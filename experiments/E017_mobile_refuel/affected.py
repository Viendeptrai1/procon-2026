"""E017 gates: split instances into affected (some day has more steps than 1.3 x fuelLimits) and not,
then compare champion and candidate on each part under the official ranking (mean of seeds).

python experiments/E017_mobile_refuel/affected.py [--holdout]
"""
import json
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.lab.instances import load_set  # noqa: E402

GATE = 1.3
E = ROOT / "experiments" / "E017_mobile_refuel" / "results"
CH, N = "planner_e015c_roll3_admit", "planner_e017_mobile13"


def means(path):
    out = {}
    for r in json.loads(path.read_text())["records"]:
        out.setdefault(r["instance"], []).append(r)
    return {k: tuple(sum(r[c] for r in v) / len(v) for c in ("distinct", "cumulative", "servings")) for k, v in out.items()}


def sign_p(w, l):
    n = w + l
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2 ** n)


def split(set_name, prefixes):
    inst = {n: b for n, b, t in load_set(set_name)[0] if n.startswith(prefixes)}
    hit = {n for n, b in inst.items() if any(s > GATE * b.fuel_limits for s in b.day_steps)}
    a, c = means(E / f"{set_name}__{CH}.json"), means(E / f"{set_name}__{N}.json")
    w = sorted(n for n in hit if c[n] > a[n])
    l = sorted(n for n in hit if c[n] < a[n])
    changed = sorted(n for n in inst if n not in hit and c[n] != a[n])
    print(f"{set_name}: {len(hit)} affected of {len(inst)}: W {len(w)} / L {len(l)} / T {len(hit) - len(w) - len(l)}"
          f" (sign p = {sign_p(len(w), len(l)):.4f}); unaffected but changed: {changed or 'none'}")
    for n in sorted(hit):
        print(f"  {n}: servings {a[n][2]:.1f} -> {c[n][2]:.1f}, daily types {a[n][1]:.2f} -> {c[n][1]:.2f}")
    return len(w), len(l), changed


if __name__ == "__main__":
    w1, l1, ch1 = split("dev", ("DEV_A", "DEV_B"))
    if "--holdout" in sys.argv:
        w2, l2, ch2 = split("holdout", ("HO_A", "HO_B"))
        print(f"dev + holdout affected: W {w1 + w2} / L {l1 + l2}, sign p = {sign_p(w1 + w2, l1 + l2):.4f}")
