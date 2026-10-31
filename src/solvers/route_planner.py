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
import random
import time
from typing import Callable, Optional

from .greedy_bfs import GreedyBfsSolver
from ..core.hex_grid import HexGrid
from ..core.models import AgentKind, BoardConfig, DayState, TeamConfig, TrafficStatus

INF = float("inf")


class RoutePlannerSolver(GreedyBfsSolver):
    def __init__(self, name: str = "RoutePlanner", iterations: int = 0, seed: int = 0,
                 time_limit: Optional[float] = None, time_fraction: float = 0.4, lookahead: bool = False):
        """iterations: ruin-and-recreate rounds per day after the cheapest-insertion build (0 = E003b).
        The search also stops at time_fraction * daySeconds or time_limit seconds, whichever is first.
        lookahead: judge candidate routes on today plus an estimate of tomorrow (E008)."""
        super().__init__(name=name, refuel_policy="need", path_metric="steps_fuel")
        self.iterations = iterations
        self.seed = seed
        self.time_limit = time_limit
        self.time_fraction = time_fraction
        self.lookahead = lookahead
        self.fallback_days = 0   # days where the planned routes failed the self-check (diagnostics)
        self.capped_days = 0     # days where the search hit the time cap before finishing its iterations

    def _legs_from(self, grid: HexGrid, board: BoardConfig, root: int, traffics: dict[int, TrafficStatus],
                   lam: float) -> tuple[dict[int, int], dict[int, int], dict[int, tuple[int, int]]]:
        """Dijkstra by steps + lam * fuel from root: (steps, fuel, prev) per reached cell."""
        cost = {root: 0.0}
        steps = {root: 0}
        fuel = {root: 0}
        prev: dict[int, tuple[int, int]] = {}
        pq = [(0.0, root)]
        while pq:
            c, u = heapq.heappop(pq)
            if c > cost[u]:
                continue
            ds = self._get_step_duration(grid, board, u, traffics)
            df = self._get_fuel_cost(grid, board, u)
            for direction, v in grid.get_all_neighbors(u, check_passable=True):
                nc = c + ds + lam * df
                if nc < cost.get(v, INF):
                    cost[v] = nc
                    steps[v] = steps[u] + ds
                    fuel[v] = fuel[u] + df
                    prev[v] = (direction, u)
                    heapq.heappush(pq, (nc, v))
        return steps, fuel, prev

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
        plan = self._plan(day, day_state, board)
        if plan is None:
            self.fallback_days += 1
            return super().solve_day(day, day_state, board, team_config)
        return plan

    def _plan(self, day: int, day_state: DayState, board: BoardConfig) -> Optional[list[list[int]]]:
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

        day_routes = DayRoutes(
            patrols=patrols, start={p: agents[p].pos for p in patrols}, fuel={p: agents[p].fuel for p in patrols},
            S=S, lam=lam, spots=spots, brand={s.pos: s.brand for s in board.spots},
            stock={s.pos: s.max_stocks for s in board.spots}, seen=set(self.collected_brands_all_match), legs=legs)
        day_routes.fill()

        # Lookahead (E008): add tomorrow's estimated score, using tomorrow's real step budget.
        nxt = None
        if self.lookahead and day + 1 < len(board.day_steps):
            nxt = (board.day_steps[day + 1], board.fuel_limits)

        def score(r: "DayRoutes") -> tuple:
            return r.objective() if nxt is None else r.two_day_objective(*nxt)

        # Ruin and recreate (E003d): keep a rebuilt solution when it is not worse in ranking order.
        cap = self.time_fraction * board.day_seconds[day] if board.day_seconds else float("inf")
        if self.time_limit is not None:
            cap = min(cap, self.time_limit)
        rng = random.Random(self.seed * 1_000_003 + day)
        current, cur_obj = day_routes, score(day_routes)
        best, best_obj = current, cur_obj
        for _ in range(self.iterations):
            if time.perf_counter() - t0 > cap:
                self.capped_days += 1
                break
            cand = current.copy()
            cand.ruin(rng)
            cand.fill()
            obj = score(cand)
            if obj >= cur_obj:
                current, cur_obj = cand, obj
                if obj > best_obj:
                    best, best_obj = cand, obj
        day_routes = best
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

        refuel_idx = next((i for i, a in enumerate(agents) if a.kind == AgentKind.REFUEL), None)
        if refuel_idx is not None:
            plans[refuel_idx] = self._plan_refuel(grid, board, day_state, S, refuel_idx, end_pos, end_fuel)
        return plans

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
        c = object.__new__(DayRoutes)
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
        route = self.route[p]
        nodes = [self.start[p]] + route
        best = None
        for k in range(len(route) + 1):
            a = nodes[k]
            s1, f1, c1 = self.leg(a, v)
            if s1 == INF:
                continue
            if k < len(route):
                b = nodes[k + 1]
                s2, f2, c2 = self.leg(v, b)
                s0, f0, c0 = self.leg(a, b)
                ds, df, dc = s1 + s2 - s0, f1 + f2 - f0, c1 + c2 - c0
            else:
                ds, df, dc = s1, f1, c1
            if self.tot_s[p] + ds > self.S or self.tot_f[p] + df > self.fuel[p]:
                continue
            if best is None or dc < best[0]:
                best = (dc, k, int(ds), int(df))
        return best

    def fill(self) -> None:
        """Cheapest insertion in ranking order: brands new to the match, brands new today, then servings."""
        visited, visits = self.visit_sets()
        today = {self.brand[v] for vs in visited.values() for v in vs}
        cache = {(p, v): self.best_insertion(p, v) for p in self.patrols for v in self.spots if v not in visited[p]}

        def cheapest(allowed: Callable[[int], bool]) -> Optional[tuple[int, int]]:
            best = None
            for (p, v), ins in cache.items():
                if ins is None or v in visited[p] or visits[v] >= self.stock[v] or not allowed(v):
                    continue
                if best is None or ins[0] < best[0]:
                    best = (ins[0], p, v)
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
                self.route[p].insert(k, v)
                self.tot_s[p] += ds
                self.tot_f[p] += df
                visited[p].add(v)
                visits[v] += 1
                today.add(self.brand[v])
                for u in self.spots:
                    cache[(p, u)] = None if u in visited[p] else self.best_insertion(p, u)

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
