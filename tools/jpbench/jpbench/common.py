"""Shared pieces for running Procon 37 (Japan) solvers on our simulator under Vietnamese rules.

The VN repo (src.core / src.lab) must be importable: run with PYTHONPATH=<repo root>.
Nothing here changes the VN simulator; it only translates boards, states and plans."""

from __future__ import annotations

import copy
import time
from typing import Any, Optional

from src.core.models import AgentKind, TerrainType
from src.core.simulator import HexudonSimulator
from src.lab.bounds import bounds


# ---------------------------------------------------------------- board / state translation

def scaled_seconds(board, time_scale: float) -> list[int]:
    """Day lengths as the JP API gives them (whole seconds), scaled for smoke tests."""
    return [max(1, int(round(float(s) * time_scale))) for s in board.day_seconds]


def jp_problem(board, team, starts_at: int, players: Optional[int] = None,
               day_seconds: Optional[list[int]] = None) -> dict[str, Any]:
    """The static problem in the Procon 37 API shape (GET /setting, Akashi `problem`). Times are ints."""
    return {
        "startsAt": int(starts_at),
        "daySeconds": list(day_seconds) if day_seconds is not None else scaled_seconds(board, 1.0),
        "daySteps": list(board.day_steps),
        "map": {"height": board.height, "width": board.width, "cells": [list(r) for r in board.cells]},
        "spots": [{"brand": s.brand, "pos": s.pos, "stocks": s.max_stocks} for s in board.spots],
        "agents": list(team.agents),
        "fuelLimits": board.fuel_limits,
        "players": int(players if players is not None else board.players),
        "busyThreshold": board.busy_threshold,
        "jammedThreshold": board.jammed_threshold,
    }


def road_cells(board) -> list[int]:
    return [r * board.width + c for r in range(board.height) for c in range(board.width)
            if board.cells[r][c] == TerrainType.ROAD]


def jp_state(sim: HexudonSimulator, roads: list[int], ends_at: float, status: str = "running") -> dict[str, Any]:
    """The day state in the Procon 37 API shape (GET /, Akashi `state`). Every road cell is listed."""
    ds = sim.get_day_state()
    return {
        "status": status,
        "day": ds.day,
        "endsAt": int(ends_at),
        "agents": [{"kind": int(a.kind), "pos": a.pos, "fuel": a.fuel} for a in ds.agents],
        "others": [],
        "traffics": [{"pos": p, "status": int(ds.traffics.get(p, 0))} for p in roads],
    }


# ---------------------------------------------------------------- VN-rule checking and repair

def wait_plan(sim: HexudonSimulator) -> list[list[int]]:
    s = sim.board.day_steps[sim.current_day]
    return [[-s] for _ in sim.agents]


def trial(sim: HexudonSimulator, actions) -> tuple[bool, str]:
    """Run the day on a copy; True if the VN simulator accepts the whole plan."""
    try:
        res = copy.deepcopy(sim).simulate_day(actions)
    except Exception as exc:                       # malformed plan
        return False, f"exception: {exc!r}"
    return bool(res.valid), res.error_message or ""


def _well_formed(actions, n: int) -> bool:
    return (isinstance(actions, list) and len(actions) == n and
            all(isinstance(a, list) and all(isinstance(x, int) and not isinstance(x, bool) for x in a) for a in actions))


def _prefix_fit(sim: HexudonSimulator, i: int, acts: list[int], k: int) -> Optional[list[int]]:
    """First k actions of agent i, padded with a wait to exactly day_steps; None if they overrun the day."""
    S = sim.board.day_steps[sim.current_day]
    pos, total = sim.agents[i].pos, 0
    for a in acts[:k]:
        if a < 0:
            total += -a
        else:
            if not 0 <= a <= 5:
                return None
            nxt = sim.grid.get_neighbor_pos(pos, a)
            if nxt is None:
                return None
            total += sim.get_action_step_duration(a, pos, sim.traffics)
            pos = nxt
    if total > S:
        return None
    return list(acts[:k]) + ([-(S - total)] if S > total else [])


def repair(sim: HexudonSimulator, actions) -> tuple[list[list[int]], str]:
    """Make a plan valid under VN rules with as little change as possible.

    Returns (plan, how) with how in {"ok", "repaired", "wait"}. Repair cuts, agent by agent, the plan
    at the longest prefix the VN simulator accepts (typical cause: a move started on 0 fuel that the JP
    server would allow because the refuel agent arrives on the same step) and waits out the day."""
    n = len(sim.agents)
    if not _well_formed(actions, n):
        return wait_plan(sim), "wait"
    ok, _ = trial(sim, actions)
    if ok:
        return actions, "ok"
    plan = [list(a) for a in actions]
    for i in range(n):                                   # make each agent's own length right first
        fixed = _prefix_fit(sim, i, plan[i], len(plan[i]))
        if fixed is None:
            k = len(plan[i])
            while k > 0 and _prefix_fit(sim, i, plan[i], k) is None:
                k -= 1
            fixed = _prefix_fit(sim, i, plan[i], k)
        plan[i] = fixed
    for _ in range(4 * n):
        ok, err = trial(sim, plan)
        if ok:
            return plan, "repaired"
        culprit = None
        for i in range(n):
            if f"Agent {i} " in err:
                culprit = i
                break
        if culprit is None:
            break
        acts = list(plan[culprit])
        while acts and acts[-1] < 0:                     # drop the terminal wait we added
            acts.pop()
        # longest prefix after which this agent is no longer the one the simulator rejects
        best = _prefix_fit(sim, culprit, acts, 0)
        for k in range(len(acts) - 1, 0, -1):
            cand = _prefix_fit(sim, culprit, acts, k)
            if cand is None:
                continue
            test = [p if j != culprit else cand for j, p in enumerate(plan)]
            good, err2 = trial(sim, test)
            if good or f"Agent {culprit} " not in err2:
                best = cand
                break
        plan[culprit] = best
    ok, _ = trial(sim, plan)
    return (plan, "repaired") if ok else (wait_plan(sim), "wait")


# ---------------------------------------------------------------- records

def make_record(name: str, board, team, sim: HexudonSimulator, extra: dict[str, Any], traffic=None,
                key: Optional[str] = None) -> dict[str, Any]:
    """Same schema as src/lab/benchmark._run_one, so run_lab.py compare / summaries work unchanged."""
    res = sim.get_match_result()
    bnd = bounds(board, team)
    brands = len({sp.brand for sp in board.spots})
    days = len(board.day_steps)
    rec = {
        "instance": name,
        "seed": None,
        "valid": bool(res.valid) and len(res.day_results) == days,
        "error": res.error_message or "",
        "distinct": res.score.distinct_types,
        "cumulative": res.score.cumulative_daily_types,
        "servings": res.score.total_servings,
        "runtime_total": round(res.score.cumulative_response_time, 4),
        "runtime_max_day": round(max((d.day_duration_sec for d in res.day_results), default=0.0), 4),
        "day_seconds_min": min(board.day_seconds) if board.day_seconds else None,
        "brands_total": brands,
        "days": days,
        "cumulative_ceiling": brands * days,
        "servings_ceiling": sum(sp.max_stocks for sp in board.spots) * days,
        "cumulative_bound": bnd["cumulative_bound"],
        "servings_bound": bnd["servings_bound"],
        "daily_diagnostics": [{"day": d.day, "brands": len(d.brands_collected_today),
                               "servings": d.servings_collected_today,
                               "end_fuel": [a["fuel"] for a in (d.timeline_trace[-1]["agents"] if d.timeline_trace else [])]}
                              for d in res.day_results],
    }
    if traffic is not None:
        rec["scenario"] = traffic.scenario
        rec["base_map"] = traffic.base_map
        rec["teams"] = traffic.teams
        rec["congested_next"] = [d.congested_next for d in res.day_results]
        rec["jammed_next"] = [d.jammed_next for d in res.day_results]
    if key:
        rec["benchmark_instance_key"] = key
    rec.update(extra)
    return rec


def write_progress(workdir, name: str, day: int, days: int, sim=None, phase: str = "day") -> None:
    """Small JSON the runner's heartbeat reads: which day a running match is on and its score so far."""
    import json as _json
    from pathlib import Path as _P
    d = {"instance": name, "phase": phase, "day": day, "days": days, "t": time.time()}
    if sim is not None and sim.day_results:
        d["types_today"] = len(sim.day_results[-1].brands_collected_today)
        d["servings"] = sum(r.servings_collected_today for r in sim.day_results)
    try:
        tmp = _P(workdir) / "progress.json.tmp"
        tmp.write_text(_json.dumps(d))
        tmp.replace(_P(workdir) / "progress.json")
    except OSError:
        pass


def now() -> float:
    return time.time()
