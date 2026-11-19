"""Benchmark runner: one fresh solver per (instance, seed), results recorded with a code fingerprint."""

from __future__ import annotations
import datetime as dt
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional, Sequence

from tabulate import tabulate

from ..solvers import make_solver, solver_key
from .instances import Instance
from .bounds import bounds
from .runner import LabRunner

ROOT = Path(__file__).resolve().parents[2]


def git_fingerprint() -> dict[str, Any]:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {"sha": git("rev-parse", "--short", "HEAD"), "dirty": bool(git("status", "--porcelain", "--", "src", "scripts"))}


def _run_one(solver: str, q_name: str, board, team_config, params: dict[str, Any], seed: Optional[int],
             bnd: dict[str, Any], verbose: bool, traffic=None) -> dict[str, Any]:
    kw = dict(params, **({"seed": seed} if seed is not None else {}))
    s = make_solver(solver, **kw)
    res = LabRunner.run_offline(solver=s, board=board, team_config=team_config, verbose=verbose, traffic=traffic)
    brands = len({sp.brand for sp in board.spots})
    days = len(board.day_steps)
    rec = {
        "instance": q_name,
        "seed": seed,
        "valid": res.valid,
        "error": res.error_message or "",
        "distinct": res.score.distinct_types,
        "cumulative": res.score.cumulative_daily_types,
        "servings": res.score.total_servings,
        "runtime_total": round(res.score.cumulative_response_time, 4),
        "runtime_max_day": round(max((d.day_duration_sec for d in res.day_results), default=0.0), 4),
        "day_seconds_min": min(board.day_seconds) if board.day_seconds else None,
        # Loose ceilings: every brand every day; every stock every day.
        "brands_total": brands,
        "days": days,
        "cumulative_ceiling": brands * days,
        "servings_ceiling": sum(sp.max_stocks for sp in board.spots) * days,
        # Tight bounds no valid plan can exceed (src/lab/bounds.py, E004).
        "cumulative_bound": bnd["cumulative_bound"],
        "servings_bound": bnd["servings_bound"],
    }
    if traffic is not None:
        rec["scenario"] = traffic.scenario
        rec["base_map"] = traffic.base_map
        rec["teams"] = traffic.teams
        # Road cells congested / jammed at the start of each following day: the status this solver
        # actually met (outside load plus its own stays divided by the team count).
        rec["congested_next"] = [d.congested_next for d in res.day_results]
        rec["jammed_next"] = [d.jammed_next for d in res.day_results]
    for attr in ("fallback_days", "capped_days", "depot_fallback_days", "guard_days", "start_picks", "skipped_starts", "packed_days", "extra_plans"):
        if hasattr(s, attr):
            rec[attr] = getattr(s, attr)
    if hasattr(s, "daily_diagnostics"):
        rec["daily_diagnostics"] = s.daily_diagnostics
    return rec


def run_benchmark(
    solver: str,
    instances: Sequence[Instance],
    set_name: str,
    set_fingerprint: str,
    params: Optional[dict[str, Any]] = None,
    seeds: Sequence[Optional[int]] = (None,),
    verbose: bool = False,
    jobs: int = 1,
    label: Optional[str] = None,
    remote: bool = False,
    traffic: Optional[dict[str, Any]] = None,
    keys: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Run `solver` on every instance for every seed and return a result document.

    jobs > 1 runs (instance, seed) pairs in parallel processes; records keep the sequential order.
    Per-day runtimes are then measured under load, which only makes the time check stricter.
    remote runs every pair in its own Modal container instead (src/lab/modal_bench.py).
    traffic maps instance name -> ExtTraffic (instances.load_traffic); instances without an entry run
    with the practice rule (own road stays, one team).
    keys maps instance name -> benchmark_instance_key (a manifest batch); every record then carries it, so results
    are joined across runs on the key, never on a source game id."""
    params = params or {}
    traffic = traffic or {}
    tasks = []
    for q_name, board, team_config in instances:
        bnd = bounds(board, team_config)
        for seed in seeds:
            tasks.append((solver, q_name, board, team_config, params, seed, bnd, verbose, traffic.get(q_name)))
    records: list[Optional[dict[str, Any]]] = [None] * len(tasks)
    started = time.perf_counter()

    def progress(done: int) -> None:
        if done == len(tasks) or done % max(1, len(tasks) // 10) == 0:
            el = time.perf_counter() - started
            eta = el / done * (len(tasks) - done)
            print(f"  [{label or solver}] {done}/{len(tasks)} runs, {el:.0f}s elapsed, ~{eta:.0f}s left",
                  file=sys.stderr, flush=True)

    if remote:
        from .modal_bench import run_remote
        records = run_remote(tasks, progress)
    elif jobs > 1:
        from concurrent.futures import ProcessPoolExecutor, as_completed
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            futures = {ex.submit(_run_one, *t): i for i, t in enumerate(tasks)}
            for done, fut in enumerate(as_completed(futures), 1):
                records[futures[fut]] = fut.result()
                progress(done)
    else:
        for i, t in enumerate(tasks):
            records[i] = _run_one(*t)
            progress(i + 1)
    if keys:
        for rec in records:
            rec["benchmark_instance_key"] = keys[rec["instance"]]
    return {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "git": git_fingerprint(),
        "set": set_name,
        "set_fingerprint": set_fingerprint,
        "solver": solver_key(solver),
        "label": solver_key(solver),
        "params": params,
        "seeds": list(seeds),
        "records": records,
        **({"runner": "modal"} if remote else {}),
    }


def format_table(result: dict[str, Any], fmt: str = "github") -> str:
    headers = ["Instance", "Seed", "Valid", "Distinct", "Cumulative", "Servings", "Max day (s)", "Notes"]
    rows = [
        [r["instance"], "-" if r["seed"] is None else r["seed"], "YES" if r["valid"] else "NO",
         f"{r['distinct']}/{r['brands_total']}", f"{r['cumulative']}/{r['cumulative_ceiling']}",
         r["servings"], r["runtime_max_day"], r["error"] or "-"]
        for r in result["records"]
    ]
    return tabulate(rows, headers=headers, tablefmt=fmt)


def summary_line(result: dict[str, Any]) -> str:
    recs = result["records"]
    n = len(recs)
    if not n:
        return "no records"
    valid = sum(r["valid"] for r in recs)
    d = sum(r["distinct"] / r["brands_total"] for r in recs) / n
    c = sum(r["cumulative"] / r["cumulative_ceiling"] for r in recs) / n
    worst = max(r["runtime_max_day"] / (r["day_seconds_min"] or 1) for r in recs)
    return (f"[{result.get('label', result['solver'])}] set={result['set']} ({result['set_fingerprint']}) runs={n} valid={valid}/{n} "
            f"distinct/brands={d:.3f} cumulative/ceiling={c:.3f} worst day time/limit={worst:.3f} "
            f"git={result['git']['sha']}{'+dirty' if result['git']['dirty'] else ''}")
