#!/usr/bin/env python3
"""Multi-team Arena benchmark runner (local or Modal) for objective evaluation under shared traffic.

Plays real multi-team matches via `src/lab/multi.py::run_match(..., pass_others=True, live_board=True)`
where our solver (Seat 0) competes against fixed rival solvers sharing road traffic.

Scenarios:
  - N4: 4 active teams (ours + 2x cpp_planner + planner E019), divisor = 4 (heavy shared congestion)
  - N8: same 4 active teams + 4 idle teams, divisor = 8 (moderate shared congestion)
  - N2: 1v1 head-to-head duel (ours + cpp_planner seed=11), divisor = 2 (direct interaction / sabotage lab)

Examples:
  # Run on Modal (recommended, fast parallel):
  MODAL_PROFILE=hzkhalid02 python3 scripts/arena_bench.py --set ood_dev --scenario N4 --modal \
      --solver cpp_planner --label cpp_v50 --out experiments/ood_baseline/results

  # Compare two saved arena outputs using standard run_lab.py compare:
  python3 scripts/run_lab.py compare results/ood_dev_N4__cpp_v50.json results/ood_dev_N4__cand.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1] if (_HERE.parent.name == "scripts") else _HERE.parent
sys.path.insert(0, str(ROOT))

FROZEN_RIVAL_COMMIT = "edd5b72"
_REMOTE_V50_LIB = "/opt/hex_engine/libhex_engine_v50.so"

try:
    import modal
    from src.lab.modal_bench import cpp_image
except Exception:
    modal = None
    cpp_image = None

FIELD_N4 = [
    ("cpp_planner", {"seed": 11, "traffic_mode": "auto", "threads": 8}),
    ("cpp_planner", {"seed": 12, "traffic_mode": "auto", "threads": 8}),
    ("planner", {
        "iterations": 200, "depot": True, "rescue": True, "guard": True,
        "depot_lam": True, "beam": 200, "starts": "0:0,0.5:0,0:1,0:0m",
        "rollout": 40, "admit": 1.25, "mobile_gate": 1.3, "complete": 8,
    }),
]
FIELD_N2 = [
    ("cpp_planner", {"seed": 11, "traffic_mode": "auto", "threads": 8}),
]

SCENARIOS: dict[str, tuple[list[tuple[str, dict[str, Any]]], int]] = {
    "SOLO": ([], 1),
    "N4": (FIELD_N4, 4),
    "N8": (FIELD_N4, 8),
    "N2": (FIELD_N2, 2),
}


def _play_one(task: tuple) -> dict[str, Any]:
    from src.lab.bounds import bounds as tight_bounds
    from src.lab.multi import run_match
    from src.solvers import make_solver

    name, board, team, scenario, solver_key, solver_params = task
    field, n_teams = SCENARIOS[scenario]
    t0 = time.time()
    ours_params = dict(solver_params)
    if solver_key == "cpp_planner":
        ours_params.setdefault("threads", 8)
    solvers = [make_solver(solver_key, **ours_params)]
    rival_lib = os.environ.get("HEX_ENGINE_RIVAL_LIB")
    for k, p in field:
        rp = dict(p)
        if k == "cpp_planner" and rival_lib and Path(rival_lib).exists():
            rp["lib_path"] = rival_lib
        solvers.append(make_solver(k, **rp))
    is_solo = (scenario == "SOLO")
    results = run_match(
        board,
        team,
        solvers,
        n_teams=n_teams,
        pass_others=not is_solo,
        live_board=not is_solo,
    )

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
            "runtime_total": round(sum(d.day_duration_sec for d in r.day_results), 4),
            "runtime_max_day": round(max((d.day_duration_sec for d in r.day_results), default=0.0), 4),
            "fallback_days": getattr(s, "fallback_days", None),
            "capped_days": getattr(s, "capped_days", None),
            "daily": [[len(d.brands_collected_today), d.servings_collected_today] for d in r.day_results],
        })

    # Rank Seat 0 among all active teams by official (valid, C1, C2, C3)
    def score_key(t: dict[str, Any]):
        return (1 if t["valid"] else 0, t["distinct"], t["cumulative"], t["servings"])

    ours_k = score_key(teams_out[0])
    rank = 1 + sum(1 for t in teams_out[1:] if score_key(t) > ours_k)
    return {
        "instance": name,
        "scenario": scenario,
        "teams": teams_out,
        "ours_rank": rank,
        "brands_total": len({sp.brand for sp in board.spots}),
        "days": len(board.day_steps),
        "cum_bound": bnds["cumulative_bound"],
        "serv_bound": bnds["servings_bound"],
        "wall": round(time.time() - t0, 1),
    }


if modal is not None and cpp_image is not None:
    from src.lab.modal_bench import _CPP_SRC, _PIP, _REMOTE_CPP_DIR

    app = modal.App("hexudon-arena")
    arena_image = cpp_image
    if (ROOT / ".git").exists():
        _v50_tmp = Path(tempfile.gettempdir()) / f"hex_engine_{FROZEN_RIVAL_COMMIT}.cpp"
        if not _v50_tmp.exists():
            src_v50 = subprocess.check_output(
                ["git", "-C", str(ROOT), "show", f"{FROZEN_RIVAL_COMMIT}:src/solvers/cpp_core/hex_engine.cpp"]
            )
            _v50_tmp.write_bytes(src_v50)
        arena_image = (
            modal.Image.debian_slim(python_version="3.11")
            .apt_install("clang")
            .pip_install(*_PIP)
            .add_local_file(str(_CPP_SRC), f"{_REMOTE_CPP_DIR}/hex_engine.cpp", copy=True)
            .add_local_file(str(_v50_tmp), f"{_REMOTE_CPP_DIR}/hex_engine_v50.cpp", copy=True)
            .run_commands(
                f"clang++ -O3 -march=x86-64-v2 -std=c++17 -pthread -shared -fPIC "
                f"{_REMOTE_CPP_DIR}/hex_engine.cpp -o {_REMOTE_CPP_DIR}/libhex_engine.so && "
                f"clang++ -O3 -march=x86-64-v2 -std=c++17 -pthread -shared -fPIC "
                f"{_REMOTE_CPP_DIR}/hex_engine_v50.cpp -o {_REMOTE_V50_LIB}"
            )
            .env({
                "HEX_ENGINE_LIB": f"{_REMOTE_CPP_DIR}/libhex_engine.so",
                "HEX_ENGINE_RIVAL_LIB": _REMOTE_V50_LIB,
            })
            .add_local_python_source("src")
        )

    @app.function(image=arena_image, cpu=(4.0, 4.0), memory=2048, timeout=3600, retries=1)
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


def _print_summary(rows: list[dict[str, Any]], label: str, scenario: str) -> None:
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        parts = r["instance"].split("_")
        fam = parts[1][:2] if len(parts) >= 2 else "ALL"
        groups.setdefault(fam, []).append(r)

    print(f"\n=== Arena Summary: {label} ({scenario}, {len(rows)} maps) ===")
    print(f"{'Group':8s} {'Maps':>4s} {'Valid':>5s} {'#1':>4s} {'C1/B':>7s} {'C2/Bnd':>7s} {'C3/Bnd':>7s} {'MissC2':>6s} {'Cap':>4s} {'MaxDay':>7s}")
    for fam in list(sorted(groups)) + ["TOTAL"]:
        grp = rows if fam == "TOTAL" else groups[fam]
        n = len(grp)
        valid = sum(1 for r in grp if r["teams"][0]["valid"])
        rank1 = sum(1 for r in grp if r["ours_rank"] == 1)
        c1 = sum(r["teams"][0]["distinct"] for r in grp)
        c1_b = sum(r["brands_total"] for r in grp)
        c2 = sum(r["teams"][0]["cumulative"] for r in grp)
        c2_b = sum(r["cum_bound"] for r in grp)
        c3 = sum(r["teams"][0]["servings"] for r in grp)
        c3_b = sum(r["serv_bound"] for r in grp)
        miss_c2 = c2_b - c2
        cap = sum((r["teams"][0]["capped_days"] or 0) for r in grp)
        max_d = max((r["teams"][0]["runtime_max_day"] for r in grp), default=0.0)
        print(
            f"{fam:8s} {n:4d} {valid:5d} {rank1:4d} "
            f"{c1 / max(1, c1_b):7.4f} {c2 / max(1, c2_b):7.4f} {c3 / max(1, c3_b):7.4f} "
            f"{miss_c2:6d} {cap:4d} {max_d:6.2f}s"
        )


def main() -> None:
    from src.lab.benchmark import git_fingerprint
    from src.lab.instances import SETS, load_set
    from src.solvers import SOLVERS

    ap = argparse.ArgumentParser(description="Multi-team Arena benchmark runner")
    ap.add_argument("--set", default="ood_dev", choices=sorted(SETS))
    ap.add_argument("--scenario", default="N4", choices=sorted(SCENARIOS))
    ap.add_argument("-s", "--solver", default="cpp_planner", choices=sorted(SOLVERS))
    ap.add_argument("--param", action="append", metavar="KEY=VALUE")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--label", help="Output label (default: solver key)")
    ap.add_argument("--prefix", action="append", help="Filter instance names by prefix (e.g. OD_CH)")
    ap.add_argument("--limit", type=int, default=0, help="Run only first N instances (smoke test)")
    ap.add_argument("--modal", action="store_true", help="Run each match in parallel on Modal")
    ap.add_argument("--jobs", type=int, default=1, help="Parallel worker processes for local runs")
    ap.add_argument("--out", help="Directory to save bench-format JSON + raw JSON")
    ap.add_argument("--reason", help="Required for holdout/final/lowho/ood_sealed")
    args = ap.parse_args()

    if args.set in ("holdout", "final", "lowho", "ood_sealed", "tight_ho") and not args.reason:
        print(f"Error: --set {args.set} requires --reason (logged to experiments/HOLDOUT_LOG.md)")
        sys.exit(1)

    instances, fp, _ = load_set(args.set)
    if args.prefix:
        instances = [x for x in instances if any(x[0].startswith(p) for p in args.prefix)]
    if args.limit:
        instances = instances[: args.limit]

    params = _parse_params(args.param)
    params.setdefault("seed", args.seed)
    label = args.label or args.solver
    tasks = [(name, board, team, args.scenario, args.solver, params) for name, board, team in instances]
    print(f"Arena {args.set} ({args.scenario}): {len(tasks)} matches, seat0={label} ({params}), runner={'modal' if args.modal else 'local'}")

    rows: list[dict[str, Any]] = []
    t0 = time.time()
    if args.modal:
        if app is None or play_remote is None:
            raise RuntimeError("Modal is not installed/configured")
        with app.run():
            for i, row in enumerate(play_remote.map(tasks), 1):
                rows.append(row)
                o = row["teams"][0]
                print(
                    f"  {i:2d}/{len(tasks)} {row['instance']:9s} #{row['ours_rank']} "
                    f"ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
                    f"(c2_bnd={row['cum_bound']}, cap={o['capped_days']}, max={o['runtime_max_day']:.2f}s, wall={row['wall']}s)",
                    flush=True,
                )
    else:
        if args.jobs > 1:
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(max_workers=args.jobs) as ex:
                for i, row in enumerate(ex.map(_play_one, tasks), 1):
                    rows.append(row)
                    o = row["teams"][0]
                    print(
                        f"  {i:2d}/{len(tasks)} {row['instance']:9s} #{row['ours_rank']} "
                        f"ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
                        f"(c2_bnd={row['cum_bound']}, cap={o['capped_days']}, max={o['runtime_max_day']:.2f}s, wall={row['wall']}s)",
                        flush=True,
                    )
        else:
            for i, task in enumerate(tasks, 1):
                row = _play_one(task)
                rows.append(row)
                o = row["teams"][0]
                print(
                    f"  {i:2d}/{len(tasks)} {row['instance']:9s} #{row['ours_rank']} "
                    f"ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
                    f"(c2_bnd={row['cum_bound']}, cap={o['capped_days']}, max={o['runtime_max_day']:.2f}s, wall={row['wall']}s)",
                    flush=True,
                )

    _print_summary(rows, label, args.scenario)
    wall = time.time() - t0
    print(f"Elapsed: {wall:.1f}s")

    if args.out and not args.limit:
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        git = git_fingerprint()
        raw_path = out_dir / f"{args.set}_{args.scenario}__{label}_raw.json"
        raw_path.write_text(
            json.dumps({"git": git, "set": args.set, "scenario": args.scenario, "label": label, "params": params, "rows": rows}, indent=1),
            encoding="utf-8",
        )
        recs = []
        for r in sorted(rows, key=lambda x: x["instance"]):
            o = r["teams"][0]
            recs.append({
                "instance": r["instance"],
                "seed": args.seed,
                "valid": o["valid"],
                "error": o["error"],
                "distinct": o["distinct"],
                "cumulative": o["cumulative"],
                "servings": o["servings"],
                "runtime_total": o["runtime_total"],
                "runtime_max_day": o["runtime_max_day"],
                "brands_total": r["brands_total"],
                "days": r["days"],
                "fallback_days": o["fallback_days"],
                "capped_days": o["capped_days"],
            })
        doc = {
            "created": dt.datetime.now().isoformat(timespec="seconds"),
            "git": git,
            "set": f"{args.set}_{args.scenario}",
            "set_fingerprint": fp,
            "solver": args.solver,
            "label": label,
            "params": params,
            "seeds": [args.seed],
            "records": recs,
            "partial": bool(args.prefix),
            "runner": "modal" if args.modal else "local",
        }
        bench_path = out_dir / f"{args.set}_{args.scenario}__{label}.json"
        bench_path.write_text(json.dumps(doc, indent=1), encoding="utf-8")
        print(f"Saved {bench_path} and {raw_path}")

        if args.set in ("holdout", "final", "lowho", "ood_sealed", "tight_ho"):
            log = ROOT / "experiments" / "HOLDOUT_LOG.md"
            with log.open("a", encoding="utf-8") as f:
                f.write(
                    f"| {doc['created']} | {git['sha']}{'+dirty' if git['dirty'] else ''} "
                    f"| {label} | {json.dumps(params)} | [{args.set.upper()}:{args.scenario}] {args.reason} |\n"
                )


if __name__ == "__main__":
    main()
