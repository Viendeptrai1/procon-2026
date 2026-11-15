#!/usr/bin/env python3
"""E021 step 1: instance features and coverage of dev against the official boards (practice + mock).

    python experiments/E021_coverage/coverage.py

Reads data/questions (practice), data/mock (Mock Contest #14) and data/instances/dev. dev_tr has the same
48 maps as the DEV_A and DEV_B maps of dev, so it adds no maps here. Needs no solver and no server.
Writes results/features.json and results/coverage.json, and figures/*.png when matplotlib is present.
"""

from __future__ import annotations
import hashlib
import heapq
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np

from src.core.hex_grid import HexGrid

HERE = Path(__file__).resolve().parent
PLAIN, ROAD, MOUNTAIN, POND = 0, 1, 2, 3
STEP = {PLAIN: 2, ROAD: 1, MOUNTAIN: 3}    # steps to leave a cell, every road smooth
FUEL = {PLAIN: 1, ROAD: 2, MOUNTAIN: 2}    # fuel charged by the cell a move starts from
SOURCES = {"practice": ROOT / "data" / "questions", "mock": ROOT / "data" / "mock",
           "dev": ROOT / "data" / "instances" / "dev"}

# Features used for the instance space. Every one is computable from the question file alone.
FEATURES = [
    ("days", "số ngày"),
    ("agents", "số xe mỗi đội"),
    ("brands", "số loại udon"),
    ("spots", "số điểm bán"),
    ("spots_per_brand", "điểm bán mỗi loại"),
    ("cells", "số ô của bản đồ"),
    ("plain", "tỉ lệ đồng bằng"),
    ("road", "tỉ lệ đường"),
    ("mountain", "tỉ lệ núi"),
    ("pond", "tỉ lệ ao"),
    ("day_seconds", "giây mỗi ngày"),
    ("steps_mean", "bước mỗi ngày (trung bình)"),
    ("steps_cv", "độ biến thiên bước mỗi ngày"),
    ("fuel", "giới hạn nhiên liệu"),
    ("busy", "ngưỡng đông"),
    ("jam", "ngưỡng ùn tắc"),
    ("spacing", "khoảng cách tới điểm bán gần nhất (bước, chuẩn hoá theo cạnh bản đồ)"),
    ("start_reach", "khoảng cách từ xuất phát tới điểm bán (bước, chuẩn hoá theo khoảng cách điểm bán)"),
    ("fuel_hops", "nhiên liệu đủ cho bao nhiêu chặng giữa các điểm bán"),
    ("day_hops", "bước mỗi ngày đủ cho bao nhiêu chặng giữa các điểm bán"),
    ("unreachable", "số điểm bán không tới được từ xuất phát"),
    ("adj_same", "tỉ lệ cặp ô kề nhau cùng địa hình (độ vón cục)"),
    ("road_lcc", "tỉ lệ đường nằm trong mảng đường lớn nhất"),
    ("road_parts", "số mảng đường rời nhau"),
    ("spot_road", "tỉ lệ điểm bán nằm trên đường"),
    ("start_road", "tỉ lệ ô xuất phát nằm trên đường"),
]


def dijkstra(grid: HexGrid, flat: list[int], root: int, cost: dict[int, int]) -> dict[int, int]:
    dist = {root: 0}
    heap = [(0, root)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            nd = d + cost[flat[u]]
            if v not in dist or nd < dist[v]:
                dist[v] = nd
                heapq.heappush(heap, (nd, v))
    return dist


def structure(grid: HexGrid, flat: list[int], spots: list[int], starts: list[list[int]]) -> dict[str, float]:
    """Spatial structure of the terrain: clumping, road connectivity, where spots and starts sit."""
    n = len(flat)
    same = pairs = 0
    for u in range(n):
        for _, v in grid.get_all_neighbors(u):
            if v > u:
                pairs += 1
                same += flat[u] == flat[v]
    seen, sizes = set(), []
    for u in range(n):
        if flat[u] != ROAD or u in seen:
            continue
        stack, size = [u], 0
        seen.add(u)
        while stack:
            x = stack.pop()
            size += 1
            for _, v in grid.get_all_neighbors(x):
                if flat[v] == ROAD and v not in seen:
                    seen.add(v)
                    stack.append(v)
        sizes.append(size)
    roads = sum(sizes)
    all_starts = [a for s in starts for a in s]
    return {
        "adj_same": same / pairs, "road_lcc": max(sizes) / roads if roads else 0.0, "road_parts": float(len(sizes)),
        "spot_road": sum(flat[s] == ROAD for s in spots) / len(spots),
        "start_road": sum(flat[a] == ROAD for a in all_starts) / len(all_starts) if all_starts else 0.0,
    }


def features(data: dict) -> dict[str, float]:
    m = data["map"]
    w, h = m["width"], m["height"]
    grid = HexGrid(w, h, m["cells"])
    flat = [t for row in m["cells"] for t in row]
    n = len(flat)
    spots = sorted(int(s["pos"]) for s in data["spots"])
    brands = {s["brand"] for s in data["spots"]}
    teams = data.get("teams", [])
    starts = [[int(a) for a in t["agents"]] for t in teams]
    steps = data["daySteps"]
    f: dict[str, float] = {
        "days": len(steps), "agents": float(np.mean([len(s) for s in starts])) if starts else 0.0,
        "brands": len(brands), "spots": len(spots), "spots_per_brand": len(spots) / len(brands),
        "cells": n, "day_seconds": float(np.mean(data["daySeconds"])),
        "steps_mean": float(np.mean(steps)), "steps_cv": float(np.std(steps) / np.mean(steps)),
        "fuel": data["fuelLimits"], "busy": data["busyThreshold"], "jam": data["jammedThreshold"],
    }
    for name, k in (("plain", PLAIN), ("road", ROAD), ("mountain", MOUNTAIN), ("pond", POND)):
        f[name] = flat.count(k) / n
    # spot -> nearest other spot, in steps and in fuel
    near_step, near_fuel = [], []
    for s in spots:
        ds = dijkstra(grid, flat, s, STEP)
        df = dijkstra(grid, flat, s, FUEL)
        others = [(ds[o], df[o]) for o in spots if o != s and o in ds]
        if others:
            near_step.append(min(a for a, _ in others))
            near_fuel.append(min(b for _, b in others))
    spacing_steps = float(np.mean(near_step))
    spacing_fuel = float(np.mean(near_fuel))
    f["spacing"] = spacing_steps / np.sqrt(n)
    # start -> every spot: shortest steps from the nearest agent start of each team, averaged over teams
    per_team, unreachable = [], []
    for starts_t in starts:
        best: dict[int, int] = {}
        for a in set(starts_t):
            for k, v in dijkstra(grid, flat, a, STEP).items():
                if k in spots and (k not in best or v < best[k]):
                    best[k] = v
        per_team.append(np.mean(list(best.values())) if best else 0.0)
        unreachable.append(len(spots) - len(best))
    f["start_reach"] = float(np.mean(per_team)) / spacing_steps if per_team else 0.0
    f["unreachable"] = float(np.mean(unreachable)) if unreachable else 0.0
    f["fuel_hops"] = data["fuelLimits"] / spacing_fuel
    f["day_hops"] = float(np.mean(steps)) / spacing_steps
    f.update(structure(grid, flat, spots, starts))
    return f


def load_all() -> list[dict]:
    out, seen = [], {}
    for source, folder in SOURCES.items():
        for path in sorted(folder.glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            data = payload["data"]
            name = payload.get("name") or path.stem
            key = hashlib.sha256(json.dumps(data["map"], sort_keys=True).encode() + json.dumps(data["spots"], sort_keys=True).encode()).hexdigest()
            if key in seen:
                seen[key]["also_in"].append(f"{source}:{name}")
                continue
            if source == "dev":
                tag = name.split("_")[1][0] if "_" in name else name[0]
                family = {"A": "dev_A", "B": "dev_B", "S": "dev_S"}.get(tag, "dev_other")
            else:
                family = source
            rec = {"name": name, "source": source, "family": family, "also_in": [], "features": features(data)}
            seen[key] = rec
            out.append(rec)
    return out


def main() -> None:
    recs = load_all()
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    (res / "features.json").write_text(json.dumps({"features": FEATURES, "instances": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    fams = {}
    for r in recs:
        fams.setdefault(r["family"], []).append(r)
    print({k: len(v) for k, v in fams.items()})


if __name__ == "__main__":
    main()
