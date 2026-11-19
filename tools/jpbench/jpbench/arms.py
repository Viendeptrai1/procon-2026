"""Map-level gates of the experiment PROTOCOLs: each arm against E019 (or another arm), same sets and seeds.

  PYTHONPATH=<repo>:. python3 -m jpbench.arms results/arms [--base results/e019] [--base-arm e033] [--only e035b]

Unit = map (instance), seeds merged by summing (C1, C2, C3) over seeds, then compared lexicographically.
Two-sided sign test over maps that differ. Also: invalid runs, maps with less C1, total C2 per tier,
slowest day as a share of daySeconds, and the noise reference E019 s0-2 vs s3-5 when both exist."""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
from collections import defaultdict


def sign_p(w: int, l: int) -> float:
    n = w + l
    if n == 0:
        return 1.0
    k = min(w, l)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def tier(name: str, set_name: str) -> str:
    if set_name in ("lowtune", "lowho"):
        return "LOW"
    m = re.match(r"[A-Z]+_([A-Z])", name)
    return m.group(1) if m else "?"


def load(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["records"]


def per_map(files: list[tuple[str, str]]) -> tuple[dict, dict]:
    """files: [(set, path)] -> {(set, map): [C1, C2, C3, n]}, stats"""
    agg: dict = defaultdict(lambda: [0, 0, 0, 0])
    st = {"invalid": 0, "runs": 0, "max_share": 0.0, "share_name": "", "bound": [], "c1": {}}
    for set_name, p in files:
        for r in load(p):
            key = (set_name, r["instance"])
            a = agg[key]
            a[0] += r["distinct"]; a[1] += r["cumulative"]; a[2] += r["servings"]; a[3] += 1
            st["runs"] += 1
            st["invalid"] += not r["valid"]
            share = r["runtime_max_day"] / max(1e-9, r.get("day_seconds_min") or 1e9)
            if share > st["max_share"]:
                st["max_share"], st["share_name"] = share, r["instance"]
            st["bound"].append(r["servings"] / max(1, r["servings_bound"]))
            st["c1"][(set_name, r["instance"], r.get("seed"), p)] = r["distinct"]
    return agg, st


def gate(base: dict, cand: dict, label: str) -> dict:
    common = sorted(set(base) & set(cand))
    w = l = t = 0
    c1_drop, c2_tier = [], defaultdict(int)
    for k in common:
        b, c = base[k], cand[k]
        if b[3] != c[3]:
            continue  # different number of seeds finished: skip until both are complete
        bt, ct = tuple(b[:3]), tuple(c[:3])
        w += ct > bt; l += ct < bt; t += ct == bt
        if c[0] < b[0]:
            c1_drop.append(k[1])
        c2_tier[tier(k[1], k[0])] += c[1] - b[1]
    return {"label": label, "maps": w + l + t, "W": w, "L": l, "T": t, "p": sign_p(w, l), "c1_drop": c1_drop,
            "c2_delta_by_tier": dict(c2_tier)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arms_dir")
    ap.add_argument("--base", default=None,
                    help="dir with <set>__e019__s<seed>.json (default: ../e019, or ../e028 from older runs)")
    ap.add_argument("--sets", default="dev,lowtune")
    ap.add_argument("--seeds", default="0,1,2,3,4,5")
    ap.add_argument("--base-arm", default=None, help="compare against this arm of arms_dir (e.g. e033) instead of E019")
    ap.add_argument("--only", default=None, help="comma-separated arms to report")
    a = ap.parse_args()
    root = os.path.dirname(os.path.abspath(a.arms_dir))
    bdir = a.base or next((os.path.join(root, d) for d in ("e019", "e028") if os.path.isdir(os.path.join(root, d))),
                          os.path.join(root, "e019"))
    sets, seeds = a.sets.split(","), a.seeds.split(",")
    if a.base_arm:
        bfiles = [(s, os.path.join(a.arms_dir, f"{a.base_arm}__{s}__s{x}.json")) for s in sets for x in seeds]
    else:
        bfiles = [(s, os.path.join(bdir, f"{s}__e019__s{x}.json")) for s in sets for x in seeds]
    bfiles = [(s, p) for s, p in bfiles if os.path.exists(p)]
    base, bst = per_map(bfiles)
    print(f"{a.base_arm or 'E019'} base: {len(bfiles)} files, {bst['runs']} runs, invalid {bst['invalid']}, "
          f"servings/bound {sum(bst['bound']) / max(1, len(bst['bound'])):.4f}, slowest day {bst['max_share']:.0%} "
          f"({bst['share_name']})")
    nfiles = [(s, os.path.join(bdir, f"{s}__e019__s{x}.json")) for s in sets for x in ("3", "4", "5")]
    nfiles = [(s, p) for s, p in nfiles if os.path.exists(p)]
    if not a.base_arm and seeds == ["0", "1", "2"] and len(nfiles) == len(bfiles) and nfiles:
        g = gate(base, per_map(nfiles)[0], "noise E019 s3-5 vs s0-2")
        print(f"  {g['label']}: {g['W']} W / {g['L']} L / {g['T']} T, p = {g['p']:.3f}  (what chance alone gives)")
    arms = sorted({os.path.basename(p).split("__")[0] for p in glob.glob(os.path.join(a.arms_dir, "*__*__s*.json"))})
    if a.only:
        arms = [x for x in arms if x in a.only.split(",")]
    for arm in arms:
        if arm == a.base_arm:
            continue
        cf = [(s, os.path.join(a.arms_dir, f"{arm}__{s}__s{x}.json")) for s in sets for x in seeds]
        cf = [(s, p) for s, p in cf if os.path.exists(p)]
        cand, cst = per_map(cf)
        g = gate(base, cand, arm)
        bnd = sum(cst["bound"]) / max(1, len(cst["bound"]))
        ok = (cst["invalid"] == 0 and not g["c1_drop"] and all(v >= 0 for v in g["c2_delta_by_tier"].values())
              and g["W"] > g["L"] and g["p"] <= 0.05 and g["W"] + g["L"] >= 8)
        verdict = "PASS dev gates" if ok else ("INCONCLUSIVE" if g["W"] + g["L"] < 8 else "FAIL")
        print(f"\n[{arm}] files {len(cf)}/{len(sets) * len(seeds)} runs {cst['runs']} invalid {cst['invalid']}")
        print(f"  maps {g['maps']}: {g['W']} W / {g['L']} L / {g['T']} T, two-sided p = {g['p']:.4f}")
        print(f"  C1 dropped on: {g['c1_drop'] or 'none'}")
        print(f"  C2 change by tier: {g['c2_delta_by_tier']}")
        print(f"  servings/bound {bnd:.4f} (base {sum(bst['bound']) / max(1, len(bst['bound'])):.4f}); "
              f"slowest day {cst['max_share']:.0%} of daySeconds ({cst['share_name']}; time gate is measured on the laptop)")
        print(f"  verdict: {verdict}")


if __name__ == "__main__":
    main()
