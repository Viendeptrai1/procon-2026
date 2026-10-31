#!/usr/bin/env python3
"""E003d budget curve (report only): servings / tight bound vs iterations, dev A+B, seed 0."""
import sys
from collections import defaultdict
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.lab.bounds import bounds
from src.lab.instances import load_meta, load_set
from src.lab.runner import LabRunner
from src.solvers import make_solver

ITERS = (0, 50, 200, 800)


def run(args):
    name, board, team, it = args
    r = LabRunner.run_offline(make_solver("planner", iterations=it, seed=0), board, team)
    return name, it, r.score.total_servings / bounds(board, team)["servings_bound"], max(d.day_duration_sec for d in r.day_results)


if __name__ == "__main__":
    meta = load_meta("dev")
    tasks = [(n, b, t, it) for n, b, t in load_set("dev")[0] if meta[n]["profile"] in ("A", "B") for it in ITERS]
    acc = defaultdict(list)
    with ProcessPoolExecutor(8) as ex:
        for name, it, ratio, tmax in ex.map(run, tasks):
            acc[(meta[name]["profile"], it)].append((ratio, tmax))
    print("| Tier | " + " | ".join(f"{it} vòng" for it in ITERS) + " |")
    print("|---|" + "---|" * len(ITERS))
    for tier in "AB":
        cells = [f"{np.mean([x[0] for x in acc[(tier, it)]]):.3f} (≤{max(x[1] for x in acc[(tier, it)]):.1f}s)" for it in ITERS]
        print(f"| {tier} | " + " | ".join(cells) + " |")
