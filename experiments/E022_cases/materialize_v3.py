#!/usr/bin/env python3
"""Turn the locked v3 selection (results/cases_v3_draft.json) into full cases: results/cases_v3.json.

L1, L2, L4 are taken unchanged from cases_draft.json (same ids K001..K100); the 48 L3 cases are the pool cases at the locked
indices, ids K101..K148. Verifies the lock first (R-050). Never overwrites. No solver, no server, no holdout, no seed 20261116.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import design                                  # noqa: E402
import design_v3 as d3                         # noqa: E402

RES = HERE / "results"
OUT = RES / "cases_v3.json"


def build():
    lock = json.loads((RES / "cases_v3_draft.json").read_text(encoding="utf-8"))
    cand, cvec = d3.pool()
    d3.verify_lock(lock, cand, cvec)
    doc = json.loads((RES / "cases_draft.json").read_text(encoding="utf-8"))
    fixed = [c for c in doc["cases"] if c["layer"] != "L3"]
    assert [c["id"] for c in fixed] == [f"K{k+1:03d}" for k in range(len(fixed))]
    l3 = []
    for k, i in enumerate(lock["l3_pool_indices"]):
        c = json.loads(json.dumps(cand[i]))
        c["kind"] = "space-filling"; c["changed_axes"] = []
        c["id"] = f"K{len(fixed) + k + 1:03d}"
        c["selection"] = {"version": "v3", "variant": lock["selected"], "pool_index": i}
        l3.append(c)
    cases = fixed + l3
    assert len(cases) == 148 and all(design.valid(c) for c in cases)
    meta = dict(doc["meta"], revision=3, l3_selection={"version": "v3", "variant": lock["selected"], "lock_hash": lock["hash"],
                                                      "protocol": "experiments/E022_cases/PROTOCOL_v3.md"})
    canon = hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    return {"meta": meta, "cases": cases, "cases_sha256_canonical": canon}, lock


HOLDOUT_OUT = RES / "cases_v3_holdout.json"


def build_holdout():
    """Cases of the geometry holdout (R-056): the v3 cases WITHOUT L1. L1 are the 12 real maps, unchanged by any map seed, so they
    carry no new geometry; a batch built from this file has 136 cases and 352 instances. Only the case file is made here: no map is
    generated, nothing is opened."""
    doc = json.loads(OUT.read_text(encoding="utf-8"))
    cases = [c for c in doc["cases"] if c["layer"] != "L1"]
    canon = hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    meta = dict(doc["meta"], derived_from="cases_v3.json", derived_from_sha256_canonical=doc["cases_sha256_canonical"],
                excluded_layers=["L1"], purpose="geometry holdout: run batch.py with a NEW map seed; never generated or opened before a promotion round")
    return {"meta": meta, "cases": cases, "cases_sha256_canonical": canon}


def main_holdout():
    if HOLDOUT_OUT.exists():
        sys.exit(f"refusing to overwrite {HOLDOUT_OUT.name}")
    out = build_holdout()
    HOLDOUT_OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(out["cases"]), "cases (no L1); hash", out["cases_sha256_canonical"])


def main():
    if "--holdout" in sys.argv:
        return main_holdout()
    if OUT.exists():
        sys.exit(f"refusing to overwrite {OUT.name}")
    out, lock = build()
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    D = np.array([design.norm(design.vec(c)) for c in out["cases"]])
    old = [c for c in json.loads((RES / "cases_draft.json").read_text(encoding="utf-8"))["cases"]]
    kept = sum(a == b for a, b in zip(out["cases"][:100], old[:100]))
    print(len(out["cases"]), "cases; L1/L2/L4 identical to draft:", kept == 100, "hash", out["cases_sha256_canonical"], "lock", lock["hash"])


if __name__ == "__main__":
    main()
