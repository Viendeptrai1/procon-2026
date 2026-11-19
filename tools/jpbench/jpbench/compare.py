"""Summaries and paired comparisons of result JSONs (ours or jpbench's), same rules as run_lab.py compare.

  PYTHONPATH=<repo>:. python -m jpbench.compare refs/e019.json results/akashi_v3_seed0.json results/sendai_v3_seed0.json

The first file is the baseline; each other file is compared with it per instance (lexicographic order:
distinct, cumulative daily types, servings) with a sign test."""

from __future__ import annotations

import json
import sys
from collections import defaultdict

from src.lab.compare import compare, format_comparison


def _summary(res: dict) -> str:
    recs = res["records"]
    n = len(recs) or 1
    by = defaultdict(list)
    for r in recs:
        by[r.get("scenario", "-")].append(r)

    def line(rs, tag):
        k = len(rs) or 1
        return (f"  {tag:<8} n={len(rs):3d}  distinct/brands={sum(r['distinct'] / r['brands_total'] for r in rs) / k:.3f}  "
                f"cumulative/ceiling={sum(r['cumulative'] / r['cumulative_ceiling'] for r in rs) / k:.3f}  "
                f"servings/bound={sum(r['servings'] / max(1, r['servings_bound']) for r in rs) / k:.3f}  "
                f"servings={sum(r['servings'] for r in rs)}")
    out = [f"[{res.get('label', res.get('solver'))}] set={res.get('set')} ({res.get('set_fingerprint')}) runs={len(recs)}",
           line(recs, "all")]
    out += [line(rs, s) for s, rs in sorted(by.items())]
    extra = [r for r in recs if "repaired_days" in r]
    if extra:
        out.append(f"  VN repair: repaired_days={sum(r['repaired_days'] for r in extra)} "
                   f"wait_days={sum(r.get('invalid_days', 0) + r.get('late_days', 0) for r in extra)} "
                   f"matches_touched={sum(1 for r in extra if r.get('repair_log'))}/{len(extra)}")
    return "\n".join(out)


def main(argv=None) -> int:
    files = (argv or sys.argv[1:])
    if not files:
        print(__doc__)
        return 2
    res = [json.load(open(f, encoding="utf-8")) for f in files]
    for r in res:
        print(_summary(r))
    base = res[0]
    for cand in res[1:]:
        names = {r["instance"] for r in base["records"]} & {r["instance"] for r in cand["records"]}
        b = {**base, "records": [r for r in base["records"] if r["instance"] in names]}
        c = {**cand, "records": [r for r in cand["records"] if r["instance"] in names], "partial": False}
        b.pop("partial", None)
        # compare only the common instances: a subset run carries a "-partial" fingerprint
        fp = str(b.get("set_fingerprint", "")).replace("-partial", "")
        b["set_fingerprint"] = c["set_fingerprint"] = fp
        cmp = compare(b, c)
        print()
        print(f"== {base.get('label')} -> {cand.get('label')} on {len(names)} common instances: "
              f"W {cmp['wins']} / L {cmp['losses']} / T {cmp['ties']}  p={cmp.get('p_value', cmp.get('p', '-'))}")
        if "--table" in (argv or sys.argv):
            print(format_comparison(cmp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
