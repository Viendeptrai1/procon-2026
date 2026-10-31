#!/usr/bin/env python3
"""E004 diagnosis: how champion patrols spend their steps (moving / waiting with low fuel / waiting otherwise)."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.lab.instances import load_set, load_meta
from src.solvers import make_solver
from src.core.simulator import HexudonSimulator
from src.core.models import AgentKind

meta = load_meta("dev")
acc = {}
for name, b, t in load_set("dev")[0]:
    if not name.startswith("DEV_A"):
        continue
    s = make_solver("greedy", refuel_policy="need")
    sim = HexudonSimulator(b, t)
    sim.initialize_match(s.select_agent_types(b, t.agents))
    move = wait_fuel = wait_other = 0
    for d in range(len(b.day_steps)):
        st = sim.get_day_state()
        plan = s.solve_day(d, st, b, t)
        res = sim.simulate_day(plan)
        for i, a in enumerate(st.agents):
            if a.kind != AgentKind.PATROL:
                continue
            waited = sum(-x for x in plan[i] if x < 0)
            end_fuel = res.timeline_trace[-1]["agents"][i]["fuel"]
            move += b.day_steps[d] - waited
            if end_fuel < 2:
                wait_fuel += waited
            else:
                wait_other += waited
    fb = meta[name]["pins"]["fuel_bin"]
    acc.setdefault(fb, []).append((move, wait_fuel, wait_other))
for fb, v in sorted(acc.items()):
    m, wf, wo = np.array(v).sum(0)
    tot = m + wf + wo
    print(f"DEV_A fuel_bin={fb}: moving {m / tot:.2f} | waiting, fuel exhausted {wf / tot:.2f} | waiting, other {wo / tot:.2f}")
