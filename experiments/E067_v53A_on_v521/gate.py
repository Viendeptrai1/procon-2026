#!/usr/bin/env python3
"""E067 gate (PROTOCOL.md): champion (E063 results) vs v5.3-A arm; argv: blocks to score (default all)."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
CHAMP = HERE.parent / "E063_short_day_boost" / "results"
BLOCKS = [("G1", "g1"), ("G2", "g2"), ("G3", "g3")]


def load(label: str, d: Path = RES) -> dict:
    return {r["instance"]: r for r in json.loads((d / f"{label}.json").read_text())["rows"]}


def key(t: dict) -> tuple:
    return (t["distinct"], t["cumulative"], t["servings"])


def sign_p(w: int, l: int) -> float:
    n = w + l
    return sum(math.comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0


def main() -> None:
    ok_all = True
    want = set(sys.argv[1:]) or {b for b, _ in BLOCKS}
    for block, tag in [x for x in BLOCKS if x[0] in want]:
        try:
            base, cand = load(f"{tag}_champ", CHAMP if tag != "g2" else RES), load(f"{tag}_arch")
        except FileNotFoundError as e:
            print(f"{block}: missing {e.filename}")
            ok_all = False
            continue
        names = sorted(set(base) & set(cand))
        w = l = t = dc1 = dc2 = dc3 = r1b = r1c = unsafe = 0
        per_prof: dict[str, list[int]] = {}
        for n in names:
            a, b = base[n]["teams"][0], cand[n]["teams"][0]
            dc1 += b["distinct"] - a["distinct"]
            dc2 += b["cumulative"] - a["cumulative"]
            dc3 += b["servings"] - a["servings"]
            r1b += base[n]["rank"] == 1
            r1c += cand[n]["rank"] == 1
            res = 1 if key(b) > key(a) else -1 if key(b) < key(a) else 0
            w, l, t = w + (res > 0), l + (res < 0), t + (res == 0)
            pp = per_prof.setdefault(cand[n]["profile"], [0, 0, 0, 0])
            pp[0 if res > 0 else 1 if res < 0 else 2] += 1
            pp[3] += b["servings"] - a["servings"]
            for r in (base[n], cand[n]):
                o = r["teams"][0]
                unsafe += (not o["valid"]) or o["fallback_days"] > 0 or o["max_day_sec"] > 0.5 * r["day_seconds"]
        p = sign_p(w, l)
        if block == "G1":
            ok = dc1 >= 0 and dc2 >= 0 and w > l and p <= 0.10 and r1c >= r1b
        elif block == "G2":
            ok = dc1 >= 0 and dc2 >= 0 and w >= l
        else:
            ok = dc1 >= 0 and dc2 >= 0
        ok = ok and unsafe == 0
        ok_all &= ok
        print(f"{block}: pairs={len(names)} W/L/T={w}/{l}/{t} p={p:.3f} dC1={dc1:+d} dC2={dc2:+d} dC3={dc3:+d} "
              f"#1 {r1b}->{r1c} unsafe={unsafe} -> {'PASS' if ok else 'FAIL'}")
        for prof, (pw, pl, pt, pc3) in sorted(per_prof.items()):
            print(f"    {prof:9s} W/L/T={pw}/{pl}/{pt} dC3={pc3:+d}")
    print(f"VERDICT: {'ACCEPT' if ok_all else 'REJECT'}")


if __name__ == "__main__":
    main()
