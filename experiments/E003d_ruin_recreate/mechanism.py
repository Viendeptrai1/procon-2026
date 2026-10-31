#!/usr/bin/env python3
"""E003d mechanism (seed 0): servings per patrol-day, idle with an empty tank, end-of-day fuel, by tier x fuel bin."""
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.core.models import AgentKind
from src.core.simulator import HexudonSimulator
from src.lab.instances import load_meta, load_set
from src.solvers import make_solver
from concurrent.futures import ProcessPoolExecutor

CONFIGS = {"planner": {}, "planner_rr200": {"iterations": 200, "seed": 0}}


def measure(args):
    name, board, team, label = args
    s = make_solver("planner", **CONFIGS[label])
    sim = HexudonSimulator(board, team)
    sim.initialize_match(s.select_agent_types(board, team.agents))
    visits = patrol_days = steps = idle_empty = 0
    end_fuel = []
    for d in range(len(board.day_steps)):
        st = sim.get_day_state()
        plan = s.solve_day(d, st, board, team)
        res = sim.simulate_day(plan)
        for i, a in enumerate(st.agents):
            if a.kind != AgentKind.PATROL:
                continue
            patrol_days += 1
            steps += board.day_steps[d]
            f = res.timeline_trace[-1]["agents"][i]["fuel"]
            end_fuel.append(f / board.fuel_limits)
            if f < 2:
                idle_empty += sum(-x for x in plan[i] if x < 0)
        visits += res.servings_collected_today
    return name, label, (visits / patrol_days, idle_empty / steps, float(np.mean(end_fuel)), s.capped_days)


if __name__ == "__main__":
    meta = load_meta("dev")
    tasks = [(n, b, t, lab) for n, b, t in load_set("dev")[0] if meta[n]["profile"] in ("A", "B") for lab in CONFIGS]
    acc = defaultdict(list)
    with ProcessPoolExecutor(8) as ex:
        for name, label, v in ex.map(measure, tasks):
            acc[(meta[name]["profile"], meta[name]["pins"]["fuel_bin"], label)].append(v)
    print("| Tier, fuel bin | Config | Servings per patrol-day | Idle with empty tank | End-of-day fuel / tank | Capped days |")
    print("|---|---|---|---|---|---|")
    for key in sorted(acc, key=lambda k: (k[0], k[1], list(CONFIGS).index(k[2]))):
        v = np.array(acc[key])
        print(f"| {key[0]} {key[1]} | {key[2]} | {v[:, 0].mean():.1f} | {v[:, 1].mean():.3f} | {v[:, 2].mean():.3f} | {int(v[:, 3].sum())} |")
