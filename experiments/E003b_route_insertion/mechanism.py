#!/usr/bin/env python3
"""E003b mechanism: spots per patrol-day, idle-with-empty-tank share, congestion, fallbacks; by tier x fuel bin."""
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.core.models import AgentKind, TrafficStatus
from src.core.simulator import HexudonSimulator
from src.lab.instances import load_meta, load_set
from src.solvers import make_solver

CONFIGS = {"greedy_sf": ("greedy", {"refuel_policy": "need", "path_metric": "steps_fuel"}), "planner": ("planner", {})}


def measure(board, team, key, params):
    s = make_solver(key, **params)
    sim = HexudonSimulator(board, team)
    sim.initialize_match(s.select_agent_types(board, team.agents))
    roads = sum(row.count(1) for row in board.cells)
    visits = patrol_days = steps = idle_empty = 0
    congested = []
    for d in range(len(board.day_steps)):
        st = sim.get_day_state()
        congested.append(sum(1 for v in st.traffics.values() if v != TrafficStatus.SMOOTH) / roads)
        plan = s.solve_day(d, st, board, team)
        res = sim.simulate_day(plan)
        for i, a in enumerate(st.agents):
            if a.kind != AgentKind.PATROL:
                continue
            patrol_days += 1
            steps += board.day_steps[d]
            if res.timeline_trace[-1]["agents"][i]["fuel"] < 2:
                idle_empty += sum(-x for x in plan[i] if x < 0)
        visits += res.servings_collected_today
    return visits / patrol_days, idle_empty / steps, float(np.mean(congested[1:])), getattr(s, "fallback_days", 0)


meta = load_meta("dev")
acc = defaultdict(list)
for name, board, team in load_set("dev")[0]:
    m = meta[name]
    if m["profile"] not in ("A", "B"):
        continue
    for label, (key, params) in CONFIGS.items():
        acc[(m["profile"], m["pins"]["fuel_bin"], label)].append(measure(board, team, key, params))
print("| Tier, fuel bin | Config | Servings per patrol-day | Idle with empty tank | Road cells not smooth (days 2+) | Fallback days |")
print("|---|---|---|---|---|---|")
for key in sorted(acc, key=lambda k: (k[0], k[1], list(CONFIGS).index(k[2]))):
    v = np.array(acc[key])
    print(f"| {key[0]} {key[1]} | {key[2]} | {v[:, 0].mean():.1f} | {v[:, 1].mean():.3f} | {v[:, 2].mean():.3f} | {int(v[:, 3].sum())} |")
