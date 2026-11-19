"""Route planner: whole-day routes for all patrols by cheapest insertion (E003b).

Everything except how patrols choose spots is inherited from the champion configuration of
GreedyBfsSolver: refuel_policy="need" (agent types), path cost steps + lambda * fuel with
lambda = daySteps[day] * patrols / fuelLimits (E003c), and the refuel agent's behaviour.

Each day:
  1. Dijkstra (steps + lambda * fuel, today's traffic) from every spot and every patrol's start cell;
     each leg keeps its exact step count, fuel and directions.
  2. Build one route per patrol by cheapest insertion, in the order of the official ranking:
     brands never collected this match, then brands not yet collected today, then any spot (servings).
     A route must fit the day's steps and the patrol's current fuel; each patrol visits a spot at most
     once; planned visits to a spot never exceed its stock.
  3. Optionally improve by ruin and recreate (E003d): remove some visits (random, spatial cluster,
     or one patrol's whole route), rebuild by the same cheapest insertion, keep the result when it is
     not worse in ranking order (new-to-match brands, brands today, servings, then lower route cost).
     With lookahead (E008) a candidate is judged on today plus an estimate of tomorrow.
  4. Turn routes into actions, re-check every move against the rules, and fall back to the champion's
     plan if anything is off.
"""

from __future__ import annotations
import heapq
import math
import random
import time
from typing import Callable, Optional

from .greedy_bfs import GreedyBfsSolver
from ..core.hex_grid import HexGrid
from ..core.models import AgentKind, BoardConfig, DayState, TeamConfig, TerrainType, TrafficStatus
from ..core.simulator import HexudonSimulator

INF = float("inf")


class RoutePlannerSolver(GreedyBfsSolver):
    def __init__(self, name: str = "RoutePlanner", iterations: int = 0, seed: int = 0,
                 time_limit: Optional[float] = None, time_fraction: float = 0.4, lookahead: bool = False,
                 depot: bool = False, rescue: bool = False, guard: bool = False, depot_lam: bool = False,
                 anneal: float = 0.0, relocate: bool = False, beam: int = 0, pick_refuel: bool = False,
                 starts: str = "", rollout: int = 0, budget: float = 0.8, admit: float = 0.0,
                 rollout_days: int = 1, pack: float = 0.0, pack_beam: int = 0, lam_scale: float = 1.0,
                 mobile: bool = False, mobile_gate: float = 0.0, rescue_tour: bool = False,
                 refuel_agent: int = -1, complete: int = 0, complete_until: float = 0.5,
                 kinds_rollout: bool = False, kinds_screen_days: int = 2, kinds_budget: float = 0.5,
                 judge: bool = False, judge_days: int = 2, judge_scen: int = 2, judge_frac: float = 0.4,
                 reach: bool = False, reach_brands: int = 2, reach_patrols: int = 2,
                 alns: bool = False, rrt: float = 0.03, regret: bool = False, alns_react: float = 0.2,
                 alns_segment: int = 20, multi_stop: int = 0,
                 meet: bool = False, steady: bool = False, steady_margin: float = 0.01, steady_seeds: int = 2,
                 carry: bool = True, rollout_meet: bool = False, rollout_beam: int = 0):
        """iterations: ruin-and-recreate rounds per day after the cheapest-insertion build (0 = E003b).
        The search also stops at time_fraction * daySeconds or time_limit seconds, whichever is first.
        lookahead: judge candidate routes on today plus an estimate of tomorrow (E008).
        depot: the refuel agent waits at a depot all day and patrols may stop there to refill (E005).
        rescue: with depot, after the depot's last use the refuel agent leaves to refill overnight the
        patrol that ends the day with the least fuel, as the champion's refuel agent does (E005c).
        guard: with depot, also plan the day without the depot (first, within the same time budget) and
        submit the depot plan only if the simulator scores it at least as well in ranking order (E005c).
        depot_lam: in the depot plan, price fuel at what a refill costs, a round trip from the average spot
        to the most central plain cell per tank, instead of a whole day of all patrols per tank (E011).
        anneal: initial temperature of simulated annealing in the ruin-and-recreate loop (0 = only accept
        candidates that are not worse). A candidate with the same brand counts and fewer servings is
        accepted with probability exp(-loss / T), T falling linearly to 0 (E012).
        relocate: after every fill, run the relocate local search and fill again (E013 probe).
        beam: if > 0, also build the day's routes patrol by patrol with a beam search of this width and
        start the ruin-and-recreate search from it when it ranks higher than cheapest insertion (E013).
        pick_refuel: when a refuel agent is used, make it the agent whose choice gives the best day-1 plan
        (a quicker planner: 50 rounds, beam 100), instead of always the last agent (E014).
        starts: several day plans instead of one (E015), as "kappa:seed_offset,..." (e.g. "0:0,0.5:0,0:1");
        each is the whole day's planning with seed + seed_offset and a planning-only surcharge of kappa
        per move that starts on a road cell; a kappa ending in "s" (e.g. "0.5s") charges only road cells
        that are smooth today; an offset ending in "m" (e.g. "0:0m") also allows the moving refuel agent
        (`mobile`) for that plan. The first is the plan the solver makes without `starts`.
        rollout: if > 0, judge each plan on today plus tomorrow, planned by a quicker planner (this many
        rounds, no beam) under the traffic the plan creates; road history is the solver's own plans.
        A plan may not do worse than the first one today on new brands and brands. If 0, judge on today.
        budget: with starts and no time_limit, all plans of a day share budget * daySeconds seconds.
        admit: if > 0, start another plan only while the time left is at least admit times what the first
        plan took (its rollout included); otherwise stop there, as a skipped start rather than a capped
        search (E015c). With 0, later plans run in whatever time is left (E015).
        rollout_days: how many following days the rollout plans and adds to the score (1 = tomorrow).
        pack: if > 0, keep every feasible route each patrol had during the search (one per set of stops, the
        cheapest), then choose one route per patrol by set packing (CP-SAT, this deterministic time limit)
        in ranking order, and keep the result if it ranks higher (E017, after HALNS, Hammami 2020).
        pack_beam: with pack, also add to each patrol's pool every state of a beam search of this width over
        that patrol's routes alone (fewest steps per number of spots), so the pool is diverse.
        lam_scale: multiplies the depot plan's fuel price (depot_lam), e.g. 0.5 to spend fuel more freely.
        mobile: with depot, also try a moving refuel agent (E017): it serves one half of the spots from a
        station there, then at a switch step drives to a station in the other half for the rest of the day;
        patrols may refill at either station while the agent is there.
        mobile_gate: try the moving refuel agent only on days with more steps than mobile_gate * fuelLimits.
        rescue_tour: with rescue, after the depot's last use the refuel agent refills as many patrols as it can
        reach before the day ends, lowest fuel first, instead of only the one with the least fuel (probe, off).
        refuel_agent: when a refuel agent is used, make agent `refuel_agent` the refuel agent (a diagnostic
        to measure what the choice is worth; -1 = the usual choice).
        complete: with starts, while the kept plan misses some of the board's brands today, make up to this
        many more plans (kappa 0, new seeds), each only if it can start and finish (by the first plan's
        time) within complete_until * daySeconds; they are judged like the other starts (E018).
        kinds_rollout: choose the agent kinds by playing the match (E028): the `need` rule's kinds G, one
        refuel agent at every other position, and no refuel agent are screened on the first
        `kinds_screen_days` days with a cheap planner (20 rounds); the top 2 plus G are then played day by
        day with the rollout planner (40 rounds) and compared on the days all of them finished; ties and
        no finished day keep G. Total time <= kinds_budget * agent_selection_time_limit. Off by default.
        judge: with starts and rollout, judge the day's plans as a pool (E029) instead of one by one: every
        valid plan is kept, then all are played the same `judge_days` following days (interleaved, so on
        running out of time all have the same finished days) under `judge_scen` traffic scenarios: (1) our
        own road history only, as E015c; (2) the same, but no road clearer than today's observed status
        (background load assumed to stay). The first plan is the primary; another replaces it only if it
        is not worse on (new brands, brands) in every scenario and better in scenario 1. With no finished
        day the plans are compared on today. Plan generation gets (1 - judge_frac) of the day's budget.
        reach: guard tomorrow's brands (E030). After today's plan is chosen, an optimistic lower bound (every
        road smooth, fuel ignored, minimum over patrols and over the brand's spots, 0 if a patrol ends on
        one) is computed for each brand; a brand whose bound already exceeds tomorrow's steps cannot be
        collected tomorrow. For up to `reach_brands` such brands and the `reach_patrols` nearest patrols,
        a repositioning plan keeps the longest prefix of the patrol's route and spends the rest of the day
        driving to the brand's nearest spot; it replaces today's plan only if it is valid, not worse today
        on (new brands, brands), and better on today + tomorrow (quick planner). Also, extra seeds of
        `complete` stop when every brand still missing today is out of reach even optimistically.
        alns (E031): the ruin-and-recreate loop picks its ruin operator (random, cluster, whole route) by
        adaptive weights (roulette; every `alns_segment` rounds a weight moves `alns_react` of the way to
        its mean reward: 3 new best, 1 accepted, 0 otherwise) and accepts by record-to-record travel: a
        candidate equal to the best on (new brands, brands) is accepted while its servings are at least
        (1 - deviation) x the best's, the deviation falling linearly from `rrt` to 0. Improvements are
        always accepted, the best is kept as before. regret: recreate by regret-2 insertion (the visit whose
        second-cheapest patrol costs most more than its cheapest goes first) inside each ranking phase.
        alns also adds a fourth ruin operator, string removal (SISR-like): a run of consecutive visits around
        a random spot is cut from the route that holds it and from the nearest run of up to 2 other routes.
        multi_stop (E032): with mobile on, also try refuel schedules with 3 stations (spots split in three
        along the map's longer axis, one plain station per third, visited as a sweep from the end nearer
        the refuel agent; switches at (1/3, 2/3), (1/4, 1/2) and (1/2, 3/4) of the day). They compete with
        the two-station schedules inside the "m" start and, as before, are kept only through the rollout's
        (today + tomorrow) choice, never against today's brands. 0 = off, 3 = three stations.
        meet (E033, step 1): inside guard, also build a rendezvous plan: the refuel agent drives to meet patrols
        on their own routes (at most one meeting per patrol per day, at one of the spots of its route) instead
        of waiting at a depot. Routes are filled with an optimistic fuel budget (current fuel + one tank); then
        each patrol over its fuel gets the latest spot of its route where it still has fuel and the rest of the
        route fits one tank; the refuel agent visits the meeting spots in the patrols' arrival order and the
        later of the two waits for the other; tails that no longer fit the day or the fuel are cut. After its
        last meeting the refuel agent drives to the end cell of the patrol with the least fuel, if in time.
        The rendezvous plan is built only in one extra start (the first start's settings), where it replaces
        that start's guard choice if the simulator ranks it strictly higher today; that start then competes in
        the rollout (today + tomorrow) like the others, as E019 does for the moving refuel agent.
        steady (E034, step 1): a steadier choice between the day's plans. (1) tomorrow is planned with
        `steady_seeds` seeds and the two-day score is (min new brands, min brands, mean servings) over them;
        (2) a plan replaces the first plan only if its two-day (new brands, brands) is higher, or equal with at
        least (1 + steady_margin) x the first plan's two-day servings; (3) with `carry`, the kept plan's
        planned tomorrow is kept and offered the next day as one more candidate (its trailing wait refitted to
        the real traffic), judged like the others.
        rollout_meet / rollout_beam (E035): the quick planner that plays tomorrow in the rollout also gets the
        rendezvous plan (meet, as one more start after its first) and/or beam starts of this width, so that it
        plays tomorrow more like the real planner does. The rollout's number of rounds stays `rollout`."""
        super().__init__(name=name, refuel_policy="need", path_metric="steps_fuel")
        self.kinds_rollout = kinds_rollout
        self.kinds_screen_days = max(1, int(kinds_screen_days))
        self.kinds_budget = kinds_budget
        self.kinds_info: Optional[dict] = None
        self.judge, self.judge_days, self.judge_scen, self.judge_frac = judge, judge_days, judge_scen, judge_frac
        self.judge_log: list[dict] = []
        self.reach, self.reach_brands, self.reach_patrols = reach, reach_brands, reach_patrols
        self.reach_log: list[dict] = []
        self.alns, self.rrt, self.regret = alns, rrt, regret
        self.alns_react, self.alns_segment = alns_react, alns_segment
        self.alns_log: list[dict] = []
        self.multi_stop = multi_stop
        self.meet = meet
        self.meet_log: list[dict] = []
        self._meet_now = False
        self.meet_start = None
        self.steady, self.steady_margin, self.steady_seeds, self.carry = steady, steady_margin, steady_seeds, carry
        self._carry: Optional[tuple[int, list[list[int]]]] = None
        self.rollout_meet, self.rollout_beam = rollout_meet, rollout_beam
        self._quick_plan: Optional[list[list[int]]] = None
        self.steady_log: list[dict] = []
        self.multi_log: list[dict] = []
        self.iterations = iterations
        self.seed = seed
        self.time_limit = time_limit
        self.time_fraction = time_fraction
        self.lookahead = lookahead
        self.depot = depot
        self.rescue = rescue
        self.guard = guard
        self.depot_lam = depot_lam
        self.anneal = anneal
        self.relocate = relocate
        self.beam = beam
        self.pick_refuel = pick_refuel
        self.starts = [(float(k.rstrip("s")), k.endswith("s"), int(o.rstrip("m")), o.endswith("m"))
                       for k, o in (c.split(":") for c in starts.split(","))] if starts else []
        self.rollout_days = rollout_days
        self.pack = pack
        self.pack_beam = pack_beam
        self.lam_scale = lam_scale
        self.mobile = mobile
        self.mobile_gate = mobile_gate
        self.rescue_tour = rescue_tour
        self.refuel_agent = refuel_agent
        self.rollout = rollout
        self.budget = budget
        self.complete = complete
        self.complete_until = complete_until
        self.extra_plans = 0  # plans made by `complete` (diagnostics)
        self.kappa = 0.0  # planning-only surcharge per move from a road cell (set per plan by `starts`)
        self.kappa_smooth = False  # charge kappa only on road cells that are smooth today
        self._legs_cache: dict = {}  # Dijkstra results of the current traffic (see _legs_from)
        if self.meet and self.starts:  # E033: one more start, the first start's settings plus the rendezvous plan
            self.meet_start = len(self.starts)
            self.starts.append(self.starts[0])
        self._graphs: dict = {}
        self._sig_of = None
        self.road_stays: dict[int, list[int]] = {}  # our own road occupancy so far, as the simulator records it
        self.admit = admit
        self.start_picks: list[int] = []  # index of the chosen plan per day (diagnostics)
        self.skipped_starts = 0  # days where `admit` left some starts out for lack of time (diagnostics)
        self.guard_days = 0  # days where the guard kept the plan without the depot (diagnostics)
        self.depot_fallback_days = 0  # days where the depot plan failed the simulator check (diagnostics)
        self.fallback_days = 0   # days where the planned routes failed the self-check (diagnostics)
        self.capped_days = 0     # days where the search hit the time cap before finishing its iterations
        self.packed_days = 0     # plans where set packing over the route pool beat the search (E017)

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        if self.kinds_rollout:
            return self._kinds_by_rollout(board, initial_agents)
        types = super().select_agent_types(board, initial_agents)
        if 1 in types and 0 <= self.refuel_agent < len(types):
            return [int(i == self.refuel_agent) for i in range(len(types))]
        if not self.pick_refuel or 1 not in types:
            return types
        from ..core.models import TeamConfig as _Team
        team = _Team(game_id=board.game_id, agents=list(initial_agents))
        best = None
        for k in reversed(range(len(types))):  # ties keep the later agent, the old rule's choice first
            cand = [0] * len(types)
            cand[k] = 1
            probe = RoutePlannerSolver(iterations=50, seed=self.seed, depot=self.depot, rescue=self.rescue,
                                       depot_lam=self.depot_lam, beam=min(self.beam, 100), time_fraction=100)
            sim = HexudonSimulator(board, team)
            sim.initialize_match(cand)
            state = sim.get_day_state()
            plan = probe._plan(0, state, board, self.depot) or probe._plan(0, state, board, False)
            if plan is None:
                continue
            res = sim.simulate_day(plan)
            if not res.valid:
                continue
            score = (len(res.brands_collected_today), res.servings_collected_today)
            if best is None or score > best[0]:
                best = (score, cand)
        self.collected_brands_all_match.clear()
        return types if best is None else best[1]

    # ------------------------------------------------------------------------------------- E028
    def _kinds_probe(self, iterations: int) -> "RoutePlannerSolver":
        """A fresh planner for trial play: no cache, RNG or brand memory shared with this solver."""
        return RoutePlannerSolver(iterations=iterations, seed=self.seed, depot=self.depot, rescue=self.rescue,
                                  guard=self.guard, depot_lam=self.depot_lam, time_fraction=self.time_fraction)

    def _kinds_by_rollout(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        from ..core.models import TeamConfig as _Team
        t0 = time.perf_counter()
        budget = self.kinds_budget * float(board.agent_selection_time_limit)
        n, D = len(initial_agents), len(board.day_steps)
        G = GreedyBfsSolver.select_agent_types(self, board, initial_agents)
        cands = [list(G)]
        for k in range(n):
            c = [int(i == k) for i in range(n)]
            if c not in cands:
                cands.append(c)
        if [0] * n not in cands:
            cands.append([0] * n)
        team = _Team(game_id=board.game_id, agents=list(initial_agents))
        info = {"kinds_rule": list(G), "kinds": list(G), "screened": len(cands), "h": 0, "finalists": []}

        def left() -> float:
            return budget - (time.perf_counter() - t0)

        def play(group: list[list[int]], iterations: int, max_days: int, share: float):
            """Play the group day by day, interleaved, so on running out of time all have the same number
            of finished days. Returns (days finished by all, [cumulative score per day] per candidate)."""
            sims, probes, seen, cum = [], [], [], []
            for kinds in group:
                sim = HexudonSimulator(board, team)
                sim.initialize_match(kinds)
                sims.append(sim)
                probes.append(self._kinds_probe(iterations))
                seen.append(set())
                cum.append([])
            stop_at = time.perf_counter() + share
            done = 0
            for d in range(min(max_days, D)):
                ok = True
                for j in range(len(group)):
                    rem = stop_at - time.perf_counter()
                    if rem <= 0:
                        ok = False
                        break
                    probes[j].time_limit = max(0.05, rem / max(1, len(group) - j))
                    state = sims[j].get_day_state()
                    res = sims[j].simulate_day(probes[j].solve_day(d, state, board, team))
                    if not res.valid:                       # a probe plan the simulator rejects scores nothing
                        b2, sv = set(), 0
                    else:
                        b2, sv = res.brands_collected_today, res.servings_collected_today
                    prev = cum[j][-1] if cum[j] else (0, 0, 0)
                    cum[j].append((prev[0] + len(b2 - seen[j]), prev[1] + len(b2), prev[2] + sv))
                    seen[j] |= b2
                if not ok:
                    break
                done = d + 1
            return done, cum

        # 1) screen every candidate on the first k days with the cheap planner
        k = min(self.kinds_screen_days, D)
        h1, cum1 = play(cands, 20, k, 0.4 * max(0.0, left()))
        if h1 > 0:
            order = sorted(range(len(cands)), key=lambda j: cum1[j][h1 - 1], reverse=True)
            final = [cands[j] for j in order[:2]]
        else:
            final = []
        if list(G) not in final:
            final.append(list(G))
        # 2) the finalists, same planner, same days; compare only on the days all of them finished
        h2, cum2 = play(final, 40, D, max(0.0, left()))
        info["h"] = h2
        info["finalists"] = [{"kinds": final[j], "score": list(cum2[j][h2 - 1]) if h2 else None}
                             for j in range(len(final))]
        chosen = list(G)
        if h2 > 0:
            gi = final.index(list(G))
            best = gi
            for j in range(len(final)):
                if cum2[j][h2 - 1] > cum2[best][h2 - 1]:
                    best = j
            chosen = final[best]
        info["kinds"] = chosen
        info["seconds"] = round(time.perf_counter() - t0, 3)
        info["screen_days"] = h1
        self.kinds_info = info
        self.collected_brands_all_match.clear()
        return chosen

    def _legs_from(self, grid: HexGrid, board: BoardConfig, root: int, traffics: dict[int, TrafficStatus],
                   lam: float) -> tuple[dict[int, int], dict[int, int], dict[int, tuple[int, int]]]:
        """Dijkstra by steps + lam * fuel from root: (steps, fuel, prev) per reached cell.
        Results are cached for the day (same board, traffic, lam and road surcharge give the same legs), and
        the per-cell costs and neighbour lists are tables built once; the search itself is unchanged."""
        sig = self._traffic_sig(traffics)
        key = (id(board), sig, root, lam, self.kappa, self.kappa_smooth)
        hit = self._legs_cache.get(key)
        if hit is not None:
            return hit
        nb, ds_of, df_of, pen_of = self._graph(grid, board, traffics, sig)
        cost = {root: 0.0}
        steps = {root: 0}
        fuel = {root: 0}
        prev: dict[int, tuple[int, int]] = {}
        pq = [(0.0, root)]
        while pq:
            c, u = heapq.heappop(pq)
            if c > cost[u]:
                continue
            ds, df, pen = ds_of[u], df_of[u], pen_of[u]
            ldf = lam * df
            for direction, v in nb[u]:
                nc = c + ds + pen + ldf
                if nc < cost.get(v, INF):
                    cost[v] = nc
                    steps[v] = steps[u] + ds
                    fuel[v] = fuel[u] + df
                    prev[v] = (direction, u)
                    heapq.heappush(pq, (nc, v))
        out = (steps, fuel, prev)
        self._legs_cache[key] = out
        return out

    def _traffic_sig(self, traffics: dict[int, TrafficStatus]) -> tuple:
        """A hashable copy of the day's traffic, computed once per traffic dict; a new day clears the caches."""
        if self._sig_of is not None and self._sig_of[0] is traffics:
            return self._sig_of[1]
        sig = tuple(sorted((p, int(t)) for p, t in traffics.items()))
        if self._sig_of is None or self._sig_of[1] != sig:
            self._legs_cache, self._graphs = {}, {}
        self._sig_of = (traffics, sig)
        return sig

    def _graph(self, grid: HexGrid, board: BoardConfig, traffics, sig: tuple):
        """Per cell: passable neighbours (direction order), step duration, fuel and road surcharge."""
        key = (id(board), sig, self.kappa, self.kappa_smooth)
        g = self._graphs.get(key)
        if g is None:
            n = board.width * board.height
            nb = [grid.get_all_neighbors(u, check_passable=True) for u in range(n)]
            ds_of = [self._get_step_duration(grid, board, u, traffics) for u in range(n)]
            df_of = [self._get_fuel_cost(grid, board, u) for u in range(n)]
            pen_of = [0.0] * n
            if self.kappa:
                for u in range(n):
                    r, col = grid.pos_to_coord(u)
                    if board.cells[r][col] == TerrainType.ROAD and not (
                            self.kappa_smooth and traffics.get(u, TrafficStatus.SMOOTH) != TrafficStatus.SMOOTH):
                        pen_of[u] = self.kappa
            g = self._graphs[key] = (nb, ds_of, df_of, pen_of)
        return g

    @staticmethod
    def _directions(prev: dict[int, tuple[int, int]], root: int, target: int) -> list[int]:
        path, v = [], target
        while v != root:
            direction, v = prev[v]
            path.append(direction)
        return path[::-1]

    def solve_day(self, day: int, day_state: DayState, board: BoardConfig, team_config: TeamConfig) -> list[list[int]]:
        if day == 0:
            self.collected_brands_all_match.clear()
            self.road_stays = {}
        if not self.starts:
            return self._solve_one(day, day_state, board, team_config)
        seen_before = set(self.collected_brands_all_match)
        plan = self._multi(day, day_state, board, team_config)
        if self.reach and day + 1 < len(board.day_steps):
            plan = self._reach_fix(day, day_state, board, team_config, plan, seen_before)
        if self.rollout:
            sim = self._sim_from(board, day_state)
            sim.simulate_day(plan)
            self.road_stays = sim.road_stays
        return plan

    def _sim_from(self, board: BoardConfig, day_state: DayState) -> HexudonSimulator:
        """A simulator at the start of this day that also knows our road history, so the traffic it
        computes for tomorrow is the one a single-team match would get."""
        sim = HexudonSimulator.from_day_state(board, day_state)
        sim.road_stays = {pos: list(v) for pos, v in self.road_stays.items()}
        return sim

    def _multi(self, day: int, day_state: DayState, board: BoardConfig, team_config: TeamConfig) -> list[list[int]]:
        """E015: one plan per entry of `starts`, sharing the day's time budget; keep the best by today
        (rollout = 0) or by today + a quick plan of tomorrow, never worse than the first plan today."""
        t0, limit, seen, seed = time.perf_counter(), self.time_limit, set(self.collected_brands_all_match), self.seed
        mobile = self.mobile
        total = limit if limit is not None else self.budget * board.day_seconds[day] if board.day_seconds else None
        last = day + 1 >= len(board.day_steps)
        judging = self.judge and self.rollout and not last
        full_total = total
        if judging and total is not None:
            total = total * (1.0 - self.judge_frac)
        pool: list = []
        best = first_today = first_secs = None
        best_b1 = None
        primary = best_q = None
        n_brands = len({s.brand for s in board.spots})
        extra_seed = max(o for _, _, o, _ in self.starts) + 1
        until = self.complete_until * board.day_seconds[day] if board.day_seconds else None
        try:
            for n in range(len(self.starts) + self.complete):
                if n == 1:
                    first_secs = time.perf_counter() - t0
                if n < len(self.starts):
                    kappa, smooth, offset, mob = self.starts[n]
                    if mob and not mobile and board.day_steps[day] <= self.mobile_gate * board.fuel_limits:
                        continue  # E019: below the gate a mobile start would repeat a plain one
                else:  # E018: more seeds while today's kept plan misses a brand
                    if best is None or best[4][1] >= n_brands:
                        break
                    if self.reach and best_b1 is not None:
                        missing = {sp.brand for sp in board.spots} - best_b1
                        lb = self._brand_bounds(board, [a.pos for a in day_state.agents
                                                        if a.kind == AgentKind.PATROL], day_state.traffics)
                        if missing and all(lb.get(b, math.inf) > board.day_steps[day] for b in missing):
                            self.reach_log.append({"day": day, "stop_seeds": sorted(missing)})
                            break
                    if until is not None and time.perf_counter() - t0 + first_secs > until:
                        break
                    kappa, smooth, offset, mob = 0.0, False, extra_seed + n - len(self.starts), False
                    self.extra_plans += 1
                left = None if total is None else total - (time.perf_counter() - t0)
                if len(self.starts) > n > 0 and left is not None and self.admit and left < self.admit * first_secs:
                    self.skipped_starts += 1
                    break
                if n and left is not None and left <= 0:
                    self.capped_days += 1
                    break
                self.kappa, self.kappa_smooth, self.seed, self.time_limit = kappa, smooth, seed + offset, left
                self.mobile = mobile or mob
                self._meet_now = n == self.meet_start
                self.collected_brands_all_match = set(seen)
                plan = self._solve_one(day, day_state, board, team_config)
                after = set(self.collected_brands_all_match)
                sim = self._sim_from(board, day_state)
                res = sim.simulate_day(plan)
                if not res.valid:
                    continue
                b1 = res.brands_collected_today
                today = (len(b1 - seen), len(b1))
                score = (*today, res.servings_collected_today)
                if judging:
                    pool.append({"n": n, "plan": plan, "after": after, "today": today, "score": score, "sim": sim,
                                 "b1": set(b1)})
                    if best is None or score > best[0]:
                        best = (score, n, plan, after, today)
                        best_b1 = set(b1)
                    continue
                if first_today is None:
                    first_today = today
                elif self.rollout and today < first_today:
                    continue
                qplan = None
                if self.rollout and not last:
                    if self.steady:
                        score, qplan = self._steady_score(day, sim, board, team_config, seen | b1, score, seed, t0,
                                                          total)
                    else:
                        score = self._tomorrow(day, sim, board, team_config, seen | b1, score, seed, t0, total)
                if self.steady:
                    if primary is None:
                        primary = score
                    elif not self._beats(score, primary):
                        continue
                if best is None or score > best[0]:
                    best = (score, n, plan, after, today)
                    best_b1 = set(b1)
                    best_q = qplan
            # E034: yesterday's planned continuation as one more candidate
            if self.steady and self.carry and self._carry is not None and self._carry[0] == day and best is not None:
                cplan = self._refit(self._carry[1], day_state, board, board.day_steps[day])
                left = None if total is None else total - (time.perf_counter() - t0)
                if cplan is not None and (left is None or left > 0):
                    sim = self._sim_from(board, day_state)
                    res = sim.simulate_day(cplan)
                    entry = {"day": day, "carry": "invalid"}
                    if res.valid:
                        b1 = res.brands_collected_today
                        today = (len(b1 - seen), len(b1))
                        entry["carry"] = "worse_today"
                        if not (self.rollout and first_today is not None and today < first_today):
                            score, qplan = (*today, res.servings_collected_today), None
                            if self.rollout and not last:
                                score, qplan = self._steady_score(day, sim, board, team_config, seen | b1, score,
                                                                  seed, t0, total)
                            entry["carry"] = "lost"
                            if (primary is None or self._beats(score, primary)) and score > best[0]:
                                best = (score, -1, cplan, seen | b1, today)
                                best_b1, best_q = set(b1), qplan
                                entry["carry"] = "kept"
                    self.steady_log.append(entry)
        finally:
            self.kappa, self.kappa_smooth, self.seed, self.time_limit, self.mobile = 0.0, False, seed, limit, mobile
            self._meet_now = False
        if self.steady:
            self._carry = (day + 1, best_q) if (best is not None and best_q is not None) else None
            if best is not None:
                self.steady_log.append({"day": day, "pick": best[1]})
        if best is None:  # every plan failed the check: the single-plan path has its own fallbacks
            self.collected_brands_all_match = set(seen)
            return self._solve_one(day, day_state, board, team_config)
        if judging and pool:
            deadline = t0 + full_total if full_total is not None else None
            pick = self._judge_pool(pool, day, day_state, board, team_config, seen, seed, deadline)
            best = (pick["score"], pick["n"], pick["plan"], pick["after"], pick["today"])
        _, n, plan, after, _ = best
        self.start_picks.append(n)
        self.collected_brands_all_match = after
        return plan

    def _judge_pool(self, pool: list, day: int, day_state: DayState, board: BoardConfig, team_config: TeamConfig,
                    seen: set[int], seed: int, deadline: Optional[float]) -> dict:
        """E029: play every plan of the pool the same following days under each scenario; pick by the rule in
        the constructor's docstring. Logs one entry per day in self.judge_log."""
        import copy as _copy
        observed = {p: int(st) for p, st in day_state.traffics.items() if int(st) > 0}
        scen = [None, observed][: max(1, min(2, self.judge_scen))]
        H = min(self.judge_days, len(board.day_steps) - 1 - day)
        runs = []                                   # [candidate][scenario] -> dict(sim, quick, seen, cum)
        for c in pool:
            row = []
            for sc in scen:
                sim = _copy.deepcopy(c["sim"])
                if sc:
                    self._floor_traffic(sim, sc)
                quick = RoutePlannerSolver(iterations=self.rollout, seed=seed, depot=self.depot, rescue=self.rescue,
                                           guard=self.guard, depot_lam=self.depot_lam,
                                           time_fraction=self.time_fraction)
                quick.collected_brands_all_match = seen | c["b1"]
                row.append({"sim": sim, "quick": quick, "seen": seen | c["b1"], "cum": [c["score"]]})
            runs.append(row)
        depth = 0
        for d in range(1, H + 1):
            ok = True
            jobs = [(i, j) for i in range(len(runs)) for j in range(len(scen))]
            for k, (i, j) in enumerate(jobs):
                r = runs[i][j]
                if deadline is not None:
                    rem = deadline - time.perf_counter()
                    if rem <= 0:
                        ok = False
                        break
                    r["quick"].time_limit = max(0.02, rem / (len(jobs) - k))
                sim = r["sim"]
                res = sim.simulate_day(r["quick"].solve_day(day + d, sim.get_day_state(), board, team_config))
                b2 = res.brands_collected_today if res.valid else set()
                sv = res.servings_collected_today if res.valid else 0
                prev = r["cum"][-1]
                r["cum"].append((prev[0] + len(b2 - r["seen"]), prev[1] + len(b2), prev[2] + sv))
                r["seen"] = r["seen"] | b2
                if scen[j]:
                    self._floor_traffic(sim, scen[j])
            if not ok:
                break
            depth = d
        prim = 0                                    # the first plan of the day (the champion's own)
        chosen = prim
        if depth > 0:
            at = lambda i, j: runs[i][j]["cum"][depth]
            for i in range(len(pool)):
                if i == prim:
                    continue
                if all(at(i, j)[:2] >= at(prim, j)[:2] for j in range(len(scen))) and at(i, 0) > at(chosen, 0):
                    if chosen == prim or all(at(i, j)[:2] >= at(chosen, j)[:2] for j in range(len(scen))):
                        chosen = i
        else:                                       # nothing played: compare on today, as without rollout
            chosen = max(range(len(pool)), key=lambda i: pool[i]["score"])
        best_today_c2 = max(c["today"][1] for c in pool)
        self.judge_log.append({"day": day, "pool": len(pool), "depth": depth, "scen": len(scen),
                               "chosen": pool[chosen]["n"], "primary": pool[prim]["n"],
                               "today_c2": pool[chosen]["today"][1], "best_today_c2": best_today_c2})
        return pool[chosen]

    @staticmethod
    def _floor_traffic(sim: HexudonSimulator, floor: dict[int, int]) -> None:
        """Scenario 2 of E029: tomorrow's road status is never clearer than today's observed one."""
        for p, st in floor.items():
            cur = sim.traffics.get(p, TrafficStatus.SMOOTH)
            if int(cur) < st:
                sim.traffics[p] = TrafficStatus(st)

    # ------------------------------------------------------------------------------------- E030
    @staticmethod
    def _step_cost(board: BoardConfig, pos: int, traffics: Optional[dict]) -> int:
        """Steps of a move starting on `pos`; with traffics None every road counts as smooth (optimistic)."""
        r, c = divmod(pos, board.width)
        t = TerrainType(board.cells[r][c])
        if t == TerrainType.PLAIN:
            return 2
        if t == TerrainType.MOUNTAIN:
            return 3
        if traffics is None:
            return 1
        return (1, 2, 4)[int(traffics.get(pos, TrafficStatus.SMOOTH))]

    def _step_tree(self, board: BoardConfig, sources: list[int], traffics: Optional[dict]):
        """Dijkstra by steps only (no fuel) from several sources: (dist, prev(dir, from))."""
        grid = HexGrid(board.width, board.height, board.cells)
        dist = {p: 0 for p in sources}
        prev: dict[int, tuple[int, int]] = {}
        pq = [(0, p) for p in sources]
        heapq.heapify(pq)
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, math.inf):
                continue
            w = self._step_cost(board, u, traffics)
            for k in range(6):
                v = grid.get_neighbor_pos(u, k)
                if v is None:
                    continue
                r, c = divmod(v, board.width)
                if TerrainType(board.cells[r][c]) == TerrainType.POND:
                    continue
                nd = d + w
                if nd < dist.get(v, math.inf):
                    dist[v] = nd
                    prev[v] = (k, u)
                    heapq.heappush(pq, (nd, v))
        return dist, prev

    def _brand_bounds(self, board: BoardConfig, patrol_cells: list[int], traffics: Optional[dict]) -> dict:
        """Optimistic lower bound of the steps any patrol needs to reach each brand (0 if one stands on it)."""
        dist, _ = self._step_tree(board, list(patrol_cells), traffics)
        out: dict[int, float] = {}
        for sp in board.spots:
            out[sp.brand] = min(out.get(sp.brand, math.inf), dist.get(sp.pos, math.inf))
        return out

    def _reach_fix(self, day: int, day_state: DayState, board: BoardConfig, team_config: TeamConfig,
                   plan: list[list[int]], seen: set[int]) -> list[list[int]]:
        sim0 = self._sim_from(board, day_state)
        res0 = sim0.simulate_day(plan)
        if not res0.valid:
            return plan
        patrols = [i for i, a in enumerate(day_state.agents) if a.kind == AgentKind.PATROL]
        if not patrols:
            return plan
        ends = {i: sim0.agents[i].pos for i in patrols}
        S1 = board.day_steps[day + 1]
        lb = self._brand_bounds(board, list(ends.values()), None)
        far = sorted((b for b, v in lb.items() if v > S1), key=lambda b: -lb[b])[: self.reach_brands]
        entry = {"day": day, "unreachable": far, "bound": {b: lb[b] for b in far}, "fixed": None}
        if not far:
            self.reach_log.append(entry)
            return plan
        b1 = res0.brands_collected_today
        today0 = (len(b1 - seen), len(b1))
        stop = time.perf_counter() + 0.15 * float(board.day_seconds[day] if board.day_seconds else 10.0)
        calls = [1 + len(far) * self.reach_patrols]

        def share() -> tuple[float, float]:
            now = time.perf_counter()
            calls[0] = max(1, calls[0] - 1)
            return now, max(0.05, (stop - now) / (calls[0] + 1))
        t_, b_ = share()
        base_score = self._tomorrow(day, sim0, board, team_config, seen | b1, (*today0, res0.servings_collected_today),
                                    self.seed, t_, b_)
        best = (base_score, plan, set(b1))
        S = board.day_steps[day]
        for b in far:
            targets = [sp.pos for sp in board.spots if sp.brand == b]
            for i in sorted(patrols, key=lambda i: min(self._step_tree(board, [ends[i]], None)[0].get(t, math.inf)
                                                        for t in targets))[: self.reach_patrols]:
                cand = self._reposition(board, day_state, plan, i, targets, S)
                if cand is None:
                    continue
                sim = self._sim_from(board, day_state)
                res = sim.simulate_day(cand)
                if not res.valid:
                    continue
                c1 = res.brands_collected_today
                today = (len(c1 - seen), len(c1))
                if today < today0:
                    continue
                if time.perf_counter() >= stop:
                    break
                t_, b_ = share()
                score = self._tomorrow(day, sim, board, team_config, seen | c1,
                                       (*today, res.servings_collected_today), self.seed, t_, b_)
                if score > best[0]:
                    best = (score, cand, set(c1))
                    entry["fixed"] = {"brand": b, "patrol": i}
        self.reach_log.append(entry)
        if best[1] is not plan:
            self.collected_brands_all_match = seen | best[2]
        return best[1]

    def _reposition(self, board: BoardConfig, day_state: DayState, plan: list[list[int]], i: int,
                    targets: list[int], S: int) -> Optional[list[list[int]]]:
        """Keep the longest prefix of patrol i's actions after which it can still drive (today's traffic,
        steps only) to the nearest target before the day ends; the simulator checks fuel afterwards."""
        grid = HexGrid(board.width, board.height, board.cells)
        traffics = day_state.traffics
        acts = plan[i]
        pos, t = day_state.agents[i].pos, 0
        prefixes = [(0, pos, t)]
        for k, a in enumerate(acts):
            if a < 0:
                t += -a
            else:
                t += self._step_cost(board, pos, traffics)
                pos = grid.get_neighbor_pos(pos, a)
            prefixes.append((k + 1, pos, t))
        for k, p, t in reversed(prefixes):
            if t > S:
                continue
            dist, prev = self._step_tree(board, [p], traffics)
            tgt = min(targets, key=lambda x: dist.get(x, math.inf))
            if dist.get(tgt, math.inf) + t > S:
                continue
            path, u = [], tgt
            while u != p:
                d, u0 = prev[u]
                path.append(d)
                u = u0
            path.reverse()
            new = list(acts[:k]) + path
            used = t + dist[tgt]
            if used < S:
                new.append(-(S - used))
            out = [list(x) for x in plan]
            out[i] = new
            return out
        return None

    # ------------------------------------------------------------------------------------- E034
    def _beats(self, score: tuple, primary: tuple) -> bool:
        """A challenger replaces the first plan only with more (new brands, brands), or the same and clearly
        more servings."""
        if score[:2] != primary[:2]:
            return score[:2] > primary[:2]
        return score[2] >= primary[2] * (1.0 + self.steady_margin)

    def _steady_score(self, day: int, sim: HexudonSimulator, board: BoardConfig, team_config: TeamConfig,
                      seen: set[int], score: tuple, seed: int, t0: float, total: Optional[float]):
        """Two-day score over several tomorrow seeds: (min, min, mean); also the first seed's tomorrow plan."""
        import copy as _copy
        outs, qplan = [], None
        k = max(1, int(self.steady_seeds))
        for j in range(k):
            s2 = sim if j == k - 1 else _copy.deepcopy(sim)
            self._quick_plan = None
            outs.append(self._tomorrow(day, s2, board, team_config, set(seen), score, seed + 7919 * j, t0, total))
            if j == 0:
                qplan = self._quick_plan
        out = (min(o[0] for o in outs), min(o[1] for o in outs), sum(o[2] for o in outs) / len(outs))
        return out, qplan

    def _refit(self, plan: list[list[int]], day_state: DayState, board: BoardConfig, S: int) -> Optional[list[list[int]]]:
        """Yesterday's planned actions for today, each agent's trailing wait refitted to today's traffic;
        None if some agent no longer fits the day (the simulator checks everything else)."""
        if plan is None or len(plan) != len(day_state.agents):
            return None
        grid = HexGrid(board.width, board.height, board.cells)
        out = []
        for i, acts in enumerate(plan):
            acts = list(acts)
            while acts and acts[-1] < 0:
                acts.pop()
            pos, t = day_state.agents[i].pos, 0
            for a in acts:
                if a < 0:
                    t += -a
                else:
                    t += self._get_step_duration(grid, board, pos, day_state.traffics)
                    pos = grid.get_neighbor_pos(pos, a)
                    if pos is None:
                        return None
            if t > S:
                return None
            if t < S:
                acts.append(-(S - t))
            out.append(acts)
        return out

    def quick_kwargs(self) -> dict:
        """Settings of the quick planner that plays the rollout's days."""
        kw = dict(iterations=self.rollout, depot=self.depot, rescue=self.rescue, guard=self.guard,
                  depot_lam=self.depot_lam, time_fraction=self.time_fraction)
        if self.rollout_meet:
            kw.update(meet=True, starts="0:0")
        if self.rollout_beam:
            kw.update(beam=self.rollout_beam)
        return kw

    def _tomorrow(self, day: int, sim: HexudonSimulator, board: BoardConfig, team_config: TeamConfig,
                  seen: set[int], score: tuple[int, int, int], seed: int, t0: float,
                  total: Optional[float], quick_kw: Optional[dict] = None) -> tuple[int, int, int]:
        """Today's score plus the next `rollout_days` days', planned by a quick planner from where today's
        plan leaves us."""
        quick = RoutePlannerSolver(seed=seed, **(quick_kw if quick_kw is not None else self.quick_kwargs()))
        quick.collected_brands_all_match = set(seen)
        for d in range(day + 1, min(day + 1 + self.rollout_days, len(board.day_steps))):
            if total is not None:
                quick.time_limit = max(0.0, total - (time.perf_counter() - t0))
            qp = quick.solve_day(d, sim.get_day_state(), board, team_config)
            if d == day + 1:
                self._quick_plan = qp
            res = sim.simulate_day(qp)
            if not res.valid:
                break
            b2 = res.brands_collected_today
            score = (score[0] + len(b2 - seen), score[1] + len(b2), score[2] + res.servings_collected_today)
            seen = seen | b2
        return score

    def _solve_one(self, day: int, day_state: DayState, board: BoardConfig, team_config: TeamConfig) -> list[list[int]]:
        if self.depot and self.guard:
            plan = self._guarded(day, day_state, board)
        else:
            plan = self._plan(day, day_state, board, self.depot)
        if plan is None and self.depot:
            self.depot_fallback_days += 1
            plan = self._plan(day, day_state, board, False)
        if plan is None:
            self.fallback_days += 1
            return super().solve_day(day, day_state, board, team_config)
        return plan

    def _guarded(self, day: int, day_state: DayState, board: BoardConfig) -> Optional[list[list[int]]]:
        """E005c: the plan without the depot first, then the depot plan in the time left; keep the depot plan
        unless the simulator ranks the other one higher (new brands, brands today, servings)."""
        t0, limit, seen = time.perf_counter(), self.time_limit, set(self.collected_brands_all_match)

        def rank(plan):
            res = HexudonSimulator.from_day_state(board, day_state).simulate_day(plan)
            brands = res.brands_collected_today
            return (len(brands - seen), len(brands), res.servings_collected_today) if res.valid else None

        plain = self._plan(day, day_state, board, False)
        plain_brands = set(self.collected_brands_all_match)
        self.collected_brands_all_match = set(seen)
        if limit is not None:
            self.time_limit = max(0.0, limit - (time.perf_counter() - t0))
        try:
            depot = self._plan(day, day_state, board, True)
        finally:
            self.time_limit = limit
        choice, choice_brands = plain, plain_brands
        if depot is None:
            self.depot_fallback_days += 1
        else:
            plain_rank = rank(plain) if plain is not None else None
            if plain_rank is None or rank(depot) >= plain_rank:
                choice, choice_brands = depot, set(self.collected_brands_all_match)
            else:
                self.guard_days += 1
        if self._meet_now:  # E033: the rendezvous plan, kept only if it ranks strictly higher
            self.collected_brands_all_match = set(seen)
            if limit is not None:
                self.time_limit = max(0.0, limit - (time.perf_counter() - t0))
            try:
                mplan = self._plan(day, day_state, board, False, meet=True)
            finally:
                self.time_limit = limit
            if mplan is not None:
                mr, cr = rank(mplan), (rank(choice) if choice is not None else None)
                if mr is not None and (cr is None or mr > cr):
                    self.meet_log.append({"day": day, "kept": True, "meet": mr, "other": cr})
                    return mplan
                self.meet_log.append({"day": day, "kept": False, "meet": mr, "other": cr})
        self.collected_brands_all_match = choice_brands
        return choice

    def _plan(self, day: int, day_state: DayState, board: BoardConfig, depot: bool = False,
              meet: bool = False) -> Optional[list[list[int]]]:
        t0 = time.perf_counter()
        grid = HexGrid(board.width, board.height, board.cells)
        S = board.day_steps[day]
        traffics = day_state.traffics
        agents = day_state.agents
        patrols = [i for i, a in enumerate(agents) if a.kind == AgentKind.PATROL]
        if not patrols:
            return None
        lam = S * len(patrols) / board.fuel_limits
        spots = [s.pos for s in board.spots]
        roots = set(spots) | {agents[i].pos for i in patrols}
        legs = {r: self._legs_from(grid, board, r, traffics, lam) for r in roots}
        refuel_idx = next((i for i, a in enumerate(agents) if a.kind == AgentKind.REFUEL), None)
        if meet and refuel_idx is None:
            return None
        if (depot or meet) and self.depot_lam and refuel_idx is not None:
            central = self._central_cell(grid, board, legs, spots)
            if central is not None:
                lam = self.lam_scale * 2 * sum(legs[s][0][central] for s in spots) / len(spots) / board.fuel_limits
                legs = {r: self._legs_from(grid, board, r, traffics, lam) for r in roots}

        args = (patrols, {p: agents[p].pos for p in patrols}, {p: agents[p].fuel for p in patrols}, S, lam, spots,
                {s.pos: s.brand for s in board.spots}, {s.pos: s.max_stocks for s in board.spots},
                set(self.collected_brands_all_match), legs)
        if meet:
            depot = False
            rstart = agents[refuel_idx].pos
            rlegs = lambda c: self._legs_from(grid, board, c, traffics, 0.0)
            day_routes = MeetRoutes(*args, tank=board.fuel_limits, rstart=rstart, rlegs=rlegs)
            day_routes.fill()
        elif depot and refuel_idx is not None:
            day_routes, refuel_steps, refuel_prev = self._depot_routes(
                grid, board, day, traffics, agents[refuel_idx].pos, legs, args)
        else:
            depot = False
            day_routes = DayRoutes(*args)
            day_routes.fill()

        # Lookahead (E008): add tomorrow's estimated score, using tomorrow's real step budget.
        nxt = None
        if self.lookahead and day + 1 < len(board.day_steps):
            nxt = (board.day_steps[day + 1], board.fuel_limits)

        def score(r: "DayRoutes") -> tuple:
            return r.objective() if nxt is None else r.two_day_objective(*nxt)

        if self.relocate:
            day_routes.improve()
            day_routes.fill()
        # Beam search starts (E013): each is searched as well, so a start that misses a brand can be repaired.
        starts = [day_routes]
        if self.beam and depot:
            for brands_first in (True, False):
                alt = day_routes.copy()
                alt.beam_build(self.beam, brands_first)
                alt.fill()
                if all(alt.feasible(p) for p in alt.patrols):
                    starts.append(alt)

        # Ruin and recreate (E003d): keep a rebuilt solution when it is not worse in ranking order.
        cap = self.time_fraction * board.day_seconds[day] if board.day_seconds else float("inf")
        if self.time_limit is not None:
            cap = min(cap, self.time_limit)
        best, best_obj, capped = None, None, False
        pool: dict[int, dict[frozenset, tuple[float, list[int]]]] = {p: {} for p in patrols}

        def collect(r: "DayRoutes") -> None:
            for p in r.patrols:
                key, c = frozenset(r.route[p]), r.cost(p)
                if (key not in pool[p] or c < pool[p][key][0]) and r.feasible(p):
                    pool[p][key] = (c, list(r.route[p]))

        for n, start in enumerate(starts):
            rng = random.Random(self.seed * 1_000_003 + day + 7_919 * n)
            if self.regret:
                start.regret = True
            weights, reward, used = [1.0] * 4, [0.0] * 4, [0] * 4
            current, cur_obj = start, score(start)
            if self.pack:
                collect(start)
            if best is None or cur_obj > best_obj:
                best, best_obj = current, cur_obj
            rounds = self.iterations // len(starts)
            if self.alns:
                self.alns_log.append({"day": day, "start": n})  # the same total budget, shared by the starts
            for k in range(rounds):
                if time.perf_counter() - t0 > cap:
                    capped = True
                    break
                cand = current.copy()
                op = None
                if self.alns:
                    op = rng.choices(range(4), weights=weights)[0]
                    cand.force_op = op
                cand.ruin(rng)
                cand.force_op = None
                cand.fill()
                if self.relocate:
                    cand.improve()
                    cand.fill()
                if self.pack:
                    collect(cand)
                obj = score(cand)
                temp = self.anneal * (1 - k / rounds)
                if self.alns:
                    dev = self.rrt * (1 - k / rounds)
                    gain = 0.0
                    if obj >= cur_obj or (obj[:2] == best_obj[:2] and obj[2] >= (1 - dev) * best_obj[2]):
                        current, cur_obj, gain = cand, obj, 1.0
                        if obj > best_obj:
                            best, best_obj, gain = cand, obj, 3.0
                    reward[op] += gain
                    used[op] += 1
                    if (k + 1) % self.alns_segment == 0:
                        for j in range(4):
                            if used[j]:
                                weights[j] = (1 - self.alns_react) * weights[j] + self.alns_react * reward[j] / used[j]
                            weights[j] = max(weights[j], 0.05)
                        reward, used = [0.0] * 4, [0] * 4
                    continue
                if obj >= cur_obj or (temp > 0 and obj[:2] == cur_obj[:2]
                                      and rng.random() < math.exp((obj[2] - cur_obj[2]) / temp)):
                    current, cur_obj = cand, obj
                    if obj > best_obj:
                        best, best_obj = cand, obj
        self.capped_days += capped
        if self.alns and self.alns_log:
            self.alns_log[-1]["weights"] = [round(w, 3) for w in weights]
        if self.pack and nxt is None:
            if self.pack_beam:
                for p in patrols:
                    for route in best.beam_pool(p, self.pack_beam):
                        trial = best.copy()
                        trial.route[p] = route
                        trial.recompute(p)
                        key, c = frozenset(route), trial.cost(p)
                        if (key not in pool[p] or c < pool[p][key][0]) and trial.feasible(p):
                            pool[p][key] = (c, route)
            packed = self._pack(best, pool)
            if packed is not None and score(packed) > best_obj:
                best = packed
                self.packed_days += 1
        day_routes = best

        if meet:
            plans = self._meet_actions(day_routes, legs, refuel_idx, len(agents), grid, board, traffics)
            res = HexudonSimulator.from_day_state(board, day_state).simulate_day(plans) if plans else None
            if res is None or not res.valid:
                self.meet_log.append({"day": day, "valid": False, "err": getattr(res, "error_message", "build")})
                return None
            self.meet_log.append({"day": day, "valid": True, "meets": len(day_routes.schedule)})
            self.collected_brands_all_match |= day_routes.today()
            return plans
        if depot:
            rescue_legs = self._legs_from(grid, board, day_routes.depot, traffics, 0.0) if self.rescue else None
            tour = (lambda c: self._legs_from(grid, board, c, traffics, 0.0)) if self.rescue_tour else None
            plans = self._depot_actions(day_routes, legs, refuel_prev, agents[refuel_idx].pos, refuel_idx, len(agents),
                                        rescue_legs, tour)
            res = HexudonSimulator.from_day_state(board, day_state).simulate_day(plans)
            if not res.valid:
                return None
            self.collected_brands_all_match |= day_routes.today()
            return plans
        self.collected_brands_all_match |= day_routes.today()

        plans: list[list[int]] = [[] for _ in agents]
        end_pos, end_fuel = {}, {}
        for p in patrols:
            actions: list[int] = []
            node = day_routes.start[p]
            for v in day_routes.route[p]:
                actions += self._directions(legs[node][2], node, v)
                node = v
            used = self._check(grid, board, traffics, day_routes.start[p], day_routes.fuel[p], actions, S)
            if used is None:
                return None
            if used < S:
                actions.append(-(S - used))
            plans[p] = actions
            end_pos[p], end_fuel[p] = node, day_routes.fuel[p] - day_routes.tot_f[p]

        if refuel_idx is not None:
            plans[refuel_idx] = self._plan_refuel(grid, board, day_state, S, refuel_idx, end_pos, end_fuel)
        return plans

    def _pack(self, template: "DayRoutes", pool: dict[int, dict]) -> Optional["DayRoutes"]:
        """Set packing over the route pool: one route per patrol (the empty route included), visits per spot
        within its stock, maximizing new brands, then brands today, then servings, then lower route cost."""
        from ortools.sat.python import cp_model
        r0 = template
        visits0 = {v: 0 for v in r0.spots}
        parked = {}
        for p in r0.patrols:  # a patrol parked on a spot collects there first (DayRoutes.visit_sets)
            v = r0.start[p]
            if v in r0.stock and visits0[v] < r0.stock[v]:
                visits0[v] += 1
                parked[p] = v
        brands0 = {r0.brand[v] for v in parked.values()}
        m = cp_model.CpModel()
        choice: dict[int, list[tuple[object, list[int]]]] = {}
        cover_spot: dict[int, list] = {v: [] for v in r0.spots}
        cover_brand: dict[int, list] = {}
        cost_terms = []
        for p in r0.patrols:
            routes = [(0.0, [])] + [cr for cr in pool[p].values() if cr[1]]
            if r0.route[p] and all(route != r0.route[p] for _, route in routes):
                routes.append((r0.cost(p), list(r0.route[p])))
            choice[p] = []
            for c, route in routes:
                x = m.NewBoolVar("")
                choice[p].append((x, route))
                cost_terms.append(int(round(c * 10)) * x)
                for v in set(route):
                    if v in cover_spot and parked.get(p) != v:
                        cover_spot[v].append(x)
                        cover_brand.setdefault(r0.brand[v], []).append(x)
            m.AddExactlyOne(x for x, _ in choice[p])
            for x, route in choice[p]:  # start from the search's own solution
                m.AddHint(x, route == r0.route[p])
        for v, xs in cover_spot.items():
            if xs:
                m.Add(sum(xs) <= r0.stock[v] - visits0[v])
        new_terms, brand_terms = [], []
        for b in set(r0.brand.values()):
            if b in brands0:
                continue
            xs = cover_brand.get(b)
            if not xs:
                continue
            y = m.NewBoolVar("")
            m.Add(y <= sum(xs))
            brand_terms.append(y)
            if b not in r0.seen:
                new_terms.append(y)
        servings = [x for xs in cover_spot.values() for x in xs]
        m.Maximize(10**12 * sum(new_terms) + 10**9 * sum(brand_terms) + 10**6 * sum(servings) - sum(cost_terms))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.max_deterministic_time = self.pack
        if solver.Solve(m) not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None
        sol = r0.copy()
        for p in r0.patrols:
            sol.route[p] = next(list(route) for x, route in choice[p] if solver.Value(x))
            sol.recompute(p)
            if not sol.feasible(p):
                return None
        return sol

    @staticmethod
    def _central_cell(grid: HexGrid, board: BoardConfig, legs, spots: list[int]) -> Optional[int]:
        """The plain non-spot cell with the fewest total steps from every spot (E011)."""
        spot_set, best = set(spots), None
        for c in legs[spots[0]][0]:
            r, col = grid.pos_to_coord(c)
            if c in spot_set or board.cells[r][col] != TerrainType.PLAIN:
                continue
            if all(c in legs[s][0] for s in spots):
                tot = sum(legs[s][0][c] for s in spots)
                if best is None or tot < best[0]:
                    best = (tot, c)
        return None if best is None else best[1]

    def _depot_routes(self, grid: HexGrid, board: BoardConfig, day: int, traffics, refuel_pos: int, legs, args):
        """E005: pick today's depot among the refuel agent's own cell and the 4 plain cells closest on
        average to every spot (reachable by the refuel agent within half the day), by the day's objective
        after cheapest insertion, each patrol also tried with a depot stop."""
        S, lam, spots = args[3], args[4], args[5]
        refuel_steps, _, refuel_prev = self._legs_from(grid, board, refuel_pos, traffics, 0.0)
        spot_set = set(spots)
        cands = [] if refuel_pos in spot_set else [refuel_pos]
        central = []
        for c, st in refuel_steps.items():
            r, col = grid.pos_to_coord(c)
            if c in spot_set or st > S / 2 or board.cells[r][col] != TerrainType.PLAIN:
                continue
            central.append((sum(legs[s][0].get(c, INF) for s in spots), c))
        for _, c in sorted(central):
            if len(cands) >= 5:
                break
            if c not in cands:
                cands.append(c)
        best = None
        for c in cands:
            if c not in legs:
                legs[c] = self._legs_from(grid, board, c, traffics, lam)
            r = DepotRoutes(*args, depot=c, open_at=refuel_steps[c], tank=board.fuel_limits,
                            reserve=day + 1 < len(board.day_steps))
            r.fill()
            for p in r.patrols:
                cand = r.copy()
                cand.route[p] = []
                cand.recompute(p)
                cand.add_depot(p)
                cand.fill()
                if cand.objective() >= r.objective():
                    r = cand
            if best is None or r.objective() > best.objective():
                best = r
        if self.mobile and S > self.mobile_gate * board.fuel_limits:
            for r in self._mobile_routes(grid, board, day, traffics, refuel_steps, legs, args):
                if r.objective() > best.objective():
                    best = r
        return best, refuel_steps, refuel_prev

    def _mobile_routes(self, grid: HexGrid, board: BoardConfig, day: int, traffics, refuel_steps, legs, args):
        """E017: two-station schedules for the refuel agent. The spots are split in two halves along the
        map's longer axis; each half's station is the plain cell (not a spot) the refuel agent can reach
        with the fewest total steps from that half's spots. The agent waits at the nearer station until a
        switch step (a third, half or two thirds of the day), then drives to the other one and stays."""
        S, lam, spots = args[3], args[4], args[5]
        spot_set = set(spots)
        coord = {v: grid.pos_to_coord(v) for v in spots}
        spread = [max(c[a] for c in coord.values()) - min(c[a] for c in coord.values()) for a in (0, 1)]
        axis = 0 if spread[0] >= spread[1] else 1
        cut = sorted(c[axis] for c in coord.values())[len(spots) // 2]
        halves = [[v for v in spots if coord[v][axis] < cut], [v for v in spots if coord[v][axis] >= cut]]
        stations = []
        for half in halves:
            best = None
            for c, st in refuel_steps.items():
                r, col = grid.pos_to_coord(c)
                if c in spot_set or st >= S or board.cells[r][col] != TerrainType.PLAIN:
                    continue
                total = sum(legs[v][0].get(c, INF) for v in half)
                if best is None or total < best[0]:
                    best = (total, c)
            if best is None or not half:
                return []
            stations.append(best[1])
        a, b = sorted(stations, key=lambda c: refuel_steps[c])
        if a == b:
            return []
        for c in (a, b):
            if c not in legs:
                legs[c] = self._legs_from(grid, board, c, traffics, lam)
        drive = {c: self._legs_from(grid, board, c, traffics, 0.0) for c in (a, b)}
        out = []
        for first, second, switch in ((a, b, S // 3), (a, b, S // 2), (a, b, 2 * S // 3), (b, a, S // 2)):
            open1 = refuel_steps[first]
            if open1 >= switch or second not in drive[first][0]:
                continue
            open2 = switch + drive[first][0][second]
            if open2 >= S:
                continue
            r = MobileRoutes(*args, stations=[(first, open1, switch), (second, open2, S)], tank=board.fuel_limits,
                             reserve=day + 1 < len(board.day_steps))
            r.drive = {first: drive[first][2]}
            r.fill()
            for p in r.patrols:
                cand = r.copy()
                cand.route[p] = []
                cand.recompute(p)
                cand.add_depot(p)
                cand.fill()
                if cand.objective() >= r.objective():
                    r = cand
            out.append(r)
        if self.multi_stop >= 3:
            out += self._three_stop_routes(grid, board, day, traffics, refuel_steps, legs, args, coord, axis)
        return out

    def _three_stop_routes(self, grid, board, day, traffics, refuel_steps, legs, args, coord, axis):
        """E032: three stations, one per third of the spots along `axis`, visited as a sweep."""
        S, lam, spots = args[3], args[4], args[5]
        spot_set = set(spots)
        order = sorted(spots, key=lambda v: coord[v][axis])
        k = len(order)
        parts = [order[: k // 3], order[k // 3: 2 * k // 3], order[2 * k // 3:]]
        if any(not part for part in parts):
            return []
        stations = []
        for part in parts:
            best = None
            for c, st in refuel_steps.items():
                r, col = grid.pos_to_coord(c)
                if c in spot_set or st >= S or board.cells[r][col] != TerrainType.PLAIN:
                    continue
                total = sum(legs[v][0].get(c, INF) for v in part)
                if best is None or total < best[0]:
                    best = (total, c)
            if best is None:
                return []
            stations.append(best[1])
        if len(set(stations)) < 3:
            return []
        if refuel_steps[stations[2]] < refuel_steps[stations[0]]:
            stations.reverse()
        for c in stations:
            if c not in legs:
                legs[c] = self._legs_from(grid, board, c, traffics, lam)
        drive = {c: self._legs_from(grid, board, c, traffics, 0.0) for c in stations[:2]}
        out = []
        for f1, f2 in ((1 / 3, 2 / 3), (1 / 4, 1 / 2), (1 / 2, 3 / 4)):
            s1, s2 = int(S * f1), int(S * f2)
            a, b, c = stations
            o1 = refuel_steps[a]
            if o1 >= s1 or b not in drive[a][0] or c not in drive[b][0]:
                continue
            o2 = s1 + drive[a][0][b]
            if o2 >= s2:
                continue
            o3 = s2 + drive[b][0][c]
            if o3 >= S:
                continue
            r = MobileRoutes(*args, stations=[(a, o1, s1), (b, o2, s2), (c, o3, S)], tank=board.fuel_limits,
                             reserve=day + 1 < len(board.day_steps))
            r.drive = {a: drive[a][2], b: drive[b][2]}
            r.fill()
            for p in r.patrols:
                cand = r.copy()
                cand.route[p] = []
                cand.recompute(p)
                cand.add_depot(p)
                cand.fill()
                if cand.objective() >= r.objective():
                    r = cand
            out.append(r)
        self.multi_log.append({"day": day, "stations": stations, "schedules": len(out)})
        return out

    def _meet_actions(self, routes: "MeetRoutes", legs, refuel_idx: int, n_agents: int, grid, board, traffics):
        """E033: patrols follow their routes and wait at their meeting spot until the refuel agent is there;
        the refuel agent visits the meeting spots in order, waiting for late patrols, then (rescue) drives to
        the end cell of the patrol with the least fuel if it gets there before the day ends."""
        S = routes.S
        plans: list[list[int]] = [[] for _ in range(n_agents)]
        for p in routes.patrols:
            actions: list[int] = []
            node = routes.start[p]
            mk = routes.meet.get(p)
            for k, v in enumerate(routes.route[p]):
                actions += self._directions(legs[node][2], node, v)
                node = v
                if mk is not None and mk[0] == k and mk[1] > 0:
                    actions.append(-mk[1])
            used = routes.tot_s[p] + (mk[1] if mk is not None else 0)
            if used > S:
                return None
            if used < S:
                actions.append(-(S - used))
            plans[p] = actions
        actions, t, cell = [], 0, routes.rstart
        for p, cell_k, m in routes.schedule:
            steps, _, prev = routes.rlegs(cell)
            if cell_k != cell:
                actions += self._directions(prev, cell, cell_k)
                t += steps[cell_k]
            if m > t:
                actions.append(-(m - t))
                t = m
            cell = cell_k
        if self.rescue and routes.schedule:
            end, fuel = routes.end_state()
            tgt = end[min(routes.patrols, key=lambda p: fuel[p])]
            steps, _, prev = routes.rlegs(cell)
            if tgt != cell and tgt in steps and t + steps[tgt] <= S:
                actions += self._directions(prev, cell, tgt)
                t += steps[tgt]
        if t > S:
            return None
        if t < S:
            actions.append(-(S - t))
        plans[refuel_idx] = actions
        return plans

    def _depot_actions(self, routes: "DepotRoutes", legs, refuel_prev, refuel_pos: int, refuel_idx: int,
                       n_agents: int, rescue_legs=None, tour=None) -> list[list[int]]:
        """Patrols follow their routes, waiting at the depot for the refuel agent when early; the refuel
        agent goes to the depot and stays, or (rescue_legs: steps-only paths from the depot) leaves after
        the depot's last use for the end cell of the patrol with the least fuel, if it gets there in time."""
        plans: list[list[int]] = [[] for _ in range(n_agents)]
        for p in routes.patrols:
            ready, raw = routes.info[p][0], routes.info[p][1]
            actions: list[int] = []
            node = routes.start[p]
            for i, v in enumerate(routes.route[p], start=1):
                actions += self._directions(legs[node][2], node, v)
                if ready[i] > raw[i]:
                    actions.append(-(ready[i] - raw[i]))
                node = v
            if routes.tot_s[p] < routes.S:
                actions.append(-(routes.S - routes.tot_s[p]))
            plans[p] = actions
        stations = getattr(routes, "stations", [(routes.depot, routes.open_at, routes.S)])
        actions = self._directions(refuel_prev, refuel_pos, stations[0][0])
        t = stations[0][1]
        for (cell, _, close), (nxt, open_next, _) in zip(stations, stations[1:]):
            if close > t:
                actions.append(-(close - t))
            actions += self._directions(routes.drive[cell], cell, nxt)
            t = open_next
        if rescue_legs is not None and tour is not None:
            actions, t = self._rescue_tour(routes, actions, t, rescue_legs, tour)
        elif rescue_legs is not None:
            end, fuel = routes.end_state()
            cell = end[min(routes.patrols, key=lambda p: fuel[p])]
            leave = max([t] + [routes.info[p][0][i] for p in routes.patrols for i in routes.info[p][5]])
            steps, _, prev = rescue_legs
            if cell != routes.depot and cell in steps and leave + steps[cell] <= routes.S:
                if leave > t:
                    actions.append(-(leave - t))
                actions += self._directions(prev, routes.depot, cell)
                t = leave + steps[cell]
        if t < routes.S:
            actions.append(-(routes.S - t))
        plans[refuel_idx] = actions
        return plans

    @staticmethod
    def _rescue_tour(routes: "DepotRoutes", actions: list[int], t: int, rescue_legs, tour) -> tuple[list[int], int]:
        """E018: from the depot's last use, visit patrols' end cells, lowest end fuel first among those the
        refuel agent can meet before the day ends (it waits there when it arrives before the patrol)."""
        end, fuel = routes.end_state()
        leave = max([t] + [routes.info[p][0][i] for p in routes.patrols for i in routes.info[p][5]])
        cur, legs_cur, now, waited = routes.depot, rescue_legs, t, False
        todo = sorted((p for p in routes.patrols if fuel[p] < routes.tank), key=lambda p: fuel[p])
        while todo:
            pick = None
            for p in todo:
                cell = end[p]
                if cell == cur:
                    meet = max(now, leave, routes.tot_s[p])
                elif cell in legs_cur[0]:
                    meet = max(max(now, leave) + legs_cur[0][cell], routes.tot_s[p])
                else:
                    continue
                if meet <= routes.S:
                    pick = (p, cell, meet)
                    break
            if pick is None:
                break
            p, cell, meet = pick
            todo.remove(p)
            if cell != cur:
                start = max(now, leave)
                if start > now:
                    actions.append(-(start - now))
                actions += RoutePlannerSolver._directions(legs_cur[2], cur, cell)
                now = start + legs_cur[0][cell]
            if meet > now:
                actions.append(-(meet - now))
                now = meet
            if cell != cur:
                cur, legs_cur = cell, tour(cell)
            # patrols that share this end cell are refilled here too
            todo = [q for q in todo if end[q] != cell or routes.tot_s[q] > now]
        return actions, now

    def _check(self, grid: HexGrid, board: BoardConfig, traffics, pos: int, fuel: int, actions: list[int],
               S: int) -> Optional[int]:
        """Steps used if every move enters a passable cell, has fuel when it starts, and fits in S; else None."""
        steps = 0
        for d in actions:
            dur = self._get_step_duration(grid, board, pos, traffics)
            cost = self._get_fuel_cost(grid, board, pos)
            nxt = grid.get_neighbor_pos(pos, d)
            if nxt is None or not grid.is_passable(nxt) or fuel < cost:
                return None
            steps += dur
            fuel -= cost
            pos = nxt
        return steps if steps <= S else None


class DayRoutes:
    """One day's patrol routes (lists of spots) with step/fuel totals and cheapest-insertion filling."""

    def __init__(self, patrols, start, fuel, S, lam, spots, brand, stock, seen, legs):
        self.patrols, self.start, self.fuel, self.S, self.lam = patrols, start, fuel, S, lam
        self.spots, self.brand, self.stock, self.seen, self.legs = spots, brand, stock, seen, legs
        self.route: dict[int, list[int]] = {p: [] for p in patrols}
        self.tot_s = {p: 0 for p in patrols}
        self.tot_f = {p: 0 for p in patrols}

    def copy(self) -> "DayRoutes":
        c = object.__new__(type(self))
        c.__dict__.update(self.__dict__)
        c.route = {p: list(r) for p, r in self.route.items()}
        c.tot_s, c.tot_f = dict(self.tot_s), dict(self.tot_f)
        return c

    def leg(self, a: int, b: int) -> tuple[float, float, float]:
        st, fu, _ = self.legs[a]
        if b not in st:
            return INF, INF, INF
        return st[b], fu[b], st[b] + self.lam * fu[b]

    def parked(self, p: int) -> bool:
        return self.start[p] in self.stock

    def visit_sets(self) -> tuple[dict[int, set[int]], dict[int, int]]:
        """Spots each patrol collects today (parked spot first, if stock allows) and visits per spot."""
        visits = {v: 0 for v in self.spots}
        visited = {p: set() for p in self.patrols}
        for p in self.patrols:
            v = self.start[p]
            if v in self.stock and visits[v] < self.stock[v]:
                visited[p].add(v)
                visits[v] += 1
        for p in self.patrols:
            for v in self.route[p]:
                if v in visits:  # a refuel depot stop (E005) is not a spot
                    visited[p].add(v)
                    visits[v] += 1
        return visited, visits

    def today(self) -> set[int]:
        visited, _ = self.visit_sets()
        return {self.brand[v] for vs in visited.values() for v in vs}

    def objective(self) -> tuple:
        visited, visits = self.visit_sets()
        today = {self.brand[v] for vs in visited.values() for v in vs}
        cost = sum(self.tot_s[p] + self.lam * self.tot_f[p] for p in self.patrols)
        return (len(today - self.seen), len(today), sum(visits.values()), -cost)

    def end_state(self) -> tuple[dict[int, int], dict[int, int]]:
        """End cell and remaining fuel of each patrol."""
        end = {p: (self.route[p][-1] if self.route[p] else self.start[p]) for p in self.patrols}
        return end, {p: self.fuel[p] - self.tot_f[p] for p in self.patrols}

    def two_day_objective(self, next_steps: int, tank: int) -> tuple:
        """Today's objective with tomorrow's brand coverage added, estimated by cheapest insertion from
        today's end state.

        Brand counts are sums over days in the official ranking, so the two days add up. Servings stay
        today-only: tomorrow's servings will be searched when tomorrow comes, and the unsearched estimate
        is too low, so trading sure servings today for estimated ones tomorrow loses (E008 probe).
        Tomorrow: each patrol starts where it ends today with the fuel it has left, except the patrol
        with the least fuel, which the refuel agent heads for and is assumed refilled. Distances reuse
        today's legs (today's traffic and lambda)."""
        new_t, types_t, serv_t, cost_t = self.objective()
        end, fuel = self.end_state()
        low = min(self.patrols, key=lambda p: fuel[p])
        fuel = {p: (tank if p == low else f) for p, f in fuel.items()}
        tomorrow = DayRoutes(self.patrols, end, fuel, next_steps, self.lam, self.spots, self.brand, self.stock,
                             self.seen | self.today(), self.legs)
        tomorrow.fill()
        new_n, types_n, _, _ = tomorrow.objective()
        return (new_t + new_n, types_t + types_n, serv_t, cost_t)

    def recompute(self, p: int) -> None:
        s = f = 0
        node = self.start[p]
        for v in self.route[p]:
            ls, lf, _ = self.leg(node, v)
            s += ls
            f += lf
            node = v
        self.tot_s[p], self.tot_f[p] = int(s), int(f)

    def best_insertion(self, p: int, v: int) -> Optional[tuple[float, int, int, int]]:
        """(cost delta, position, step delta, fuel delta) of the cheapest feasible insertion of v into p."""
        # Same arithmetic as leg(), with the distance tables looked up once per node (hot loop).
        route = self.route[p]
        nodes = [self.start[p]] + route
        lam, legs = self.lam, self.legs
        v_st, v_fu, _ = legs[v]
        best = None
        for k in range(len(route) + 1):
            a = nodes[k]
            a_st, a_fu, _ = legs[a]
            if v not in a_st:
                continue
            s1, f1 = a_st[v], a_fu[v]
            c1 = s1 + lam * f1
            if k < len(route):
                b = nodes[k + 1]
                if b in v_st:
                    s2, f2 = v_st[b], v_fu[b]
                    c2 = s2 + lam * f2
                else:
                    s2 = f2 = c2 = INF
                if b in a_st:
                    s0, f0 = a_st[b], a_fu[b]
                    c0 = s0 + lam * f0
                else:
                    s0 = f0 = c0 = INF
                ds, df, dc = s1 + s2 - s0, f1 + f2 - f0, c1 + c2 - c0
            else:
                ds, df, dc = s1, f1, c1
            if self.tot_s[p] + ds > self.S or self.tot_f[p] + df > self.fuel[p]:
                continue
            if best is None or dc < best[0]:
                best = (dc, k, int(ds), int(df))
        return best

    def insert(self, p: int, k: int, v: int, ds: int, df: int) -> None:
        self.route[p].insert(k, v)
        self.tot_s[p] += ds
        self.tot_f[p] += df

    def fill(self) -> None:
        """Cheapest insertion in ranking order: brands new to the match, brands new today, then servings."""
        visited, visits = self.visit_sets()
        today = {self.brand[v] for vs in visited.values() for v in vs}
        cache = {(p, v): self.best_insertion(p, v) for p in self.patrols for v in self.spots if v not in visited[p]}

        def cheapest(allowed: Callable[[int], bool]) -> Optional[tuple[int, int]]:
            if getattr(self, "regret", False):
                return regret2(allowed)
            best = None
            for (p, v), ins in cache.items():
                if ins is None or v in visited[p] or visits[v] >= self.stock[v] or not allowed(v):
                    continue
                if best is None or ins[0] < best[0]:
                    best = (ins[0], p, v)
            return None if best is None else (best[1], best[2])

        def regret2(allowed: Callable[[int], bool]) -> Optional[tuple[int, int]]:
            """E031: the visit whose second-cheapest patrol costs most more than its cheapest goes first."""
            per: dict[int, list[tuple[float, int]]] = {}
            for (p, v), ins in cache.items():
                if ins is None or v in visited[p] or visits[v] >= self.stock[v] or not allowed(v):
                    continue
                per.setdefault(v, []).append((ins[0], p))
            best = None
            for v, opts in per.items():
                opts.sort()
                c1, p1 = opts[0]
                c2 = opts[1][0] if len(opts) > 1 else c1 + 1e6
                key = (c2 - c1, -c1, -v)
                if best is None or key > best[0]:
                    best = (key, p1, v)
            return None if best is None else (best[1], best[2])

        phases = [
            lambda v: self.brand[v] not in self.seen and self.brand[v] not in today,
            lambda v: self.brand[v] not in today,
            lambda v: True,
        ]
        for allowed in phases:
            while True:
                pick = cheapest(allowed)
                if pick is None:
                    break
                p, v = pick
                dc, k, ds, df = cache[(p, v)]
                self.insert(p, k, v, ds, df)
                visited[p].add(v)
                visits[v] += 1
                today.add(self.brand[v])
                for u in self.spots:
                    cache[(p, u)] = None if u in visited[p] else self.best_insertion(p, u)

    def beam_build(self, width: int, brands_first: bool = True) -> None:
        """Rebuild every route from scratch, one patrol after another, by beam search over spot sequences
        (E013). States extend a route by one spot; each depth keeps the `width` best states in ranking
        order (brands new to the match, brands new today, then fewest steps), and the patrol takes the best
        state of any depth. Later patrols see the stock and brands earlier ones used. Respects the day's
        steps, the patrol's fuel and, for a depot plan, the reserve to get back to the depot.
        brands_first=False ranks states by servings alone (fewest steps per depth)."""
        idx = {v: j for j, v in enumerate(self.spots)}
        depot = getattr(self, "depot", None)
        reserve = getattr(self, "reserve", False)
        S, seen, brand = self.S, self.seen, self.brand
        # per cell: spots reachable from it, nearest first: (steps, spot, bit, fuel, brand, fuel back to depot)
        moves: dict[int, list] = {}

        def options(cell):
            if cell not in moves:
                ls, lf, _ = self.legs[cell]
                moves[cell] = sorted((ls[v], v, 1 << idx[v], lf[v], brand[v],
                                      self.legs[v][1].get(depot, INF) if reserve else 0)
                                     for v in self.spots if v in ls)
            return moves[cell]

        visits = {v: 0 for v in self.spots}
        parked = {}
        for p in self.patrols:
            v = self.start[p]
            if v in self.stock and visits[v] < self.stock[v]:
                parked[p] = v
                visits[v] += 1
        today = {brand[v] for v in parked.values()}
        for p in self.patrols:
            cap = self.fuel[p]
            floor = self.floor[p] if reserve else 0
            full = {v for v in self.spots if visits[v] >= self.stock[v]}
            mask0 = 1 << idx[parked[p]] if p in parked else 0
            beam = [(0, 0, 0, 0, self.start[p], mask0, frozenset(), ())]  # new, newt, steps, fuel, cell, mask, brands, path
            best = (0, 0, 0, 0, ())
            while beam:
                nxt = {}
                for new, newt, stp, fu, cell, mask, brands, path in beam:
                    for d, v, bit, f1, c, back in options(cell):
                        t = stp + d
                        if t > S:
                            break
                        if mask & bit or v in full:
                            continue
                        f = fu + f1
                        if f > cap or (reserve and cap - f - back < floor):
                            continue
                        fresh = c not in brands and c not in today
                        if brands_first:
                            val = (new + (fresh and c not in seen), newt + fresh, -t, -f)
                        else:
                            val = (0, 0, -t, -f)
                        key = (v, mask | bit)
                        old = nxt.get(key)
                        if old is None or val > old[0]:
                            nxt[key] = (val, brands | {c} if fresh else brands, path + (v,))
                if not nxt:
                    break
                ranked = sorted(nxt.items(), key=lambda kv: kv[1][0], reverse=True)[:width]
                beam = [(val[0], val[1], -val[2], -val[3], v, m, br, path) for (v, m), (val, br, path) in ranked]
                top = beam[0]
                cand = (top[0], top[1], len(top[7]), -top[2], top[7])
                if cand[:4] > best[:4]:
                    best = cand
            self.route[p] = list(best[4])
            self.recompute(p)
            for v in self.route[p]:
                visits[v] += 1
                today.add(brand[v])

    def beam_pool(self, p: int, width: int) -> list[list[int]]:
        """Every state of a beam search over patrol p's routes alone (other patrols and brands ignored): each
        depth keeps the `width` routes with the fewest steps among those ending at a spot with a given set of
        spots. Respects the day's steps, p's fuel and, for a depot plan, the reserve to get back to the depot."""
        idx = {v: j for j, v in enumerate(self.spots)}
        depot = getattr(self, "depot", None)
        reserve = getattr(self, "reserve", False)
        cap, floor = self.fuel[p], (self.floor[p] if reserve else 0)
        ls0 = {v: self.legs[v] for v in self.spots}
        parked = self.start[p] if self.start[p] in self.stock else None
        beam = [(0, 0, self.start[p], (1 << idx[parked]) if parked is not None else 0, ())]
        out = []
        while beam:
            nxt = {}
            for stp, fu, cell, mask, path in beam:
                ls, lf, _ = self.legs[cell]
                for v in self.spots:
                    if v not in ls or mask >> idx[v] & 1:
                        continue
                    t, f = stp + ls[v], fu + lf[v]
                    if t > self.S or f > cap:
                        continue
                    if reserve and cap - f - ls0[v][1].get(depot, INF) < floor:
                        continue
                    key = (v, mask | 1 << idx[v])
                    if key not in nxt or (t, f) < nxt[key][:2]:
                        nxt[key] = (t, f, path + (v,))
            if not nxt:
                break
            ranked = sorted(nxt.items(), key=lambda kv: kv[1][:2])[:width]
            beam = [(t, f, v, m, path) for (v, m), (t, f, path) in ranked]
            out += [list(path) for *_, path in beam]
        return out

    def feasible(self, p: int) -> bool:
        return self.tot_s[p] <= self.S and self.tot_f[p] <= self.fuel[p]

    def cost(self, p: int) -> float:
        return self.tot_s[p] + self.lam * self.tot_f[p]

    def improve(self, passes: int = 2) -> None:
        """Relocate local search (E013): move one spot visit to its cheapest feasible position in the same
        or another patrol's route when that lowers the two routes' total cost. The set of visits, and so
        brands and servings, is unchanged; the time saved is for the next fill()."""
        for _ in range(passes):
            moved = False
            for p in self.patrols:
                i = 0
                while i < len(self.route[p]):
                    v = self.route[p][i]
                    if v not in self.stock:  # a depot stop stays where the search put it
                        i += 1
                        continue
                    old_route, old_p = list(self.route[p]), self.cost(p)
                    self.route[p] = old_route[:i] + old_route[i + 1:]
                    self.recompute(p)
                    if not self.feasible(p):
                        self.route[p] = old_route
                        self.recompute(p)
                        i += 1
                        continue
                    best = None
                    for q in self.patrols:
                        if q != p and v in self.route[q]:
                            continue
                        ins = self.best_insertion(q, v)
                        if ins is None:
                            continue
                        gain = old_p - self.cost(p) - ins[0] if q != p else old_p - self.cost(p) - ins[0]
                        if gain > 1e-9 and (best is None or gain > best[0]):
                            best = (gain, q, ins)
                    if best is None:
                        self.route[p] = old_route
                        self.recompute(p)
                        i += 1
                        continue
                    _, q, (dc, k, ds, df) = best
                    old_q = list(self.route[q])
                    self.insert(q, k, v, ds, df)
                    if q != p:
                        self.recompute(q)
                    if not (self.feasible(p) and self.feasible(q)):  # exact re-check (depot waits, reserve)
                        self.route[q] = old_q
                        self.recompute(q)
                        self.route[p] = old_route
                        self.recompute(p)
                        i += 1
                        continue
                    moved = True
                    if q != p:
                        continue  # the next visit slid into position i
                    i += 1
            if not moved:
                break

    def ruin(self, rng: random.Random) -> None:
        """Remove some planned visits: random ones, a spatial cluster, or one patrol's whole route."""
        planned = [(p, v) for p in self.patrols for v in self.route[p]]
        if not planned:
            return
        op = getattr(self, "force_op", None)
        op = rng.randrange(3) if op is None else op
        if op == 0:
            q = rng.uniform(0.1, 0.3)
            drop = {x for x in planned if rng.random() < q} or {rng.choice(planned)}
        elif op == 1:
            _, centre = rng.choice(planned)
            k = rng.randint(2, max(2, len(planned) // 4))
            dist = lambda x: min(self.leg(centre, x[1])[2], self.leg(x[1], centre)[2])
            drop = set(sorted(planned, key=dist)[:k])
        elif op == 2:
            p = rng.choice([p for p in self.patrols if self.route[p]])
            drop = {(p, v) for v in self.route[p]}
        else:  # E031 string removal
            p0, centre = rng.choice(planned)
            dist = lambda v: min(self.leg(centre, v)[2], self.leg(v, centre)[2])
            others = sorted((q for q in self.patrols if q != p0 and self.route[q]),
                            key=lambda q: min(dist(v) for v in self.route[q]))[:2]
            drop = set()
            for q in [p0] + others:
                r = self.route[q]
                i = min(range(len(r)), key=lambda j: dist(r[j]))
                L = rng.randint(1, max(1, len(r) // 3))
                lo = max(0, min(i - rng.randrange(L), len(r) - L))
                drop |= {(q, v) for v in r[lo:lo + L]}
        for p in self.patrols:
            if any(x[0] == p for x in drop):
                self.route[p] = [v for v in self.route[p] if (p, v) not in drop]
                self.recompute(p)


class DepotRoutes(DayRoutes):
    """DayRoutes with a refuel depot (E005). The refuel agent reaches cell `depot` at step `open_at` and
    stays there for the rest of the day. A route may stop at the depot (an entry equal to `depot`): a
    patrol that arrives earlier waits for the refuel agent, then leaves with a full tank. With `reserve`,
    a route must end with enough fuel to get back to the depot (unless even standing still could not),
    so no patrol is stranded away from it overnight."""

    def __init__(self, *args, depot: int, open_at: int, tank: int, reserve: bool):
        super().__init__(*args)
        self.depot, self.open_at, self.tank, self.reserve = depot, open_at, tank, reserve
        self.floor = {p: min(0, self.fuel[p] - self.leg(self.start[p], depot)[1]) for p in self.patrols}
        self.info: dict[int, tuple] = {}
        for p in self.patrols:
            self.recompute(p)

    def copy(self) -> "DepotRoutes":
        c = super().copy()
        c.info = dict(self.info)
        return c

    def recompute(self, p: int) -> None:
        """Timeline of p's route: ready step and raw arrival step per node, the fuel segment a move leaving
        each node draws from, and each segment's capacity and use (a depot stop opens a full-tank segment)."""
        nodes = [self.start[p]] + self.route[p]
        ready, raw, seg = [0] * len(nodes), [0] * len(nodes), [0] * len(nodes)
        caps, used, depots = [self.fuel[p]], [0], []
        t = total_f = 0
        for i in range(1, len(nodes)):
            s, f, _ = self.leg(nodes[i - 1], nodes[i])
            t += s
            used[-1] += f
            total_f += f
            raw[i] = t
            if nodes[i] == self.depot:
                t = max(t, self.open_at)
                caps.append(self.tank)
                used.append(0)
                depots.append(i)
            ready[i] = t
            seg[i] = len(caps) - 1
        self.tot_s[p], self.tot_f[p] = int(t), int(total_f)
        self.info[p] = (ready, raw, seg, caps, used, depots)

    def slack(self, p: int, end: int, extra: int = 0) -> float:
        """Fuel left after getting back to the depot from `end`, with `extra` more fuel used in the last segment."""
        _, _, _, caps, used, _ = self.info[p]
        return caps[-1] - used[-1] - extra - self.leg(end, self.depot)[1]

    def feasible(self, p: int) -> bool:
        _, _, _, caps, used, _ = self.info[p]
        if self.tot_s[p] > self.S or any(u > c for u, c in zip(used, caps)):
            return False
        end = self.route[p][-1] if self.route[p] else self.start[p]
        return not self.reserve or self.slack(p, end) >= self.floor[p]

    def best_insertion(self, p: int, v: int) -> Optional[tuple[float, int, int, int]]:
        # Same arithmetic as DayRoutes.leg, with the distance tables looked up once per node (hot loop).
        ready, raw, seg, caps, used, depots = self.info[p]
        route = self.route[p]
        nodes = [self.start[p]] + route
        last = len(caps) - 1
        lam, legs, open_at = self.lam, self.legs, self.open_at
        v_st, v_fu, _ = legs[v]
        best = None
        for k in range(len(route) + 1):
            a = nodes[k]
            a_st, a_fu, _ = legs[a]
            s1 = a_st.get(v)
            if s1 is None:
                continue
            f1 = a_fu[v]
            c1 = s1 + lam * f1
            if k < len(route):
                b = nodes[k + 1]
                s2 = v_st.get(b)
                if s2 is None:
                    continue
                f2, s0, f0 = v_fu[b], a_st[b], a_fu[b]
                c2, c0 = s2 + lam * f2, s0 + lam * f0
                ds, df, dc = s1 + s2 - s0, f1 + f2 - f0, c1 + c2 - c0
            else:
                ds, df, dc = s1, f1, c1
            g = seg[k]
            if used[g] + df > caps[g]:
                continue
            shift = ds  # a later wait at the depot absorbs part of the delay
            for j in depots:
                if j > k and shift:
                    shift = max(raw[j] + shift, open_at) - max(raw[j], open_at)
            if self.tot_s[p] + shift > self.S:
                continue
            if self.reserve and g == last:
                end = v if k == len(route) else nodes[-1]
                if caps[-1] - used[-1] - df - legs[end][1].get(self.depot, INF) < self.floor[p]:
                    continue
            if best is None or dc < best[0]:
                best = (dc, k, int(ds), int(df))
        return best

    def insert(self, p: int, k: int, v: int, ds: int, df: int) -> None:
        self.route[p].insert(k, v)
        self.recompute(p)

    def end_state(self) -> tuple[dict[int, int], dict[int, int]]:
        end = {p: (self.route[p][-1] if self.route[p] else self.start[p]) for p in self.patrols}
        return end, {p: self.info[p][3][-1] - self.info[p][4][-1] for p in self.patrols}

    def add_depot(self, p: int) -> None:
        """Add a depot stop to p's route where it costs least and keeps the route feasible."""
        route, best = self.route[p], None
        for k in range(len(route) + 1):
            if (k > 0 and route[k - 1] == self.depot) or (k < len(route) and route[k] == self.depot):
                continue
            self.route[p] = route[:k] + [self.depot] + route[k:]
            self.recompute(p)
            if self.feasible(p):
                c = self.tot_s[p] + self.lam * self.tot_f[p]
                if best is None or c < best[0]:
                    best = (c, k)
        self.route[p] = route if best is None else route[:best[1]] + [self.depot] + route[best[1]:]
        self.recompute(p)

    def repair(self, p: int) -> None:
        """Drop visits from the end until the route is feasible (the empty route always is)."""
        while self.route[p] and not self.feasible(p):
            self.route[p].pop()
            self.recompute(p)

    def ruin(self, rng: random.Random) -> None:
        """The champion's ruin moves, or (2 rounds in 5) add a depot stop to one patrol or remove its stop."""
        if rng.random() < 0.4:
            p = rng.choice(self.patrols)
            stops = [i for i, v in enumerate(self.route[p]) if v == self.depot]
            if stops:
                del self.route[p][rng.choice(stops)]
                self.recompute(p)
            else:
                self.add_depot(p)
        else:
            super().ruin(rng)
        for p in self.patrols:
            self.repair(p)


class MobileRoutes(DepotRoutes):
    """DepotRoutes with a moving refuel agent (E017): `stations` = [(cell, open, close), ...] in order; the
    agent is at each cell from `open` to `close` (the last closes at the end of the day). A route's stop at a
    station cell refills there: a patrol that arrives early waits for the agent, and one that would leave
    after `close` makes the route infeasible. The reserve to get back is to the last station."""

    def __init__(self, *args, stations: list[tuple[int, int, int]], tank: int, reserve: bool):
        self.stations = stations
        self.at = {c: (o, cl) for c, o, cl in stations}
        self.late: dict[int, bool] = {}
        super().__init__(*args, depot=stations[-1][0], open_at=stations[-1][1], tank=tank, reserve=reserve)

    def copy(self) -> "MobileRoutes":
        c = super().copy()
        c.late = dict(self.late)
        return c

    def recompute(self, p: int) -> None:
        nodes = [self.start[p]] + self.route[p]
        ready, raw, seg = [0] * len(nodes), [0] * len(nodes), [0] * len(nodes)
        caps, used, depots = [self.fuel[p]], [0], []
        t = total_f = 0
        late = False
        for i in range(1, len(nodes)):
            s, f, _ = self.leg(nodes[i - 1], nodes[i])
            t += s
            used[-1] += f
            total_f += f
            raw[i] = t
            window = self.at.get(nodes[i])
            if window is not None:
                t = max(t, window[0])
                late = late or t > window[1]
                caps.append(self.tank)
                used.append(0)
                depots.append(i)
            ready[i] = t
            seg[i] = len(caps) - 1
        self.tot_s[p], self.tot_f[p] = int(t), int(total_f)
        self.info[p] = (ready, raw, seg, caps, used, depots)
        self.late[p] = late

    def feasible(self, p: int) -> bool:
        return not self.late[p] and super().feasible(p)

    def best_insertion(self, p: int, v: int) -> Optional[tuple[float, int, int, int]]:
        ready, raw, seg, caps, used, depots = self.info[p]
        route = self.route[p]
        nodes = [self.start[p]] + route
        last = len(caps) - 1
        lam, legs = self.lam, self.legs
        v_st, v_fu, _ = legs[v]
        best = None
        for k in range(len(route) + 1):
            a = nodes[k]
            a_st, a_fu, _ = legs[a]
            s1 = a_st.get(v)
            if s1 is None:
                continue
            f1 = a_fu[v]
            c1 = s1 + lam * f1
            if k < len(route):
                b = nodes[k + 1]
                s2 = v_st.get(b)
                if s2 is None:
                    continue
                f2, s0, f0 = v_fu[b], a_st[b], a_fu[b]
                c2, c0 = s2 + lam * f2, s0 + lam * f0
                ds, df, dc = s1 + s2 - s0, f1 + f2 - f0, c1 + c2 - c0
            else:
                ds, df, dc = s1, f1, c1
            g = seg[k]
            if used[g] + df > caps[g]:
                continue
            shift, ok = ds, True  # a later wait at a station absorbs part of the delay; a station may close
            for j in depots:
                if j > k and shift:
                    o, close = self.at[nodes[j]]
                    new = max(raw[j] + shift, o)
                    if new > close:
                        ok = False
                        break
                    shift = new - max(raw[j], o)
            if not ok or self.tot_s[p] + shift > self.S:
                continue
            if self.reserve and g == last:
                end = v if k == len(route) else nodes[-1]
                if caps[-1] - used[-1] - df - legs[end][1].get(self.depot, INF) < self.floor[p]:
                    continue
            if best is None or dc < best[0]:
                best = (dc, k, int(ds), int(df))
        return best

    def add_depot(self, p: int) -> None:
        """Add a stop at whichever station, wherever, costs least and keeps the route feasible."""
        route, best = self.route[p], None
        for cell, _, _ in self.stations:
            for k in range(len(route) + 1):
                if (k > 0 and route[k - 1] == cell) or (k < len(route) and route[k] == cell):
                    continue
                self.route[p] = route[:k] + [cell] + route[k:]
                self.recompute(p)
                if self.feasible(p):
                    c = self.tot_s[p] + self.lam * self.tot_f[p]
                    if best is None or c < best[0]:
                        best = (c, k, cell)
        self.route[p] = route if best is None else route[:best[1]] + [best[2]] + route[best[1]:]
        self.recompute(p)

    def ruin(self, rng: random.Random) -> None:
        """As DepotRoutes, with a stop at any station."""
        if rng.random() < 0.4:
            p = rng.choice(self.patrols)
            stops = [i for i, v in enumerate(self.route[p]) if v in self.at]
            if stops and rng.random() < 0.5:
                del self.route[p][rng.choice(stops)]
                self.recompute(p)
            else:
                self.add_depot(p)
        else:
            DayRoutes.ruin(self, rng)
        for p in self.patrols:
            self.repair(p)


class MeetRoutes(DayRoutes):
    """E033 step 1: DayRoutes where each patrol may meet the refuel agent once, at a spot of its own route.
    Insertion uses an optimistic fuel budget (fuel + tank); `compile` then fixes the meetings and the refuel
    agent's schedule and cuts what does not fit. `meet[p] = (index in route, wait)`, `schedule` = [(patrol,
    cell, meeting step)] in the refuel agent's order."""

    def __init__(self, *args, tank: int, rstart: int, rlegs):
        super().__init__(*args)
        self.tank, self.rstart, self.rlegs = tank, rstart, rlegs
        self.fuel0 = dict(self.fuel)
        self.fuel = {p: self.fuel0[p] + tank for p in self.patrols}  # insertion budget: one refill
        self.meet: dict[int, tuple[int, int]] = {}
        self.schedule: list[tuple[int, int, int]] = []

    def copy(self) -> "MeetRoutes":
        c = super().copy()
        c.meet = dict(self.meet)
        c.schedule = list(self.schedule)
        return c

    def fill(self) -> None:
        DayRoutes.fill(self)
        self.compile()

    def _prefix(self, p: int) -> tuple[list[int], list[int]]:
        """Arrival step and fuel used at each node of p's route (no waits)."""
        s = f = 0
        node = self.start[p]
        ts, fs = [], []
        for v in self.route[p]:
            ls, lf, _ = self.leg(node, v)
            s += ls
            f += lf
            ts.append(int(s))
            fs.append(int(f))
            node = v
        return ts, fs

    def _cut(self, p: int, keep: int) -> None:
        self.route[p] = self.route[p][:keep]
        self.recompute(p)

    def compile(self) -> None:
        self.meet, self.schedule = {}, []
        want = []
        for p in self.patrols:
            while True:
                ts, fs = self._prefix(p)
                if not fs or fs[-1] <= self.fuel0[p]:
                    break
                ks = [k for k in range(len(fs)) if fs[k] <= self.fuel0[p] and fs[-1] - fs[k] <= self.tank]
                if ks:
                    want.append((ts[ks[-1]], p, ks[-1]))
                    break
                self._cut(p, len(self.route[p]) - 1)
        want.sort()
        t, cell = 0, self.rstart
        for a, p, k in want:
            ck = self.route[p][k]
            steps = self.rlegs(cell)[0]
            if ck not in steps:
                self._drop_meet(p)
                continue
            r = t + steps[ck]
            m = max(a, r)
            wait = m - a
            if self.tot_s[p] + wait > self.S:  # cut the tail after the meeting until the day fits
                while len(self.route[p]) > k + 1 and self.tot_s[p] + wait > self.S:
                    self._cut(p, len(self.route[p]) - 1)
                if self.tot_s[p] + wait > self.S or m > self.S:
                    self._drop_meet(p)
                    continue
            self.meet[p] = (k, wait)
            self.schedule.append((p, ck, m))
            t, cell = m, ck

    def _drop_meet(self, p: int) -> None:
        """No meeting for p: cut its route until it fits its own fuel."""
        while self.route[p] and self._prefix(p)[1][-1] > self.fuel0[p]:
            self._cut(p, len(self.route[p]) - 1)
        self.meet.pop(p, None)

    def feasible(self, p: int) -> bool:
        wait = self.meet[p][1] if p in self.meet else 0
        return self.tot_s[p] + wait <= self.S

    def end_state(self) -> tuple[dict[int, int], dict[int, int]]:
        end = {p: (self.route[p][-1] if self.route[p] else self.start[p]) for p in self.patrols}
        fuel = {}
        for p in self.patrols:
            ts, fs = self._prefix(p)
            if p in self.meet:
                k = self.meet[p][0]
                fuel[p] = self.tank - (fs[-1] - fs[k])
            else:
                fuel[p] = self.fuel0[p] - (fs[-1] if fs else 0)
        return end, fuel
