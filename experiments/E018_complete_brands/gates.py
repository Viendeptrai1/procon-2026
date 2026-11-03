"""E018 gates: candidate (and the complete-only control) against the champion, mean of seeds, official order.

python experiments/E018_complete_brands/gates.py [--holdout]
"""
import json
import sys
from math import comb
from pathlib import Path

E = Path(__file__).resolve().parent / "results"
CH, N, CTRL = "planner_e015c_roll3_admit", "planner_e018_complete_mobile", "planner_e018_complete"
PREFIX = {"dev": ("DEV_A", "DEV_B"), "holdout": ("HO_A", "HO_B"), "mock": ("",), "practice": ("",)}


def load(set_name, label):
    path = E / f"{set_name}__{label}.json"
    return json.loads(path.read_text())["records"] if path.exists() else None


def means(records, prefixes):
    out = {}
    for r in records:
        if r["instance"].startswith(prefixes):
            out.setdefault(r["instance"], []).append(r)
    return {k: tuple(sum(r[c] for r in v) / len(v) for c in ("distinct", "cumulative", "servings")) for k, v in out.items()}


def sign_p(w, l):
    n = w + l
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2 ** n)


def compare(set_name, label):
    base, cand = load(set_name, CH), load(set_name, label)
    if base is None or cand is None:
        print(f"{set_name} {label}: missing results")
        return None
    a, c = means(base, PREFIX[set_name]), means(cand, PREFIX[set_name])
    w = sorted(n for n in a if c[n] > a[n])
    l = sorted(n for n in a if c[n] < a[n])
    lost12 = sorted(n for n in a if c[n][:2] < a[n][:2])
    won12 = sorted(n for n in a if c[n][:2] > a[n][:2])
    recs = [r for r in cand if r["instance"].startswith(PREFIX[set_name])]
    days = sum(r["days"] for r in recs)
    print(f"{set_name} {label}: W {len(w)} / L {len(l)} / T {len(a) - len(w) - len(l)} (sign p = {sign_p(len(w), len(l)):.4f});"
          f" criteria 1-2 lost {lost12 or 'none'}, won {won12 or 'none'}")
    print(f"  valid {sum(r['valid'] for r in recs)}/{len(recs)}; capped_days {sum(r['capped_days'] for r in recs)};"
          f" skipped_starts {sum(r['skipped_starts'] for r in recs)}; depot_fallback_days"
          f" {sum(r['depot_fallback_days'] for r in recs)}/{days}; extra_plans {sum(r.get('extra_plans', 0) for r in recs)};"
          f" longest day {max(r['runtime_max_day'] / r['day_seconds_min'] for r in recs):.2f} daySeconds")
    for n in sorted(set(w) | set(l)):
        print(f"  {n}: {a[n][0]:.2f}/{a[n][1]:.2f}/{a[n][2]:.1f} -> {c[n][0]:.2f}/{c[n][1]:.2f}/{c[n][2]:.1f}")
    return len(w), len(l), lost12, won12


if __name__ == "__main__":
    sets = ["holdout"] if "--holdout" in sys.argv else ["dev", "mock", "practice"]
    for s in sets:
        compare(s, N)
    if "--holdout" not in sys.argv:
        print("--- control (report only)")
        for s in ("dev", "mock"):
            compare(s, CTRL)
