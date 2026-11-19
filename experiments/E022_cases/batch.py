#!/usr/bin/env python3
"""E022 step 2, draft batch: every case of results/cases_draft.json built once (one map seed) with its traffic levels.

    python experiments/E022_cases/batch.py

Writes data/instances/case_batch/<batch_id>/map_seed_<seed>/<case_id>__<scenario>.json (L1: map_seed_null, the real map
unchanged) and results/batch_<batch_id>_{manifest,summary}.json. Refuses to run when the batch directory already exists
(a batch is never overwritten, nothing is deleted). A case that cannot be built is recorded as `unrealizable` (or `error`
for a software fault) and never replaced or skipped silently.

DRAFT only: the coverage gate of the design (R-033) is not met, so this is not the benchmark. No solver runs, no server,
no holdout / lowho / final, no final probe (seed 20261116). Traffic seed: make_traffic derives it from the map name and the
traffic version, so there is no separate traffic seed to record.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import sys
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.core.hex_grid import HexGrid
from src.lab import case_generator as cg
from src.lab import traffic as trf
from src.lab.case_generator import CaseNotRealizable, generate_case, wrap_real
from src.lab.instances import load_set
from src.lab.traffic import SCENARIOS, make_variant

OLD_FINGERPRINTS = {"dev": "2d82b50941c62751", "dev_tr": "cfab6949823cbffe"}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


design = _load(HERE / "design.py", "e022_design")
cov = _load(ROOT / "experiments" / "E021_coverage" / "coverage.py", "e021_coverage")


def sha(path_or_bytes) -> str:
    b = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return hashlib.sha256(b).hexdigest()


def canonical_cases_sha256(cases) -> str:
    """Same rule as design.py: sort_keys, compact separators, ensure_ascii False, UTF-8."""
    return hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def sha_lf(path) -> str:
    """SHA-256 of a text file with CRLF folded to LF (scheme 'utf8-lf-sha256'); independent of git autocrlf."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def benchmark_key(batch_id, case_id, map_seed, scenario) -> str:
    """Unique per instance of a batch. The source game id is NOT unique (several real maps share one), so never join on it."""
    return f"{batch_id}/{case_id}/{'null' if map_seed is None else map_seed}/{scenario}"


def scenarios_of(case):
    return list(SCENARIOS) if case["traffic"] == "all4" else [case["traffic"]]


def postconditions(case, base):
    """Everything the contract promises that does not depend on a solver; returns a list of violations.
    "stocks == agents" is a rule of the generated maps only: real maps keep their own stocks (Q06 has 5 and 6)."""
    d, bad = base["data"], []
    m = d["map"]
    W, H = m["width"], m["height"]
    flat = [c for row in m["cells"] for c in row]
    grid = HexGrid(W, H, m["cells"])
    spots = [int(s["pos"]) for s in d["spots"]]
    starts = d["teams"][0]["agents"]
    if (W, H) != (case["W"], case["H"]):
        bad.append("size")
    if len(d["daySteps"]) != case["days"] or len(d["daySeconds"]) != case["days"]:
        bad.append("days")
    if len(spots) != case["spots"] or len(set(spots)) != len(spots):
        bad.append("spots")
    if len({s["brand"] for s in d["spots"]}) != case["brands"]:
        bad.append("brands")
    if len(starts) != case["agents"] or len(set(starts)) != len(starts):
        bad.append("agents")
    if case["layer"] != "L1" and any(s["stocks"] != case["agents"] for s in d["spots"]):
        bad.append("stocks")
    if (d["busyThreshold"], d["jammedThreshold"]) != (case["busy"], case["jam"]):
        bad.append("thresholds")
    if any(flat[q] != 0 or not any(flat[v] == 1 for _, v in grid.get_all_neighbors(q)) for q in spots):
        bad.append("spot_not_plain_with_road")
    if any(flat[a] != 0 or a in set(spots) for a in starts):
        bad.append("start_not_plain_free")
    passable = [q for q in range(W * H) if flat[q] != 3]
    seen, queue = {passable[0]}, deque([passable[0]])
    while queue:
        u = queue.popleft()
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            if v not in seen:
                seen.add(v)
                queue.append(v)
    if len(seen) != len(passable):
        bad.append("not_connected")
    if min(d["daySteps"]) < 1 or d["fuelLimits"] < 1:
        bad.append("steps_or_fuel")
    return bad


def realized_vec(base):
    d = base["data"]
    m = d["map"]
    W, H = m["width"], m["height"]
    flat = [c for row in m["cells"] for c in row]
    st = d["daySteps"]
    t = min(1.0, max(0.0, (flat.count(0) / len(flat) - .21) / .25))
    sp = len(d["spots"])
    br = len({s["brand"] for s in d["spots"]})
    return [(W + H) / 2, len(st), len(d["teams"][0]["agents"]), br / sp, sp / max(W, H), sum(st) / len(st) / (W + H),
            d["fuelLimits"] / st[0], d["busyThreshold"], d["jammedThreshold"] - d["busyThreshold"], t]


def stats_by(vals):
    a = np.array(vals, float)
    return {"n": int(a.size), "median": round(float(np.median(a)), 3), "p90": round(float(np.percentile(a, 90)), 3), "max": round(float(a.max()), 3)} if a.size else {"n": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map-seed", type=int, default=0)
    ap.add_argument("--batch-id", default=None)
    ap.add_argument("--cases", default="cases_draft.json", help="file in results/ with the cases (default: the v2 draft)")
    ap.add_argument("--status", default=None, help="status text written to the manifest")
    args = ap.parse_args()
    seed = args.map_seed
    batch_id = args.batch_id or f"draft1_seed{seed}"
    out_root = ROOT / "data" / "instances" / "case_batch" / batch_id
    if out_root.exists():
        sys.exit(f"{out_root} exists; a batch is never overwritten. Use another --batch-id.")
    before = {k: load_set(k)[1] for k in OLD_FINGERPRINTS}

    doc = json.loads((HERE / "results" / args.cases).read_text(encoding="utf-8"))
    cases = doc["cases"]
    attempts, bases = [], {}
    names, files = set(), set()
    for c in cases:
        origin = "real" if c["layer"] == "L1" else "synthetic"
        sub = out_root / (f"map_seed_{seed}" if origin == "synthetic" else "map_seed_null")
        try:
            if origin == "real":
                base = wrap_real(c, json.loads((ROOT / c["source_file"]).read_text(encoding="utf-8")))
            else:
                base = generate_case(c, seed)
            status, reason = "success", None
        except CaseNotRealizable as e:
            base, status, reason = None, "unrealizable", str(e)
        except Exception as e:                       # a software fault is reported as such, never as a hard case
            base, status, reason = None, "error", f"{type(e).__name__}: {e}"
        violations = postconditions(c, base) if base else []
        if base:
            bases[c["id"]] = base
        for sc in scenarios_of(c):
            row = {"case_id": c["id"], "layer": c["layer"], "origin_kind": origin, "map_seed": None if origin == "real" else seed,
                   "scenario": sc, "benchmark_instance_key": benchmark_key(batch_id, c["id"], None if origin == "real" else seed, sc),
                   "requested": c.get("requested"), "status": status, "reason": reason, "realized": None,
                   "postcondition_violations": violations}
            if base:
                name = f"{base['name']}_{sc}"
                payload = make_variant(base, name, sc)
                sub.mkdir(parents=True, exist_ok=True)
                f = sub / f"{c['id']}__{sc}.json"
                f.write_bytes(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
                row.update(realized=payload["metadata"]["realized"], instance_name=name, instance_id=payload["id"],
                           file=f.relative_to(ROOT).as_posix(), payload_sha256=sha(f))
                if origin == "real":
                    row.update(source_file=c["source_file"], config_sha256=payload["metadata"]["config_sha256"])
                names.add(name)
                files.add(row["file"])
            attempts.append(row)

    after = {k: load_set(k)[1] for k in OLD_FINGERPRINTS}
    ok = [a for a in attempts if a["status"] == "success"]
    dup = lambda key: sorted(k for k, v in Counter(a[key] for a in ok).items() if v > 1)
    geom = Counter(c["map_spots_sha256"] if c["layer"] == "L1" else
                   hashlib.sha256(json.dumps([bases[c["id"]]["data"]["map"], bases[c["id"]]["data"]["spots"]], sort_keys=True).encode()).hexdigest()[:16]
                   for c in cases if c["id"] in bases)
    layers = ("L1", "L2", "L3", "L4")
    by_layer = {L: {"expected": sum(1 for a in attempts if a["layer"] == L), "success": sum(1 for a in ok if a["layer"] == L),
                    "failed": sum(1 for a in attempts if a["layer"] == L and a["status"] != "success")} for L in layers}

    # requested -> realized, synthetic cases only (one value per case)
    dev_axes = {"s": [], "phi": [], "rho": [], "sigma": [], "terrain_max": [], "spacing": []}
    for c in cases:
        if c["layer"] == "L1" or c["id"] not in bases:
            continue
        r = bases[c["id"]]["metadata"]["realized"]
        rq = r["requested"]
        dev_axes["s"].append(abs(r["s"] - rq["s"]))
        dev_axes["phi"].append(abs(r["phi"] - rq["phi"]))
        dev_axes["rho"].append(abs(r["rho"] - rq["rho"]))
        dev_axes["sigma"].append(abs(r["sigma"] - rq["sigma"]))
        dev_axes["terrain_max"].append(max(abs(a - b) for a, b in zip(r["terrain"], rq["terrain"])))
        dev_axes["spacing"].append(r["agent_min_spacing"])
    spacing = Counter(dev_axes["spacing"])

    # coverage on the built maps: the design's own probe distance, on realized vectors
    prng = np.random.default_rng(design.PROBE_SEED)
    probes = []
    while len(probes) < design.N_PROBE:
        pc = design.draw(prng, layer="probe")
        if design.valid(pc):
            probes.append(pc)
    P = np.array([design.norm(design.vec(pc)) for pc in probes])
    D_req = np.array([design.norm(design.vec(c)) for c in cases])
    D_real = np.array([design.norm(realized_vec(bases[c["id"]])) for c in cases if c["id"] in bases])
    cov_probe = {"n_probes": design.N_PROBE, "probe_seed": design.PROBE_SEED, "n_maps_realized": int(len(D_real)),
                 "design_requested_vectors": {k: round(v, 3) for k, v in design.probe_stats(P, D_req).items()},
                 "built_maps_realized_vectors": {k: round(v, 3) for k, v in design.probe_stats(P, D_real).items()},
                 "gate": {"p95_max": 0.944, "max_max": 1.122, "note": "threshold of the design (R-033); not changed, only reported on realized vectors"}}

    # E021 features of the built maps against the 12 real maps and dev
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
    lo = {k: (min(r["features"][k] for r in real), max(r["features"][k] for r in real)) for k in keys}
    dist = {L: {"real": [], "dev": []} for L in layers}
    outside = {L: 0 for L in layers}
    n_maps = {L: 0 for L in layers}
    for c in cases:
        if c["id"] not in bases:
            continue
        f = cov.features(bases[c["id"]]["data"])
        zf = z(np.array([[f[k] for k in keys]], float))[0]
        dist[c["layer"]]["real"].append(float(np.linalg.norm(Zr - zf, axis=1).min()))
        dist[c["layer"]]["dev"].append(float(np.linalg.norm(Zd - zf, axis=1).min()))
        n_maps[c["layer"]] += 1
        outside[c["layer"]] += int(any(f[k] < lo[k][0] - 1e-9 or f[k] > lo[k][1] + 1e-9 for k in keys))
    e021 = {L: {"maps": n_maps[L], "maps_with_a_feature_outside_real_range": outside[L],
                "distance_to_nearest_real": stats_by(dist[L]["real"]), "distance_to_nearest_dev": stats_by(dist[L]["dev"])} for L in layers}

    src = {p: sha(ROOT / p) for p in ("src/lab/case_generator.py", "src/lab/generator.py", "src/lab/traffic.py", "src/lab/instances.py",
                                      "experiments/E022_cases/design.py", "experiments/E022_cases/batch.py")}
    src_lf = {p: sha_lf(ROOT / p) for p in src}
    manifest = {
        "batch": {"batch_id": batch_id, "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "status": args.status or "DRAFT: design coverage gate (R-033) not met; not the benchmark",
                  "cases_file": f"experiments/E022_cases/results/{args.cases}", "cases_sha256_file": sha(HERE / "results" / args.cases),
                  "cases_sha256_canonical": canonical_cases_sha256(cases), "n_cases": len(cases),
                  "case_generator_version": cg.CASE_GENERATOR_VERSION, "rng_tag": cg.RNG_TAG, "traffic_version": trf.TRAFFIC_VERSION,
                  "traffic_teams_N": trf.PARAMS["teams"], "scenarios": list(SCENARIOS), "map_seeds": [seed],
                  "traffic_seeds": "derived from map name and traffic version (none recorded separately)",
                  "source_sha256": src, "source_sha256_lf": src_lf, "source_hash_schemes": {"source_sha256": "raw bytes as read on the generating machine",
                                                                                          "source_sha256_lf": "utf8-lf-sha256: CRLF folded to LF before hashing"}, "python": sys.version.split()[0], "numpy": np.__version__},
        "attempts": attempts}
    summary = {
        "batch_id": batch_id, "expected_instances": len(attempts), "built": len(ok), "failed": len(attempts) - len(ok),
        "by_layer": by_layer,
        "design_cases": len(cases), "independent_map_configurations": len(geom),
        "note_counts": "400 instances = 12 real maps x 4 + 72 L2 maps x 4 + 64 maps x 1; the four traffic levels of one map share its geometry, "
                       "so they are not independent maps. L1 maps are the real ones; repeating a map seed would add no new L1 geometry.",
        "duplicate_instance_names": dup("instance_name"), "duplicate_instance_ids": dup("instance_id"),
        "note_instance_ids": "instance_id is the source game id plus a traffic suffix; several real maps share a source game id, so it is not unique. "
                             "Join on benchmark_instance_key (or instance_name), never on instance_id.", "duplicate_files": dup("file"),
        "duplicate_payload_hashes": dup("payload_sha256"), "geometries_shared_by_two_cases": sorted(k for k, v in geom.items() if v > 1),
        "cases_with_postcondition_violations": sorted({a["case_id"]: a["postcondition_violations"] for a in attempts if a["postcondition_violations"]}.items()),
        "unrealizable_or_error": [{"case_id": a["case_id"], "scenario": a["scenario"], "status": a["status"], "reason": a["reason"]} for a in attempts if a["status"] != "success"],
        "requested_vs_realized_synthetic": {"abs_diff_s": stats_by(dev_axes["s"]), "abs_diff_phi": stats_by(dev_axes["phi"]),
                                            "abs_diff_rho": stats_by(dev_axes["rho"]), "abs_diff_sigma": stats_by(dev_axes["sigma"]),
                                            "max_abs_diff_terrain_fraction": stats_by(dev_axes["terrain_max"]),
                                            "agent_min_spacing_counts": dict(sorted(spacing.items(), reverse=True)),
                                            "share_spacing_below_9": round(sum(v for k, v in spacing.items() if k is not None and k < 9) / max(1, sum(spacing.values())), 3)},
        "coverage_design_probe_distance": cov_probe, "coverage_e021_features": e021,
        "old_set_fingerprints": {"before": before, "after": after, "expected": OLD_FINGERPRINTS, "unchanged": before == after == OLD_FINGERPRINTS}}
    res = HERE / "results"
    for name, obj in ((f"batch_{batch_id}_manifest.json", manifest), (f"batch_{batch_id}_summary.json", summary)):
        with open(res / name, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: summary[k] for k in ("expected_instances", "built", "failed", "by_layer", "independent_map_configurations",
                                              "duplicate_instance_names", "duplicate_payload_hashes", "cases_with_postcondition_violations",
                                              "unrealizable_or_error")}, ensure_ascii=False))
    print(json.dumps(summary["requested_vs_realized_synthetic"], ensure_ascii=False))
    print(json.dumps(cov_probe, ensure_ascii=False))
    print(json.dumps(e021, ensure_ascii=False))
    print(json.dumps(summary["old_set_fingerprints"], ensure_ascii=False))


if __name__ == "__main__":
    main()
