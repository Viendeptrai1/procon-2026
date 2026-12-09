#!/usr/bin/env python3
"""E062 follow-up probe (diagnostic, not a gate): on the in-range `lean` maps where v5.2.1 lost C2 while every
v5.0 rival reached the ceiling, is it seed variance, or the v5.1 multi-team machinery (traffic_mode=self)?"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import stress_arena as st
from run_lab import CHAMPION

MAPS = [("V1_hard", "lean", 3), ("V1_vhard", "lean", 3)]
ARMS = [("seed1", {"seed": 1}), ("seed2", {"seed": 2}), ("self", {"seed": 0, "traffic_mode": "self"})]
out = ROOT / "experiments/E062_stress_maps/lean_probe/probe.json"
rows = json.loads(out.read_text()) if out.exists() else []
st.fa.ensure_local_rival_lib()
for tag, scen, rep in MAPS:
    for arm, extra in ARMS:
        r = st._run((tag, scen, rep, 4, CHAMPION[0], {**CHAMPION[1], "threads": 8, **extra}, "moderate", "strong"))
        r["arm"] = arm
        rows.append(r)
        out.write_text(json.dumps(rows, indent=1))
        o = r["teams"][0]
        b = max(r["teams"][1:], key=st.fa._key)
        print(f"{r['instance']:26s} {arm:5s} #{r['rank']} ours={o['cumulative']}/{o['servings']} "
              f"rival={b['cumulative']}/{b['servings']} daily={o['daily_types']}", flush=True)
