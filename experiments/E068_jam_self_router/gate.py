#!/usr/bin/env python3
"""E068 gate (PROTOCOL.md): champion vs jam_self per map in blocks T, B, W, F; prints VERDICT."""
import json
import math
from pathlib import Path

RES = Path(__file__).resolve().parent / "results"


def load(label):
    return {r["instance"]: r for r in json.loads((RES / f"{label}.json").read_text())["rows"]}


def key(t):
    return (t["distinct"], t["cumulative"], t["servings"])


def sign_p(w, l):
    n = w + l
    return sum(math.comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0


ok_all = True
for tag in ("T", "B", "W", "F"):
    try:
        a, b = load(f"{tag}_champ"), load(f"{tag}_jam")
    except FileNotFoundError as e:
        print(f"{tag}: missing {e.filename}")
        ok_all = False
        continue
    names = sorted(set(a) & set(b))
    w = l = t = dc1 = dc2 = dc3 = unsafe = r1a = r1b = 0
    for n in names:
        x, y = a[n]["teams"][0], b[n]["teams"][0]
        dc1 += y["distinct"] - x["distinct"]
        dc2 += y["cumulative"] - x["cumulative"]
        dc3 += y["servings"] - x["servings"]
        r1a += a[n]["rank"] == 1
        r1b += b[n]["rank"] == 1
        w, l, t = w + (key(y) > key(x)), l + (key(y) < key(x)), t + (key(y) == key(x))
        for r in (a[n], b[n]):
            o = r["teams"][0]
            unsafe += (not o["valid"]) or o["fallback_days"] > 0 or o["max_day_sec"] > 0.5 * r["day_seconds"]
    p = sign_p(w, l)
    if tag == "T":
        ok = dc1 >= 0 and dc2 > 0 and w > l and p <= 0.10
    elif tag in ("B", "W"):
        ok = dc1 >= 0 and dc2 >= 0 and w >= l
    else:
        ok = dc1 >= 0 and dc2 >= 0
    ok = ok and unsafe == 0 and len(names) > 0
    ok_all &= ok
    print(f"{tag}: pairs={len(names)} W/L/T={w}/{l}/{t} p={p:.3f} dC1={dc1:+d} dC2={dc2:+d} dC3={dc3:+d} "
          f"#1 {r1a}->{r1b} unsafe={unsafe} -> {'PASS' if ok else 'FAIL'}")
print(f"VERDICT: {'ACCEPT' if ok_all else 'REJECT'}")
