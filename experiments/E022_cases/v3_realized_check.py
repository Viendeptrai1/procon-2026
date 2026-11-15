#!/usr/bin/env python3
"""Diagnostic (not a gate): coverage of the REALIZED vectors of batch v3_seed0 against the same-set controls of the v3 protocol.
Controls are the 200 random L3 designs in requested vectors (as in the protocol); the realized vectors differ from requested
ones by rounding only. Uses probe seeds 20261115 (dev) and 20261201-05 (already seen). Never 20261116."""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
import design                                              # noqa: E402
import design_v3 as d3                                     # noqa: E402
from r033_analysis import baseline_designs, nearest, probe_matrix, raw   # noqa: E402

spec = importlib.util.spec_from_file_location("e022_batch", HERE / "batch.py")
batch = importlib.util.module_from_spec(spec); spec.loader.exec_module(batch)

OUT = HERE / "results" / "v3_realized_check.json"


def main():
    if OUT.exists():
        sys.exit("refusing to overwrite")
    man = json.loads((HERE / "results" / "batch_v3_seed0_manifest.json").read_text(encoding="utf-8"))
    cases = json.loads((HERE / "results" / "cases_v3.json").read_text(encoding="utf-8"))["cases"]
    first = {}
    for r in man["attempts"]:
        first.setdefault(r["case_id"], r["file"])
    real = []
    for c in cases:
        payload = json.loads((ROOT / first[c["id"]]).read_text(encoding="utf-8"))
        real.append(design.norm(batch.realized_vec({"data": payload["data"] if "data" in payload else payload})))
    Dr = np.array(real)
    Dq = np.array([design.norm(design.vec(c)) for c in cases])
    fixed, pvec, chosen, _ = baseline_designs(json.loads((HERE / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"])
    rows = []
    for sd in (design.PROBE_SEED,) + d3.CONFIRM_SEEDS:
        P = probe_matrix(sd)
        bs = [raw(nearest(P, np.vstack([fixed, pvec[ids]]))[0]) for ids in chosen]
        thr = {q: float(np.percentile([b[q] for b in bs], design.ACCEPT_PCT)) for q in ("p95", "max")}
        rq, rr = raw(nearest(P, Dq)[0]), raw(nearest(P, Dr)[0])
        rows.append({"probe_seed": sd, "ctrl_p10": thr, "requested": rq, "realized": rr,
                     "realized_pass_both": bool(rr["p95"] <= thr["p95"] and rr["max"] <= thr["max"])})
    out = {"batch_id": "v3_seed0", "max_abs_realized_minus_requested_normalized": float(np.abs(Dr - Dq).max()),
           "rows": rows, "sets_passing_realized": sum(r["realized_pass_both"] for r in rows),
           "note": "diagnostic on realized vectors; the acceptance rule of PROTOCOL_v3 was decided on requested vectors and is not re-run or changed"}
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("max_abs_realized_minus_requested_normalized", "sets_passing_realized")}))
    for r in rows:
        print(r["probe_seed"], round(r["realized"]["p95"], 4), round(r["ctrl_p10"]["p95"], 4), round(r["realized"]["max"], 4), round(r["ctrl_p10"]["max"], 4), r["realized_pass_both"])


if __name__ == "__main__":
    main()
