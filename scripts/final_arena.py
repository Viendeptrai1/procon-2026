#!/usr/bin/env python3
"""Final-like arena: every team in the match plays (no idle teams), on maps drawn from the official ranges.

Why: earlier multi-team benches (arena_bench N4/N8, bench_contest_2026) played our engine against copies of
itself, and filled N8/N10 with idle teams that only enlarge the traffic divisor, so roads were far clearer
than in a real 10-team final. Here all N teams move, with a mixed field (strong / medium / weak).

Map ranges follow the official Q&A of the KOSEN contest the problem comes from (2026, Q&A parts 1-3):
  - daySteps uniform in [W+H, 4(W+H)]                         (A20)
  - fuelLimits uniform in [1, 3] x daySteps[0], integer       (A14, A60, A62)
  - busyThreshold in 1..5, jammedThreshold in 2..10           (A13), jammed >= busy
  - spots: agents..max(W, H); brands per the profile          (A15)
Profiles are the organizers' (context/contest_2026_config.md).

Examples:
  MODAL_PROFILE=kotorikotorii0 python3 scripts/final_arena.py --profile V3_med --profile V3_hard --reps 20 \
      --modal --label v521 --out experiments/E060_final_arena/results
  python3 scripts/final_arena.py --profile V3_med --reps 1 --rival-budget fast   # local smoke test
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1] if (_HERE.parent.name == "scripts") else _HERE.parent
sys.path.insert(0, str(ROOT))

from src.core.hex_grid import HexGrid
from src.core.models import BoardConfig, TeamConfig
from src.lab.generator import PLAIN, ROAD, MOUNTAIN, POND, _place_agents, _terrain

FROZEN_RIVAL_COMMIT = "edd5b72"  # cpp_planner v5.0, the strong rival
_REMOTE_RIVAL_LIB = "/opt/hex_engine/libhex_engine_v50.so"

try:
    import modal
    from src.lab.modal_bench import _CPP_SRC, _PIP, _REMOTE_CPP_DIR
except Exception:
    modal = None

# (tag, w, h, days, sec, spots, brands, cap, agents, n_teams, sel_sec, road_f, mtn_f, pond_f)
PROFILES = {
    "V1_easy":  (32, 32,  6, 30.0, 32, 20, 5, 7,  4,  30.0, 0.34, 0.20, 0.25),
    "V1_med":   (20, 20,  7, 45.0, 20, 16, 4, 4,  4,  45.0, 0.28, 0.17, 0.18),
    "V1_hard":  (26, 26,  8, 45.0, 26, 24, 5, 5,  8,  45.0, 0.31, 0.18, 0.22),
    "V1_vhard": (32, 32, 10, 45.0, 32, 32, 5, 5,  8,  45.0, 0.34, 0.20, 0.25),
    "V3_med":   (24, 24,  7, 60.0, 24, 18, 5, 5, 10,  90.0, 0.30, 0.18, 0.20),
    "V3_hard":  (32, 32,  8, 60.0, 32, 26, 7, 7, 10, 120.0, 0.34, 0.20, 0.25),
}

E019 = ("planner", {
    "iterations": 200, "depot": True, "rescue": True, "guard": True, "depot_lam": True, "beam": 200,
    "starts": "0:0,0.5:0,0:1,0:0m", "rollout": 40, "admit": 1.25, "mobile_gate": 1.3, "complete": 8,
})
GREEDY = ("greedy", {"refuel_policy": "need", "path_metric": "steps_fuel"})


# Rival search budgets. "full" is the frozen engine's default; "moderate" keeps the same algorithm at about
# a third of the work, so a 10-team match fits on a laptop; "fast" is for smoke tests only.
RIVAL_BUDGET = {
    "full": {"cpp": {}, "planner": {}},
    "moderate": {"cpp": {"iterations": 1500, "beam_width": 200, "rollout_iters": 120, "rollout_beam": 60},
                 "planner": {"iterations": 100, "beam": 100, "rollout": 20}},
    "fast": {"cpp": {"iterations": 300, "beam_width": 60, "rollout_iters": 40, "rollout_beam": 30},
             "planner": {"iterations": 20, "beam": 30, "rollout": 5}},
}


def strong(seed: int) -> tuple[str, dict[str, Any]]:
    return ("cpp_planner", {"seed": seed, "traffic_mode": "auto", "threads": 4, "rival": True})


def rival_field(n_teams: int, field: str = "default") -> list[tuple[str, dict[str, Any]]]:
    """n_teams - 1 rivals, about 45% strong (frozen v5.0), 25% medium (E019), 30% weak (greedy_sf).
    field="weak" (E061 no-harm check): no v5.0 engine, about 25% E019 and the rest greedy_sf.
    field="strong" (E062 stress maps): every rival is a frozen v5.0 engine (distinct seeds)."""
    k = n_teams - 1
    if field == "strong":
        return [strong(11 + i) for i in range(k)]
    if field == "weak":
        n_med = max(1, round(k * 0.25))
        return [E019] * n_med + [GREEDY] * (k - n_med)
    n_strong = max(1, round(k * 0.45))
    n_med = max(1, round(k * 0.25)) if k >= 2 else 0
    n_weak = k - n_strong - n_med
    return [strong(11 + i) for i in range(n_strong)] + [E019] * n_med + [GREEDY] * n_weak


def make_board(tag: str, rep: int, seed_base: int = 60000,
               fuel_range: tuple[float, float] = (1.0, 3.0)) -> tuple[str, BoardConfig, TeamConfig, int]:
    w, h, days, sec, n_spots, n_brands, cap, n_agents, n_teams, sel_sec, rf, mf, pf = PROFILES[tag]
    rng = random.Random(seed_base + sorted(PROFILES).index(tag) * 1000 + rep)
    fracs = {ROAD: rf, MOUNTAIN: mf, POND: pf}
    for _ in range(500):
        cells = _terrain(rng, w, h, fracs)
        grid = HexGrid(w, h, cells)
        plains = [r * w + c for r in range(h) for c in range(w) if cells[r][c] == PLAIN]
        road_adj = [p for p in plains
                    if any(cells[v // w][v % w] == ROAD for _, v in grid.get_all_neighbors(p, True))]
        if len(road_adj) < n_spots or len(plains) < n_spots + n_agents:
            continue
        spot_cells = rng.sample(road_adj, n_spots)
        agents = _place_agents(rng, grid, [p for p in plains if p not in set(spot_cells)], n_agents)
        if agents is not None:
            break
    else:
        raise RuntimeError(f"cannot generate {tag}_{rep}")

    day_steps = [rng.randint(w + h, 4 * (w + h)) for _ in range(days)]
    fuel = max(2, int(round(day_steps[0] * rng.uniform(*fuel_range))))
    busy = rng.randint(1, 5)
    jam = rng.randint(max(2, busy), 10)
    brands = list(range(1, n_brands + 1)) + [rng.randint(1, n_brands) for _ in range(n_spots - n_brands)]
    rng.shuffle(brands)
    data = {
        "game_id": f"FA_{tag}_{rep:02d}",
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
    return f"FA_{tag}_{rep:02d}", BoardConfig.from_dict(data), TeamConfig.from_dict(data["teams"][0]), n_teams


def ensure_local_rival_lib() -> str:
    """Build the frozen v5.0 engine next to the champion library (gitignored) unless HEX_ENGINE_RIVAL_LIB is set."""
    env = os.environ.get("HEX_ENGINE_RIVAL_LIB")
    if env:
        return env
    ext = ".dylib" if sys.platform == "darwin" else ".so"
    cpp_dir = ROOT / "src" / "solvers" / "cpp_core"
    lib = cpp_dir / f"libhex_engine_v50{ext}"
    if not lib.exists():
        src = Path(tempfile.gettempdir()) / f"hex_engine_{FROZEN_RIVAL_COMMIT}.cpp"
        src.write_bytes(subprocess.check_output(
            ["git", "-C", str(ROOT), "show", f"{FROZEN_RIVAL_COMMIT}:src/solvers/cpp_core/hex_engine.cpp"]))
        print(f"building rival engine v5.0 ({FROZEN_RIVAL_COMMIT}) -> {lib}", flush=True)
        subprocess.run([os.environ.get("CXX", "clang++"), "-O3", "-march=native", "-std=c++17", "-pthread",
                        "-shared", "-fPIC", str(src), "-o", str(lib)], check=True)
    os.environ["HEX_ENGINE_RIVAL_LIB"] = str(lib)
    return str(lib)


def _key(t: dict[str, Any]) -> tuple:
    return (t["distinct"], t["cumulative"], t["servings"])


def _play_one(task: tuple) -> dict[str, Any]:
    name, board, team, n_teams, solver_key, ours_params, rival_budget, *rest = task
    field = rest[0] if rest else "default"
    oracle = bool(rest[1]) if len(rest) > 1 else False   # E065: seat 0 sees the rivals' actual road stays
    from src.lab.multi import run_match
    from src.solvers import make_solver

    t0 = time.time()
    rival_lib = os.environ.get("HEX_ENGINE_RIVAL_LIB", "")
    solvers, labels = [make_solver(solver_key, **ours_params)], ["ours"]
    for key, p in rival_field(n_teams, field):
        p = dict(p)
        if p.pop("rival", False) and rival_lib and Path(rival_lib).exists():
            p["lib_path"] = rival_lib
        if key == "cpp_planner":
            p.update(RIVAL_BUDGET[rival_budget]["cpp"])
        if key == "planner":
            p.update(RIVAL_BUDGET[rival_budget]["planner"])
        solvers.append(make_solver(key, **p))
        labels.append(f"{key}:{p.get('seed', '')}" if key == "cpp_planner" else key)
    results = run_match(board, team, solvers, n_teams=n_teams, pass_others=True, live_board=True,
                        oracle_seats=(0,) if oracle else ())

    teams = []
    for lab, s, r in zip(labels, solvers, results):
        teams.append({
            "solver": lab,
            "valid": r.valid,
            "distinct": r.score.distinct_types,
            "cumulative": r.score.cumulative_daily_types,
            "servings": r.score.total_servings,
            "daily_types": [len(d.brands_collected_today) for d in r.day_results],
            "daily_servings": [d.servings_collected_today for d in r.day_results],
            "max_day_sec": round(max((d.day_duration_sec for d in r.day_results), default=0.0), 2),
            "fallback_days": getattr(s, "fallback_days", 0),
            "capped_days": getattr(s, "capped_days", 0),
        })
    ours = teams[0]
    rank = 1 + sum(1 for t in teams[1:] if _key(t) > _key(ours))
    best = max(teams[1:], key=_key)
    # Which criterion separates us from the best rival (the runner-up if we lead, the leader otherwise)?
    decided = "tie"
    for crit, a, b in (("C1", ours["distinct"], best["distinct"]),
                       ("C2", ours["cumulative"], best["cumulative"]),
                       ("C3", ours["servings"], best["servings"])):
        if a != b:
            decided = crit
            break
    return {
        "instance": name, "n_teams": n_teams, "rank": rank, "decided_by": decided,
        "fuel": board.fuel_limits, "day_steps": list(board.day_steps),
        "busy": board.busy_threshold, "jam": board.jammed_threshold,
        "agents": len(team.agents), "brands": len({s.brand for s in board.spots}),
        "teams": teams, "wall": round(time.time() - t0, 1),
    }


if modal is not None:
    app = modal.App("hexudon-final-arena")
    _rival_src = Path(tempfile.gettempdir()) / f"hex_engine_{FROZEN_RIVAL_COMMIT}.cpp"
    if (ROOT / ".git").exists() and not _rival_src.exists():
        _rival_src.write_bytes(subprocess.check_output(
            ["git", "-C", str(ROOT), "show", f"{FROZEN_RIVAL_COMMIT}:src/solvers/cpp_core/hex_engine.cpp"]))
    image = (
        modal.Image.debian_slim(python_version="3.11")
        .apt_install("clang")
        .pip_install(*_PIP)
        .add_local_file(str(_CPP_SRC), f"{_REMOTE_CPP_DIR}/hex_engine.cpp", copy=True)
        .add_local_file(str(_rival_src), f"{_REMOTE_CPP_DIR}/hex_engine_v50.cpp", copy=True)
        .run_commands(
            f"clang++ -O3 -march=x86-64-v2 -std=c++17 -pthread -shared -fPIC "
            f"{_REMOTE_CPP_DIR}/hex_engine.cpp -o {_REMOTE_CPP_DIR}/libhex_engine.so && "
            f"clang++ -O3 -march=x86-64-v2 -std=c++17 -pthread -shared -fPIC "
            f"{_REMOTE_CPP_DIR}/hex_engine_v50.cpp -o {_REMOTE_RIVAL_LIB}")
        .env({"HEX_ENGINE_LIB": f"{_REMOTE_CPP_DIR}/libhex_engine.so", "HEX_ENGINE_RIVAL_LIB": _REMOTE_RIVAL_LIB})
        .add_local_python_source("src")
    )

    @app.function(image=image, cpu=(8.0, 8.0), memory=4096, timeout=3600, retries=1)
    def play_remote(task: tuple) -> dict[str, Any]:
        return _play_one(task)
else:
    app = None
    play_remote = None


def _parse_params(items: list[str] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in items or []:
        k, _, v = item.partition("=")
        try:
            out[k] = json.loads(v)
        except json.JSONDecodeError:
            out[k] = v
    return out


def summarize(rows: list[dict[str, Any]], label: str) -> None:
    n = len(rows)
    if not n:
        return
    r1 = sum(r["rank"] == 1 for r in rows)
    top2 = sum(r["rank"] <= 2 for r in rows)
    top5 = sum(r["rank"] <= 5 for r in rows)
    avg_rank = sum(r["rank"] for r in rows) / n
    dec = {}
    for r in rows:
        dec[r["decided_by"]] = dec.get(r["decided_by"], 0) + 1
    valid = sum(r["teams"][0]["valid"] for r in rows)
    fb = sum(r["teams"][0]["fallback_days"] for r in rows)
    print(f"\n=== {label}: matches={n} valid={valid}/{n} #1={r1} top2={top2} top5={top5} "
          f"avg_rank={avg_rank:.2f} decided_by={dec} fallback_days={fb} ===")
    for tag in sorted({r["instance"].rsplit('_', 1)[0] for r in rows}):
        sub = [r for r in rows if r["instance"].startswith(tag + "_")]
        print(f"  {tag}: #1={sum(r['rank'] == 1 for r in sub)}/{len(sub)} "
              f"avg_rank={sum(r['rank'] for r in sub) / len(sub):.2f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", action="append", choices=sorted(PROFILES), help="Profiles (default V3_med, V3_hard)")
    ap.add_argument("--reps", type=int, default=20, help="Maps per profile")
    ap.add_argument("--rep-start", type=int, default=1)
    ap.add_argument("-s", "--solver", default="cpp_planner")
    ap.add_argument("--param", action="append", metavar="KEY=VALUE")
    ap.add_argument("--label", default="cand")
    ap.add_argument("--modal", action="store_true")
    ap.add_argument("--rival-budget", choices=sorted(RIVAL_BUDGET), default="moderate")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--field", choices=["default", "weak", "strong"], default="default",
                    help="Rival field: default (v5.0 + E019 + greedy) or weak (E019 + greedy only)")
    ap.add_argument("--fuel-range", type=float, nargs=2, default=[1.0, 3.0], metavar=("LO", "HI"),
                    help="Fuel tank as a multiple of day-1 steps, drawn uniformly (default 1.0 3.0)")
    ap.add_argument("--out", help="Directory for <label>.json")
    args = ap.parse_args()

    params = _parse_params(args.param)
    if args.solver == "cpp_planner":
        params.setdefault("threads", 8)
        params.setdefault("seed", 0)
    profiles = args.profile or ["V3_med", "V3_hard"]
    tasks = []
    for tag in profiles:
        for rep in range(args.rep_start, args.rep_start + args.reps):
            name, board, team, n_teams = make_board(tag, rep, fuel_range=tuple(args.fuel_range))
            tasks.append((name, board, team, n_teams, args.solver, params, args.rival_budget, args.field))
    if args.limit:
        tasks = tasks[: args.limit]
    print(f"Final arena: {len(tasks)} matches {profiles}, seat0={args.label} {params}, rivals={args.rival_budget}, "
          f"runner={'modal' if args.modal else 'local'}", flush=True)

    rows: list[dict[str, Any]] = []
    t0 = time.time()

    def show(row: dict[str, Any]) -> None:
        o = row["teams"][0]
        b = max(row["teams"][1:], key=_key)
        print(f"  {row['instance']:14s} N{row['n_teams']:<2d} F={row['fuel']:3d} th={row['busy']}/{row['jam']} "
              f"#{row['rank']:<2d} by={row['decided_by']:3s} ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
              f"best_rival={b['solver']} {b['distinct']}/{b['cumulative']}/{b['servings']} "
              f"maxD={o['max_day_sec']}s wall={row['wall']}s", flush=True)

    if args.modal:
        if app is None:
            raise SystemExit("modal is not available")
        with app.run():
            for row in play_remote.map(tasks, order_outputs=False):
                rows.append(row)
                show(row)
    else:
        print(f"rival engine: {ensure_local_rival_lib()}", flush=True)
        for t in tasks:
            row = _play_one(t)
            rows.append(row)
            show(row)
    rows.sort(key=lambda r: r["instance"])
    summarize(rows, args.label)
    print(f"elapsed {time.time() - t0:.0f}s")
    if args.out:
        git = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "src"],
                                    capture_output=True, text=True).stdout.strip())
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{args.label}.json"
        path.write_text(json.dumps({"label": args.label, "solver": args.solver, "params": params,
                                    "git": git + ("+dirty" if dirty else ""), "profiles": profiles,
                                    "field": args.field, "fuel_range": list(args.fuel_range),
                                    "rows": rows}, indent=1))
        print(f"saved {path}")


if __name__ == "__main__":
    main()
