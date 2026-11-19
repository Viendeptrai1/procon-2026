"""L3 selection round v3 (PROTOCOL_v3.md). Stages: dev, lock, confirm. Never uses the sealed seed 20261116."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import design                                   # noqa: E402
from r033_analysis import baseline_designs, nearest, probe_matrix, raw   # noqa: E402

REF_SEED = 20261118
DEV_SEED = design.PROBE_SEED                    # 20261115
CONFIRM_SEEDS = (20261201, 20261202, 20261203, 20261204, 20261205)
RES = HERE / "results"
V2_SCORE = (0.9960 + 1.0500) / 2
OBJ = {"V3a": None, "V3b": 0.05, "V3c": 0.01}


def objective(nd, tail):
    if tail is None:
        return nd.mean(axis=0)
    k = max(1, int(round(len(nd) * tail)))
    return np.partition(nd, len(nd) - k, axis=0)[len(nd) - k:].mean(axis=0)


def select_ref(cand, cvec, fixed, n, R, tail):
    cen = np.array([design.central(c) for c in cand])
    D = np.linalg.norm(R[:, None, :] - cvec[None], axis=2)                       # (probes, candidates)
    nd = np.min(np.linalg.norm(R[:, None, :] - np.array(fixed)[None], axis=2), axis=1)
    taken = np.zeros(len(cand), bool); chosen = []
    days_n = {d: 0 for d in range(4, 11)}; ag_n = {a: 0 for a in range(4, 8)}; cen_n = 0

    def pick(ok):
        nonlocal nd, cen_n
        idx = np.flatnonzero(ok & ~taken)
        score = objective(np.minimum(nd[:, None], D[:, idx]), tail)
        i = int(idx[np.argmin(score)])
        taken[i] = True; chosen.append(i)
        c = cand[i]; days_n[c["days"]] += 1; ag_n[c["agents"]] += 1; cen_n += int(cen[i])
        nd = np.minimum(nd, D[:, i])

    while len(chosen) < n and cen_n < design.QUOTA_CENTRAL:
        pick(cen)
    while len(chosen) < n and (any(v < design.QUOTA_DAYS for v in days_n.values()) or any(v < design.QUOTA_AGENTS for v in ag_n.values())):
        nd_ = {d for d, v in days_n.items() if v < design.QUOTA_DAYS}; na = {a for a, v in ag_n.items() if v < design.QUOTA_AGENTS}
        pick(np.array([c["days"] in nd_ or c["agents"] in na for c in cand]))
    while len(chosen) < n:
        pick(np.ones(len(cand), bool))
    return chosen


def pool():
    rng = np.random.default_rng(design.SEED)
    u = np.stack([(rng.permutation(design.N_CAND) + rng.random(design.N_CAND)) / design.N_CAND for _ in range(10)], axis=1)
    cand = [c for c in (design.draw(rng, u=r) for r in u) if design.valid(c)]
    return cand, np.array([design.norm(design.vec(c)) for c in cand])


def v2_cases():
    return json.loads((RES / "cases_draft.json").read_text(encoding="utf-8"))["cases"]


def evaluate(D, fixed, pvec, chosen, seed):
    P = probe_matrix(seed)
    mine = raw(nearest(P, D)[0])
    bs = [raw(nearest(P, np.vstack([fixed, pvec[ids]]))[0]) for ids in chosen]
    thr = {q: float(np.percentile([b[q] for b in bs], design.ACCEPT_PCT)) for q in ("p95", "max")}
    return {"probe_seed": seed, "design_p95": mine["p95"], "ctrl_p10_p95": thr["p95"], "ratio_p95": mine["p95"] / thr["p95"],
            "design_max": mine["max"], "ctrl_p10_max": thr["max"], "ratio_max": mine["max"] / thr["max"],
            "pass_both": bool(mine["p95"] <= thr["p95"] and mine["max"] <= thr["max"])}


def write_once(path, obj):
    if path.exists():
        sys.exit(f"refusing to overwrite {path.name}")
    path.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8", newline="\n")


def case_hash(cases):
    return hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_lock(lock, cand, cvec):
    """R-050: refuse a lock whose hash, pool indices or vectors do not match each other, or the dev stage it came from."""
    if case_hash(lock["l3_vectors"]) != lock["hash"]:
        sys.exit("lock refused: stored hash does not match the vectors")
    ids = lock["l3_pool_indices"]
    if len(ids) != design.N_L3 or len(set(ids)) != len(ids):
        sys.exit("lock refused: pool indices are not 48 distinct values")
    if not np.array_equal(np.array(lock["l3_vectors"]), cvec[ids]):
        sys.exit("lock refused: vectors differ from pool[indices]")
    dev = json.loads((RES / "v3_dev.json").read_text())
    if dev["selected"] != lock["selected"] or dev["variants"][lock["selected"]]["ids"] != ids:
        sys.exit("lock refused: selection differs from the dev stage")


def variant_vectors(name, cand, cvec, fixed, R):
    ids = select_ref(cand, cvec, fixed, design.N_L3, R, OBJ[name])
    return ids


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("stage", choices=["dev", "lock", "confirm"]); a = ap.parse_args()
    cases = v2_cases()
    fixed, pvec, chosen, _ = baseline_designs(cases)
    cand, cvec = pool()
    R = probe_matrix(REF_SEED)
    if a.stage == "dev":
        rows = {}
        for name in OBJ:
            ids = variant_vectors(name, cand, cvec, list(fixed), R)
            D = np.vstack([fixed, cvec[ids]])
            r = evaluate(D, fixed, pvec, chosen, DEV_SEED)
            r["score"] = (r["ratio_p95"] + r["ratio_max"]) / 2; r["ids"] = ids
            rows[name] = r
        best = min(rows, key=lambda k: rows[k]["score"])
        out = {"ref_seed": REF_SEED, "dev_seed": DEV_SEED, "v2_score": V2_SCORE, "variants": rows, "best": best,
               "selected": best if rows[best]["score"] < V2_SCORE else None}
        write_once(RES / "v3_dev.json", out)
        print(json.dumps({k: (v if k != "variants" else {n: {x: y for x, y in r.items() if x != "ids"} for n, r in v.items()}) for k, v in out.items()}, indent=1))
    elif a.stage == "lock":
        dev = json.loads((RES / "v3_dev.json").read_text())
        if dev["selected"] is None:
            sys.exit("no variant beat v2: round stops, nothing to lock")
        ids = dev["variants"][dev["selected"]]["ids"]
        base = [c for c in cases if c["layer"] != "L3"]
        l3 = []
        for k, i in enumerate(ids):
            c = dict(cand[i]); l3.append(c)
        out = {"selected": dev["selected"], "l3_pool_indices": ids, "l3_vectors": cvec[ids].tolist(), "n_fixed": len(base)}
        out["hash"] = case_hash(out["l3_vectors"])
        write_once(RES / "cases_v3_draft.json", out)
        print(out["selected"], out["hash"])
    else:
        lock = json.loads((RES / "cases_v3_draft.json").read_text())
        verify_lock(lock, cand, cvec)
        D3 = np.vstack([fixed, np.array(lock["l3_vectors"])])
        D2 = np.array([design.norm(design.vec(c)) for c in cases])
        rows = []
        for sd in CONFIRM_SEEDS:
            rows.append({"v3": evaluate(D3, fixed, pvec, chosen, sd), "v2": evaluate(D2, fixed, pvec, chosen, sd)})
        n_ok = sum(r["v3"]["pass_both"] for r in rows)
        out = {"selected": lock["selected"], "lock_hash": lock["hash"], "rule": ">=4 of 5 sets with p95 and max <= control p10",
               "v3_sets_passing": n_ok, "accepted": n_ok >= 4, "v2_sets_passing": sum(r["v2"]["pass_both"] for r in rows), "rows": rows}
        write_once(RES / "v3_confirm.json", out)
        print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
