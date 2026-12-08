"""E061: paired gate of `deep` vs `v521` on fresh 32x32 maps (criteria fixed in PROTOCOL.md section 4).

Usage: python3 experiments/E061_deep_big_maps/analyze.py experiments/E061_deep_big_maps/results
Pairs <dir>/v521_<suffix>.json with <dir>/deep_<suffix>.json for every suffix present in both.
"""
from __future__ import annotations

import json
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from final_arena import PROFILES  # noqa: E402  (tag -> (..., day_seconds at index 3, ...))


def key(t: dict) -> tuple:
    return (t["distinct"], t["cumulative"], t["servings"])


def profile_of(instance: str) -> str:
    return instance[len("FA_"):].rsplit("_", 1)[0]


def sign_p(w: int, l: int) -> float:
    n = w + l
    return 1.0 if n == 0 else sum(comb(n, k) for k in range(w, n + 1)) / 2 ** n


def main(d: Path) -> int:
    pairs = []
    for base in sorted(d.glob("v521_*.json")):
        cand = d / base.name.replace("v521_", "deep_", 1)
        if not cand.exists():
            print(f"missing {cand.name}, skipped")
            continue
        b = {r["instance"]: r for r in json.loads(base.read_text())["rows"]}
        c = {r["instance"]: r for r in json.loads(cand.read_text())["rows"]}
        pairs += [(b[k], c[k]) for k in sorted(b.keys() & c.keys())]
    if not pairs:
        print("no pairs")
        return 1

    print(f"{'instance':16s} {'v521':>14s} {'deep':>14s} {'dC2':>4s} {'dC3':>4s} rank b->c  maxD(c)")
    per = {}
    w = l = t = 0
    d_c1_neg = 0
    sum_dc2 = sum_dc3 = 0
    top_b = top_c = 0
    valid_ok = True
    worst_ratio = 0.0
    for rb, rc in pairs:
        ob, oc = rb["teams"][0], rc["teams"][0]
        prof = profile_of(rb["instance"])
        day_sec = PROFILES[prof][3]
        for row, o in ((rb, ob), (rc, oc)):
            if not o["valid"] or o["fallback_days"] or o["capped_days"]:
                valid_ok = False
        worst_ratio = max(worst_ratio, oc["max_day_sec"] / day_sec)
        kb, kc = key(ob), key(oc)
        res = "W" if kc > kb else "L" if kc < kb else "T"
        w, l, t = w + (res == "W"), l + (res == "L"), t + (res == "T")
        d_c1_neg += oc["distinct"] < ob["distinct"]
        dc2, dc3 = oc["cumulative"] - ob["cumulative"], oc["servings"] - ob["servings"]
        sum_dc2 += dc2
        sum_dc3 += dc3
        top_b += rb["rank"] == 1
        top_c += rc["rank"] == 1
        p = per.setdefault(prof, {"W": 0, "L": 0, "T": 0, "dc3": 0, "top_b": 0, "top_c": 0, "rk_b": 0, "rk_c": 0, "n": 0})
        p[res] += 1
        p["dc3"] += dc3
        p["top_b"] += rb["rank"] == 1
        p["top_c"] += rc["rank"] == 1
        p["rk_b"] += rb["rank"]
        p["rk_c"] += rc["rank"]
        p["n"] += 1
        print(f"{rb['instance']:16s} {'/'.join(map(str, kb)):>14s} {'/'.join(map(str, kc)):>14s} "
              f"{dc2:+4d} {dc3:+4d}  #{rb['rank']}->#{rc['rank']}  {oc['max_day_sec']:.1f}s {res}")

    print("\nper profile:")
    for prof, p in sorted(per.items()):
        print(f"  {prof:9s} n={p['n']:2d} W/L/T={p['W']}/{p['L']}/{p['T']} dC3={p['dc3']:+d} "
              f"#1 {p['top_b']}->{p['top_c']} avg_rank {p['rk_b'] / p['n']:.2f}->{p['rk_c'] / p['n']:.2f}")

    pv = sign_p(w, l)
    gates = [
        ("1 valid, no fallback/capped days", valid_ok),
        ("2 no C1 loss and sum dC2 >= 0", d_c1_neg == 0 and sum_dc2 >= 0),
        ("3 W > L and sign p <= 0.05", w > l and pv <= 0.05),
        ("4 #1 count deep >= v521", top_c >= top_b),
        ("5 max day <= 50% daySeconds", worst_ratio <= 0.5),
    ]
    print(f"\npairs={len(pairs)} W/L/T={w}/{l}/{t} sign p={pv:.4f} sum dC2={sum_dc2:+d} sum dC3={sum_dc3:+d} "
          f"#1 {top_b}->{top_c} worst day {worst_ratio:.0%} of daySeconds")
    for name, ok in gates:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    verdict = all(ok for _, ok in gates)
    print(f"\nVERDICT: {'ACCEPT' if verdict else 'REJECT'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "experiments/E061_deep_big_maps/results")))
