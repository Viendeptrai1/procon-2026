#!/usr/bin/env python3
"""E065: oracle arm vs the E063 champion arms on the same maps; prints the decision of PROTOCOL.md."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHAMP = HERE.parent / "E063_short_day_boost" / "results"
# Modal arms (amendment 2026-12-09): the champion G1 arm is E067's g1_champ_modal (same maps, same config).
MODAL = {"g1": (HERE.parent / "E067_v53A_on_v521" / "results" / "g1_champ_modal.json",
                HERE / "results" / "g1_oracle_modal.json"),
         "g3": (HERE / "results" / "g3_champ_modal.json", HERE / "results" / "g3_oracle_modal.json")}


def load(path):
    return {r["instance"]: r for r in json.loads(path.read_text())["rows"]}


def key(t):
    return (t["distinct"], t["cumulative"], t["servings"])


tot = {"w": 0, "l": 0, "t": 0, "dc1": 0, "dc2": 0, "dc3": 0, "c3": 0}
for tag in ("g1", "g3"):
    if MODAL[tag][1].exists():
        base, cand = load(MODAL[tag][0]), load(MODAL[tag][1])
    else:
        base, cand = load(CHAMP / f"{tag}_champ.json"), load(HERE / "results" / f"{tag}_oracle.json")
    names = sorted(set(base) & set(cand))
    w = l = t = dc1 = dc2 = dc3 = c3 = r1b = r1c = 0
    for n in names:
        a, b = base[n]["teams"][0], cand[n]["teams"][0]
        dc1 += b["distinct"] - a["distinct"]
        dc2 += b["cumulative"] - a["cumulative"]
        dc3 += b["servings"] - a["servings"]
        c3 += a["servings"]
        r1b += base[n]["rank"] == 1
        r1c += cand[n]["rank"] == 1
        w += key(b) > key(a)
        l += key(b) < key(a)
        t += key(b) == key(a)
    print(f"{tag}: pairs={len(names)} W/L/T={w}/{l}/{t} dC1={dc1:+d} dC2={dc2:+d} dC3={dc3:+d} "
          f"({100 * dc3 / max(1, c3):+.2f}%) #1 {r1b}->{r1c}")
    for k, v in (("w", w), ("l", l), ("t", t), ("dc1", dc1), ("dc2", dc2), ("dc3", dc3), ("c3", c3)):
        tot[k] += v
pct = 100 * tot["dc3"] / max(1, tot["c3"])
high = tot["w"] - tot["l"] >= 7 and (pct >= 0.5 or tot["dc2"] >= 3)
print(f"total: W/L/T={tot['w']}/{tot['l']}/{tot['t']} dC1={tot['dc1']:+d} dC2={tot['dc2']:+d} "
      f"dC3={tot['dc3']:+d} ({pct:+.2f}%)")
print(f"VERDICT: {'HIGH CEILING -> E066' if high else 'LOW CEILING -> skip E066, robust rollout'}")
