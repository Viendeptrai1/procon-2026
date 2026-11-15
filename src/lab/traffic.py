"""Fixed outside road load ("traffic noise") for benchmark instances (E020).

A real match divides road load by the number of teams in the match, so our own agents hardly jam a road
and the road status comes from everybody else. The offline simulator alone only knows our own agents
divided by one team. This module draws, once per map, a fixed table `ext[day][road cell]` that the
simulator adds to our own load divided by `teams` (src/core/simulator.py, step 6). The table is stored
in the question file, so every solver meets the same roads; no solver is used to make it.

Shape of the noise on day d and road cell c (PARAMS holds every constant):

    shape[d][c] = daySteps[d] / mean(daySteps) * w[d][c] * osc[d][c]
    w[d][c]     = (1 - r) * S[c] + r * ((1 - h) * U[c] + h * H[d][c])
    ext[d][c]   = level * shape[d][c]

  S  structure: how many shortest paths (start cell -> every spot, every spot -> its nearest spots) cross c
  U  uniform noise: one lognormal value per road cell, fixed for the match
  H  hotspots: 0-3 clusters of road cells around random centres, each moving after a few days
  osc  day-to-day lognormal wobble
  r  share of the random part, drawn per map

S, U and H are each scaled to mean 1 over the road cells before mixing, so r really is the random
share. The three levels of a map share one shape and differ only in `level`, found by bisection so that
the busy rate reaches the scenario's target (see `busy_rate`).
"""

from __future__ import annotations
import heapq
import random
from typing import Any, Optional

from ..core.hex_grid import HexGrid

TRAFFIC_VERSION = 1
PLAIN, ROAD, MOUNTAIN, POND = 0, 1, 2, 3
STEP_COST = {PLAIN: 2, ROAD: 1, MOUNTAIN: 3}   # steps to leave a cell, every road smooth
PARAMS = {
    "teams": 46,                 # divisor of our own road stays (Mock Contest #14 had 46 teams)
    "nearest_spots": 3,          # spot -> this many nearest spots count as structural routes
    "r_range": (0.3, 0.7),       # share of the random part, uniform per map
    "hotspot_counts": (0, 1, 2, 3),
    "hotspot_share": 0.5,        # h: share of hotspots inside the random part (0 if the map has none)
    "hotspot_radius": (2, 3),    # hex radius, drawn per placement
    "hotspot_life": (2, 4),      # days a hotspot stays before it moves
    "sigma_uniform": 0.75,       # lognormal sigma of U
    "sigma_day": 0.35,           # lognormal sigma of osc
    "decimals": 3,               # stored precision of ext
}
# scenario -> target busy rate on the upper half of the road cells; None = no outside load at all.
SCENARIOS: dict[str, Optional[float]] = {"quiet": None, "light": 0.10, "mid": 0.30, "heavy": 0.60}
TOLERANCE = 0.02


def _road_cells(data: dict[str, Any]) -> list[int]:
    w = data["map"]["width"]
    return [r * w + c for r, row in enumerate(data["map"]["cells"]) for c, t in enumerate(row) if t == ROAD]


def _dijkstra(grid: HexGrid, flat: list[int], root: int) -> tuple[dict[int, int], dict[int, int]]:
    """Steps from root with every road smooth (cost charged by the cell a move starts from).
    Ties keep the first path found: lower distance, then lower cell index, neighbours in direction order."""
    dist, prev = {root: 0}, {}
    heap = [(0, root)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            nd = d + STEP_COST[flat[u]]
            if v not in dist or nd < dist[v]:
                dist[v], prev[v] = nd, u
                heapq.heappush(heap, (nd, v))
    return dist, prev


def _mean_one(values: dict[int, float], cells: list[int]) -> dict[int, float]:
    total = sum(values.get(c, 0.0) for c in cells)
    if total <= 0:
        return {c: 1.0 for c in cells}
    k = len(cells) / total
    return {c: values.get(c, 0.0) * k for c in cells}


def structure_field(data: dict[str, Any]) -> dict[int, float]:
    """S: per road cell, the number of structural shortest paths that cross it, scaled to mean 1."""
    m = data["map"]
    grid = HexGrid(m["width"], m["height"], m["cells"])
    flat = [t for row in m["cells"] for t in row]
    roads = _road_cells(data)
    spots = sorted(int(s["pos"]) for s in data["spots"])
    starts = sorted({int(a) for team in data.get("teams", []) for a in team.get("agents", [])})
    count = {c: 0.0 for c in roads}

    def walk(prev: dict[int, int], root: int, target: int) -> None:
        u = target
        while u != root:
            if flat[u] == ROAD:
                count[u] += 1
            u = prev[u]
        if flat[root] == ROAD:
            count[root] += 1

    for root in starts:
        dist, prev = _dijkstra(grid, flat, root)
        for s in spots:
            if s in dist:
                walk(prev, root, s)
    for root in spots:
        dist, prev = _dijkstra(grid, flat, root)
        near = sorted((dist[s], s) for s in spots if s != root and s in dist)[:PARAMS["nearest_spots"]]
        for _, s in near:
            walk(prev, root, s)
    return _mean_one(count, roads)


def shape_field(data: dict[str, Any], base_map: str) -> tuple[list[dict[int, float]], list[dict[int, float]], dict[str, Any]]:
    """(shape, w, info): the level-free noise of every day, its mixing weights, and what was drawn.
    Deterministic in (map data, base_map, TRAFFIC_VERSION); no scenario name enters the seed."""
    m = data["map"]
    grid = HexGrid(m["width"], m["height"], m["cells"])
    roads = _road_cells(data)
    days = len(data["daySteps"])
    rng = random.Random(f"{base_map}:trf:v{TRAFFIC_VERSION}")

    r = rng.uniform(*PARAMS["r_range"])
    k = rng.choice(PARAMS["hotspot_counts"])
    # Each hotspot is a chain of placements (centre, radius) that together cover every day.
    covers = [{c: 0.0 for c in roads} for _ in range(days)]
    placements = []
    for _ in range(k):
        d = 0
        while d < days:
            centre = rng.choice(roads)
            radius = rng.choice(PARAMS["hotspot_radius"])
            life = rng.randint(*PARAMS["hotspot_life"])
            last = min(days, d + life)
            hit = [c for c in roads if grid.hex_distance(centre, c) <= radius]
            for day in range(d, last):
                for c in hit:
                    covers[day][c] += 1
            placements.append({"centre": centre, "radius": radius, "days": [d, last - 1]})
            d = last
    total = sum(sum(day.values()) for day in covers)
    scale = len(roads) * days / total if total > 0 else 0.0   # mean 1 over (day, road cell)
    h = PARAMS["hotspot_share"] if total > 0 else 0.0

    S = structure_field(data)
    U = _mean_one({c: rng.lognormvariate(0.0, PARAMS["sigma_uniform"]) for c in roads}, roads)
    mean_steps = sum(data["daySteps"]) / days
    w, shape = [], []
    for d in range(days):
        wd = {c: (1 - r) * S[c] + r * ((1 - h) * U[c] + h * covers[d][c] * scale) for c in roads}
        f = data["daySteps"][d] / mean_steps
        w.append(wd)
        shape.append({c: f * wd[c] * rng.lognormvariate(0.0, PARAMS["sigma_day"]) for c in roads})
    return shape, w, {"r": round(r, 4), "hotspots": k, "placements": placements}


def upper_half(w: list[dict[int, float]]) -> list[int]:
    """R: the upper half of the road cells by mean weight over the days; ties go to the lower cell index."""
    cells = sorted(w[0])
    mean = {c: sum(day[c] for day in w) / len(w) for c in cells}
    ranked = sorted(cells, key=lambda c: (-mean[c], c))
    return sorted(ranked[:(len(cells) + 1) // 2])


def window(ext: list[dict[int, float]], t: int, c: int) -> float:
    """Outside load at the start of 0-based day t: the days t-1 and t-2 that exist."""
    return sum(ext[d].get(c, 0.0) for d in (t - 1, t - 2) if 0 <= d < len(ext))


def busy_rate(ext: list[dict[int, float]], cells: list[int], threshold: float) -> float:
    """Share of (day t = 1..D-1, cell) pairs whose outside load alone reaches `threshold`.
    With the busy threshold this is the calibrated rate (jammed pairs included); with the jammed
    threshold it is the jammed rate. Our own agents never enter this number."""
    days = len(ext)
    if days < 2 or not cells:
        return 0.0
    hit = sum(1 for t in range(1, days) for c in cells if window(ext, t, c) >= threshold)
    return hit / ((days - 1) * len(cells))


def _scaled(shape: list[dict[int, float]], level: float) -> list[dict[int, float]]:
    nd = PARAMS["decimals"]
    return [{c: round(level * v, nd) for c, v in day.items()} for day in shape]


def calibrate(shape: list[dict[int, float]], cells: list[int], busy: float, target: float) -> float:
    """Smallest level (to bisection precision) whose stored table reaches the target busy rate."""
    hi = 1.0
    while busy_rate(_scaled(shape, hi), cells, busy) < target:
        hi *= 2
        if hi > 1e9:
            raise RuntimeError("cannot reach the target busy rate")
    lo = 0.0
    for _ in range(50):
        mid = (lo + hi) / 2
        if busy_rate(_scaled(shape, mid), cells, busy) >= target:
            hi = mid
        else:
            lo = mid
    return hi


def make_traffic(data: dict[str, Any], base_map: str, scenario: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(traffic block for the question's `data`, statistics for its metadata)."""
    target = SCENARIOS[scenario]
    block: dict[str, Any] = {"teams": PARAMS["teams"], "scenario": scenario, "base_map": base_map,
                             "generator_version": TRAFFIC_VERSION, "seed": f"{base_map}:trf:v{TRAFFIC_VERSION}",
                             "cells": [], "ext": []}
    if target is None:
        return block, {"scenario": scenario, "base_map": base_map, "target": None}
    shape, w, info = shape_field(data, base_map)
    roads = sorted(shape[0])
    R = upper_half(w)
    busy, jam = data["busyThreshold"], data["jammedThreshold"]
    level = calibrate(shape, R, busy, target)
    ext = _scaled(shape, level)
    block["cells"] = roads
    block["ext"] = [[day[c] for c in roads] for day in ext]
    stats = {
        "scenario": scenario, "base_map": base_map, "target": target, "level": round(level, 6),
        "busy_rate_upper": round(busy_rate(ext, R, busy), 4), "jam_rate_upper": round(busy_rate(ext, R, jam), 4),
        "busy_rate_all": round(busy_rate(ext, roads, busy), 4), "jam_rate_all": round(busy_rate(ext, roads, jam), 4),
        "r": info["r"], "hotspots": info["hotspots"],
    }
    return block, stats


def make_variant(base_payload: dict[str, Any], name: str, scenario: str) -> dict[str, Any]:
    """A question payload: the base map plus the traffic block of `scenario`. `players` is set to the
    team count, as the server reports it in a real match; the simulator never reads it."""
    base_name = base_payload["name"]
    block, stats = make_traffic(base_payload["data"], base_name, scenario)
    data = dict(base_payload["data"])
    data["game_id"] = f"{data['game_id']}#trf-{scenario}"
    data["players"] = block["teams"]
    data["traffic"] = block
    meta = dict(base_payload.get("metadata", {}))
    meta.update(stats)
    meta["traffic_version"] = TRAFFIC_VERSION
    return {"id": data["game_id"], "name": name, "data": data, "metadata": meta}
