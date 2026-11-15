#!/usr/bin/env python3
"""R-033 analysis: where are the design's coverage holes? Analysis only; the design, the cases and the gate are not changed.

    python experiments/E022_cases/r033_analysis.py

Uses the validation probes of the design (seed 20261115, 2000 valid random cases, same draw as design.py) against the 148
requested case vectors. Never draws the holdout seed 20261116, runs no solver, touches no server.
Output: results/r033_probe_analysis.json
"""
from __future__ import annotations
import importlib.util
import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


design = _load(HERE / "design.py", "e022_design")
NAMES = design.NAMES
GATE_P95, GATE_MAX = 0.944, 1.122


def probes():
    rng = np.random.default_rng(design.PROBE_SEED)
    out = []
    while len(out) < design.N_PROBE:
        c = design.draw(rng, layer="probe")
        if design.valid(c):
            out.append(c)
    return out


def nearest(P, D):
    d = np.linalg.norm(P[:, None, :] - D[None], axis=2)
    return d.min(1), d.argmin(1)


ANALYSIS_SEEDS = (9001, 9002, 9003, 9004, 9005)      # published analysis probe sets; never the holdout seed


def same_rows(a, b):
    """True when two sets of vectors hold the same whole rows (multiplicities kept); column-wise sorting is not enough."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        return False
    ka = sorted(map(tuple, np.round(a, 12).tolist()))
    kb = sorted(map(tuple, np.round(b, 12).tolist()))
    return ka == kb


def baseline_designs(cases):
    """The 200 random L3 designs of design.py main(), rebuilt: same pool (design seed), same fixed L1/L2/L4 cases, same quotas,
    same baseline seed. Returns (fixed_vectors, pool_vectors, chosen_index_lists, check) where `check` says whether the
    maximin selection on this pool gives back exactly the design's own 48 L3 cases."""
    rng = np.random.default_rng(design.SEED)
    u = np.stack([(rng.permutation(design.N_CAND) + rng.random(design.N_CAND)) / design.N_CAND for _ in range(10)], axis=1)
    pool = [c for c in (design.draw(rng, u=r) for r in u) if design.valid(c)]
    pvec = np.array([design.norm(design.vec(c)) for c in pool])
    fixed = [design.norm(design.vec(c)) for c in cases if c["layer"] != "L3"]
    l3 = np.array([design.norm(design.vec(c)) for c in cases if c["layer"] == "L3"])
    mm = design.select(pool, pvec, fixed, design.N_L3, np.random.default_rng(0), "maximin")
    check = same_rows(pvec[mm], l3)
    brng = np.random.default_rng(design.SEED + 7)
    chosen = [design.select(pool, pvec, fixed, design.N_L3, brng, "random") for _ in range(design.N_BASELINE)]
    return np.array(fixed), pvec, chosen, check


def probe_matrix(seed):
    rng, out = np.random.default_rng(seed), []
    while len(out) < design.N_PROBE:
        c = design.draw(rng, layer="probe")
        if design.valid(c):
            out.append(design.norm(design.vec(c)))
    return np.array(out)


def raw(d):
    """p95 and max of nearest distances, not rounded (the control comparison must not compare rounded numbers)"""
    return {"p95": float(np.percentile(d, 95)), "max": float(d.max())}


def stat(d):
    return {"median": round(float(np.median(d)), 3), "p90": round(float(np.percentile(d, 90)), 3),
            "p95": round(float(np.percentile(d, 95)), 3), "max": round(float(d.max()), 3)}


def main():
    cases = json.loads((HERE / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"]
    D = np.array([design.norm(design.vec(c)) for c in cases])
    pr = probes()
    P = np.array([design.norm(design.vec(c)) for c in pr])
    d, nn = nearest(P, D)
    far95, far_max = d > GATE_P95, d > GATE_MAX
    res = {"probe_seed": design.PROBE_SEED, "n_probes": len(P), "n_cases": len(D), "distance": stat(d),
           "n_over_p95_gate_0.944": int(far95.sum()), "n_over_max_gate_1.122": int(far_max.sum())}

    # 1. the ten-dimensional cube is large: distance of a random probe to its nearest of 148 uniform points, as reference
    rng = np.random.default_rng(1)
    ref = [stat(nearest(P, rng.random((len(D), 10)))[0]) for _ in range(20)]
    res["reference_uniform_148_points_in_unit_cube"] = {"median_of_p95": round(float(np.median([r["p95"] for r in ref])), 3),
                                                        "median_of_max": round(float(np.median([r["max"] for r in ref])), 3)}

    # 2. extremeness: probes far from the design sit near the corners of several axes at once
    ext = ((P < 0.2) | (P > 0.8)).sum(1)
    res["extreme_axes_per_probe"] = {
        "mean_all": round(float(ext.mean()), 2), "mean_far_over_0.944": round(float(ext[far95].mean()), 2),
        "mean_far_over_1.122": round(float(ext[far_max].mean()), 2) if far_max.any() else None,
        "corr_distance_vs_extreme_count": round(float(np.corrcoef(d, ext)[0, 1]), 3),
        "corr_distance_vs_dist_from_centre": round(float(np.corrcoef(d, np.linalg.norm(P - 0.5, axis=1))[0, 1]), 3)}
    for lo, hi in ((0, 2), (3, 3), (4, 4), (5, 10)):
        m = (ext >= lo) & (ext <= hi)
        res["extreme_axes_per_probe"][f"share_far_when_extreme_axes_{lo}-{hi}"] = {"n": int(m.sum()), "share_over_0.944": round(float(far95[m].mean()), 3) if m.any() else None}

    # 3. one axis at a time: share of far probes by third of the axis (lift = share / overall share)
    base = far95.mean()
    one = {}
    for j, nme in enumerate(NAMES):
        t = np.minimum((P[:, j] * 3).astype(int), 2)
        one[nme] = [{"third": ["low", "mid", "high"][k], "n": int((t == k).sum()), "share_far": round(float(far95[t == k].mean()), 3),
                     "lift": round(float(far95[t == k].mean() / base), 2)} for k in range(3)]
    res["one_axis_thirds"] = one

    # 4. pairs of axes: 3 x 3 cells, share of far probes, cells with at least 25 probes, and design points in the cell
    cells = []
    td = np.minimum((D * 3).astype(int), 2)
    for a, b in itertools.combinations(range(10), 2):
        ta, tb = np.minimum((P[:, a] * 3).astype(int), 2), np.minimum((P[:, b] * 3).astype(int), 2)
        for i in range(3):
            for j in range(3):
                m = (ta == i) & (tb == j)
                if m.sum() >= 25:
                    n_des = int(((td[:, a] == i) & (td[:, b] == j)).sum())
                    cells.append({"axes": [NAMES[a], NAMES[b]], "cell": [["low", "mid", "high"][i], ["low", "mid", "high"][j]],
                                  "n_probes": int(m.sum()), "mean_distance": round(float(d[m].mean()), 3), "share_over_0.944": round(float(far95[m].mean()), 3),
                                  "lift": round(float(far95[m].mean() / base), 2), "design_cases_in_cell": n_des,
                                  "design_cases_expected_uniform": round(len(D) * m.sum() / len(P), 1)})
    cells.sort(key=lambda x: -x["lift"])
    res["pair_cells_top_lift"] = cells[:12]
    res["pair_cells_total"] = len(cells)
    res["pair_cells_with_lift_over_1.5"] = sum(c["lift"] > 1.5 for c in cells)

    # 5. the farthest probes, in words and with their nearest design case
    far = []
    for i in np.argsort(-d)[:10]:
        c = pr[i]
        far.append({"distance": round(float(d[i]), 3), "nearest_case": cases[nn[i]]["id"], "layer_of_nearest": cases[nn[i]]["layer"],
                    "values": {"side": round((c["W"] + c["H"]) / 2, 1), "days": c["days"], "agents": c["agents"], "s": round(float(c["s"]), 2),
                               "phi": round(float(c["phi"]), 2), "busy": c["busy"], "gap": c["jam"] - c["busy"], "t": round(float(c["t"]), 2)},
                    "extreme_axes": [NAMES[j] + (":low" if P[i, j] < 0.2 else ":high") for j in range(10) if P[i, j] < 0.2 or P[i, j] > 0.8]})
    res["farthest_probes"] = far

    # 6. what-if, cross-fitted: choose added cases on probe half A (even index), judge on half B (odd index). The probes used to
    #    choose are never the probes used to judge. A random-addition baseline shows what extra cases give by chance.
    A, B = np.arange(len(P)) % 2 == 0, np.arange(len(P)) % 2 == 1
    out = {"note": "extra cases are valid random cases picked from half A of the validation probes (greedy: always the probe currently "
                   "farthest from the design); the gate-style statistics are measured on half B only",
           "before_on_B": stat(nearest(P[B], D)[0]), "rows": []}
    rng2 = np.random.default_rng(7)
    for k in (4, 8, 12, 16, 24):
        Dk, PA = D.copy(), P[A]
        for _ in range(k):
            dd, _ = nearest(PA, Dk)
            Dk = np.vstack([Dk, PA[int(np.argmax(dd))]])
        base_runs = []
        for _ in range(20):
            Dr = np.vstack([D, np.array([design.norm(design.vec(c)) for c in [design.draw(rng2) for _ in range(k)]])])
            base_runs.append(stat(nearest(P[B], Dr)[0]))
        out["rows"].append({"added_cases": k, "greedy_far_on_B": stat(nearest(P[B], Dk)[0]),
                            "random_add_on_B_median_of_20": {q: round(float(np.median([r[q] for r in base_runs])), 3) for q in ("p95", "max")}})
    res["what_if_cross_fitted"] = out
    # 7. how stable is the max? the same design against five other independent probe sets (analysis seeds 9001..9005, not the holdout
    #    seed and not used to choose anything); p95 and max of each
    stab = []
    for sd in range(9001, 9006):
        rr, pp = np.random.default_rng(sd), []
        while len(pp) < design.N_PROBE:
            c = design.draw(rr, layer="probe")
            if design.valid(c):
                pp.append(design.norm(design.vec(c)))
        stab.append({"seed": sd, **{k: v for k, v in stat(nearest(np.array(pp), D)[0]).items() if k in ("p95", "max")}})
    res["max_stability_other_probe_sets"] = {"runs": stab, "max_range": [min(r["max"] for r in stab), max(r["max"] for r in stab)],
                                             "p95_range": [min(r["p95"] for r in stab), max(r["p95"] for r in stab)],
                                             "note": "raw design p95 and max only. The thresholds 0.944 / 1.122 belong to seed 20261115, so these runs say "
                                                     "nothing about passing; see per_probe_set_control for the same-set control (R-047)."}
    # 8. R-047: the acceptance rule compares the design with the 10th percentile of 200 random L3 designs on THE SAME probe set.
    #    Each probe set gets its own control; the fixed numbers 0.944 / 1.122 belong to seed 20261115 only.
    fixed, pvec, chosen, same_l3 = baseline_designs(cases)
    rows = []
    for sd in (design.PROBE_SEED,) + ANALYSIS_SEEDS:
        PP = probe_matrix(sd)
        mine = raw(nearest(PP, D)[0])
        bs = [raw(nearest(PP, np.vstack([fixed, pvec[ids]]))[0]) for ids in chosen]
        thr = {q: float(np.percentile([b[q] for b in bs], design.ACCEPT_PCT)) for q in ("p95", "max")}
        rows.append({"probe_seed": sd, "role": "validation (design)" if sd == design.PROBE_SEED else "analysis",
                     "design_p95": round(mine["p95"], 6), "control_p10_p95": round(thr["p95"], 6), "ratio_p95": round(mine["p95"] / thr["p95"], 4),
                     "share_of_controls_design_p95_is_at_least_as_good": round(float(np.mean([mine["p95"] <= b["p95"] for b in bs])), 3),
                     "design_max": round(mine["max"], 6), "control_p10_max": round(thr["max"], 6), "ratio_max": round(mine["max"] / thr["max"], 4),
                     "share_of_controls_design_max_is_at_least_as_good": round(float(np.mean([mine["max"] <= b["max"] for b in bs])), 3),
                     "pass_p95": bool(mine["p95"] <= thr["p95"]), "pass_max": bool(mine["max"] <= thr["max"]),
                     "pass_both": bool(mine["p95"] <= thr["p95"] and mine["max"] <= thr["max"])})
    others = [r for r in rows if r["role"] == "analysis"]
    res["per_probe_set_control"] = {
        "rule": "design p95 and max <= the 10th percentile of the 200 random L3 designs, on the same probe set (design.py, unchanged)",
        "n_controls": design.N_BASELINE, "baseline_rebuilt_matches_design_L3_selection": same_l3, "rows": rows,
        "analysis_sets": {"n": len(others), "pass_p95": sum(r["pass_p95"] for r in others), "pass_max": sum(r["pass_max"] for r in others),
                          "pass_both": sum(r["pass_both"] for r in others)},
        "note": "diagnostic, not a new gate. All these seeds have been looked at: they are validation or analysis sets, not a clean holdout."}
    res["gate"] = {"p95": GATE_P95, "max": GATE_MAX, "unchanged": True}
    with open(HERE / "results" / "r033_probe_analysis.json", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("distance", "n_over_p95_gate_0.944", "n_over_max_gate_1.122", "reference_uniform_148_points_in_unit_cube", "extreme_axes_per_probe")}, indent=1))
    print(json.dumps(res["pair_cells_top_lift"][:6], indent=0)[:1800])
    print(res["pair_cells_total"], res["pair_cells_with_lift_over_1.5"])
    print(json.dumps(res["per_probe_set_control"], indent=0)[:3000])


if __name__ == "__main__":
    main()
