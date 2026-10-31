#!/usr/bin/env python3
"""E001 prediction 5: on instances where the refuel decision changes, daily brand coverage in the last 5 days."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.lab.instances import load_set
from src.solvers import make_solver
from src.core.simulator import HexudonSimulator


def daily_ratio(solver, board, team):
    sim = HexudonSimulator(board, team)
    types = solver.select_agent_types(board, team.agents)
    sim.initialize_match(types)
    brands = len({s.brand for s in board.spots})
    out = []
    for d in range(len(board.day_steps)):
        r = sim.simulate_day(solver.solve_day(d, sim.get_day_state(), board, team))
        out.append(len(r.brands_collected_today) / brands)
    return types, out


rows = []
for name, board, team in load_set("dev")[0]:
    if len(board.day_steps) != 10:
        continue
    t0, champ = daily_ratio(make_solver("greedy"), board, team)
    t1, cand = daily_ratio(make_solver("greedy", refuel_policy="need"), board, team)
    if t0 != t1:
        rows.append((name, np.mean(champ[5:]), np.mean(cand[5:])))
print(f"10-day dev instances whose refuel decision changes: {len(rows)}")
print(f"mean daily-types ratio, days 6-10: champion {np.mean([r[1] for r in rows]):.3f}, candidate {np.mean([r[2] for r in rows]):.3f}")
print(f"candidate instances with days 6-10 ratio < 0.5: {[r[0] for r in rows if r[2] < 0.5]}")
