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
import itertools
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
                 multi_stop: int = 0, meet: bool = False, rollout_meet: bool = False, rollout_beam: int = 0,
                 proactive_refuel: bool = False, meet_v2: bool = False, pick_central: bool = False,
                 hard_brand: bool = False, polish: bool = False, adaptive_kappa: bool = False,
                 complete_first: bool = False, pass_through: bool = False):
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
        multi_stop (E032, not decided yet): with mobile on, also try refuel schedules with 3 stations (spots split in three
        along the map's longer axis, one plain station per third, visited as a sweep from the end nearer
        the refuel agent; switches at (1/3, 2/3), (1/4, 1/2) and (1/2, 3/4) of the day). They compete with
        the two-station schedules inside the "m" start and, as before, are kept only through the rollout's
        (today + tomorrow) choice, never against today's brands. 0 = off, 3 = three stations.
        meet (E033, step 1): build a rendezvous plan: the refuel agent drives to meet patrols
        on their own routes (at most one meeting per patrol per day, at one of the spots of its route) instead
        of waiting at a depot. Routes are filled with an optimistic fuel budget (current fuel + one tank); then
        each patrol over its fuel gets the latest spot of its route where it still has fuel and the rest of the
        route fits one tank; the refuel agent visits the meeting spots in the patrols' arrival order and the
        later of the two waits for the other; tails that no longer fit the day or the fuel are cut. After its
        last meeting the refuel agent drives to the end cell of the patrol with the least fuel, if in time.
        The rendezvous plan is built only in one extra start (the first start's settings), where it replaces
        that start's guard choice if the simulator ranks it strictly higher today; that start then competes in
        the rollout (today + tomorrow) like the others, as E019 does for the moving refuel agent.
        rollout_meet / rollout_beam (E035): the quick planner that plays tomorrow in the rollout also gets the
        rendezvous plan (meet, as one more start after its first) and/or beam starts of this width, so that it
        plays tomorrow more like the real planner does. The rollout's number of rounds stays `rollout`."""
        super().__init__(name=name, refuel_policy="need", path_metric="steps_fuel")
        self.multi_stop = multi_stop
        self.meet = meet
        self.meet_log: list[dict] = []
        self._meet_now = False
        self.meet_start = None
        self.rollout_meet, self.rollout_beam = rollout_meet, rollout_beam
        self.proactive_refuel = proactive_refuel
        self.meet_v2 = meet_v2
        self.pick_central = pick_central
        self.hard_brand = hard_brand
        self.polish = polish
        self.adaptive_kappa = adaptive_kappa
        self.complete_first = complete_first
        self.pass_through = pass_through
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
        self._static_boards: dict = {}  # static map tables per id(board), shared with quick rollout solvers
        self._cached_choice = None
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
        types = super().select_agent_types(board, initial_agents)
        if 1 in types and 0 <= self.refuel_agent < len(types):
            return [int(i == self.refuel_agent) for i in range(len(types))]
        if 1 in types and self.pick_central and not self.pick_refuel and board.spots:
            grid = HexGrid(board.width, board.height, board.cells)
            spots = [s.pos for s in board.spots]
            # Most central agent (minimum total hex distance to all spots; ties keep later index)
            best_k = min(range(len(types)), key=lambda k: (sum(grid.hex_distance(initial_agents[k], s) for s in spots), -k))
            return [int(i == best_k) for i in range(len(types))]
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

    def _legs_from(self, grid: HexGrid, board: BoardConfig, root: int, traffics: dict[int, TrafficStatus],
                   lam: float) -> tuple[dict[int, int], dict[int, int], dict[int, tuple[int, int]]]:
        """Dijkstra by steps + lam * fuel from root: (steps, fuel, prev) per reached cell.
        Results are cached for the day (same board, traffic, lam and road surcharge give the same legs), and
        the per-cell costs and neighbour lists are tables built once; the search itself is unchanged."""
        sig = self._traffic_sig(traffics)
        pt_flag = self.pass_through and lam > 0.0
        key = (id(board), sig, root, lam, self.kappa, self.kappa_smooth, pt_flag) if pt_flag else (
            id(board), sig, root, lam, self.kappa, self.kappa_smooth
        )
        hit = self._legs_cache.get(key)
        if hit is not None:
            return hit
        nb, ds_of, df_of, pen_of = self._graph(grid, board, traffics, sig)
        n = len(nb)
        cost = [INF] * n
        steps_arr = [0] * n
        fuel_arr = [0] * n
        prev_dir = [-1] * n
        prev_u = [-1] * n
        cost[root] = 0.0
        pq = [(0.0, root)]
        heappop = heapq.heappop
        heappush = heapq.heappush
        reached = [root]
        spot_bonus = None
        if pt_flag:
            spot_bonus = [0.0] * n
            for sp in board.spots:
                spot_bonus[sp.pos] = 0.01
        while pq:
            c, u = heappop(pq)
            if c > cost[u]:
                continue
            ds = ds_of[u]
            df = df_of[u]
            step_c = ds + pen_of[u] + lam * df
            su = steps_arr[u]
            fu = fuel_arr[u]
            if spot_bonus is None:
                for direction, v in nb[u]:
                    nc = c + step_c
                    if nc < cost[v]:
                        if cost[v] == INF:
                            reached.append(v)
                        cost[v] = nc
                        steps_arr[v] = su + ds
                        fuel_arr[v] = fu + df
                        prev_dir[v] = direction
                        prev_u[v] = u
                        heappush(pq, (nc, v))
            else:
                for direction, v in nb[u]:
                    nc = c + step_c - spot_bonus[v]
                    if nc < cost[v]:
                        if cost[v] == INF:
                            reached.append(v)
                        cost[v] = nc
                        steps_arr[v] = su + ds
                        fuel_arr[v] = fu + df
                        prev_dir[v] = direction
                        prev_u[v] = u
                        heappush(pq, (nc, v))
        steps = {u: steps_arr[u] for u in reached}
        fuel = {u: fuel_arr[u] for u in reached}
        prev = {u: (prev_dir[u], prev_u[u]) for u in reached if u != root}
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

    def _board_static(self, grid: HexGrid, board: BoardConfig):
        bkey = (id(board), board.width, board.height)
        st = self._static_boards.get(bkey)
        if st is None:
            n = board.width * board.height
            w = board.width
            cells = board.cells
            nb = [grid.get_all_neighbors(u, check_passable=True) for u in range(n)]
            base_ds = [2] * n
            df_of = [0] * n
            is_road = [False] * n
            road_cells = []
            for u in range(n):
                t = cells[u // w][u % w]
                if t == TerrainType.PLAIN:
                    base_ds[u], df_of[u] = 2, 1
                elif t == TerrainType.ROAD:
                    base_ds[u], df_of[u] = 1, 2
                    is_road[u] = True
                    road_cells.append(u)
                elif t == TerrainType.MOUNTAIN:
                    base_ds[u], df_of[u] = 3, 2
            st = (nb, base_ds, df_of, is_road, road_cells)
            self._static_boards[bkey] = st
        return st

    def _graph(self, grid: HexGrid, board: BoardConfig, traffics, sig: tuple):
        """Per cell: passable neighbours (direction order), step duration, fuel and road surcharge."""
        key = (id(board), sig, self.kappa, self.kappa_smooth)
        g = self._graphs.get(key)
        if g is None:
            nb, base_ds, df_of, is_road, road_cells = self._board_static(grid, board)
            n = len(nb)
            ds_of = base_ds.copy()
            for u, st in traffics.items():
                if is_road[u]:
                    ds_of[u] = 1 if st == TrafficStatus.SMOOTH else (2 if st == TrafficStatus.CONGESTED else 4)
            pen_of = [0.0] * n
            if self.kappa:
                kap = self.kappa
                if self.kappa_smooth:
                    for u in road_cells:
                        if traffics.get(u, TrafficStatus.SMOOTH) == TrafficStatus.SMOOTH:
                            pen_of[u] = kap
                else:
                    for u in road_cells:
                        pen_of[u] = kap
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
        plan = self._multi(day, day_state, board, team_config)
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
        best = first_today = first_secs = None
        first_choice = None  # (plan, rank, after) from start 0, reused by meet_start to avoid duplicate plain+depot
        rolled: dict[tuple, tuple[int, int, int]] = {}
        n_brands = len({s.brand for s in board.spots})
        extra_seed = max(o for _, _, o, _ in self.starts) + 1
        until = self.complete_until * board.day_seconds[day] if board.day_seconds else None
        # Build the ordered list of planned runs: (pick_idx, kappa, smooth, offset, mob, is_meet, is_complete)
        base_runs = [(i, k, sm, o, mb, i == self.meet_start, False)
                     for i, (k, sm, o, mb) in enumerate(self.starts)]
        next_idx = len(self.starts)
        if self.adaptive_kappa and board.busy_threshold <= 2:
            base_runs.append((next_idx, 1.5, False, 0, False, False, False))
            next_idx += 1
            if self.meet and self.meet_v2:
                base_runs.append((next_idx, 1.5, False, 0, False, True, False))
                next_idx += 1
        if self.meet and self.meet_v2 and any(k > 0 for k, _, _, _ in self.starts):
            k_road, sm_road, o_road, _ = next(s for s in self.starts if s[0] > 0)
            base_runs.append((next_idx, k_road, sm_road, o_road, False, True, False))
            next_idx += 1
        comp_runs = [(next_idx + c, 0.0, False, extra_seed + c, False, bool(self.meet and self.meet_v2 and c % 2 == 1), True)
                     for c in range(self.complete)]
        schedule = ([base_runs[0]] + comp_runs + base_runs[1:]) if (self.complete_first and base_runs) else (base_runs + comp_runs)
        n_base_done = 0
        try:
            for step_i, (n, kappa, smooth, offset, mob, is_meet, is_comp) in enumerate(schedule):
                if step_i == 1:
                    first_secs = time.perf_counter() - t0
                if not is_comp:
                    if mob and not mobile and board.day_steps[day] <= self.mobile_gate * board.fuel_limits:
                        continue  # E019: below the gate a mobile start would repeat a plain one
                else:  # E018: more seeds while today's kept plan misses a brand
                    if best is None or best[4][1] >= n_brands:
                        continue
                    if until is not None and time.perf_counter() - t0 + (first_secs or 0.0) > until:
                        continue
                    self.extra_plans += 1
                left = None if total is None else total - (time.perf_counter() - t0)
                if not is_comp and n_base_done > 0 and left is not None and self.admit and left < self.admit * first_secs:
                    self.skipped_starts += 1
                    break
                if step_i > 0 and left is not None and left <= 0:
                    self.capped_days += 1
                    break
                if not is_comp:
                    n_base_done += 1
                self.kappa, self.kappa_smooth, self.seed, self.time_limit = kappa, smooth, seed + offset, left
                self.mobile = mobile or mob
                self._meet_now = is_meet
                is_same_as_0 = (kappa, smooth, offset, mob) == self.starts[0]
                self._cached_choice = first_choice if (is_meet and is_same_as_0) else None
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
                if step_i == 0:
                    first_choice = (plan, score, after)
                if first_today is None:
                    first_today = today
                elif self.rollout and today < first_today:
                    continue
                if self.rollout and not last:
                    pkey = tuple(tuple(a) for a in plan)
                    if pkey in rolled:
                        score = rolled[pkey]
                    else:
                        score = self._tomorrow(day, sim, board, team_config, seen | b1, score, seed, t0, total)
                        rolled[pkey] = score
                if best is None or score > best[0]:
                    best = (score, n, plan, after, today)
        finally:
            self.kappa, self.kappa_smooth, self.seed, self.time_limit, self.mobile = 0.0, False, seed, limit, mobile
            self._meet_now = False
            self._cached_choice = None
        if best is None:  # every plan failed the check: the single-plan path has its own fallbacks
            self.collected_brands_all_match = set(seen)
            return self._solve_one(day, day_state, board, team_config)
        _, n, plan, after, _ = best
        self.start_picks.append(n)
        self.collected_brands_all_match = after
        return plan

    def quick_kwargs(self) -> dict:
        """Settings of the quick planner that plays the rollout's days."""
        kw = dict(iterations=self.rollout, depot=self.depot, rescue=self.rescue, guard=self.guard,
                  depot_lam=self.depot_lam, time_fraction=self.time_fraction,
                  proactive_refuel=self.proactive_refuel, pass_through=self.pass_through)
        if self.rollout_meet:
            kw.update(meet=True, starts="0:0", meet_v2=self.meet_v2)
        if self.rollout_beam:
            kw.update(beam=self.rollout_beam)
        return kw

    def _tomorrow(self, day: int, sim: HexudonSimulator, board: BoardConfig, team_config: TeamConfig,
                  seen: set[int], score: tuple[int, int, int], seed: int, t0: float,
                  total: Optional[float], quick_kw: Optional[dict] = None) -> tuple[int, int, int]:
        """Today's score plus the next `rollout_days` days', planned by a quick planner from where today's
        plan leaves us."""
        quick = RoutePlannerSolver(seed=seed, **(quick_kw if quick_kw is not None else self.quick_kwargs()))
        quick._static_boards = self._static_boards
        quick.collected_brands_all_match = set(seen)
        for d in range(day + 1, min(day + 1 + self.rollout_days, len(board.day_steps))):
            if total is not None:
                quick.time_limit = max(0.0, total - (time.perf_counter() - t0))
            res = sim.simulate_day(quick.solve_day(d, sim.get_day_state(), board, team_config))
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

        if self._meet_now and self.meet_v2:
            # In meet_v2 mode, run the rendezvous plan directly so rollout (today + tomorrow) compares it
            # against depot/plain on multi-day fuel as well as today's score.
            self.collected_brands_all_match = set(seen)
            mplan = self._plan(day, day_state, board, False, meet=True)
            if mplan is not None:
                mr = rank(mplan)
                cr = self._cached_choice[1] if self._cached_choice is not None else None
                if mr is not None and (cr is None or mr[:2] >= cr[:2]):
                    self.meet_log.append({"day": day, "kept": True, "meet": mr, "other": cr})
                    return mplan
                self.meet_log.append({"day": day, "kept": False, "meet": mr, "other": cr})
            if self._cached_choice is not None:
                self.collected_brands_all_match = self._cached_choice[2]
                return self._cached_choice[0]
        if self._meet_now and self._cached_choice is not None:
            choice, choice_rank, choice_brands = self._cached_choice
        else:
            plain = self._plan(day, day_state, board, False)
            plain_brands = set(self.collected_brands_all_match)
            self.collected_brands_all_match = set(seen)
            if limit is not None:
                self.time_limit = max(0.0, limit - (time.perf_counter() - t0))
            try:
                depot = self._plan(day, day_state, board, True)
            finally:
                self.time_limit = limit
            choice, choice_brands, choice_rank = plain, plain_brands, None
            if depot is None:
                self.depot_fallback_days += 1
            else:
                plain_rank = rank(plain) if plain is not None else None
                depot_rank = rank(depot)
                if plain_rank is None or (depot_rank is not None and depot_rank >= plain_rank):
                    choice, choice_brands, choice_rank = depot, set(self.collected_brands_all_match), depot_rank
                else:
                    choice_rank = plain_rank
                    self.guard_days += 1
        if self._meet_now and not self.meet_v2:  # E033: the rendezvous plan, kept only if it ranks strictly higher
            self.collected_brands_all_match = set(seen)
            if limit is not None:
                self.time_limit = max(0.0, limit - (time.perf_counter() - t0))
            try:
                mplan = self._plan(day, day_state, board, False, meet=True)
            finally:
                self.time_limit = limit
            if mplan is not None:
                mr = rank(mplan)
                cr = choice_rank if choice_rank is not None else (rank(choice) if choice is not None else None)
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
            day_routes = MeetRoutes(*args, tank=board.fuel_limits, rstart=rstart, rlegs=rlegs,
                                    smart_compile=self.meet_v2, pass_through=self.pass_through)
            day_routes.fill()
        elif depot and refuel_idx is not None:
            day_routes, refuel_steps, refuel_prev = self._depot_routes(
                grid, board, day, traffics, agents[refuel_idx].pos, legs, args)
        else:
            depot = False
            day_routes = DayRoutes(*args, pass_through=self.pass_through)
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
        if self.hard_brand and len(day_routes.today()) < len({s.brand for s in board.spots}):
            hb = day_routes.copy()
            for p in hb.patrols:
                hb.route[p] = []
                hb.recompute(p)
            hb.fill(hard_first=True)
            if all(hb.feasible(p) for p in hb.patrols):
                starts.append(hb)
        if self.beam and (depot or (meet and self.meet_v2)):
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
            current, cur_obj = start, score(start)
            if self.pack:
                collect(start)
            if best is None or cur_obj > best_obj:
                best, best_obj = current, cur_obj
            rounds = self.iterations // len(starts)  # the same total budget, shared by the starts
            for k in range(rounds):
                if time.perf_counter() - t0 > cap:
                    capped = True
                    break
                cand = current.copy()
                cand.ruin(rng)
                cand.fill()
                if self.relocate:
                    cand.improve()
                    cand.fill()
                if self.pack:
                    collect(cand)
                obj = score(cand)
                temp = self.anneal * (1 - k / rounds)
                if obj >= cur_obj or (temp > 0 and obj[:2] == cur_obj[:2]
                                      and rng.random() < math.exp((obj[2] - cur_obj[2]) / temp)):
                    current, cur_obj = cand, obj
                    if obj > best_obj:
                        best, best_obj = cand, obj
        self.capped_days += capped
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
        if self.polish and not meet:
            cand = best.copy()
            cand.two_opt()
            cand.improve(passes=1)
            cand.fill()
            if all(cand.feasible(p) for p in cand.patrols) and score(cand) > best_obj:
                day_routes = cand
        elif self.polish and meet:
            cand = best.copy()
            cand.two_opt()
            cand.fill()
            if all(cand.feasible(p) for p in cand.patrols) and score(cand) > best_obj:
                day_routes = cand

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
            tour = (lambda c: self._legs_from(grid, board, c, traffics, 0.0)) if (self.rescue_tour or self.proactive_refuel) else None
            plans = self._depot_actions(day_routes, legs, refuel_prev, agents[refuel_idx].pos, refuel_idx, len(agents),
                                        rescue_legs, tour, grid=grid, board=board, traffics=traffics)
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
            if self.proactive_refuel:
                rlegs = lambda c: self._legs_from(grid, board, c, traffics, 0.0)
                plans[refuel_idx] = self._proactive_refuel_actions(
                    grid, board, traffics, patrols, day_routes.start, end_pos, end_fuel, plans,
                    S, board.fuel_limits, 0, agents[refuel_idx].pos, [], rlegs
                )
            else:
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
                            reserve=day + 1 < len(board.day_steps), pass_through=self.pass_through)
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
                             reserve=day + 1 < len(board.day_steps), pass_through=self.pass_through)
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
                             reserve=day + 1 < len(board.day_steps), pass_through=self.pass_through)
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
        if self.proactive_refuel or self.meet_v2:
            end, fuel = routes.end_state()
            min_step = {p: (routes.meet[p][1] + routes._prefix(p)[0][routes.meet[p][0]]) if p in routes.meet else 0
                        for p in routes.patrols}
            segments = [(m, cell_k, m) for _, cell_k, m in routes.schedule] + [(S, None, S)]
            ref_acts = self._proactive_refuel_actions(
                grid, board, traffics, routes.patrols, routes.start, end, fuel, plans,
                S, routes.tank, 0, routes.rstart, [], routes.rlegs,
                min_step_by_patrol=min_step, segments=segments
            )
            if ref_acts is None:
                return None
            plans[refuel_idx] = ref_acts
            return plans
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

    def _proactive_refuel_actions(self, grid: HexGrid, board: BoardConfig, traffics, patrols: list[int],
                                  starts: dict[int, int], end_pos: dict[int, int], base_end_fuel: dict[int, int],
                                  plans: list[list[int]], S: int, tank: int, start_t: int, start_cell: int,
                                  prefix_actions: list[int], rlegs,
                                  min_step_by_patrol: Optional[dict[int, int]] = None,
                                  segments: Optional[list[tuple[int, Optional[int], int]]] = None) -> Optional[list[int]]:
        """Optimize a segmented multi-patrol refuel tour (intercepting patrols along their spots and at end
        cells BEFORE, BETWEEN, and AFTER mandatory meetings/depot windows) without altering patrol actions."""
        actions = list(prefix_actions)
        segs = segments if segments is not None else [(S, None, S)]
        if start_t >= S and len(segs) == 1 and segs[0][1] is None:
            return actions
        spot_set = {s.pos for s in board.spots}
        allowed = spot_set | set(end_pos.values())
        stays_by_p: dict[int, list[tuple[int, int, int, int]]] = {}
        for p in patrols:
            if base_end_fuel[p] >= tank:
                continue
            min_t = max(1, (min_step_by_patrol.get(p, 0) + 1) if min_step_by_patrol else 1)
            pos_t = [0] * (S + 1)
            dep_f = [0] * (S + 1)
            curr = starts[p]
            t = 0
            for act in plans[p]:
                if act < 0:
                    w = -act
                    for _ in range(w):
                        t += 1
                        if t <= S:
                            pos_t[t] = curr
                else:
                    dur = self._get_step_duration(grid, board, curr, traffics)
                    fc = self._get_fuel_cost(grid, board, curr)
                    nxt = grid.get_neighbor_pos(curr, act)
                    for _ in range(dur - 1):
                        t += 1
                        if t <= S:
                            pos_t[t] = curr
                    t += 1
                    if t <= S:
                        pos_t[t] = nxt
                        dep_f[t] = fc
                    curr = nxt
            after = [0] * (S + 1)
            acc = 0
            for step in range(S - 1, 0, -1):
                acc += dep_f[step + 1]
                after[step] = acc
            stays = []
            step = min_t
            while step <= S:
                c = pos_t[step]
                j = step
                while j < S and pos_t[j + 1] == c:
                    j += 1
                if c in allowed and j >= start_t:
                    nf = tank - after[j]
                    if nf > base_end_fuel[p]:
                        stays.append((c, step, j, nf))
                step = j + 1
            if stays:
                stays_by_p[p] = stays

        active_p = [p for p in patrols if p in stays_by_p]
        t1, t2 = 0.35 * tank, 0.65 * tank

        def util(fuels: list[int]) -> float:
            u = 0.0
            for f in fuels:
                u += f + 3.0 * (f if f < t1 else t1) + 1.5 * (f if f < t2 else t2)
            return u

        init_fuels = [base_end_fuel[p] for p in patrols]
        p_to_idx = {p: i for i, p in enumerate(patrols)}
        n_segs = len(segs)
        best_score = None
        best_stops: Optional[list[tuple[int, int]]] = None
        expansions = [0]

        def dfs(seg_i: int, cur_t: int, cur_cell: int, mask: int, fuels: list[int],
                chosen: list[tuple[int, int]]) -> None:
            nonlocal best_score, best_stops
            deadline, next_cell, hold_until = segs[seg_i]
            if next_cell is None:
                sc = (util(fuels), sum(fuels), -cur_t)
                if best_score is None or sc > best_score:
                    best_score = sc
                    best_stops = list(chosen)
            if expansions[0] >= 500:
                return
            expansions[0] += 1
            st_dist = rlegs(cur_cell)[0]
            # Branch 1 (always explored first): advance directly to the next mandatory stop so baseline is guaranteed
            if next_cell is not None:
                d_next = 0 if cur_cell == next_cell else st_dist.get(next_cell, -1)
                if d_next >= 0 and cur_t + d_next <= deadline:
                    chosen.append((next_cell, hold_until))
                    dfs(seg_i + 1, hold_until, next_cell, mask, fuels, chosen)
                    chosen.pop()
            if cur_t >= deadline or not active_p:
                return
            # Branch 2: proactively intercept one more patrol within this segment
            rem = [p for p in active_p if not (mask & (1 << p_to_idx[p]))]
            rem.sort(key=lambda p: fuels[p_to_idx[p]])
            for p in rem:
                pi = p_to_idx[p]
                cands = []
                for c, t_in, t_out, nf in stays_by_p[p]:
                    if t_in > deadline or t_out < cur_t:
                        continue
                    d = 0 if c == cur_cell else st_dist.get(c, -1)
                    if d < 0:
                        continue
                    arr = cur_t + d
                    if arr > t_out:
                        continue
                    m = arr if arr > t_in else t_in
                    if m < 1:
                        m = 1
                    if m > deadline:
                        continue
                    if next_cell is not None:
                        d_to_next = 0 if c == next_cell else rlegs(c)[0].get(next_cell, -1)
                        if d_to_next < 0 or m + d_to_next > deadline:
                            continue
                    cands.append((m, -nf, c, nf))
                if not cands:
                    continue
                cands.sort()
                pareto = []
                max_nf = fuels[pi]
                for m, _, c, nf in cands:
                    if nf > max_nf:
                        pareto.append((m, nf, c))
                        max_nf = nf
                if len(pareto) > 3:
                    pareto = [pareto[0], pareto[len(pareto) // 2], pareto[-1]]
                old_f = fuels[pi]
                for m, nf, c in pareto:
                    fuels[pi] = nf
                    chosen.append((c, m))
                    dfs(seg_i, m, c, mask | (1 << pi), fuels, chosen)
                    chosen.pop()
                fuels[pi] = old_f

        dfs(0, start_t, start_cell, 0, list(init_fuels), [])
        if best_stops is None:
            return None
        t, cell = start_t, start_cell
        for c, m in best_stops:
            if c != cell:
                steps, _, prev = rlegs(cell)
                actions += self._directions(prev, cell, c)
                t += steps[c]
                cell = c
            if m > t:
                actions.append(-(m - t))
                t = m
        if t > S:
            return None
        if t < S:
            actions.append(-(S - t))
        return actions

    def _depot_actions(self, routes: "DepotRoutes", legs, refuel_prev, refuel_pos: int, refuel_idx: int,
                       n_agents: int, rescue_legs=None, tour=None, grid=None, board=None, traffics=None) -> list[list[int]]:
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
        if self.proactive_refuel and tour is not None and grid is not None and board is not None:
            depot_uses = [routes.info[p][0][i] for p in routes.patrols for i in routes.info[p][5]]
            end, fuel = routes.end_state()
            stations = getattr(routes, "stations", [(routes.depot, routes.open_at, routes.S)])
            if not depot_uses:
                # No patrol stopped at any station: run full-day proactive tour right from refuel_pos
                plans[refuel_idx] = self._proactive_refuel_actions(
                    grid, board, traffics, routes.patrols, routes.start, end, fuel, plans,
                    routes.S, routes.tank, 0, refuel_pos, [], tour
                )
                return plans
            if len(stations) == 1:
                u_first, u_last = min(depot_uses), max(depot_uses)
                min_step = {p: max([0] + [routes.info[p][0][i] for i in routes.info[p][5]]) for p in routes.patrols}
                ref_acts = self._proactive_refuel_actions(
                    grid, board, traffics, routes.patrols, routes.start, end, fuel, plans,
                    routes.S, routes.tank, 0, refuel_pos, [], tour,
                    min_step_by_patrol=min_step,
                    segments=[(u_first, routes.depot, u_last), (routes.S, None, routes.S)],
                )
                if ref_acts is not None:
                    plans[refuel_idx] = ref_acts
                    return plans
            actions = self._directions(refuel_prev, refuel_pos, stations[0][0])
            t = stations[0][1]
            for (cell, _, close), (nxt, open_next, _) in zip(stations, stations[1:]):
                if close > t:
                    actions.append(-(close - t))
                actions += self._directions(routes.drive[cell], cell, nxt)
                t = open_next
            leave = max([t] + depot_uses)
            if leave > t:
                actions.append(-(leave - t))
                t = leave
            min_step = {p: max([0] + [routes.info[p][0][i] for i in routes.info[p][5]]) for p in routes.patrols}
            plans[refuel_idx] = self._proactive_refuel_actions(
                grid, board, traffics, routes.patrols, routes.start, end, fuel, plans,
                routes.S, routes.tank, t, routes.depot, actions, tour, min_step_by_patrol=min_step
            )
            return plans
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

    def __init__(self, patrols, start, fuel, S, lam, spots, brand, stock, seen, legs, pass_through: bool = False):
        self.patrols, self.start, self.fuel, self.S, self.lam = patrols, start, fuel, S, lam
        self.spots, self.brand, self.stock, self.seen, self.legs = spots, brand, stock, seen, legs
        self.pass_through = pass_through
        self.route: dict[int, list[int]] = {p: [] for p in patrols}
        self.tot_s = {p: 0 for p in patrols}
        self.tot_f = {p: 0 for p in patrols}
        nodes_all = list(dict.fromkeys(list(spots) + list(start.values()) + list(legs.keys())))
        n2i = {u: i for i, u in enumerate(nodes_all)}
        m = len(nodes_all)
        S_mat = [[-1] * m for _ in range(m)]
        F_mat = [[-1] * m for _ in range(m)]
        C_mat = [[INF] * m for _ in range(m)]
        pass_spots = [[() for _ in range(m)] for _ in range(m)] if pass_through else None
        spot_set = set(spots) if pass_through else None
        for a, ia in n2i.items():
            lg = legs.get(a)
            if lg is not None:
                st, fu, prev = lg
                rs, rf, rc = S_mat[ia], F_mat[ia], C_mat[ia]
                rp = pass_spots[ia] if pass_through else None
                for b, ib in n2i.items():
                    sv = st.get(b)
                    if sv is not None:
                        fv = fu[b]
                        rs[ib] = sv
                        rf[ib] = fv
                        rc[ib] = sv + lam * fv
                        if pass_through and b != a and b in prev:
                            cur = prev[b][1]
                            mid = []
                            while cur != a:
                                if cur in spot_set:
                                    mid.append(cur)
                                cur = prev[cur][1]
                            if mid:
                                rp[ib] = tuple(mid[::-1])
        self._n2i, self._S, self._F, self._C = n2i, S_mat, F_mat, C_mat
        self._pass_spots = pass_spots
        self._ridx: dict[int, list[int]] = {p: [n2i[start[p]]] for p in patrols}

    def copy(self) -> "DayRoutes":
        c = object.__new__(type(self))
        c.__dict__.update(self.__dict__)
        c.route = {p: list(r) for p, r in self.route.items()}
        c.tot_s, c.tot_f = dict(self.tot_s), dict(self.tot_f)
        c._ridx = {p: list(r) for p, r in self._ridx.items()}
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
        if self.pass_through and self._pass_spots is not None:
            ps = self._pass_spots
            for p in self.patrols:
                ridx = self._ridx[p]
                vp = visited[p]
                rp = self.route[p]
                for idx_e in range(len(rp)):
                    for u in ps[ridx[idx_e]][ridx[idx_e + 1]]:
                        if u not in vp and visits[u] < self.stock[u]:
                            vp.add(u)
                            visits[u] += 1
                    v = rp[idx_e]
                    if v in visits and v not in vp and visits[v] < self.stock[v]:
                        vp.add(v)
                        visits[v] += 1
            return visited, visits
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
        n2i, S_mat, F_mat = self._n2i, self._S, self._F
        s = f = 0
        ia = n2i[self.start[p]]
        ridx = [ia]
        for v in self.route[p]:
            ib = n2i[v]
            ls = S_mat[ia][ib]
            if ls < 0:
                self.tot_s[p], self.tot_f[p] = 1 << 30, 1 << 30
                ridx.append(ib)
                ia = ib
                continue
            s += ls
            f += F_mat[ia][ib]
            ridx.append(ib)
            ia = ib
        self._ridx[p] = ridx
        self.tot_s[p], self.tot_f[p] = int(s), int(f)

    def best_insertion(self, p: int, v: int) -> Optional[tuple[float, int, int, int]]:
        """(cost delta, position, step delta, fuel delta) of the cheapest feasible insertion of v into p."""
        rnodes = self._ridx[p]
        n_r = len(rnodes) - 1
        S_mat, F_mat, C_mat = self._S, self._F, self._C
        iv = self._n2i[v]
        Sv, Fv, Cv = S_mat[iv], F_mat[iv], C_mat[iv]
        rem_s = self.S - self.tot_s[p]
        rem_f = self.fuel[p] - self.tot_f[p]
        best = None
        best_dc = INF
        for k in range(n_r + 1):
            ia = rnodes[k]
            s1 = S_mat[ia][iv]
            if s1 < 0:
                continue
            f1 = F_mat[ia][iv]
            c1 = C_mat[ia][iv]
            if k < n_r:
                ib = rnodes[k + 1]
                s2 = Sv[ib]
                if s2 < 0:
                    continue
                s0 = S_mat[ia][ib]
                if s0 < 0:
                    continue
                ds = s1 + s2 - s0
                if ds > rem_s:
                    continue
                df = f1 + Fv[ib] - F_mat[ia][ib]
                if df > rem_f:
                    continue
                dc = c1 + Cv[ib] - C_mat[ia][ib]
            else:
                ds, df, dc = s1, f1, c1
                if ds > rem_s or df > rem_f:
                    continue
            if dc < best_dc:
                best_dc = dc
                best = (dc, k, int(ds), int(df))
        return best

    def insert(self, p: int, k: int, v: int, ds: int, df: int) -> None:
        self.route[p].insert(k, v)
        self._ridx[p].insert(k + 1, self._n2i[v])
        self.tot_s[p] += ds
        self.tot_f[p] += df

    def fill(self, hard_first: bool = False) -> None:
        """Cheapest insertion in ranking order: brands new to the match, brands new today, then servings.
        With hard_first=True, phases 0-1 insert the hardest-to-reach uncovered brand first (fewest feasible
        patrols, then largest minimum insertion cost) before easy nearby brands consume step budget."""
        visited, visits = self.visit_sets()
        today = {self.brand[v] for vs in visited.values() for v in vs}
        patrols, spots, brand, stock, seen = self.patrols, self.spots, self.brand, self.stock, self.seen
        cache = {(p, v): (self.best_insertion(p, v) if visits[v] < stock[v] else None)
                 for p in patrols for v in spots if v not in visited[p]}

        for phase in (0, 1, 2):
            while True:
                if phase == 0:
                    cands = [v for v in spots if visits[v] < stock[v] and brand[v] not in seen and brand[v] not in today]
                elif phase == 1:
                    cands = [v for v in spots if visits[v] < stock[v] and brand[v] not in today]
                else:
                    cands = [v for v in spots if visits[v] < stock[v]]
                if not cands:
                    break
                pick = None
                if hard_first and phase < 2:
                    by_b: dict[int, list[tuple[float, int, int, tuple]]] = {}
                    for v in cands:
                        b = brand[v]
                        for p in patrols:
                            if v in visited[p]:
                                continue
                            ins = cache[(p, v)]
                            if ins is not None:
                                by_b.setdefault(b, []).append((ins[0], p, v, ins))
                    best_key = None
                    for b, opts in by_b.items():
                        opts.sort(key=lambda x: x[0])
                        min_dc, bp, bv, bins = opts[0]
                        n_pat = len({x[1] for x in opts})
                        key = (-n_pat, min_dc)  # fewest patrols able to cover brand b, then highest min cost
                        if best_key is None or key > best_key:
                            best_key = key
                            pick = (bp, bv, bins)
                else:
                    best_dc = INF
                    for p in patrols:
                        vp = visited[p]
                        for v in cands:
                            if v in vp:
                                continue
                            ins = cache[(p, v)]
                            if ins is not None and ins[0] < best_dc:
                                best_dc = ins[0]
                                pick = (p, v, ins)
                if pick is None:
                    break
                p, v, (dc, k, ds, df) = pick
                self.insert(p, k, v, ds, df)
                vp = visited[p]
                if v not in vp and visits[v] < stock[v]:
                    vp.add(v)
                    visits[v] += 1
                    today.add(brand[v])
                if self.pass_through and self._pass_spots is not None:
                    ridx = self._ridx[p]
                    ps = self._pass_spots
                    for u in ps[ridx[k]][ridx[k + 1]]:
                        if u not in vp and visits[u] < stock[u]:
                            vp.add(u)
                            visits[u] += 1
                            today.add(brand[u])
                    if k + 2 < len(ridx):
                        for u in ps[ridx[k + 1]][ridx[k + 2]]:
                            if u not in vp and visits[u] < stock[u]:
                                vp.add(u)
                                visits[u] += 1
                                today.add(brand[u])
                for u in spots:
                    if u in vp or visits[u] >= stock[u]:
                        cache[(p, u)] = None
                    else:
                        cache[(p, u)] = self.best_insertion(p, u)

    def two_opt(self) -> None:
        """Intra-route 2-opt: reverse subsegments that strictly reduce route cost while staying feasible."""
        for p in self.patrols:
            improved = True
            while improved:
                improved = False
                route = self.route[p]
                L = len(route)
                if L < 3:
                    break
                base_cost = self.cost(p)
                for i in range(L - 1):
                    for j in range(i + 2, L + 1):
                        old = list(route)
                        self.route[p] = old[:i] + old[i:j][::-1] + old[j:]
                        self.recompute(p)
                        ok = self.tot_s[p] <= self.S and self.tot_f[p] <= self.fuel[p]
                        if ok and not isinstance(self, MeetRoutes):
                            ok = self.feasible(p)
                        if ok and self.cost(p) < base_cost - 1e-9:
                            base_cost = self.cost(p)
                            improved = True
                            break
                        self.route[p] = old
                        self.recompute(p)
                    if improved:
                        break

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
        brand_vals = sorted(set(brand.values()))
        b2bit = {b: 1 << i for i, b in enumerate(brand_vals)}
        seen_mask = 0
        for b in seen:
            bit = b2bit.get(b)
            if bit:
                seen_mask |= bit
        # per cell: spots reachable from it, nearest first: (steps, spot, bit, fuel, brand_bit, is_unseen, fuel back)
        moves: dict[int, list] = {}

        def options(cell):
            m = moves.get(cell)
            if m is None:
                ls, lf, _ = self.legs[cell]
                m = sorted(
                    (ls[v], v, 1 << idx[v], lf[v], b2bit[brand[v]], 0 if (b2bit[brand[v]] & seen_mask) else 1,
                     self.legs[v][1].get(depot, INF) if reserve else 0)
                    for v in self.spots if v in ls
                )
                moves[cell] = m
            return m

        visits = {v: 0 for v in self.spots}
        parked = {}
        for p in self.patrols:
            v = self.start[p]
            if v in self.stock and visits[v] < self.stock[v]:
                parked[p] = v
                visits[v] += 1
        today_mask = 0
        for v in parked.values():
            today_mask |= b2bit[brand[v]]
        for p in self.patrols:
            cap = self.fuel[p]
            floor = self.floor[p] if reserve else 0
            full_mask = 0
            for v in self.spots:
                if visits[v] >= self.stock[v]:
                    full_mask |= 1 << idx[v]
            mask0 = (1 << idx[parked[p]]) if p in parked else 0
            beam = [(0, 0, 0, 0, self.start[p], mask0, 0, ())]  # new, newt, steps, fuel, cell, mask, bmask, path
            best = (0, 0, 0, 0, ())
            while beam:
                nxt = {}
                for new, newt, stp, fu, cell, mask, bmask, path in beam:
                    blocked = mask | full_mask
                    have_b = bmask | today_mask
                    for d, v, bit, f1, bbit, is_unseen, back in options(cell):
                        t = stp + d
                        if t > S:
                            break
                        if blocked & bit:
                            continue
                        f = fu + f1
                        if f > cap or (reserve and cap - f - back < floor):
                            continue
                        if brands_first:
                            if not (have_b & bbit):
                                val = (new + is_unseen, newt + 1, -t, -f)
                                nbmask = bmask | bbit
                            else:
                                val = (new, newt, -t, -f)
                                nbmask = bmask
                        else:
                            val = (0, 0, -t, -f)
                            nbmask = bmask
                        key = (v, mask | bit)
                        old = nxt.get(key)
                        if old is None or val > old[0]:
                            nxt[key] = (val, nbmask, path + (v,))
                if not nxt:
                    break
                ranked = sorted(nxt.items(), key=lambda kv: kv[1][0], reverse=True)[:width]
                beam = [(val[0], val[1], -val[2], -val[3], v, m, bm, path) for (v, m), (val, bm, path) in ranked]
                top = beam[0]
                cand = (top[0], top[1], len(top[7]), -top[2], top[7])
                if cand[:4] > best[:4]:
                    best = cand
            self.route[p] = list(best[4])
            self.recompute(p)
            for v in self.route[p]:
                visits[v] += 1
                today_mask |= b2bit[brand[v]]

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
        op = rng.randrange(3)
        if op == 0:
            q = rng.uniform(0.1, 0.3)
            drop = {x for x in planned if rng.random() < q} or {rng.choice(planned)}
        elif op == 1:
            _, centre = rng.choice(planned)
            k = rng.randint(2, max(2, len(planned) // 4))
            dist = lambda x: min(self.leg(centre, x[1])[2], self.leg(x[1], centre)[2])
            drop = set(sorted(planned, key=dist)[:k])
        else:
            p = rng.choice([p for p in self.patrols if self.route[p]])
            drop = {(p, v) for v in self.route[p]}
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

    def __init__(self, *args, depot: int, open_at: int, tank: int, reserve: bool, pass_through: bool = False):
        super().__init__(*args, pass_through=pass_through)
        self.depot, self.open_at, self.tank, self.reserve = depot, open_at, tank, reserve
        di = self._n2i.get(depot)
        self._back_f = [self._F[i][di] if (di is not None and self._F[i][di] >= 0) else INF for i in range(len(self._n2i))]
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
        n2i, S_mat, F_mat = self._n2i, self._S, self._F
        nodes = [self.start[p]] + self.route[p]
        ridx = [n2i[x] for x in nodes]
        self._ridx[p] = ridx
        ready, raw, seg = [0] * len(nodes), [0] * len(nodes), [0] * len(nodes)
        caps, used, depots = [self.fuel[p]], [0], []
        t = total_f = 0
        depot_cell, open_at, tank = self.depot, self.open_at, self.tank
        for i in range(1, len(nodes)):
            ia, ib = ridx[i - 1], ridx[i]
            s = S_mat[ia][ib]
            f = F_mat[ia][ib]
            if s < 0:
                t, total_f = 1 << 30, 1 << 30
                used[-1] = 1 << 30
            else:
                t += s
                used[-1] += f
                total_f += f
            raw[i] = t
            if nodes[i] == depot_cell:
                if open_at > t:
                    t = open_at
                caps.append(tank)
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
        ready, raw, seg, caps, used, depots = self.info[p]
        rnodes = self._ridx[p]
        n_r = len(rnodes) - 1
        last = len(caps) - 1
        S_mat, F_mat, C_mat = self._S, self._F, self._C
        iv = self._n2i[v]
        Sv, Fv, Cv = S_mat[iv], F_mat[iv], C_mat[iv]
        S_lim, tot_sp, open_at = self.S, self.tot_s[p], self.open_at
        reserve = self.reserve
        cap_last_rem = caps[-1] - used[-1]
        fl_p = self.floor[p]
        back_f = self._back_f
        end_back = back_f[rnodes[-1]]
        v_back = back_f[iv]
        has_depots = bool(depots)
        best = None
        best_dc = INF
        for k in range(n_r + 1):
            ia = rnodes[k]
            s1 = S_mat[ia][iv]
            if s1 < 0:
                continue
            f1 = F_mat[ia][iv]
            c1 = C_mat[ia][iv]
            if k < n_r:
                ib = rnodes[k + 1]
                s2 = Sv[ib]
                if s2 < 0:
                    continue
                ds = s1 + s2 - S_mat[ia][ib]
                df = f1 + Fv[ib] - F_mat[ia][ib]
                dc = c1 + Cv[ib] - C_mat[ia][ib]
            else:
                ds, df, dc = s1, f1, c1
            g = seg[k]
            if used[g] + df > caps[g]:
                continue
            if has_depots:
                shift = ds
                for j in depots:
                    if j > k and shift:
                        rj = raw[j]
                        shift = (rj + shift if rj + shift > open_at else open_at) - (rj if rj > open_at else open_at)
                if tot_sp + shift > S_lim:
                    continue
            elif tot_sp + ds > S_lim:
                continue
            if reserve and g == last:
                if cap_last_rem - df - (v_back if k == n_r else end_back) < fl_p:
                    continue
            if dc < best_dc:
                best_dc = dc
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

    def __init__(self, *args, stations: list[tuple[int, int, int]], tank: int, reserve: bool, pass_through: bool = False):
        self.stations = stations
        self.at = {c: (o, cl) for c, o, cl in stations}
        self.late: dict[int, bool] = {}
        super().__init__(*args, depot=stations[-1][0], open_at=stations[-1][1], tank=tank, reserve=reserve,
                         pass_through=pass_through)

    def copy(self) -> "MobileRoutes":
        c = super().copy()
        c.late = dict(self.late)
        return c

    def recompute(self, p: int) -> None:
        n2i, S_mat, F_mat = self._n2i, self._S, self._F
        nodes = [self.start[p]] + self.route[p]
        ridx = [n2i[x] for x in nodes]
        self._ridx[p] = ridx
        ready, raw, seg = [0] * len(nodes), [0] * len(nodes), [0] * len(nodes)
        caps, used, depots = [self.fuel[p]], [0], []
        t = total_f = 0
        late = False
        at, tank = self.at, self.tank
        for i in range(1, len(nodes)):
            ia, ib = ridx[i - 1], ridx[i]
            s = S_mat[ia][ib]
            f = F_mat[ia][ib]
            if s < 0:
                t, total_f = 1 << 30, 1 << 30
                used[-1] = 1 << 30
            else:
                t += s
                used[-1] += f
                total_f += f
            raw[i] = t
            window = at.get(nodes[i])
            if window is not None:
                if window[0] > t:
                    t = window[0]
                if t > window[1]:
                    late = True
                caps.append(tank)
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
        rnodes = self._ridx[p]
        n_r = len(rnodes) - 1
        last = len(caps) - 1
        S_mat, F_mat, C_mat = self._S, self._F, self._C
        iv = self._n2i[v]
        Sv, Fv, Cv = S_mat[iv], F_mat[iv], C_mat[iv]
        S_lim, tot_sp, at = self.S, self.tot_s[p], self.at
        reserve = self.reserve
        cap_last_rem = caps[-1] - used[-1]
        fl_p = self.floor[p]
        back_f = self._back_f
        end_back = back_f[rnodes[-1]]
        v_back = back_f[iv]
        has_depots = bool(depots)
        best = None
        best_dc = INF
        for k in range(n_r + 1):
            ia = rnodes[k]
            s1 = S_mat[ia][iv]
            if s1 < 0:
                continue
            f1 = F_mat[ia][iv]
            c1 = C_mat[ia][iv]
            if k < n_r:
                ib = rnodes[k + 1]
                s2 = Sv[ib]
                if s2 < 0:
                    continue
                ds = s1 + s2 - S_mat[ia][ib]
                df = f1 + Fv[ib] - F_mat[ia][ib]
                dc = c1 + Cv[ib] - C_mat[ia][ib]
            else:
                ds, df, dc = s1, f1, c1
            g = seg[k]
            if used[g] + df > caps[g]:
                continue
            if has_depots:
                shift, ok = ds, True
                for j in depots:
                    if j > k and shift:
                        o, close = at[nodes[j]]
                        rj = raw[j]
                        new = rj + shift if rj + shift > o else o
                        if new > close:
                            ok = False
                            break
                        shift = new - (rj if rj > o else o)
                if not ok or tot_sp + shift > S_lim:
                    continue
            elif tot_sp + ds > S_lim:
                continue
            if reserve and g == last:
                if cap_last_rem - df - (v_back if k == n_r else end_back) < fl_p:
                    continue
            if dc < best_dc:
                best_dc = dc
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

    def __init__(self, *args, tank: int, rstart: int, rlegs, smart_compile: bool = False, pass_through: bool = False):
        super().__init__(*args, pass_through=pass_through)
        self.tank, self.rstart, self.rlegs = tank, rstart, rlegs
        self.smart_compile = smart_compile
        self.fuel0 = dict(self.fuel)
        self.fuel = {p: self.fuel0[p] + tank for p in self.patrols}  # insertion budget: one refill
        self.meet: dict[int, tuple[int, int]] = {}
        self.schedule: list[tuple[int, int, int]] = []

    def copy(self) -> "MeetRoutes":
        c = super().copy()
        c.meet = dict(self.meet)
        c.schedule = list(self.schedule)
        return c

    def fill(self, hard_first: bool = False) -> None:
        DayRoutes.fill(self, hard_first=hard_first)
        self.compile()

    def _prefix(self, p: int) -> tuple[list[int], list[int]]:
        """Arrival step and fuel used at each node of p's route (no waits)."""
        ridx, S_mat, F_mat = self._ridx[p], self._S, self._F
        s = f = 0
        ts, fs = [], []
        for i in range(1, len(ridx)):
            ia, ib = ridx[i - 1], ridx[i]
            s += S_mat[ia][ib]
            f += F_mat[ia][ib]
            ts.append(s)
            fs.append(f)
        return ts, fs

    def _cut(self, p: int, keep: int) -> None:
        self.route[p] = self.route[p][:keep]
        self.recompute(p)

    def compile(self) -> None:
        if self.smart_compile:
            self._compile_smart()
            return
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

    def _compile_smart(self) -> None:
        """MeetRoutes v2 compiler: tries patrol visit orders and meeting-spot choices (earliest vs latest)
        to minimize lost brands/servings and maximize end-of-day fuel."""
        self.meet, self.schedule = {}, []
        need = []  # (p, ts, fs, ks)
        for p in self.patrols:
            while True:
                ts, fs = self._prefix(p)
                if not fs or fs[-1] <= self.fuel0[p]:
                    break
                ks = [k for k in range(len(fs)) if fs[k] <= self.fuel0[p] and fs[-1] - fs[k] <= self.tank]
                if ks:
                    need.append((p, ts, fs, ks))
                    break
                self._cut(p, len(self.route[p]) - 1)
        if not need:
            return
        # Precompute no-meet fallback keep length per needed patrol
        no_meet_keep = {}
        for p, ts, fs, _ in need:
            k0 = 0
            while k0 < len(fs) and fs[k0] <= self.fuel0[p]:
                k0 += 1
            no_meet_keep[p] = k0
        # Base brands from parked spots and non-needed patrols
        base_brands = set()
        for p in self.patrols:
            if self.start[p] in self.stock:
                base_brands.add(self.brand[self.start[p]])
        need_set = {x[0] for x in need}
        for p in self.patrols:
            if p not in need_set:
                for v in self.route[p]:
                    base_brands.add(self.brand[v])

        if len(need) <= 4:
            orders = list(itertools.permutations(need))
        else:
            orders = [
                tuple(sorted(need, key=lambda x: x[1][x[3][-1]])),
                tuple(sorted(need, key=lambda x: x[1][x[3][0]])),
            ]
        t1_f, t2_f = 0.35 * self.tank, 0.65 * self.tank
        best_eval = None
        best_res = None
        for order in orders:
            for prefer_early in (True, False):
                t, cell = 0, self.rstart
                sched = []
                meets = {}
                keeps = {}
                fuel_util = 0.0
                serv_kept = 0
                brands = set(base_brands)
                for idx_o, (p, ts, fs, ks) in enumerate(order):
                    steps = self.rlegs(cell)[0]
                    route_p = self.route[p]
                    L = len(route_p)
                    best_k = None
                    for k in ks:
                        ck = route_p[k]
                        d = 0 if ck == cell else steps.get(ck, -1)
                        if d < 0:
                            continue
                        a = ts[k]
                        r = t + d
                        m = a if a > r else r
                        if m > self.S:
                            continue
                        wait = m - a
                        # Find largest keep <= L with ts[keep-1] + wait <= S and keep >= k+1
                        keep = L
                        while keep > k + 1 and ts[keep - 1] + wait > self.S:
                            keep -= 1
                        if ts[keep - 1] + wait > self.S:
                            continue
                        cuts = L - keep
                        end_f = self.tank - (fs[keep - 1] - fs[k])
                        if prefer_early and idx_o < len(order) - 1:
                            cand_key = (-cuts, -m, end_f)
                        else:
                            cand_key = (-cuts, end_f, -m)
                        if best_k is None or cand_key > best_k[0]:
                            best_k = (cand_key, k, ck, m, wait, keep, end_f)
                    if best_k is None:
                        keep = no_meet_keep[p]
                        keeps[p] = keep
                        serv_kept += keep
                        ef = self.fuel0[p] - (fs[keep - 1] if keep else 0)
                        fuel_util += ef + 3.0 * (ef if ef < t1_f else t1_f) + 1.5 * (ef if ef < t2_f else t2_f)
                        for v in route_p[:keep]:
                            brands.add(self.brand[v])
                    else:
                        _, k, ck, m, wait, keep, end_f = best_k
                        meets[p] = (k, wait)
                        sched.append((p, ck, m))
                        keeps[p] = keep
                        serv_kept += keep
                        fuel_util += end_f + 3.0 * (end_f if end_f < t1_f else t1_f) + 1.5 * (end_f if end_f < t2_f else t2_f)
                        for v in route_p[:keep]:
                            brands.add(self.brand[v])
                        t, cell = m, ck
                ev = (len(brands - self.seen), len(brands), serv_kept, fuel_util, -t)
                if best_eval is None or ev > best_eval:
                    best_eval = ev
                    best_res = (meets, sched, keeps)
        assert best_res is not None
        meets, sched, keeps = best_res
        for p, keep in keeps.items():
            if keep < len(self.route[p]):
                self._cut(p, keep)
        self.meet = meets
        self.schedule = sched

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
