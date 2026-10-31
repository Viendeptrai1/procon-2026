#!/usr/bin/env python3
"""E003d generalisation gap on fresh-seed instances (seed 0), servings / tight bound."""
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E004_bounds"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from validity import fresh
from src.lab.bounds import bounds
from src.lab.runner import LabRunner
from src.solvers import make_solver


def one(x):
    name, b, t = x
    bd = bounds(b, t)
    sc = [LabRunner.run_offline(make_solver("planner", **p), b, t).score for p in ({}, {"iterations": 200, "seed": 0})]
    win = (sc[1].cumulative_daily_types, sc[1].total_servings) > (sc[0].cumulative_daily_types, sc[0].total_servings)
    return name[6], sc[0].total_servings / bd["servings_bound"], sc[1].total_servings / bd["servings_bound"], win


if __name__ == "__main__":
    rows = list(ProcessPoolExecutor(8).map(one, fresh()))
    for tier in "AB":
        v = [r for r in rows if r[0] == tier]
        print(f"| fresh {tier} (seed 0) | {np.mean([r[1] for r in v]):.3f} | {np.mean([r[2] for r in v]):.3f} | "
              f"{np.mean([r[2] - r[1] for r in v]):+.3f} (thắng {sum(r[3] for r in v)}/{len(v)}) |")
