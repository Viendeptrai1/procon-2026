#!/usr/bin/env python3
"""E004 bound looseness: one patrol, one day, fuel ignored, parked on a spot.

The bound says at most k_bound spots; a cheapest-insertion heuristic (started from every spot) finds a
real route with k_heur spots. The true optimum of this relaxed problem lies in [k_heur, k_bound], so
k_heur / k_bound is a floor on the bound's tightness at the per-patrol level.
"""
import sys
from itertools import accumulate
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.core.hex_grid import HexGrid
from src.lab.bounds import STEPS, _dijkstra, mst_edges, max_visits
from src.lab.instances import load_set


def best_route(spots, d, budget):
    """Cheapest insertion from every start spot; returns the most spots on one route of cost <= budget."""
    best = 1
    for s0 in spots:
        route, cost = [s0], 0
        left = set(spots) - {s0}
        while left:
            pick = None
            for v in left:
                for i in range(1, len(route) + 1):         # insert v between route[i-1] and route[i] (or at end)
                    a = route[i - 1]
                    add = d[a][v] + (d[v][route[i]] - d[a][route[i]] if i < len(route) else 0)
                    if cost + add <= budget and (pick is None or add < pick[0]):
                        pick = (add, v, i)
            if pick is None:
                break
            cost += pick[0]
            route.insert(pick[2], pick[1])
            left.discard(pick[1])
        best = max(best, len(route))
    return best


if __name__ == "__main__":
    rows = []
    for name, b, t in load_set("dev")[0]:
        if not name.startswith(("DEV_A", "DEV_B")):
            continue
        g = HexGrid(b.width, b.height, b.cells)
        spots = [s.pos for s in b.spots]
        d = {s: _dijkstra(g, b.cells, s, STEPS) for s in spots}
        pre = list(accumulate(mst_edges(spots, d)))
        for S in sorted(set(b.day_steps))[::3]:          # a spread of day lengths per map
            rows.append((name[4], S, max_visits(pre, S), best_route(spots, d, S)))
    for tier in "AB":
        r = [x for x in rows if x[0] == tier]
        kb, kh = np.array([x[2] for x in r]), np.array([x[3] for x in r])
        print(f"tier {tier}: {len(r)} (map, day) pairs | spots per patrol-day: bound {kb.mean():.1f}, "
              f"heuristic route {kh.mean():.1f} | heuristic / bound = {np.mean(kh / kb):.3f} (min {np.min(kh / kb):.2f})")
