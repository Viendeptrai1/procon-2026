#!/usr/bin/env python3
"""Collect counterfactual state-value pairs across dev sets for E050 (Stockfish-NNUE Value Function).

STRICTLY dev-only maps (dev 60 + tight_dev 20 + ood_dev 40 Solo + ood_dev 40 Multi-team).
Zero leakage from holdout / tight_ho / ood_sealed / final / practice_m28.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FEATURE_NAMES = [
    "mean_fuel_ratio",
    "min_fuel_ratio",
    "starv_25",
    "starv_50",
    "fuel_runway",
    "voronoi_mean",
    "voronoi_max",
    "on_spot_frac",
    "uniq_brand_start",
    "ref_to_lowf_dist",
    "jam_frac",
    "busy_frac",
    "jam_near_spot",
    "cur_d2_jam_risk",
    "cur_d2_busy_risk",
    "rem_days_norm",
    "tight_c2_ratio",
    "is_multi_team",
]


def extract_state_features(board, sim, multi_team: bool) -> list[float]:
    """Compute the exact 18 universal dimensionless features right after simulating Day d.

    At this point, `sim.current_day == d + 1`, `sim.agents` holds end-of-day positions & fuels,
    `sim.traffics` holds Day d+1 road conditions, and `sim.road_stays[u][-1]` holds Day d stays.
    """
    from src.core.hex_grid import HexGrid
    from src.core.models import AgentKind, TerrainType, TrafficStatus

    grid = HexGrid(board.width, board.height, board.cells)
    next_day = sim.current_day
    total_days = len(board.day_steps)
    rem_days = max(0, total_days - next_day)
    next_S = float(board.day_steps[next_day]) if next_day < total_days else float(board.day_steps[-1])
    tank = float(board.fuel_limits if isinstance(board.fuel_limits, int) else board.fuel_limits[0])
    tank = max(1.0, tank)

    patrols = [a for a in sim.agents if a.kind == AgentKind.PATROL]
    refuels = [a for a in sim.agents if a.kind == AgentKind.REFUEL]
    P = max(1, len(patrols))

    fratios = [a.fuel / tank for a in patrols]
    mean_fuel_ratio = sum(fratios) / P
    min_fuel_ratio = min(fratios)
    starv_25 = sum(max(0.0, 0.25 - r) for r in fratios) / P
    starv_50 = sum(max(0.0, 0.50 - r) for r in fratios) / P
    fuel_runway = min(2.0, sum(a.fuel for a in patrols) / max(1.0, P * next_S))

    # Spatial / Voronoi
    p_pos = [a.pos for a in patrols]
    spot_by_pos = {s.pos: s.brand for s in board.spots}
    n_spots = max(1, len(board.spots))
    n_brands = len({s.brand for s in board.spots})
    vor_d = [min(grid.hex_distance(s.pos, pp) for pp in p_pos) for s in board.spots]
    step_scale = max(1.0, next_S * 0.5)
    voronoi_mean = (sum(vor_d) / n_spots) / step_scale
    voronoi_max = max(vor_d) / step_scale
    on_spot_frac = sum(1 for pp in p_pos if pp in spot_by_pos) / P
    uniq_brand_start = len({spot_by_pos[pp] for pp in p_pos if pp in spot_by_pos}) / P

    if refuels:
        low_p = min(patrols, key=lambda a: (a.fuel, a.id))
        ref_to_lowf_dist = grid.hex_distance(refuels[0].pos, low_p.pos) / step_scale
    else:
        ref_to_lowf_dist = 0.0

    # Traffic (zeroed when multi_team)
    if multi_team:
        jam_frac = 0.0
        busy_frac = 0.0
        jam_near_spot = 0.0
        cur_d2_jam_risk = 0.0
        cur_d2_busy_risk = 0.0
    else:
        road_cells = [
            r * board.width + c
            for r in range(board.height)
            for c in range(board.width)
            if board.cells[r][c] == TerrainType.ROAD.value
        ]
        n_roads = max(1, len(road_cells))
        jammed = [u for u in road_cells if sim.traffics.get(u, TrafficStatus.SMOOTH) == TrafficStatus.JAMMED]
        busy = [u for u in road_cells if sim.traffics.get(u, TrafficStatus.SMOOTH) == TrafficStatus.CONGESTED]
        jam_frac = len(jammed) / n_roads
        busy_frac = len(busy) / n_roads
        near_cnt = 0
        if jammed:
            spot_positions = [s.pos for s in board.spots]
            for u in jammed:
                if any(grid.hex_distance(u, sp) <= 3 for sp in spot_positions):
                    near_cnt += 1
        jam_near_spot = near_cnt / n_roads

        # Day d road stays (most recent entry in sim.road_stays[u])
        d_idx = next_day - 1
        j_risk = 0
        b_risk = 0
        j_th_m1 = max(1, board.jammed_threshold - 1)
        b_th = board.busy_threshold
        for u in road_cells:
            hist = sim.road_stays.get(u)
            cs = hist[d_idx] if (hist and d_idx < len(hist)) else 0
            if cs >= j_th_m1:
                j_risk += 1
            if cs >= b_th:
                b_risk += 1
        cur_d2_jam_risk = j_risk / n_roads
        cur_d2_busy_risk = b_risk / n_roads

    rem_days_norm = rem_days / 10.0
    tight_c2_ratio = min(3.0, (n_brands / n_spots) * (n_spots / max(1.0, P * next_S / 8.0)))
    is_multi = 1.0 if multi_team else 0.0

    return [
        round(mean_fuel_ratio, 6),
        round(min_fuel_ratio, 6),
        round(starv_25, 6),
        round(starv_50, 6),
        round(fuel_runway, 6),
        round(voronoi_mean, 6),
        round(voronoi_max, 6),
        round(on_spot_frac, 6),
        round(uniq_brand_start, 6),
        round(ref_to_lowf_dist, 6),
        round(jam_frac, 6),
        round(busy_frac, 6),
        round(jam_near_spot, 6),
        round(cur_d2_jam_risk, 6),
        round(cur_d2_busy_risk, 6),
        round(rem_days_norm, 6),
        round(tight_c2_ratio, 6),
        is_multi,
    ]


def _family_of(set_name: str, inst_name: str) -> str:
    if set_name == "tight_dev":
        return "TD"
    if inst_name.startswith("DEV_"):
        return inst_name[:5]  # DEV_A, DEV_B, DEV_S
    if inst_name.startswith("OD_"):
        return inst_name[:5]  # OD_AR, OD_CH, OD_CL, OD_EX
    return set_name


def run_one_map_job(job: dict[str, Any]) -> list[dict[str, Any]]:
    from src.core.models import BoardConfig, ExtTraffic, TeamConfig
    from src.core.simulator import HexudonSimulator
    from src.solvers.cpp_planner import CppRoutePlannerSolver

    set_name = job["set_name"]
    inst_name = job["inst_name"]
    multi_team = job["multi_team"]
    board = BoardConfig.from_dict(job["board_dict"])
    team = TeamConfig.from_dict(job["team_dict"])
    traffic = ExtTraffic.from_dict(job["traffic_dict"]) if job.get("traffic_dict") else None
    tmode = "multi" if multi_team else "self"

    # Build main trajectory solver
    cpp_threads = int(job.get("cpp_threads", 2))
    main_solver = CppRoutePlannerSolver(
        iterations=1200, beam_width=200, rollout_iters=100, rollout_beam=50,
        rollout_days=2, threads=cpp_threads, seed=0, traffic_mode=tmode,
    )
    sim = HexudonSimulator(board, team, traffic=traffic)
    kinds = main_solver.select_agent_types(board, team.agents)
    sim.initialize_match(kinds)
    total_days = len(board.day_steps)

    # Sample up to 4 days with >= 2 remaining days (d = 0..total_days-3)
    eligible = list(range(0, max(0, total_days - 2)))
    if len(eligible) > 4:
        idxs = sorted({int(round(i * (len(eligible) - 1) / 3)) for i in range(4)})
        sample_days = {eligible[i] for i in idxs}
    else:
        sample_days = set(eligible)

    records: list[dict[str, Any]] = []
    seen_brands: set[int] = set()
    family = _family_of(set_name, inst_name)

    cand_specs = [
        ("r0", dict(iterations=600, beam_width=140, rollout_days=0, seed=0, traffic_mode=tmode)),
        ("r1", dict(iterations=700, beam_width=150, rollout_iters=60, rollout_beam=30, rollout_days=1, seed=1, traffic_mode=tmode)),
        ("r2", dict(iterations=800, beam_width=160, rollout_iters=60, rollout_beam=30, rollout_days=2, seed=0, traffic_mode=tmode)),
        ("opp", dict(iterations=600, beam_width=130, rollout_iters=50, rollout_beam=25, rollout_days=1, seed=3, traffic_mode=("self" if multi_team else "multi"))),
    ]

    for d in range(total_days):
        ds = sim.get_day_state()
        if d in sample_days:
            # Generate 4 diverse candidate actions from this exact state
            seen_states: set[tuple] = set()
            day_cands = []
            main_acts = None

            for tag, kw in cand_specs:
                cs = CppRoutePlannerSolver(threads=cpp_threads, **kw)
                cs._seen_brands = set(seen_brands)
                # Copy road_stays history into solver for load-aware routing
                cs.road_stays = copy.deepcopy(sim.road_stays)
                acts = cs.solve_day(d, ds, board, team)
                if tag == "r2":
                    main_acts = acts

                sim_c = copy.deepcopy(sim)
                res_d = sim_c.simulate_day(acts)
                if not res_d.valid:
                    continue
                sig = (
                    tuple(a.pos for a in sim_c.agents),
                    tuple(a.fuel for a in sim_c.agents),
                    sum(1 for v in sim_c.traffics.values() if int(v) == 2),
                    sum(1 for v in sim_c.traffics.values() if int(v) == 1),
                )
                if sig in seen_states:
                    continue
                seen_states.add(sig)

                feats = extract_state_features(board, sim_c, multi_team)
                # Fast, consistent remaining-match rollout from sim_c (d+1 .. total_days-1)
                eval_solver = CppRoutePlannerSolver(
                    iterations=350, beam_width=90, rollout_days=0,
                    threads=cpp_threads, seed=77, traffic_mode=tmode,
                )
                eval_solver._seen_brands = set(seen_brands) | set(res_d.brands_collected_today)
                eval_solver.road_stays = copy.deepcopy(sim_c.road_stays)
                c2_rem = 0
                c3_rem = 0
                disc_c3_rem = 0.0
                valid_rem = True
                for fd in range(d + 1, total_days):
                    fds = sim_c.get_day_state()
                    facts = eval_solver.solve_day(fd, fds, board, team)
                    fres = sim_c.simulate_day(facts)
                    if not fres.valid:
                        valid_rem = False
                        break
                    c2_rem += len(fres.brands_collected_today)
                    c3_rem += fres.servings_collected_today
                    disc_c3_rem += (0.85 ** (fd - d - 1)) * fres.servings_collected_today
                if not valid_rem:
                    continue

                day_cands.append({
                    "set": set_name,
                    "family": family,
                    "instance": inst_name,
                    "multi_team": int(multi_team),
                    "day": d,
                    "total_days": total_days,
                    "tag": tag,
                    "c2_today": len(res_d.brands_collected_today),
                    "c3_today": res_d.servings_collected_today,
                    "c2_rem": c2_rem,
                    "c3_rem": c3_rem,
                    "disc_c3_rem": round(disc_c3_rem, 4),
                    "features": feats,
                })
            if len(day_cands) >= 2:
                records.extend(day_cands)

            # Advance main simulation using r2 (or fallback to main_solver)
            if main_acts is None:
                main_acts = main_solver.solve_day(d, ds, board, team)
            res = sim.simulate_day(main_acts)
        else:
            main_solver._seen_brands = set(seen_brands)
            main_solver.road_stays = copy.deepcopy(sim.road_stays)
            acts = main_solver.solve_day(d, ds, board, team)
            res = sim.simulate_day(acts)

        if not res.valid:
            break
        seen_brands |= set(res.brands_collected_today)

    return records


# Modal setup
try:
    import modal

    app = modal.App("procon-e050-value-data")
    val_image = (
        modal.Image.debian_slim(python_version="3.12")
        .apt_install("clang", "g++")
        .pip_install("pydantic", "requests", "python-dotenv")
        .add_local_python_source("src")
    )

    @app.function(image=val_image, cpu=(4.0, 4.0), memory=2048, timeout=1800, retries=1)
    def run_job_modal(job: dict[str, Any]) -> list[dict[str, Any]]:
        return run_one_map_job(job)
except ImportError:
    modal = None


def build_jobs(sets_arg: list[str], limit: int = 0, prefixes: list[str] | None = None, stride: int = 1) -> list[dict[str, Any]]:
    from src.lab.instances import load_set
    from src.lab.traffic import make_traffic

    jobs: list[dict[str, Any]] = []
    for spec in sets_arg:
        multi = spec.endswith(":multi")
        sname = spec.split(":")[0]
        items, _, _ = load_set(sname)
        if prefixes:
            items = [it for it in items if any(it[0].startswith(pf) for pf in prefixes)]
        if stride > 1:
            items = items[::stride]
        if limit > 0:
            items = items[:limit]
        for inst_name, board, team in items:
            bdict = {
                "map": {
                    "width": board.width,
                    "height": board.height,
                    "cells": board.cells,
                },
                "spots": [{"pos": s.pos, "brand": s.brand, "stocks": s.max_stocks} for s in board.spots],
                "daySteps": board.day_steps,
                "daySeconds": board.day_seconds,
                "fuelLimits": board.fuel_limits,
                "busyThreshold": board.busy_threshold,
                "jammedThreshold": board.jammed_threshold,
                "players": board.players,
                "is_practice": board.is_practice,
            }
            tdict = {"agents": list(team.agents)}
            tr_dict = None
            if multi:
                raw_payload = dict(bdict)
                raw_payload["players"] = 46
                tr_dict, _ = make_traffic(raw_payload, inst_name, "mid")
            jobs.append({
                "set_name": sname,
                "inst_name": inst_name,
                "multi_team": multi,
                "board_dict": bdict,
                "team_dict": tdict,
                "traffic_dict": tr_dict,
            })
    return jobs


def main():
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from src.solvers.cpp_planner import build_and_load_lib

    p = argparse.ArgumentParser()
    p.add_argument("--sets", nargs="+", default=["dev", "tight_dev", "ood_dev", "ood_dev:multi"])
    p.add_argument("--prefixes", nargs="*", default=None)
    p.add_argument("--stride", type=int, default=1)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--append", action="store_true")
    p.add_argument("--modal", action="store_true")
    p.add_argument("--jobs", type=int, default=1, help="Parallel local worker processes (e.g. 8 on 32-vCPU server)")
    p.add_argument("--out", default="experiments/E050_learned_value_function/data/counterfactual_dev.jsonl")
    args = p.parse_args()

    jobs = build_jobs(args.sets, args.limit, args.prefixes, args.stride)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    print(f"Collecting counterfactual value data: {len(jobs)} map-jobs, modal={args.modal}, jobs={args.jobs}", flush=True)

    all_recs: list[dict[str, Any]] = []
    if args.modal:
        assert modal is not None
        with app.run():
            for i, recs in enumerate(run_job_modal.map(jobs, order_outputs=False), 1):
                all_recs.extend(recs)
                if i % 10 == 0 or i == len(jobs):
                    print(f"  [{i}/{len(jobs)}] states={len(all_recs)} elapsed={time.perf_counter()-t0:.1f}s", flush=True)
    elif args.jobs > 1:
        # Pre-build shared C++ library once before forking workers
        build_and_load_lib(force=False)
        for j in jobs:
            j["cpp_threads"] = max(1, 32 // args.jobs) if args.jobs >= 8 else 4
        with open(out_path, "a" if args.append else "w") as fout:
            with ProcessPoolExecutor(max_workers=args.jobs) as ex:
                futs = {ex.submit(run_one_map_job, j): j for j in jobs}
                for i, fut in enumerate(as_completed(futs), 1):
                    j = futs[fut]
                    recs = fut.result()
                    all_recs.extend(recs)
                    for r in recs:
                        fout.write(json.dumps(r) + "\n")
                    fout.flush()
                    if i % 4 == 0 or i == len(jobs):
                        print(f"  [{i}/{len(jobs)}] {j['inst_name']} (multi={j['multi_team']}) -> states={len(all_recs)} elapsed={time.perf_counter()-t0:.1f}s", flush=True)
        print(f"Saved {len(all_recs)} states to {out_path} in {time.perf_counter()-t0:.1f}s", flush=True)
        return
    else:
        for i, j in enumerate(jobs, 1):
            recs = run_one_map_job(j)
            all_recs.extend(recs)
            print(f"  [{i}/{len(jobs)}] {j['inst_name']} (multi={j['multi_team']}) -> +{len(recs)} states (total={len(all_recs)})", flush=True)

    with open(out_path, "w") as f:
        for r in all_recs:
            f.write(json.dumps(r) + "\n")
    print(f"Saved {len(all_recs)} states to {out_path} in {time.perf_counter()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
