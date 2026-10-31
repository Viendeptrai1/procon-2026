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
  3. Turn routes into actions, re-check every move against the rules, and fall back to the champion's
     plan if anything is off.
"""

from __future__ import annotations
import heapq
from typing import Optional

from .greedy_bfs import GreedyBfsSolver
from ..core.hex_grid import HexGrid
from ..core.models import AgentKind, BoardConfig, DayState, TeamConfig, TrafficStatus

INF = float("inf")


class RoutePlannerSolver(GreedyBfsSolver):
    def __init__(self, name: str = "RoutePlanner"):
        super().__init__(name=name, refuel_policy="need", path_metric="steps_fuel")
        self.fallback_days = 0   # days where the planned routes failed the self-check (diagnostics)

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
        grid = HexGrid(board.width, board.height, board.cells)
        S = board.day_steps[day]
        traffics = day_state.traffics
        agents = day_state.agents
        patrols = [i for i, a in enumerate(agents) if a.kind == AgentKind.PATROL]
        if not patrols:
            return None
        lam = S * len(patrols) / board.fuel_limits
        spots = [s.pos for s in board.spots]
        brand = {s.pos: s.brand for s in board.spots}
        stock = {s.pos: s.max_stocks for s in board.spots}

        roots = set(spots) | {agents[i].pos for i in patrols}
        legs = {r: self._legs_from(grid, board, r, traffics, lam) for r in roots}

        def leg(a: int, b: int) -> tuple[float, float, float]:
            st, fu, _ = legs[a]
            if b not in st:
                return INF, INF, INF
            return st[b], fu[b], st[b] + lam * fu[b]

        start = {p: agents[p].pos for p in patrols}
        budget_f = {p: agents[p].fuel for p in patrols}
        route: dict[int, list[int]] = {p: [] for p in patrols}
        tot_s = {p: 0 for p in patrols}
        tot_f = {p: 0 for p in patrols}
        visited = {p: set() for p in patrols}
        visits = {v: 0 for v in spots}
        today: set[int] = set()

        # A patrol parked on a spot collects it at step 1 without moving.
        for p in patrols:
            v = start[p]
            if v in stock and visits[v] < stock[v]:
                visited[p].add(v)
                visits[v] += 1
                today.add(brand[v])
                self.collected_brands_all_match.add(brand[v])

        def best_insertion(p: int, v: int) -> Optional[tuple[float, int, int, int]]:
            """(cost delta, position, step delta, fuel delta) of the cheapest feasible insertion of v into p."""
            nodes = [start[p]] + route[p]
            best = None
            for k in range(len(route[p]) + 1):
                a = nodes[k]
                s1, f1, c1 = leg(a, v)
                if s1 == INF:
                    continue
                if k < len(route[p]):
                    b = nodes[k + 1]
                    s2, f2, c2 = leg(v, b)
                    s0, f0, c0 = leg(a, b)
                    ds, df, dc = s1 + s2 - s0, f1 + f2 - f0, c1 + c2 - c0
                else:
                    ds, df, dc = s1, f1, c1
                if tot_s[p] + ds > S or tot_f[p] + df > budget_f[p]:
                    continue
                if best is None or dc < best[0]:
                    best = (dc, k, int(ds), int(df))
            return best

        cache = {(p, v): best_insertion(p, v) for p in patrols for v in spots if v not in visited[p]}

        def insert(p: int, v: int) -> None:
            dc, k, ds, df = cache[(p, v)]
            route[p].insert(k, v)
            tot_s[p] += ds
            tot_f[p] += df
            visited[p].add(v)
            visits[v] += 1
            today.add(brand[v])
            self.collected_brands_all_match.add(brand[v])
            for u in spots:
                cache[(p, u)] = None if u in visited[p] else best_insertion(p, u)

        def cheapest(allowed) -> Optional[tuple[int, int]]:
            best = None
            for (p, v), ins in cache.items():
                if ins is None or v in visited[p] or visits[v] >= stock[v] or not allowed(v):
                    continue
                if best is None or ins[0] < best[0]:
                    best = (ins[0], p, v)
            return None if best is None else (best[1], best[2])

        phases = [
            lambda v: brand[v] not in self.collected_brands_all_match,   # brands new to the match
            lambda v: brand[v] not in today,                             # brands new today
            lambda v: True,                                              # servings
        ]
        for allowed in phases:
            while True:
                pick = cheapest(allowed)
                if pick is None:
                    break
                insert(*pick)

        plans: list[list[int]] = [[] for _ in agents]
        end_pos, end_fuel = {}, {}
        for p in patrols:
            actions: list[int] = []
            node = start[p]
            for v in route[p]:
                actions += self._directions(legs[node][2], node, v)
                node = v
            used = self._check(grid, board, traffics, start[p], budget_f[p], actions, S)
            if used is None:
                return None
            if used < S:
                actions.append(-(S - used))
            plans[p] = actions
            end_pos[p], end_fuel[p] = node, budget_f[p] - tot_f[p]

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
