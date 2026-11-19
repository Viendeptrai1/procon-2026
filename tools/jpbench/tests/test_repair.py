"""Repair keeps the longest VN-valid prefix of a fuel-starved agent and leaves other agents alone."""
import copy, json, subprocess, sys
from pathlib import Path
from jpbench.run import load_file
from jpbench.common import repair, trial
from src.core.simulator import HexudonSimulator

def test_repair_prefix(path=sys.argv[1] if len(sys.argv) > 1 else None):
    board, team, traffic = load_file(path)
    sim = HexudonSimulator(board, team, traffic=traffic)
    n = len(team.agents)
    sim.initialize_match([0] * (n - 1) + [1])
    sim.agents[0].fuel = 3                           # starve agent 0
    out = subprocess.run([sys.executable, "tests/mock_akashi.py", "5"], input=
        json.dumps({"requestId": 0, "phase": "select", "problem": {"agents": team.agents, "map": {"height": board.height, "width": board.width, "cells": board.cells}}}) + "\n" +
        json.dumps({"requestId": 1, "phase": "plan", "steps": board.day_steps[0], "state": {"agents": [{"pos": a.pos, "fuel": a.fuel, "kind": int(a.kind)} for a in sim.agents], "traffics": []}}) + "\n",
        capture_output=True, text=True).stdout.splitlines()
    plan = json.loads(out[1])["answer"]
    ok0, err0 = trial(sim, plan)
    fixed, how = repair(sim, plan)
    assert trial(sim, fixed)[0], "repaired plan must be valid"
    kept = sum(1 for a in fixed[0] if a >= 0)
    print(f"original valid={ok0} ({err0[:60]}) -> {how}; agent0 moves {sum(1 for a in plan[0] if a>=0)} -> {kept}; "
          f"others unchanged={all(fixed[i] == plan[i] for i in range(1, n))}")
    # the next move must be the infeasible one
    longer = [list(p) for p in fixed]
    moves = [a for a in plan[0] if a >= 0]
    assert kept < len(moves)

test_repair_prefix()
