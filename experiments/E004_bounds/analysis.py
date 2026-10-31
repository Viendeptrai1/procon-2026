#!/usr/bin/env python3
"""E004: champion vs tight bounds, by tier and fuel bin; plus fresh instances and bound tightness."""
import sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.lab.instances import load_meta, load_set
from src.lab.bounds import bounds
from src.lab.runner import LabRunner
from src.solvers import make_solver
from validity import fresh

E = Path(__file__).parent / "results"


def table(recs, label):
    sv = [r["servings"] / r["servings_bound"] for r in recs]
    cu = [r["cumulative"] / r["cumulative_bound"] for r in recs]
    tight = [r["servings_bound"] / r["servings_ceiling"] for r in recs]
    return (f"| {label} | {len(recs)} | {np.mean(sv):.3f} ({min(sv):.2f}–{max(sv):.2f}) | {np.mean(cu):.3f} | "
            f"{np.mean(tight):.3f} |")


print("| Set / part | n | servings / tight bound (min–max) | daily types / tight bound | tight / loose servings bound |")
print("|---|---|---|---|---|")
for st in ("practice", "mock", "dev"):
    recs = json.load(open(E / f"{st}__greedy_need.json"))["records"]
    if st != "dev":
        print(table(recs, st))
        continue
    meta = load_meta("dev")
    for tier in ("A", "B", "S"):
        part = [r for r in recs if r["instance"].startswith(f"DEV_{tier}")]
        print(table(part, f"dev {tier}"))
        if tier in "AB":
            for fb in sorted({meta[r["instance"]]["pins"]["fuel_bin"] for r in part}):
                print(table([r for r in part if meta[r["instance"]]["pins"]["fuel_bin"] == fb], f"  dev {tier} fuel_bin={fb}"))

rows = []
for name, board, team in fresh():
    b = bounds(board, team)
    s = LabRunner.run_offline(make_solver("greedy", refuel_policy="need"), board, team).score
    rows.append({"instance": name, "servings": s.total_servings, "servings_bound": b["servings_bound"],
                 "cumulative": s.cumulative_daily_types, "cumulative_bound": b["cumulative_bound"],
                 "servings_ceiling": sum(x.max_stocks for x in board.spots) * len(board.day_steps)})
for tier in "AB":
    print(table([r for r in rows if r["instance"].startswith(f"FRESH_{tier}")], f"fresh {tier}"))

# Which configuration gives the bound, and how many spots a patrol could reach per day vs what it does.
print("\nDev A: which configuration sets the bound; patrol visits per day, bound vs champion")
recs = {r["instance"]: r for r in json.load(open(E / "dev__greedy_need.json"))["records"]}
share_r1, vb, va = [], [], []
for name, board, team in load_set("dev")[0]:
    if not name.startswith("DEV_A"):
        continue
    b = bounds(board, team)
    share_r1.append(b["servings_bound_with_refuel"] >= b["servings_bound_no_refuel"])
    patrols = len(team.agents) - 1
    vb.append(np.mean(b["visits_per_patrol_day"]))
    va.append(recs[name]["servings"] / (patrols * len(board.day_steps)))
print(f"  bound set by the with-refuel configuration on {sum(share_r1)}/{len(share_r1)} maps")
print(f"  spots per patrol per day: bound {np.mean(vb):.1f}, champion {np.mean(va):.1f}")
