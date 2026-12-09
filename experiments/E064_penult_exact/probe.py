#!/usr/bin/env python3
"""E064 diagnostic probe (not a gate): on the E062 P1 V1_vhard rep-2 maps (final day 64 steps; C2 lost in 4 of 5
scenarios), does penult_iters recover the final-day types, across seeds 0-2, and how long does the day take?"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import stress_arena as st
from run_lab import CHAMPION

MAPS = [("V1_vhard", s, 2) for s in ("fuel_low", "base", "start_close", "spots_far", "brands_unique")]
ARMS = [(f"penult_s{k}", {"seed": k, "penult_iters": 2000, "penult_beam": 300}) for k in (0, 1, 2)]

out = ROOT / "experiments/E064_penult_exact/probe/probe.json"
rows = json.loads(out.read_text()) if out.exists() else []
done = {(r["arm"], r["instance"]) for r in rows}
st.fa.ensure_local_rival_lib()
for tag, scen, rep in MAPS:
    for arm, extra in ARMS:
        name = f"ST_{tag}_{scen}_{rep:02d}"
        if (arm, name) in done:
            continue
        params = {**CHAMPION[1], "threads": 8, **extra}
        r = st._run((tag, scen, rep, 4, CHAMPION[0], params, "moderate", "strong"))
        r["arm"] = arm
        rows.append(r)
        out.write_text(json.dumps(rows, indent=1))
        o = r["teams"][0]
        b = max(r["teams"][1:], key=st.fa._key)
        print(f"{name:30s} {arm:9s} #{r['rank']} ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
              f"rival={b['distinct']}/{b['cumulative']}/{b['servings']} daily={o['daily_types']} "
              f"maxD={o['max_day_sec']}s", flush=True)
