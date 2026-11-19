"""Run one of OUR solvers (src/solvers, e.g. akashi / sendai rebuilt for VN rules) with jpbench's progress
log, E019 comparison and resume. The record matches src/lab/benchmark._run_one plus daily diagnostics."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

from src.lab.bounds import bounds
from src.lab.runner import LabRunner
from src.solvers import make_solver

from .common import write_progress


def run_one(name: str, board, team, traffic, *, solver: str, params: dict, seed: Optional[int], workdir: Path,
            key: Optional[str] = None) -> dict[str, Any]:
    workdir = Path(workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    D = len(board.day_steps)
    kw = dict(params, **({"seed": seed} if seed is not None else {}))
    s = make_solver(solver, **kw)
    sel, day_fn = s.select_agent_types, s.solve_day

    def select(b, agents):
        write_progress(workdir, name, 0, D, phase="select")
        return sel(b, agents)

    def solve(day, ds, b, tc):
        write_progress(workdir, name, day + 1, D)
        return day_fn(day, ds, b, tc)

    s.select_agent_types, s.solve_day = select, solve
    t0 = time.time()
    res = LabRunner.run_offline(solver=s, board=board, team_config=team, traffic=traffic)
    write_progress(workdir, name, D, D, phase="done")
    bnd = bounds(board, team)
    brands = len({sp.brand for sp in board.spots})
    rec = {
        "instance": name, "seed": seed, "valid": res.valid, "error": res.error_message or "",
        "distinct": res.score.distinct_types, "cumulative": res.score.cumulative_daily_types,
        "servings": res.score.total_servings,
        "runtime_total": round(res.score.cumulative_response_time, 4),
        "runtime_max_day": round(max((d.day_duration_sec for d in res.day_results), default=0.0), 4),
        "day_seconds_min": min(board.day_seconds) if board.day_seconds else None,
        "brands_total": brands, "days": D, "cumulative_ceiling": brands * D,
        "servings_ceiling": sum(sp.max_stocks for sp in board.spots) * D,
        "cumulative_bound": bnd["cumulative_bound"], "servings_bound": bnd["servings_bound"],
        "daily_diagnostics": [{"day": d.day, "brands": len(d.brands_collected_today),
                               "servings": d.servings_collected_today} for d in res.day_results],
        "wall_seconds": round(time.time() - t0, 1),
    }
    if traffic is not None:
        rec.update(scenario=traffic.scenario, base_map=traffic.base_map, teams=traffic.teams,
                   congested_next=[d.congested_next for d in res.day_results],
                   jammed_next=[d.jammed_next for d in res.day_results])
    info = getattr(s, "kinds_info", None)
    if info:
        rec["kinds_info"] = info
    for attr in ("judge_log", "reach_log", "alns_log", "multi_log", "meet_log", "steady_log"):  # E029-E032 diagnostics
        log = getattr(s, attr, None)
        if log:
            rec[attr] = log
    if key:
        rec["benchmark_instance_key"] = key
    return rec
