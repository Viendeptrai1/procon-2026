"""E060 analysis (TASK.md step 5): per-config tables, paired comparison against v521, V3_hard loss breakdown.

Usage: python3 experiments/E060_final_arena/analyze.py
v521_sab was stopped after 22 matches (identical to v521 so far) and its last two maps were rerun as
v521_sab_tail; sab rows for the first 22 maps are rebuilt from v521_sab.log (summary fields only).
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

R = Path(__file__).resolve().parent / "results"
LINE = re.compile(r"\s*(FA_\S+)\s+N(\d+).*#(\d+)\s+by=(\S+)\s+ours=(\d+)/(\d+)/(\d+) best_rival=(\S+) "
                  r"(\d+)/(\d+)/(\d+) maxD=([\d.]+)s")


def key(t: dict) -> tuple:
    return (t["distinct"], t["cumulative"], t["servings"])


def rows_from_json(name: str) -> dict:
    return {r["instance"]: r for r in json.loads((R / name).read_text())["rows"]}


def rows_from_log(name: str) -> dict:
    out = {}
    for line in (R / name).read_text().splitlines():
        m = LINE.match(line)
        if m:
            ours = {"distinct": int(m[5]), "cumulative": int(m[6]), "servings": int(m[7]), "valid": True,
                    "max_day_sec": float(m[12]), "fallback_days": 0}
            out[m[1]] = {"instance": m[1], "rank": int(m[3]), "decided_by": m[4], "teams": [ours]}
    return out


def prof(inst: str) -> str:
    return inst[len("FA_"):].rsplit("_", 1)[0]


def table(label: str, rows: dict) -> None:
    for p in sorted({prof(k) for k in rows}) + ["all"]:
        rs = [r for k, r in rows.items() if p == "all" or prof(k) == p]
        o = [r["teams"][0] for r in rs]
        n = len(rs)
        print(f"| {label} | {p} | {n} | {sum(x['valid'] for x in o)}/{n} | {sum(r['rank'] == 1 for r in rs)} | "
              f"{sum(r['rank'] <= 2 for r in rs)} | {sum(r['rank'] <= 5 for r in rs)} | "
              f"{sum(r['rank'] for r in rs) / n:.2f} | {dict(Counter(r['decided_by'] for r in rs))} | "
              f"{max(x['max_day_sec'] for x in o):.2f} | {sum(x.get('fallback_days', 0) for x in o)} |")


def paired(label: str, base: dict, cand: dict) -> None:
    for p in sorted({prof(k) for k in cand}):
        ks = sorted(k for k in cand if prof(k) == p and k in base)
        better = sum(cand[k]["rank"] < base[k]["rank"] for k in ks)
        worse = sum(cand[k]["rank"] > base[k]["rank"] for k in ks)
        w = sum(key(cand[k]["teams"][0]) > key(base[k]["teams"][0]) for k in ks)
        l_ = sum(key(cand[k]["teams"][0]) < key(base[k]["teams"][0]) for k in ks)
        dc2 = sum(cand[k]["teams"][0]["cumulative"] - base[k]["teams"][0]["cumulative"] for k in ks)
        dc3 = [cand[k]["teams"][0]["servings"] - base[k]["teams"][0]["servings"] for k in ks]
        print(f"| {label} | {p} | {len(ks)} | {better} / {worse} | {w} / {l_} | {dc2:+d} | {sum(dc3):+d} | "
              f"{' '.join(f'{x:+d}' for x in dc3)} |")


def v3_hard_losses(label: str, rows: dict) -> None:
    print(f"\n### {label}: V3_hard, C2 ceiling and where we lose to the best rival\n")
    print("| map | ceiling C2 | ours C1/C2/C3 | best rival | rank | gap C3 | days we lose servings to best rival (Δ) |")
    print("|---|---|---|---|---|---|---|")
    for k in sorted(k for k in rows if prof(k) == "V3_hard"):
        r = rows[k]
        o = r["teams"][0]
        best = max(r["teams"][1:], key=key)
        ceil = r["brands"] * len(r["day_steps"])
        lost = [f"d{i + 1} {a - b:+d}" for i, (a, b) in enumerate(zip(o["daily_servings"], best["daily_servings"]))
                if a < b]
        lost_types = [f"d{i + 1}" for i, (a, b) in enumerate(zip(o["daily_types"], best["daily_types"])) if a < b]
        print(f"| {k} | {ceil} | {o['distinct']}/{o['cumulative']}/{o['servings']} | {best['solver']} "
              f"{best['distinct']}/{best['cumulative']}/{best['servings']} | #{r['rank']} | "
              f"{o['servings'] - best['servings']:+d} | {', '.join(lost) or '-'}"
              f"{' (types: ' + ', '.join(lost_types) + ')' if lost_types else ''} |")


def per_rival(rows: dict) -> None:
    print("\n### v521 against each rival seat (C1, C2, C3 lexicographic), all 24 maps\n")
    print("| rival | W / L / T | ΔC3 total |")
    print("|---|---|---|")
    stats: dict[str, list[int]] = {}
    for r in rows.values():
        o = r["teams"][0]
        for i, t in enumerate(r["teams"][1:], 1):
            s = stats.setdefault(f"{i}:{t['solver']}", [0, 0, 0, 0])
            s[0 if key(o) > key(t) else 1 if key(o) < key(t) else 2] += 1
            s[3] += o["servings"] - t["servings"]
    for name, (w, l_, t, d) in stats.items():
        print(f"| {name} | {w} / {l_} / {t} | {d:+d} |")


def main() -> None:
    v521 = rows_from_json("v521.json")
    deep = rows_from_json("v521_deep.json")
    sab = rows_from_log("v521_sab.log")
    if (R / "v521_sab_tail.json").exists():
        sab.update(rows_from_json("v521_sab_tail.json"))
    print("## (a) Per configuration\n")
    print("| config | profile | n | valid | #1 | top 2 | top 5 | avg rank | decided_by | max_day_sec | fallback |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for label, rows in (("v521", v521), ("v521_deep", deep), ("v521_sab", sab)):
        table(label, rows)
    print("\n## (b) Paired against v521 (same maps)\n")
    print("| config | profile | n | rank better / worse | (C1,C2,C3) W / L | ΔC2 | ΔC3 | ΔC3 per map |")
    print("|---|---|---|---|---|---|---|---|")
    paired("v521_deep", v521, deep)
    paired("v521_sab", v521, sab)
    print("\n## (c)")
    v3_hard_losses("v521", v521)
    v3_hard_losses("v521_deep", deep)
    per_rival(v521)


if __name__ == "__main__":
    main()
