#!/usr/bin/env python3
"""E071 gate (PROTOCOL.md): A = v5.2.1, C = v5.3-A full on v5.2.1; blocks R1S, R1W, R2, F."""
from __future__ import annotations
import json, math
from pathlib import Path

RES = Path(__file__).resolve().parent / "results"
BLOCKS = ["R1S", "R1W", "R2", "F"]
key = lambda t: (t["distinct"], t["cumulative"], t["servings"])


def sign_p(w, l):
    n = w + l
    return sum(math.comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0


def load(label):
    return {r["instance"]: r for r in json.loads((RES / f"{label}.json").read_text())["rows"]}


ok_all, W, L = True, 0, 0
for blk in BLOCKS:
    try:
        a, c = load(f"{blk}_A"), load(f"{blk}_C")
    except FileNotFoundError as e:
        print(f"{blk}: missing {e.filename}"); ok_all = False; continue
    names = sorted(set(a) & set(c))
    w = l = t = dc1 = dc2 = dc3 = r1a = r1c = unsafe = 0
    mx = {"A": 0.0, "C": 0.0}
    for n in names:
        x, y = a[n]["teams"][0], c[n]["teams"][0]
        dc1 += y["distinct"] - x["distinct"]; dc2 += y["cumulative"] - x["cumulative"]; dc3 += y["servings"] - x["servings"]
        r1a += a[n]["rank"] == 1; r1c += c[n]["rank"] == 1
        w += key(y) > key(x); l += key(y) < key(x); t += key(y) == key(x)
        for arm, r in (("A", a[n]), ("C", c[n])):
            o = r["teams"][0]
            mx[arm] = max(mx[arm], o["max_day_sec"] / r["day_seconds"])
            unsafe += (not o["valid"]) or o["fallback_days"] > 0 or o["max_day_sec"] > 0.5 * r["day_seconds"]
    ok = l <= w and dc1 >= 0 and dc2 >= 0 and unsafe == 0
    ok_all &= ok; W += w; L += l
    print(f"{blk}: pairs={len(names)} W/L/T={w}/{l}/{t} dC1={dc1:+d} dC2={dc2:+d} dC3={dc3:+d} #1 {r1a}->{r1c} "
          f"maxday/limit A={mx['A']:.2f} C={mx['C']:.2f} unsafe={unsafe} -> {'PASS' if ok else 'FAIL'}")
p = sign_p(W, L)
ok_all &= W > L and p <= 0.05
print(f"TOTAL: W/L={W}/{L} p={p:.3f}")
print(f"VERDICT: {'C qualifies (ask the user)' if ok_all else 'KEEP v5.2.1'}")
