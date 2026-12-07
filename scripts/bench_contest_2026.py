#!/usr/bin/env python3
"""Official Procon 2026 6-profile multi-team contest stress & Arena benchmark.

Generates deterministic, rule-valid maps matching the exact 6 official BTC profiles:
  - V1_easy:  32x32,  6d, 30s, steps [64..256],  32 spots, 20 brands, cap=5, 7 agents, N4  (4 teams)
  - V1_med:   20x20,  7d, 45s, steps [40..160],  20 spots, 16 brands, cap=4, 4 agents, N4  (4 teams)
  - V1_hard:  26x26,  8d, 45s, steps [52..208],  26 spots, 24 brands, cap=5, 5 agents, N8  (8 teams)
  - V1_vhard: 32x32, 10d, 45s, steps [64..256],  32 spots, 32 brands, cap=5, 5 agents, N8  (8 teams)
  - V3_med:   24x24,  7d, 60s, steps [48..192],  24 spots, 18 brands, cap=5, 5 agents, N10 (10 teams)
  - V3_hard:  32x32,  8d, 60s, steps [64..256],  32 spots, 26 brands, cap=7, 7 agents, N10 (10 teams)

Competes Seat 0 (candidate solver) against frozen v5.0/v5.1 rivals (`HEX_ENGINE_RIVAL_LIB`)
under exact shared traffic (`run_match(..., pass_others=True, live_board=True)`).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core.hex_grid import HexGrid
from src.core.models import BoardConfig, TeamConfig
from src.lab.bounds import bounds as tight_bounds
from src.lab.generator import PLAIN, ROAD, MOUNTAIN, POND, _place_agents, _terrain
from src.lab.multi import run_match
from src.solvers import make_solver

PROFILES = [
    # (tag, w, h, days, sec, spots, brands, cap, agents, n_teams, sel_sec, road_f, mtn_f, pond_f)
    ("V1_easy",  32, 32,  6, 30.0, 32, 20, 5, 7,  4,  30.0, 0.34, 0.20, 0.25),
    ("V1_med",   20, 20,  7, 45.0, 20, 16, 4, 4,  4,  45.0, 0.28, 0.17, 0.18),
    ("V1_hard",  26, 26,  8, 45.0, 26, 24, 5, 5,  8,  45.0, 0.31, 0.18, 0.22),
    ("V1_vhard", 32, 32, 10, 45.0, 32, 32, 5, 5,  8,  45.0, 0.34, 0.20, 0.25),
    ("V3_med",   24, 24,  7, 60.0, 24, 18, 5, 5, 10,  90.0, 0.30, 0.18, 0.20),
    ("V3_hard",  32, 32,  8, 60.0, 32, 26, 7, 7, 10, 120.0, 0.34, 0.20, 0.25),
]


def make_contest_board(prof: tuple, rep: int, seed_base: int = 20260) -> tuple[str, BoardConfig, TeamConfig, int]:
    tag, w, h, days, sec, n_spots, n_brands, cap, n_agents, n_teams, sel_sec, rf, mf, pf = prof
    seed = seed_base + PROFILES.index(prof) * 100 + rep
    rng = random.Random(seed)
    fracs = {ROAD: rf, MOUNTAIN: mf, POND: pf}

    for _ in range(500):
        cells = _terrain(rng, w, h, fracs)
        grid = HexGrid(w, h, cells)
        plains = [r * w + c for r in range(h) for c in range(w) if cells[r][c] == PLAIN]
        road_adj = [p for p in plains if any(cells[v // w][v % w] == ROAD for _, v in grid.get_all_neighbors(p, True))]
        if len(road_adj) < n_spots or len(plains) < n_spots + n_agents:
            continue
        spot_cells = rng.sample(road_adj, n_spots)
        spot_set = set(spot_cells)
        ag_pool = [p for p in plains if p not in spot_set]
        agents = _place_agents(rng, grid, ag_pool, n_agents)
        if agents is not None:
            break
    else:
        raise RuntimeError(f"Failed to generate {tag}_{rep}")

    lo_s, hi_s = w + h, 4 * (w + h)
    # Mix short, medium, and long days (always include at least one near-max long day & one short tight day!)
    day_steps = [rng.randint(lo_s, hi_s) for _ in range(days)]
    day_steps[0] = rng.randint(lo_s, lo_s + (hi_s - lo_s) // 3)
    if days >= 3:
        day_steps[days // 2] = rng.randint(int(0.85 * hi_s), hi_s)  # Stress-test 256-step peak!
    avg_s = sum(day_steps) / len(day_steps)
    # Recommended fuel_limits calibrated to official maps (~1.05..1.45 * avg_steps)
    fuel_lim = int(round(avg_s * (1.10 if rep % 2 == 0 else 1.40)))
    busy_th = rng.randint(2, 4)
    jam_th = busy_th + rng.randint(2, 4)

    brand_ids = list(range(1, n_brands + 1)) + [rng.randint(1, n_brands) for _ in range(n_spots - n_brands)]
    rng.shuffle(brand_ids)
    spots_data = [{"pos": p, "brand": b, "stocks": cap} for p, b in zip(spot_cells, brand_ids)]

    data = {
        "game_id": f"{tag}_{rep:02d}",
        "map": {"width": w, "height": h, "cells": cells},
        "daySteps": day_steps,
        "daySeconds": [sec] * days,
        "fuelLimits": fuel_lim,
        "busyThreshold": busy_th,
        "jammedThreshold": jam_th,
        "spots": spots_data,
        "players": n_teams,
        "is_practice": False,
        "agentSelectionTimeLimit": sel_sec,
        "teams": [{"team_id": 0, "agents": agents}],
    }
    board = BoardConfig.from_dict(data)
    team = TeamConfig.from_dict(data["teams"][0])
    return f"{tag}_{rep:02d}", board, team, n_teams


def _play_one(task: tuple) -> dict[str, Any]:
    name, board, team, n_teams, ours_params, rival_lib = task
    t0 = time.time()
    ours = make_solver("cpp_planner", **ours_params)
    # 2 frozen rival C++ teams + 1 greedy/planner rival (rest idle up to n_teams, same as arena_bench N4/N8)
    r1_p: dict[str, Any] = {"seed": 11, "traffic_mode": "auto", "threads": ours_params.get("threads", 8)}
    r2_p: dict[str, Any] = {"seed": 12, "traffic_mode": "auto", "threads": ours_params.get("threads", 8)}
    if rival_lib and Path(rival_lib).exists():
        r1_p["lib_path"] = rival_lib
        r2_p["lib_path"] = rival_lib
    rivals = [
        make_solver("cpp_planner", **r1_p),
        make_solver("cpp_planner", **r2_p),
        make_solver("greedy", refuel_policy="need", path_metric="steps_fuel"),
    ]
    solvers = [ours] + rivals
    results = run_match(board, team, solvers, n_teams=n_teams, pass_others=True, live_board=True)
    bnds = tight_bounds(board, team)

    teams_out = []
    for s, r in zip(solvers, results):
        teams_out.append({
            "solver": s.name,
            "valid": r.valid,
            "error": r.error_message or "",
            "distinct": r.score.distinct_types,
            "cumulative": r.score.cumulative_daily_types,
            "servings": r.score.total_servings,
            "runtime_total": round(sum(d.day_duration_sec for d in r.day_results), 3),
            "runtime_max_day": round(max((d.day_duration_sec for d in r.day_results), default=0.0), 3),
            "fallback_days": getattr(s, "fallback_days", 0),
            "capped_days": getattr(s, "capped_days", 0),
        })

    def sk(t: dict[str, Any]):
        return (1 if t["valid"] else 0, t["distinct"], t["cumulative"], t["servings"])

    ours_k = sk(teams_out[0])
    rank = 1 + sum(1 for t in teams_out[1:] if sk(t) > ours_k)
    best_r = max(teams_out[1:], key=sk)
    return {
        "instance": name,
        "n_teams": n_teams,
        "day_sec": board.day_seconds[0],
        "max_steps": max(board.day_steps),
        "fuel": board.fuel_limits,
        "agents": len(team.agents),
        "ours_rank": rank,
        "teams": teams_out,
        "dc2_vs_best_rival": teams_out[0]["cumulative"] - best_r["cumulative"],
        "dc3_vs_best_rival": teams_out[0]["servings"] - best_r["servings"],
        "cum_bound": bnds["cumulative_bound"],
        "serv_bound": bnds["servings_bound"],
        "wall": round(time.time() - t0, 1),
    }


def _parse_params(items: list[str] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in items or []:
        k, _, v = item.partition("=")
        try:
            out[k] = json.loads(v)
        except json.JSONDecodeError:
            out[k] = v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2, help="Maps per official profile (default 2 -> 12 maps)")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--param", action="append")
    ap.add_argument("--label", default="cand")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    params = _parse_params(args.param)
    params.setdefault("threads", 8)
    params.setdefault("seed", 0)
    rival_lib = os.environ.get("HEX_ENGINE_RIVAL_LIB", "")

    tasks = []
    for prof in PROFILES:
        for rep in range(1, args.reps + 1):
            name, board, team, n_teams = make_contest_board(prof, rep)
            tasks.append((name, board, team, n_teams, params, rival_lib))

    print(f"Contest 2026 6-Profile Arena ({len(tasks)} matches), seat0={args.label} ({params}), rival_lib={rival_lib or 'same'}")
    rows = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for i, row in enumerate(ex.map(_play_one, tasks), 1):
            rows.append(row)
            o = row["teams"][0]
            print(
                f"  {i:2d}/{len(tasks)} {row['instance']:11s} N{row['n_teams']:<2d} {int(row['day_sec'])}s "
                f"Smax={row['max_steps']:3d} F={row['fuel']:3d} A={row['agents']} | "
                f"#{row['ours_rank']} valid={int(o['valid'])} ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
                f"(bndC2={row['cum_bound']}, vsBest={row['dc2_vs_best_rival']:+d}C2/{row['dc3_vs_best_rival']:+d}C3) "
                f"fb={o['fallback_days']} cap={o['capped_days']} maxD={o['runtime_max_day']:.2f}s wall={row['wall']}s",
                flush=True,
            )

    n = len(rows)
    r1 = sum(1 for r in rows if r["ours_rank"] == 1)
    val = sum(1 for r in rows if r["teams"][0]["valid"])
    fb = sum(r["teams"][0]["fallback_days"] for r in rows)
    cap = sum(r["teams"][0]["capped_days"] for r in rows)
    c2 = sum(r["teams"][0]["cumulative"] for r in rows)
    c2b = sum(r["cum_bound"] for r in rows)
    c3 = sum(r["teams"][0]["servings"] for r in rows)
    maxd = max(r["teams"][0]["runtime_max_day"] for r in rows)
    print(f"\n=== SUMMARY {args.label}: valid={val}/{n} #1={r1}/{n} C2={c2}/{c2b} (miss={c2b-c2}) C3={c3} fb={fb} cap={cap} maxDay={maxd:.2f}s elapsed={time.time()-t0:.1f}s ===")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"label": args.label, "params": params, "rows": rows}, indent=1))
        print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
