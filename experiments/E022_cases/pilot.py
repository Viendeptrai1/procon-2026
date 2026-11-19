#!/usr/bin/env python3
"""E022 step 2: technical pilot of the case -> map generator.

    python experiments/E022_cases/pilot.py

Builds 12 cases chosen by a fixed rule (CASE_TO_MAP.md section 4), one map seed each, two traffic levels (quiet, mid):
data/instances/case_pilot/CASE_Kxxx_{quiet,mid}.json (24 files). Then (a) checks realized values against the case,
(b) measures the E021 features on the built maps and compares with the 12 real maps, (c) runs greedy_sf once on every
instance only to check that each one is playable. This is a technical check, not a statistical sample, and no ranking is made.
Writes results/pilot_report.json. No server, no heavy solver, no holdout.
"""
from __future__ import annotations
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.lab.benchmark import run_benchmark
from src.lab.case_generator import CaseNotRealizable, generate_case, wrap_real
from src.lab.instances import SETS, load_set, load_traffic
from src.lab.traffic import make_variant


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


design = _load(HERE / "design.py", "e022_design")
cov = _load(ROOT / "experiments" / "E021_coverage" / "coverage.py", "e021_coverage")
MAP_SEED = 0
GREEDY = ("greedy", {"refuel_policy": "need", "path_metric": "steps_fuel"})   # = label greedy_sf of E003c
LEVELS = ("quiet", "mid")


def select(cases):
    by_id = {c["id"]: c for c in cases}
    l1 = [next(c for c in cases if c["layer"] == "L1" and c["note"].endswith(n)) for n in ("questions:Q01", "mock:Q11")]
    l2 = [c for c in cases if c["layer"] == "L2"]
    pick = [
        next(c for c in l2 if {"sigma", "rho"} <= set(c["rounded_axes"])),
        next(c for c in l2 if c["rounded_axes"] == ["rho"]),
        next(c for c in l2 if c["note"] == "OFAT base A: days=4"),
        next(c for c in l2 if c["note"] == "OFAT base A: phi=3.0"),
    ]
    l3 = [c for c in cases if c["layer"] == "L3"]
    pick += [c for c in l3 if design.central(c)][:2]
    pick += [c for c in l3 if c["out_of_domain_axes"]][:2]
    l4 = [c for c in cases if c["layer"] == "L4"]
    pick += [l4[0], l4[-1]]
    ids = []
    for c in l1 + pick:
        if c["id"] not in ids:
            ids.append(c["id"])
    return [by_id[i] for i in ids]


def build(cases, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in out_dir.glob("CASE_*.json"):          # only this script's own files
        f.unlink()
    built, failed = [], []
    for c in cases:
        try:
            if c["layer"] == "L1":
                base = wrap_real(c, json.loads((ROOT / c["source_file"]).read_text(encoding="utf-8")))
            else:
                base = generate_case(c, MAP_SEED)
        except CaseNotRealizable as e:
            failed.append({"case": c["id"], "reason": str(e)})
            continue
        for level in LEVELS:
            name = f"{base['name']}_{level}"
            payload = make_variant(base, name, level)
            (out_dir / f"{name}.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        built.append((c, base))
    return built, failed


def main():
    cases = json.loads((HERE / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"]
    chosen = select(cases)
    built, failed = build(chosen, SETS["case_pilot"])
    feats = json.loads((ROOT / "experiments" / "E021_coverage" / "results" / "features.json").read_text(encoding="utf-8"))
    keys = [k for k, _ in feats["features"]]
    real = [r for r in feats["instances"] if r["family"] in ("practice", "mock")]
    dev = [r for r in feats["instances"] if r["family"] in ("dev_A", "dev_B")]
    mat = lambda rs: np.array([[r["features"][k] for k in keys] for r in rs], float)
    pool = np.vstack([mat(real), mat(dev)])
    sd, mu = pool.std(axis=0), pool.mean(axis=0)
    used = [i for i, s in enumerate(sd) if s > 1e-9]
    z = lambda M: (M - mu)[:, used] / sd[used]
    Zr, Zd = z(mat(real)), z(mat(dev))
    rows = []
    for c, base in built:
        f = cov.features(base["data"])
        zf = z(np.array([[f[k] for k in keys]], float))[0]
        dr = np.linalg.norm(Zr - zf, axis=1)
        dd = np.linalg.norm(Zd - zf, axis=1)
        lo = {k: (min(r["features"][k] for r in real), max(r["features"][k] for r in real)) for k in keys}
        outside = [k for k in keys if f[k] < lo[k][0] - 1e-9 or f[k] > lo[k][1] + 1e-9]
        rows.append({"case": c["id"], "layer": c["layer"], "note": c["note"],
                     "size": f"{base['data']['map']['width']}x{base['data']['map']['height']}", "days": len(base["data"]["daySteps"]),
                     "realized": base["metadata"].get("realized"), "nearest_real": real[int(np.argmin(dr))]["name"],
                     "dist_nearest_real": round(float(dr.min()), 2), "dist_nearest_dev": round(float(dd.min()), 2),
                     "features_outside_real_range": outside})
    instances, fp, _ = load_set("case_pilot")
    res = run_benchmark(GREEDY[0], instances, "case_pilot", fp, params=GREEDY[1], seeds=(0,), traffic=load_traffic("case_pilot"), label="greedy_sf")
    play = [{"instance": r["instance"], "valid": r["valid"], "distinct": r.get("distinct"), "servings": r.get("servings"),
             "cumulative": r.get("cumulative")} for r in res["records"]]
    out = {"map_seed": MAP_SEED, "levels": LEVELS, "n_cases": len(chosen), "built": len(built), "failed": failed,
           "fingerprint": fp, "cases": rows, "greedy_sf_playability": play}
    (HERE / "results" / "pilot_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("cases", "greedy_sf_playability")}, ensure_ascii=False))
    for r in rows:
        print(r["case"], r["layer"], r["size"], f"d{r['days']}", r["nearest_real"], r["dist_nearest_real"], r["dist_nearest_dev"], r["features_outside_real_range"])
    print("valid", sum(1 for p in play if p["valid"]), "/", len(play))


if __name__ == "__main__":
    main()
