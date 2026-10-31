#!/usr/bin/env python3
"""E003d loss analysis (seed 0): on which days does the candidate collect fewer brands than the champion?"""
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.core.simulator import HexudonSimulator
from src.lab.instances import load_set
from src.solvers import make_solver


def per_day(args):
    name, board, team = args
    out = {}
    for label, params in (("champ", {}), ("cand", {"iterations": 200, "seed": 0})):
        s = make_solver("planner", **params)
        sim = HexudonSimulator(board, team)
        sim.initialize_match(s.select_agent_types(board, team.agents))
        out[label] = [len(sim.simulate_day(s.solve_day(d, sim.get_day_state(), board, team)).brands_collected_today)
                      for d in range(len(board.day_steps))]
    steps = np.array(board.day_steps)
    rank = steps.argsort().argsort() / (len(steps) - 1)          # 0 = shortest day of the match, 1 = longest
    return [(name, d, rank[d], out["cand"][d] - out["champ"][d]) for d in range(len(steps))]


if __name__ == "__main__":
    inst = [x for x in load_set("dev")[0] if x[0].startswith(("DEV_A", "DEV_B"))]
    inst += load_set("practice")[0] + [x for x in load_set("mock")[0] if x[0] in ("Q02", "Q05", "Q11", "Q18")]
    rows = [r for rs in ProcessPoolExecutor(8).map(per_day, inst) for r in rs]
    lost = [r for r in rows if r[3] < 0]
    gained = [r for r in rows if r[3] > 0]
    print(f"days: {len(rows)}, candidate loses brands on {len(lost)}, gains on {len(gained)}")
    for lab, grp in (("lost", lost), ("gained", gained), ("all", rows)):
        print(f"  {lab:6s} mean day-length rank {np.mean([r[2] for r in grp]):.2f} | share in shortest 30% of days {np.mean([r[2] <= 0.3 for r in grp]):.2f}")
    print("  days lost by instance:", sorted({r[0] for r in lost}))
