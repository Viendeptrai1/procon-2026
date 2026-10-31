"""Upper bounds on servings and daily brand types that no valid plan can exceed (E004).

Distances between spots use the cheapest possible conditions: every road smooth, step duration and
fuel charged by the departure cell (plain 2/1, road 1/2, mountain 3/2 steps/fuel).

Per patrol and day, the first visits to k distinct spots form a path through those k spots, so its
k-1 legs are an acyclic edge set of the complete graph on spots. With symmetric weights
min(d(a,b), d(b,a)), Gale's greedy-matroid property says the i-th cheapest leg is at least the i-th
cheapest edge of the spots' minimum spanning tree. Hence the legs cost at least the sum of the k-1
cheapest MST edges, which must fit in the day's steps (and, without a refuel agent, in the fuel).
"""

from __future__ import annotations
import heapq
from bisect import bisect_right
from itertools import accumulate
from typing import Any

from ..core.hex_grid import HexGrid
from ..core.models import BoardConfig, TeamConfig

STEPS = {0: 2, 1: 1, 2: 3}
FUEL = {0: 1, 1: 2, 2: 2}


def _dijkstra(grid: HexGrid, cells: list[list[int]], src: int, cost: dict[int, int]) -> dict[int, int]:
    w = grid.width
    dist = {src: 0}
    pq = [(0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        c = cost[cells[u // w][u % w]]
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            if d + c < dist.get(v, 1 << 30):
                dist[v] = d + c
                heapq.heappush(pq, (d + c, v))
    return dist


def mst_edges(nodes: list[int], dist: dict[int, dict[int, int]]) -> list[int]:
    """Sorted MST edge weights of the complete graph on nodes, weight min(d(a,b), d(b,a)) (Prim)."""
    if len(nodes) < 2:
        return []
    w = lambda a, b: min(dist[a][b], dist[b][a])
    best = {v: w(nodes[0], v) for v in nodes[1:]}
    edges = []
    while best:
        v = min(best, key=best.get)
        edges.append(best.pop(v))
        for u in best:
            best[u] = min(best[u], w(v, u))
    return sorted(edges)


def max_visits(prefix: list[int], budget: float, first_cost: int = 0) -> int:
    """Largest k with first_cost + (sum of the k-1 cheapest edges) <= budget; 0 if even one is unaffordable."""
    if first_cost > budget:
        return 0
    return 1 + bisect_right(prefix, budget - first_cost)


def bounds(board: BoardConfig, team: TeamConfig) -> dict[str, Any]:
    grid = HexGrid(board.width, board.height, board.cells)
    spots = [s.pos for s in board.spots]
    n = len(team.agents)
    days = board.day_steps
    brands = len({s.brand for s in board.spots})
    step_d = {s: _dijkstra(grid, board.cells, s, STEPS) for s in spots}
    fuel_d = {s: _dijkstra(grid, board.cells, s, FUEL) for s in spots}
    step_pre = list(accumulate(mst_edges(spots, step_d)))
    fuel_edges = mst_edges(spots, fuel_d)

    # Day 1: travel from each start cell to its nearest spot (spot -> start distance reversed is not
    # valid, so run Dijkstra from the start cell itself).
    start_steps, start_fuel = [], []
    for a in team.agents:
        sd = _dijkstra(grid, board.cells, a, STEPS)
        fd = _dijkstra(grid, board.cells, a, FUEL)
        start_steps.append(min(sd.get(s, 1 << 30) for s in spots))
        start_fuel.append(min(fd.get(s, 1 << 30) for s in spots))

    # k[p][d]: most distinct spots patrol p can collect on day d (time only).
    k = [[max_visits(step_pre, S, start_steps[p] if d == 0 else 0) for d, S in enumerate(days)] for p in range(n)]

    def cap(patrols: int) -> int:
        return sum(min(s.max_stocks, patrols) for s in board.spots)

    # With >= 1 refuel agent: n-1 patrols, fuel ignored. Taking the best n-1 per day keeps the
    # per-day bound valid whichever agent is the refueler.
    per_day_r1 = [min(sum(sorted((k[p][d] for p in range(n)), reverse=True)[: n - 1]), cap(n - 1))
                  for d in range(len(days))]

    # Without refuel: per patrol, free first visit each day (day 1 costs start_fuel), then the j-th
    # extra visit on a day costs >= the j-th cheapest fuel-MST edge; spend fuelLimits on the cheapest.
    per_patrol_r0 = []
    per_day_r0 = [0] * len(days)
    for p in range(n):
        fuel_left = board.fuel_limits - start_fuel[p]
        base = [1 if k[p][d] >= 1 else 0 for d in range(len(days))]
        if fuel_left < 0:
            base[0] = 0
            fuel_left = board.fuel_limits
        extras = sorted((fuel_edges[j], d) for d in range(len(days)) for j in range(max(k[p][d] - 1, 0)))
        got = list(base)
        for c, d in extras:
            if c > fuel_left:
                break
            fuel_left -= c
            got[d] += 1
        per_patrol_r0.append(sum(got))
        for d in range(len(days)):
            per_day_r0[d] += got[d]
    per_day_r0 = [min(x, cap(n)) for x in per_day_r0]

    servings_r0, servings_r1 = sum(per_day_r0), sum(per_day_r1)
    per_day = [max(a, b) for a, b in zip(per_day_r0, per_day_r1)]
    return {
        "servings_bound": max(servings_r0, servings_r1),
        "servings_bound_no_refuel": servings_r0,
        "servings_bound_with_refuel": servings_r1,
        "cumulative_bound": sum(min(brands, x) for x in per_day),
        "visits_per_patrol_day": [round(sum(k[p][d] for p in range(n)) / n, 2) for d in range(len(days))],
    }
