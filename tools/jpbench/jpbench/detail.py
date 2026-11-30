"""Play one match exactly like LabRunner.run_offline and keep a detailed log of every day and every agent.

The loop below is the same as src/lab/runner.py (same simulator calls, same timing of solve_day), so scores are
identical to a normal bench run; it only reads more. Per day and per agent it records:

  - the raw actions, the cells visited (route), moves and waits, steps by terrain, road moves by traffic status and
    the steps lost to traffic, fuel at start / end / used / refilled, refuel events;
  - what each patrol collected (step, cell, brand), recomputed with the simulator's own order and checked against
    the simulator's day total (`check_servings`);
  - day totals: brands, servings, missed brands, new brands of the match, road status at the start of the day and
    of the next day, time spent by the solver;
  - solver diagnostics when the solver keeps them: cpp_planner `day_telemetry`, `start_picks`, multi-team detection;
    planner `meet_log`, `start_picks`, counters (`guard_days`, `extra_plans`, ...), as per-day differences.

One gzip JSON per match is written by `write_detail`."""

from __future__ import annotations

import copy
import gzip
import json
import time
from pathlib import Path
from typing import Any, Optional

from src.core.models import AgentKind, TerrainType, TrafficStatus
from src.core.simulator import HexudonSimulator

DETAIL_VERSION = 1
TERRAIN = {int(TerrainType.PLAIN): "plain", int(TerrainType.ROAD): "road", int(TerrainType.MOUNTAIN): "mountain"}
STATUS = {int(TrafficStatus.SMOOTH): "smooth", int(TrafficStatus.CONGESTED): "congested",
          int(TrafficStatus.JAMMED): "jammed"}
COUNTERS = ("fallback_days", "capped_days", "depot_fallback_days", "guard_days", "skipped_starts", "packed_days",
            "extra_plans")


def _counters(s) -> dict[str, int]:
    return {k: int(getattr(s, k)) for k in COUNTERS if isinstance(getattr(s, k, None), (int, float))}


def _len(s, attr: str) -> int:
    v = getattr(s, attr, None)
    return len(v) if isinstance(v, list) else 0


def _jsonable(x):
    """Solver logs may hold sets / tuples / enums: make them plain JSON."""
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [_jsonable(v) for v in (sorted(x) if isinstance(x, set) else x)]
    if isinstance(x, (int, float, str, bool)) or x is None:
        return x
    try:
        return int(x)
    except (TypeError, ValueError):
        return str(x)


def _agent_day(sim: HexudonSimulator, board, i: int, ag, acts: list[int], traffics: dict) -> dict[str, Any]:
    """Moves of one agent from the plan alone (no simulation): route, steps, terrain, traffic, fuel cost."""
    pos = ag.pos
    path = [pos]
    waits = moves = move_steps = traffic_extra = fuel_cost = 0
    step = 0
    arrivals: dict[int, int] = {}   # step at which a move ends -> its fuel cost (patrols pay it then)
    by_terrain = {"plain": 0, "road": 0, "mountain": 0}
    road_by_status = {"smooth": 0, "congested": 0, "jammed": 0}
    bad = None
    for a in acts:
        if a < 0:
            waits += -a
            step += -a
            continue
        r, c = sim.grid.pos_to_coord(pos)
        t = int(board.cells[r][c])
        dur = sim.get_action_step_duration(a, pos, traffics)
        cost = sim.get_action_fuel_cost(a, pos, ag.kind)
        nxt = sim.grid.get_neighbor_pos(pos, a)
        if nxt is None:
            bad = f"move {a} leaves the map at {pos}"
            break
        moves += 1
        move_steps += dur
        step += dur
        arrivals[step] = cost
        fuel_cost += cost
        by_terrain[TERRAIN.get(t, str(t))] = by_terrain.get(TERRAIN.get(t, str(t)), 0) + 1
        if t == int(TerrainType.ROAD):
            st = STATUS[int(traffics.get(pos, TrafficStatus.SMOOTH))]
            road_by_status[st] += 1
            traffic_extra += dur - 1
        pos = nxt
        path.append(pos)
    return {
        "agent": i, "kind": "refuel" if ag.kind == AgentKind.REFUEL else "patrol",
        "start": ag.pos, "end_planned": pos, "fuel_start": ag.fuel,
        "actions": list(acts), "path": path,
        "moves": moves, "wait_steps": waits, "move_steps": move_steps, "steps_total": waits + move_steps,
        "moves_by_terrain": by_terrain, "road_moves_by_status": road_by_status,
        "traffic_extra_steps": traffic_extra, "fuel_cost_planned": fuel_cost,
        "distinct_cells": len(set(path)), **({"plan_error": bad} if bad else {}),
        "_arrivals": arrivals,
    }


def _collections(sim_spots_before: dict[int, int], spot_brand: dict[int, int], kinds: list, trace: list[dict],
                 arrivals: list[dict[int, int]], tank: int):
    """Who collected what and who was refuelled, in the simulator's order: at step t, moves ending at t pay their
    fuel, patrols collect (agents by index, one per patrol per spot per day), then a patrol on a refuel agent's cell
    with less than a full tank is filled up (one refuel event)."""
    stocks = dict(sim_spots_before)
    got: list[set[int]] = [set() for _ in kinds]
    events: list[list[tuple[int, int, int]]] = [[] for _ in kinds]
    refuels = [0] * len(kinds)
    refuel_added = [0] * len(kinds)
    for k in range(1, len(trace)):
        t = trace[k]["step"]
        ags = trace[k]["agents"]
        for i, kind in enumerate(kinds):
            if kind != AgentKind.PATROL:
                continue
            p = ags[i]["pos"]
            if p in stocks and stocks[p] > 0 and p not in got[i]:
                stocks[p] -= 1
                got[i].add(p)
                events[i].append((t, p, spot_brand[p]))
        stations = {ags[j]["pos"] for j, kd in enumerate(kinds) if kd == AgentKind.REFUEL}
        prev = trace[k - 1]["agents"]
        for i, kind in enumerate(kinds):
            if kind != AgentKind.PATROL:
                continue
            f = prev[i]["fuel"] - arrivals[i].get(t, 0)
            if ags[i]["pos"] in stations and f < tank:
                refuels[i] += 1
                refuel_added[i] += tank - f
    return events, refuels, refuel_added


def play(solver, board, team, traffic, *, keep_trace: bool = False) -> tuple[Any, dict[str, Any]]:
    """Run the match (same calls as LabRunner.run_offline) and return (SimulationMatchResult, detail dict)."""
    sim = HexudonSimulator(board, team, traffic=traffic)
    t0, c0 = time.perf_counter(), time.process_time()
    agent_types = solver.select_agent_types(board, team.agents)
    sel_sec, sel_cpu = time.perf_counter() - t0, time.process_time() - c0
    sim.initialize_match(agent_types)
    spot_brand = {sp.pos: sp.brand for sp in board.spots}
    brands_total = len(set(spot_brand.values()))
    seen: set[int] = set()
    days = []
    for day in range(len(board.day_steps)):
        ds = sim.get_day_state()
        ds_copy = copy.deepcopy(ds)
        stocks_before = {p: s.stocks for p, s in sim.spots.items()}
        before = _counters(solver)
        n_picks, n_tel, n_meet = _len(solver, "start_picks"), _len(solver, "day_telemetry"), _len(solver, "meet_log")
        t, c = time.perf_counter(), time.process_time()
        actions = solver.solve_day(day, ds, board, team)
        elapsed = time.perf_counter() - t
        cpu = time.process_time() - c   # CPU time of every thread of this process (C++ workers included)
        dr = sim.simulate_day(actions, response_time_sec=elapsed)
        after = _counters(solver)

        S = board.day_steps[day]
        dsec = float(board.day_seconds[day]) if board.day_seconds else None
        kinds = [a.kind for a in ds_copy.agents]
        agents = [_agent_day(sim, board, i, ag, list(actions[i]) if i < len(actions) else [], ds_copy.traffics)
                  for i, ag in enumerate(ds_copy.agents)]
        rec: dict[str, Any] = {
            "day": day, "steps": S, "day_seconds": dsec, "solve_seconds": round(elapsed, 4),
            "solve_frac": round(elapsed / dsec, 4) if dsec else None,
            "solve_cpu_seconds": round(cpu, 4), "cores_busy": round(cpu / elapsed, 2) if elapsed > 0 else None,
            "valid": dr.valid, "error": dr.error_message or "",
            "road_today": {"congested": sum(1 for v in ds_copy.traffics.values() if v == TrafficStatus.CONGESTED),
                           "jammed": sum(1 for v in ds_copy.traffics.values() if v == TrafficStatus.JAMMED)},
            "steps_mismatch": [a["agent"] for a in agents if a["steps_total"] != S],
        }
        if dr.valid:
            trace = dr.timeline_trace
            events, refuels, added = _collections(stocks_before, spot_brand, kinds, trace,
                                                  [a["_arrivals"] for a in agents], board.fuel_limits)
            end = trace[-1]["agents"]
            road_stays = 0
            for k in range(1, len(trace)):
                for i in range(len(kinds)):
                    r, c = sim.grid.pos_to_coord(trace[k]["agents"][i]["pos"])
                    road_stays += int(board.cells[r][c]) == int(TerrainType.ROAD)
            for i, a in enumerate(agents):
                a["end"] = end[i]["pos"]
                a["fuel_end"] = end[i]["fuel"]
                if kinds[i] == AgentKind.PATROL:
                    a["collected"] = [list(e) for e in events[i]]
                    a["servings"] = len(events[i])
                    a["brands"] = sorted({e[2] for e in events[i]})
                    a["refuels"] = refuels[i]
                    a["fuel_refilled"] = added[i]
                    a["fuel_used"] = a["fuel_start"] + added[i] - end[i]["fuel"]   # = fuel_cost_planned
                    a["end_on_spot"] = end[i]["pos"] in spot_brand
                    a["collected_at_step1"] = any(e[0] == 1 for e in events[i])
                    a["idle_on_empty_tank"] = (a["moves"] == 0 and a["fuel_start"] == 0)
            today = set(dr.brands_collected_today)
            new = today - seen
            seen |= today
            rec.update({
                "brands": len(today), "brands_total": brands_total,
                "missed_brands": sorted(set(spot_brand.values()) - today),
                "new_brands_for_match": len(new), "brands_so_far": len(seen),
                "servings": dr.servings_collected_today, "refuel_events": dr.refuel_events,
                "spots_visited": len(dr.visited_spots_today),
                "check_servings": sum(len(e) for e in events) == dr.servings_collected_today,
                "check_refuels": sum(refuels) == dr.refuel_events,
                "check_fuel": all(a["fuel_used"] == a["fuel_cost_planned"] for a in agents if a["kind"] == "patrol"),
                "road_stay_steps": road_stays,
                "road_next": {"congested": dr.congested_next, "jammed": dr.jammed_next},
            })
            if keep_trace:
                rec["trace"] = [[ag["pos"] for ag in st["agents"]] for st in trace]
        for a in agents:
            a.pop("_arrivals", None)
        rec["agents"] = agents
        diag: dict[str, Any] = {k: after[k] - before.get(k, 0) for k in after if after[k] != before.get(k, 0)}
        if _len(solver, "start_picks") > n_picks:
            diag["start_pick"] = _jsonable(solver.start_picks[-1])
        if _len(solver, "day_telemetry") > n_tel:
            diag["telemetry"] = _jsonable(solver.day_telemetry[-1])
        if _len(solver, "meet_log") > n_meet:
            diag["meet_log"] = _jsonable(solver.meet_log[n_meet:])
        if hasattr(solver, "_detected_multi"):
            diag["multi_team_detected"] = bool(solver._detected_multi)
        rec["solver_diag"] = diag
        days.append(rec)
        if not dr.valid:
            break
    res = sim.get_match_result()
    detail = {
        "detail_version": DETAIL_VERSION,
        "board": {"width": board.width, "height": board.height, "days": len(board.day_steps),
                  "day_steps": list(board.day_steps), "day_seconds": list(board.day_seconds or []),
                  "fuel_limit": board.fuel_limits, "busy": board.busy_threshold, "jam": board.jammed_threshold,
                  "n_agents": len(team.agents), "n_spots": len(board.spots), "n_brands": brands_total,
                  "spots": [[sp.pos, sp.brand, sp.max_stocks] for sp in board.spots],
                  "teams": traffic.teams if traffic is not None else 1},
        "selection": {"kinds": [int(k) for k in agent_types], "seconds": round(sel_sec, 4),
                      "cpu_seconds": round(sel_cpu, 4)},
        "days": days,
        "result": {"valid": res.valid, "error": res.error_message or "",
                   "distinct": res.score.distinct_types, "cumulative": res.score.cumulative_daily_types,
                   "servings": res.score.total_servings,
                   "response_time": round(res.score.cumulative_response_time, 4)},
    }
    return res, detail


def write_detail(path: Path, detail: dict[str, Any], header: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as fh:
        json.dump({**header, **detail}, fh, separators=(",", ":"))
    tmp.replace(path)


def read_detail(path: Path) -> dict[str, Any]:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def summarize(detail: dict[str, Any]) -> dict[str, Any]:
    """Match-level numbers from a detail log (used by the bench record and by the analysis)."""
    pd = [a for d in detail["days"] for a in d["agents"] if a["kind"] == "patrol" and "servings" in a]
    rd = [a for d in detail["days"] for a in d["agents"] if a["kind"] == "refuel"]
    n = max(1, len(pd))
    steps = sum(a["steps_total"] for a in pd) or 1
    road = sum(a["moves_by_terrain"].get("road", 0) for a in pd)
    return {
        "kinds": detail["selection"]["kinds"], "select_seconds": detail["selection"]["seconds"],
        "day_seconds_used": [d["solve_seconds"] for d in detail["days"]],
        "max_solve_frac": max((d["solve_frac"] or 0 for d in detail["days"]), default=0.0),
        "cores_busy_mean": round(sum(d.get("solve_cpu_seconds", 0) for d in detail["days"])
                                 / max(1e-9, sum(d["solve_seconds"] for d in detail["days"])), 2),
        "patrol_days": len(pd),
        "servings_per_patrol_day": round(sum(a["servings"] for a in pd) / n, 3),
        "moves_per_patrol_day": round(sum(a["moves"] for a in pd) / n, 2),
        "wait_share": round(sum(a["wait_steps"] for a in pd) / steps, 4),
        "road_move_share": round(road / max(1, sum(a["moves"] for a in pd)), 4),
        "traffic_extra_steps": sum(a["traffic_extra_steps"] for a in pd + rd),
        "fuel_used_per_patrol_day": round(sum(a["fuel_used"] for a in pd) / n, 2),
        "patrol_refuels": sum(a["refuels"] for a in pd),
        "end_on_spot_share": round(sum(a["end_on_spot"] for a in pd) / n, 4),
        "step1_collect_share": round(sum(a["collected_at_step1"] for a in pd) / n, 4),
        "idle_empty_tank_days": sum(a["idle_on_empty_tank"] for a in pd),
        "refuel_moves_per_day": round(sum(a["moves"] for a in rd) / max(1, len(rd)), 2),
        "days_missing_brands": sum(1 for d in detail["days"] if d.get("missed_brands")),
        "servings_check_ok": all(d.get("check_servings", True) for d in detail["days"]),
        "refuel_check_ok": all(d.get("check_refuels", True) for d in detail["days"]),
        "fuel_check_ok": all(d.get("check_fuel", True) for d in detail["days"]),
        "steps_mismatch_days": sum(1 for d in detail["days"] if d["steps_mismatch"]),
    }
