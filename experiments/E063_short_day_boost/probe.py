#!/usr/bin/env python3
"""E063 diagnostic probe (not a gate): on the E062 P1 maps where v5.2.1 lost C2, does another seed of the champion,
or short_boost, recover the type? Search variance vs a systematic gap."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import stress_arena as st
from run_lab import CHAMPION

MAPS = [("V1_hard", "base", 3), ("V1_vhard", "base", 3), ("V1_vhard", "fuel_low", 2), ("V1_hard", "fuel_low", 3),
        ("V1_hard", "road_poor", 3), ("V1_vhard", "start_close", 2)]
ARMS = [("seed1", {"seed": 1}), ("seed2", {"seed": 2}), ("boost", {"seed": 0, "short_boost": 1.5})]

out = ROOT / "experiments/E063_short_day_boost/probe/probe.json"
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
        print(f"{name:30s} {arm:6s} #{r['rank']} ours={o['distinct']}/{o['cumulative']}/{o['servings']} "
              f"rival={b['distinct']}/{b['cumulative']}/{b['servings']} daily={o['daily_types']}", flush=True)
