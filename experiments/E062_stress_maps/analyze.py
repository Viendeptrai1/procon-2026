#!/usr/bin/env python3
"""E062: per-scenario weakness flags (W1-W5 of PROTOCOL.md) and per-cell descriptive table."""

from __future__ import annotations

import json
import sys
from collections import defaultdict


def key(t):
    return (t["distinct"], t["cumulative"], t["servings"])


def stats(rows):
    n = len(rows)
    o = [r["teams"][0] for r in rows]
    best = [max(r["teams"][1:], key=key) for r in rows]
    lose12 = sum(1 for a, b in zip(o, best) if (a["distinct"], a["cumulative"]) < (b["distinct"], b["cumulative"]))
    return {
        "n": n,
        "r1": sum(r["rank"] == 1 for r in rows),
        "top2": sum(r["rank"] <= 2 for r in rows),
        "avg_rank": sum(r["rank"] for r in rows) / n,
        "unsafe": sum((not a["valid"]) or a["fallback_days"] > 0 or a["max_day_sec"] > 0.5 * r["day_seconds"]
                      for a, r in zip(o, rows)),
        "max_day": max(a["max_day_sec"] for a in o),
        "lose12": lose12,
        "c2_gap": sum(r["cumulative_bound"] - a["cumulative"] for a, r in zip(o, rows)) / n,
        "c3_vs_rival": 100 * sum(a["servings"] / max(1, b["servings"]) for a, b in zip(o, best)) / n,
        "c3_vs_bound": 100 * sum(a["servings"] / max(1, r["servings_bound"]) for a, r in zip(o, rows)) / n,
        "rival_vs_bound": 100 * sum(b["servings"] / max(1, r["servings_bound"]) for b, r in zip(best, rows)) / n,
        "dc1": sum(a["distinct"] - b["distinct"] for a, b in zip(o, best)),
        "dc2": sum(a["cumulative"] - b["cumulative"] for a, b in zip(o, best)),
        "dc3": sum(a["servings"] - b["servings"] for a, b in zip(o, best)),
    }


def main() -> None:
    data = json.load(open(sys.argv[1]))
    rows = data["rows"]
    by_s = defaultdict(list)
    for r in rows:
        by_s[r["scenario"]].append(r)
    if "base" not in by_s:
        raise SystemExit("no base rows")
    base = stats(by_s["base"])
    print(f"# {data['label']} ({data['git']}, field={data['field']}, {len(rows)} matches)\n")
    print("| Kịch bản | n | #1 | top2 | hạng TB | ΔC1 | ΔC2 | ΔC3 | thua C1/C2 | C3/đối thủ % | C3/trần % "
          "| đối thủ/trần % | trần C2 − ta | giây max | cờ |")
    print("|---|" + "---:|" * 14 + "---|")
    order = ["base"] + sorted(s for s in by_s if s != "base")
    for s in order:
        st = stats(by_s[s])
        n = st["n"]
        flags = []
        if st["unsafe"]:
            flags.append("W1")
        if s != "base":
            if base["r1"] / base["n"] - st["r1"] / n >= 1 / 3 or st["avg_rank"] - base["avg_rank"] >= 0.5:
                flags.append("W2")
            if base["c3_vs_rival"] - st["c3_vs_rival"] >= 2:
                flags.append("W4")
            if (base["c3_vs_bound"] - st["c3_vs_bound"]) - (base["rival_vs_bound"] - st["rival_vs_bound"]) >= 2:
                flags.append("W5")
        if st["lose12"] >= n / 4:
            flags.append("W3")
        print(f"| {s} | {n} | {st['r1']} | {st['top2']} | {st['avg_rank']:.2f} | {st['dc1']:+d} | {st['dc2']:+d} "
              f"| {st['dc3']:+d} | {st['lose12']} | {st['c3_vs_rival']:.1f} | {st['c3_vs_bound']:.1f} "
              f"| {st['rival_vs_bound']:.1f} | {st['c2_gap']:.1f} | {st['max_day']:.1f} | {' '.join(flags) or '—'} |")

    print("\n## Từng ô (profile × kịch bản): #1/n, ΔC3 tổng, thua C1/C2\n")
    profiles = sorted({r["profile"] for r in rows})
    print("| Kịch bản | " + " | ".join(profiles) + " |")
    print("|---|" + "---|" * len(profiles))
    for s in order:
        cells = []
        for p in profiles:
            sub = [r for r in by_s[s] if r["profile"] == p]
            if not sub:
                cells.append("")
                continue
            st = stats(sub)
            cells.append(f"{st['r1']}/{st['n']} {st['dc3']:+d}" + (f" L{st['lose12']}" if st["lose12"] else ""))
        print(f"| {s} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
