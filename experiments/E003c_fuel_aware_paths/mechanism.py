#!/usr/bin/env python3
"""E003c predictions 1 and 3: same measurements as E003a, for champion, E003a and E003c paths."""
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E003a_step_paths"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mechanism import measure
from src.lab.instances import load_meta, load_set

CONFIGS = {"greedy_need": {"refuel_policy": "need"},
           "greedy_steps (E003a)": {"refuel_policy": "need", "path_metric": "steps"},
           "greedy_sf": {"refuel_policy": "need", "path_metric": "steps_fuel"}}

meta = load_meta("dev")
acc = defaultdict(list)
for name, board, team in load_set("dev")[0]:
    m = meta[name]
    if m["profile"] not in ("A", "B"):
        continue
    for label, params in CONFIGS.items():
        acc[(m["profile"], m["pins"]["fuel_bin"], label)].append(measure(board, team, params))
print("| Tier, fuel bin | Config | Servings per patrol-day | Idle with empty tank | Road cells not smooth (days 2+) |")
print("|---|---|---|---|---|")
for key in sorted(acc, key=lambda k: (k[0], k[1], list(CONFIGS).index(k[2]))):
    v = np.array(acc[key]).mean(0)
    print(f"| {key[0]} {key[1]} | {key[2]} | {v[0]:.1f} | {v[1]:.3f} | {v[2]:.3f} |")
