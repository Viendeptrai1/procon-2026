"""E061 no-harm gate (PROTOCOL.md, amendment of 2026-12-09): blocks `nhweak` and `nhfuel`, deep vs v521.

Usage: python3 experiments/E061_deep_big_maps/noharm_check.py experiments/E061_deep_big_maps/noharm
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def key(t: dict) -> tuple:
    return (t["distinct"], t["cumulative"], t["servings"])


def ok_row(o: dict) -> bool:
    return o["valid"] and not o["fallback_days"] and not o["capped_days"]


def main(d: Path) -> int:
    verdict = True
    for block in ("nhweak", "nhfuel"):
        fb, fc = d / f"v521_{block}.json", d / f"deep_{block}.json"
        if not (fb.exists() and fc.exists()):
            print(f"{block}: missing results -> FAIL")
            verdict = False
            continue
        b = {r["instance"]: r for r in json.loads(fb.read_text())["rows"]}
        c = {r["instance"]: r for r in json.loads(fc.read_text())["rows"]}
        ks = sorted(b.keys() & c.keys())
        valid = all(ok_row(b[k]["teams"][0]) and ok_row(c[k]["teams"][0]) for k in ks)
        dc1 = sum(c[k]["teams"][0]["distinct"] - b[k]["teams"][0]["distinct"] for k in ks)
        dc2 = sum(c[k]["teams"][0]["cumulative"] - b[k]["teams"][0]["cumulative"] for k in ks)
        dc3 = sum(c[k]["teams"][0]["servings"] - b[k]["teams"][0]["servings"] for k in ks)
        w = sum(key(c[k]["teams"][0]) > key(b[k]["teams"][0]) for k in ks)
        l_ = sum(key(c[k]["teams"][0]) < key(b[k]["teams"][0]) for k in ks)
        top_b = sum(b[k]["rank"] == 1 for k in ks)
        top_c = sum(c[k]["rank"] == 1 for k in ks)
        c2_short = sum(b[k]["teams"][0]["cumulative"] < b[k]["brands"] * len(b[k]["day_steps"]) for k in ks)
        gates = [("NH-1 valid, no fallback/capped", valid), ("NH-2 sum dC1 >= 0 and sum dC2 >= 0", dc1 >= 0 and dc2 >= 0),
                 ("NH-3 W >= L", w >= l_)]
        print(f"\n{block}: pairs={len(ks)} W/L/T={w}/{l_}/{len(ks) - w - l_} dC1={dc1:+d} dC2={dc2:+d} dC3={dc3:+d} "
              f"#1 {top_b}->{top_c}; v521 below the C2 ceiling on {c2_short}/{len(ks)} maps")
        for name, ok in gates:
            print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
        verdict &= all(ok for _, ok in gates) and len(ks) == 24
    print(f"\nNO-HARM VERDICT: {'PASS' if verdict else 'FAIL'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "experiments/E061_deep_big_maps/noharm")))
