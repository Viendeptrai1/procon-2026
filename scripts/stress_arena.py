#!/usr/bin/env python3
"""Stress arena (E062): official-profile maps pushed to one extreme at a time, to find where the champion is weak.

Each scenario changes one factor of the final_arena map (same profiles, same rival engines) so a drop against
`base` points at that factor. Maps use their own seed space (string seeds "e062:<tag>:<rep>"), so the
final_arena maps of E060/E061 are untouched. Map, steps, fuel, traffic thresholds and brands each have their
own RNG, so a parameter-only scenario (fuel, steps, jam, brands) plays on exactly the terrain, spots and starts
of `base` and changes nothing else (fuel stays a multiple of day-1 steps).

Besides rank against rivals, every match records the field-free gaps: ours / bounds() for C2 and C3
(src/lab/bounds.py: smooth roads, solo), so a scenario that is hard for everyone is told apart from one where
only we fall behind.

Examples:
  python3 scripts/stress_arena.py --profile V1_vhard --scenario base --reps 1 --teams 4 --field strong   # smoke
  python3 scripts/stress_arena.py --profile V1_easy --profile V1_med --scenario all --reps 3 --teams 4 \\
      --field strong --jobs 3 --label v521 --out experiments/E062_stress_maps/results
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(_HERE.parent))

from src.core.hex_grid import HexGrid
from src.core.models import BoardConfig, TeamConfig
from src.lab.bounds import bounds
from src.lab.generator import PLAIN, ROAD, MOUNTAIN, POND, _connected, _place_agents, _terrain
import final_arena as fa

SCENARIOS = {
    "base":         "official ranges (final_arena draws)",
    "fuel_low":     "fuel = U[1.0, 1.3] x day-1 steps (bottom of the official range)",
    "steps_short":  "every day U[w+h, 1.4(w+h)] steps: few moves, daily types tight",
    "steps_long":   "every day U[3(w+h), 4(w+h)] steps: long days, fuel binds",
    "steps_swing":  "days alternate short / long",
    "jam":          "busy = 1, jammed = 2: roads congest at the first visitor",
    "road_poor":    "road 18%, mountain 32% (ponds as the profile): slow, fuel-hungry moves",
    "blobs":        "same terrain counts, but ponds / mountains in blobs and roads as lines: chokepoints",
    "spots_cluster": "all spots near one centre: every team converges on the same roads",
    "spots_far":    "starts in one corner, spots in the far half: long first day",
    "start_close":  "starts packed together (spacing 2) instead of >= 9 apart",
    "brands_unique": "brands = spots, stock 2: C1/C2 need every spot, servings small",
    "brands_few":   "brands = max(4, spots / 4): C1/C2 easy, servings decide",
    # Escalation (P3): beyond the official ranges or several extremes at once, to find the breaking point.
    "fuel_vlow":    "fuel = U[0.6, 1.0] x day-1 steps (below the official range)",
    "steps_min":    "every day exactly w+h steps (the official minimum)",
    "jam_cluster":  "jam + spots_cluster: every team on the same jammed roads",
    "lean":         "fuel_low + steps_short + jam",
    "worst":        "fuel_low + steps_short + jam + blobs + brands_unique",
    "jam_short":    "jam + steps_short (fuel as base): E068 boundary block",
}
COMBOS = {
    "jam_cluster": {"jam", "spots_cluster"},
    "lean": {"fuel_low", "steps_short", "jam"},
    "worst": {"fuel_low", "steps_short", "jam", "blobs", "brands_unique"},
    "jam_short": {"jam", "steps_short"},
}
ESCALATION = {"fuel_vlow", "steps_min", "jam_cluster", "lean", "worst"}
EXTRA = {"jam_short"}   # not in 'all' nor 'escalate' 


def _terrain_blobs(rng: random.Random, w: int, h: int, fracs: dict[int, float]) -> list[list[int]]:
    """Exact floor counts like _terrain, but ponds and mountains grow as blobs and roads as random-walk lines."""
    n = w * h
    for _ in range(2000):
        flat = [-1] * n
        grid = HexGrid(w, h, [[PLAIN] * w for _ in range(h)])
        for t in (POND, MOUNTAIN):
            left = int(fracs[t] * n)
            while left > 0:
                free = [p for p in range(n) if flat[p] < 0]
                blob, size = [rng.choice(free)], min(left, rng.randint(6, 28))
                flat[blob[0]] = t
                while len(blob) < size:
                    front = [v for p in blob for _, v in grid.get_all_neighbors(p) if flat[v] < 0]
                    if not front:
                        break
                    v = rng.choice(front)
                    flat[v] = t
                    blob.append(v)
                left -= len(blob)
        left = int(fracs[ROAD] * n)
        while left > 0:
            free = [p for p in range(n) if flat[p] < 0]
            p, d = rng.choice(free), rng.randrange(6)
            for _ in range(rng.randint(8, 30)):
                if left == 0 or p is None:
                    break
                if flat[p] < 0:
                    flat[p] = ROAD
                    left -= 1
                if rng.random() < 0.2:
                    d = (d + rng.choice((-1, 1))) % 6
                p = grid.get_neighbor_pos(p, d)
        flat = [PLAIN if t < 0 else t for t in flat]
        cells = [flat[r * w:(r + 1) * w] for r in range(h)]
        if _connected(cells, w, h):
            return cells
    raise RuntimeError(f"no connected blob map {w}x{h}")


def _place_near(rng: random.Random, grid: HexGrid, pool: list[int], k: int, center: int, spacing: int):
    near = sorted(pool, key=lambda p: (grid.hex_distance(p, center), rng.random()))
    chosen: list[int] = []
    for p in near:
        if all(grid.hex_distance(p, q) >= spacing for q in chosen):
            chosen.append(p)
            if len(chosen) == k:
                return chosen
    return None


def make_stress_board(tag: str, scenario: str, rep: int, n_teams: int | None = None):
    w, h, days, sec, n_spots, n_brands, cap, n_agents, prof_teams, sel_sec, rf, mf, pf = fa.PROFILES[tag]
    n_teams = n_teams or prof_teams
    f = COMBOS.get(scenario, {scenario})
    rng = random.Random(f"e062:{tag}:{rep}:map:{scenario if f & MAP_SCENARIOS else 'base'}")
    def par_rng(what: str) -> random.Random:
        return random.Random(f"e062:{tag}:{rep}:{what}")
    fracs = {ROAD: rf, MOUNTAIN: mf, POND: pf}
    if "road_poor" in f:
        fracs = {ROAD: 0.18, MOUNTAIN: 0.32, POND: pf}
    for _ in range(500):
        cells = (_terrain_blobs if "blobs" in f else _terrain)(rng, w, h, fracs)
        grid = HexGrid(w, h, cells)
        plains = [r * w + c for r in range(h) for c in range(w) if cells[r][c] == PLAIN]
        road_adj = [p for p in plains
                    if any(cells[v // w][v % w] == ROAD for _, v in grid.get_all_neighbors(p, True))]
        if len(road_adj) < 2 * n_spots or len(plains) < n_spots + n_agents + 10:
            continue
        if "spots_far" in f:
            corner = rng.choice([0, w - 1, (h - 1) * w, h * w - 1])
            agents = _place_near(rng, grid, plains, n_agents, corner, 3)
            if agents is None:
                continue
            far = [p for p in road_adj if grid.hex_distance(p, corner) >= max(w, h) // 2 and p not in agents]
            if len(far) < n_spots:
                continue
            spot_cells = rng.sample(far, n_spots)
            break
        if "spots_cluster" in f:
            center = rng.choice(road_adj)
            near = sorted(road_adj, key=lambda p: (grid.hex_distance(p, center), rng.random()))
            spot_cells = rng.sample(near[: int(1.5 * n_spots)], n_spots)
        else:
            spot_cells = rng.sample(road_adj, n_spots)
        pool = [p for p in plains if p not in set(spot_cells)]
        if "start_close" in f:
            agents = _place_near(rng, grid, pool, n_agents, rng.choice(pool), 2)
        else:
            agents = _place_agents(rng, grid, pool, n_agents)
        if agents is not None:
            break
    else:
        raise RuntimeError(f"cannot generate {tag}/{scenario}/{rep}")

    lo, hi = w + h, 4 * (w + h)
    par = par_rng("steps")
    if "steps_min" in f:
        day_steps = [lo] * days
    elif "steps_short" in f:
        day_steps = [par.randint(lo, int(1.4 * lo)) for _ in range(days)]
    elif "steps_long" in f:
        day_steps = [par.randint(3 * lo, hi) for _ in range(days)]
    elif "steps_swing" in f:
        day_steps = [par.randint(lo, int(1.4 * lo)) if d % 2 == 0 else par.randint(3 * lo, hi) for d in range(days)]
        par.shuffle(day_steps)
    else:
        day_steps = [par.randint(lo, hi) for _ in range(days)]
    par = par_rng("fuel")
    fuel_mult = (par.uniform(0.6, 1.0) if "fuel_vlow" in f else
                 par.uniform(1.0, 1.3) if "fuel_low" in f else par.uniform(1.0, 3.0))
    fuel = max(2, int(round(day_steps[0] * fuel_mult)))
    par = par_rng("traffic")
    busy = par.randint(1, 5)
    jam = par.randint(max(2, busy), 10)
    if "jam" in f:
        busy, jam = 1, 2
    if "brands_unique" in f:
        n_brands, cap = n_spots, 2
    elif "brands_few" in f:
        n_brands = max(4, n_spots // 4)
    par = par_rng("brands")
    brands = list(range(1, n_brands + 1)) + [par.randint(1, n_brands) for _ in range(n_spots - n_brands)]
    par.shuffle(brands)
    name = f"ST_{tag}_{scenario}_{rep:02d}"
    data = {
        "game_id": name,
        "map": {"width": w, "height": h, "cells": cells},
        "daySteps": day_steps,
        "daySeconds": [sec] * days,
        "fuelLimits": fuel,
        "busyThreshold": busy,
        "jammedThreshold": jam,
        "spots": [{"pos": p, "brand": b, "stocks": cap} for p, b in zip(spot_cells, brands)],
        "players": n_teams,
        "is_practice": False,
        "agentSelectionTimeLimit": sel_sec,
        "teams": [{"team_id": 0, "agents": agents}],
    }
    return name, BoardConfig.from_dict(data), TeamConfig.from_dict(data["teams"][0]), n_teams


MAP_SCENARIOS = {"road_poor", "blobs", "spots_cluster", "spots_far", "start_close"}


def _run(task: tuple) -> dict[str, Any]:
    tag, scenario, rep, n_teams, solver, params, budget, field, *more = task
    oracle = bool(more[0]) if more else False
    if os.environ.get("MODAL_TASK_ID") is None:
        os.nice(10)
    name, board, team, n = make_stress_board(tag, scenario, rep, n_teams)
    row = fa._play_one((name, board, team, n, solver, params, budget, field, oracle))
    b = bounds(board, team)
    row.update({"profile": tag, "scenario": scenario, "rep": rep, "field": field, "oracle": oracle,
                "servings_bound": b["servings_bound"], "cumulative_bound": b["cumulative_bound"],
                "brands_total": len({s.brand for s in board.spots}), "days": len(board.day_steps),
                "day_seconds": board.day_seconds[0]})
    return row


if fa.modal is not None and fa.image is not None:
    # E067: one Modal container per match, on the final_arena image (champion + frozen v5.0 engines built for x86)
    # plus this script and final_arena.py. Run both arms of a comparison on Modal; never pair Modal with local rows.
    modal_app = fa.modal.App("hexudon-stress-arena")
    _st_image = (fa.image.add_local_file(str(_HERE), "/root/stress_arena.py")
                 .add_local_file(str(_HERE.parent / "final_arena.py"), "/root/final_arena.py"))

    @modal_app.function(image=_st_image, cpu=(8.0, 8.0), memory=4096, timeout=3600, retries=1)
    def run_remote(task: tuple) -> dict[str, Any]:
        return _run(task)
else:
    modal_app = None
    run_remote = None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", action="append", choices=sorted(fa.PROFILES), required=True)
    ap.add_argument("--scenario", action="append", required=True, help=f"'all' or any of {sorted(SCENARIOS)}")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--rep-start", type=int, default=1)
    ap.add_argument("--teams", type=int, default=0, help="Teams per match (default: the profile's)")
    ap.add_argument("--field", choices=["default", "weak", "strong"], default="strong")
    ap.add_argument("--rival-budget", choices=sorted(fa.RIVAL_BUDGET), default="moderate")
    ap.add_argument("-s", "--solver", default="cpp_planner")
    ap.add_argument("--param", action="append", metavar="KEY=VALUE")
    ap.add_argument("--champion", action="store_true", help="Seat 0 plays CHAMPION from run_lab.py (plus --param)")
    ap.add_argument("--oracle", action="store_true",
                    help="E065: seat 0 gets the rivals' actual road stays each day (perfect opponent knowledge)")
    ap.add_argument("--modal", action="store_true", help="Run every match in its own Modal container")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--label", default="cand")
    ap.add_argument("--out")
    args = ap.parse_args()

    scen = (sorted(set(SCENARIOS) - ESCALATION - EXTRA) if "all" in args.scenario else
            ["base"] + sorted(ESCALATION) if "escalate" in args.scenario else args.scenario)
    for s in scen:
        if s not in SCENARIOS:
            raise SystemExit(f"unknown scenario {s}")
    params = fa._parse_params(args.param)
    solver = args.solver
    if args.champion:
        from run_lab import CHAMPION
        solver, params = CHAMPION[0], {**CHAMPION[1], **params}
    if solver == "cpp_planner":
        params.setdefault("threads", max(1, 8 // max(1, args.jobs)))
        params.setdefault("seed", 0)
    if not args.modal:
        fa.ensure_local_rival_lib()
    tasks = [(tag, s, rep, args.teams or None, solver, params, args.rival_budget, args.field, args.oracle)
             for s in scen for tag in args.profile for rep in range(args.rep_start, args.rep_start + args.reps)]
    print(f"Stress arena: {len(tasks)} matches, seat0={args.label} {solver} {params}, field={args.field}, "
          f"teams={args.teams or 'profile'}, jobs={args.jobs}", flush=True)

    out = Path(args.out) if args.out else None
    rows: list[dict[str, Any]] = []
    t0 = time.time()

    def save() -> None:
        if not out:
            return
        out.mkdir(parents=True, exist_ok=True)
        git = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "src"],
                                    capture_output=True, text=True).stdout.strip())
        (out / f"{args.label}.json").write_text(json.dumps(
            {"label": args.label, "solver": solver, "params": params, "git": git + ("+dirty" if dirty else ""),
             "runner": "modal" if args.modal else "local",
             "field": args.field, "teams": args.teams, "rows": sorted(rows, key=lambda r: r["instance"])}, indent=1))

    def show(r: dict[str, Any]) -> None:
        o = r["teams"][0]
        b = max(r["teams"][1:], key=fa._key)
        print(f"  {r['instance']:32s} N{r['n_teams']} F={r['fuel']:3d} th={r['busy']}/{r['jam']} #{r['rank']} "
              f"by={r['decided_by']:3s} ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
              f"rival={b['distinct']}/{b['cumulative']}/{b['servings']} "
              f"bound=-/{r['cumulative_bound']}/{r['servings_bound']} valid={o['valid']} "
              f"maxD={o['max_day_sec']}s wall={r['wall']}s", flush=True)

    if args.modal:
        if modal_app is None:
            raise SystemExit("modal is not available")
        with modal_app.run():
            for r in run_remote.map(tasks, order_outputs=False):
                rows.append(r)
                show(r)
                save()
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            futs = [ex.submit(_run, t) for t in tasks]
            for f in as_completed(futs):
                r = f.result()
                rows.append(r)
                show(r)
                save()
    print(f"done {len(rows)} matches in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
