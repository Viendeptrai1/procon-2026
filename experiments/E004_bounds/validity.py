#!/usr/bin/env python3
"""E004 validity check: no solver result may exceed the bounds, on any set (including fresh instances)."""
import sys, itertools, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.core.models import BoardConfig, TeamConfig
from src.lab.bounds import bounds
from src.lab.generator import generate
from src.lab.instances import load_set
from src.lab.runner import LabRunner
from src.solvers import make_solver


def fresh():
    out = []
    for i, st in enumerate(itertools.product(range(3), [4, 5, 6], [15, 20])):
        out.append((f"FRESH_A{i + 1:02d}", generate("A", 5000 + i, fuel_bin=st[0], agents=st[1], brands=st[2])))
    for i in range(6):
        out.append((f"FRESH_B{i + 1:02d}", generate("B", 5000 + i, fuel_bin=i % 2)))
    return [(n, BoardConfig.from_dict(d), TeamConfig(game_id=n, agents=d["teams"][0]["agents"])) for n, d in out]


if __name__ == "__main__":
    t0, n, bad = time.time(), 0, []
    sets = {s: load_set(s)[0] for s in ("practice", "mock", "dev")}
    sets["fresh"] = fresh()
    for set_name, inst in sets.items():
        for name, board, team in inst:
            b = bounds(board, team)
            for params in ({}, {"refuel_policy": "need"}):
                r = LabRunner.run_offline(make_solver("greedy", **params), board, team).score
                n += 1
                if r.total_servings > b["servings_bound"] or r.cumulative_daily_types > b["cumulative_bound"]:
                    bad.append((set_name, name, params, r.total_servings, b["servings_bound"], r.cumulative_daily_types, b["cumulative_bound"]))
    print(f"checked {n} runs in {time.time() - t0:.0f}s; violations: {len(bad)}")
    for x in bad:
        print("  VIOLATION", x)
