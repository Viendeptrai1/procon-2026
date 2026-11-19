#!/usr/bin/env python3
"""E022 step 1 (revision 2): design the CASES (parameter vectors) for a benchmark that covers the survey domain.

    python experiments/E022_cases/design.py

A case is a parameter vector, not a map. No map is generated and no solver is run.
Output: results/cases_draft.json (cases + meta) and results/coverage_summary.json. Deterministic; files are written with LF.
Revision 2 (REVIEW.md R-034; the L3 selection was also made quota-feasible after the first run of this revision left the central quota unmet, 10 of 12): busy and gap are drawn uniformly over the 34 valid (busy, gap) pairs (busy 1..5, gap 1..8, busy+gap <= 10) for the L3 pool
and for the validation probes, instead of drawing them independently and capping the jam threshold. Reference distribution declared before running; run once.
Changes against revision 0 (REVIEW.md R-026..R-032): requested vs realized values and adjustment records, OFAT relabelled
when more than one axis moves, quotas for L3 checked on realized values, independent validation probes with a random-design
baseline and a pre-registered acceptance rule, source table in constraints_sources.md, reproducibility metadata.
"""
from __future__ import annotations
import glob, hashlib, itertools, json, platform
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from src.lab.case_generator import config_hash   # one definition of the L1 configuration hash
SEED = 20261114
PROBE_SEED = SEED + 1            # validation probes: used to decide whether the design stops
HOLDOUT_PROBE_SEED = SEED + 2    # registered only. Never generated or looked at in this revision.
N_CAND, N_PROBE, N_BASELINE, N_L3 = 3000, 2000, 200, 48
QUOTA_DAYS, QUOTA_AGENTS, QUOTA_CENTRAL = 4, 6, 12   # L3 quotas, checked on realized values
ACCEPT_PCT = 10                  # accept if p95 and max probe distance are at or below this percentile of random designs
PAIRS = [(b, g) for b in range(1, 6) for g in range(1, 9) if b + g <= 10]   # 34 valid pairs; reference distribution = uniform over these
CENTRAL_AXES = 6                 # "central" case: at least this many of 10 normalized axes in [1/3, 2/3]

# axis: (name, lo, hi) = survey domain, used for normalisation and for the pairwise bins
AXES = [("side", 16, 32), ("days", 4, 10), ("agents", 4, 7), ("rho", .5, .9), ("sigma", .5, 1.0),
        ("s", 1.2, 3.8), ("phi", 1.0, 3.0), ("busy", 1, 5), ("gap", 1, 8), ("t", 0.0, 1.0)]
NAMES = [a[0] for a in AXES]
SIZES = [(16, 16), (20, 20), (24, 24), (25, 25), (25, 30), (30, 30), (32, 30), (32, 32)]
LEVELS = {"size": SIZES, "days": [4, 6, 7, 8, 10], "agents": [4, 5, 6, 7], "rho": [.5, .62, .8, .9],
          "sigma": [.5, .67, .8, 1.0], "s": [1.2, 2.0, 2.5, 3.0, 3.8], "phi": [1.0, 1.5, 2.0, 2.7, 3.0],
          "busy": [1, 2, 3, 5], "gap": [1, 3, 5, 6], "t": [0.0, 0.5, 1.0]}
BASE = {"A": dict(size=(30, 30), days=10, agents=5, rho=.5, sigma=1.0, s=2.5, phi=2.0, busy=3, gap=3, t=0.0),
        "B": dict(size=(25, 25), days=7, agents=4, rho=.8, sigma=.8, s=2.0, phi=1.5, busy=3, gap=5, t=1.0)}
TERRAIN_A, TERRAIN_B = (.21, .34, .20, .25), (.46, .24, .15, .15)   # plain, road, mountain, pond
FIXED_FACTORS = {  # held constant in this revision; what src/lab/generator.py does today
    "stocks": "per-spot stock = number of agents (7 of 8 maps); the VN statement allows 1..agents. Not varied.",
    "day_steps": "each day drawn iid uniform in a fixed range (A 61-255, B 59-210) in the current generator; the case only fixes the mean via s, "
                 "so ordering of long and short days is not controlled.",
    "chains": "every brand gets at least one spot, the other spots get uniform random brands. Rare-chain structure not controlled.",
    "starts": "agents start on plain non-spot cells with pairwise hex distance >= 9; all teams of a file share one start list (17 of 17 official files).",
    "day_seconds": "30 or 45 s as in the current generator. Not varied.",
    "terrain": "t only moves along the line between template A (t=0) and template B (t=1); the four ratios are not independent axes.",
}


def half_up(x):
    return int(x + 0.5)


def make(layer, kind, note, req, traffic, target=None):
    W, H = req["size"]
    ag = req["agents"]
    sp_raw = half_up(req["sigma"] * max(W, H))
    spots = max(ag, sp_raw)
    br_raw = half_up(req["rho"] * spots)
    brands = max(2, min(spots, br_raw))
    jam_req = req["busy"] + req["gap"]
    jam = min(10, jam_req)
    c = dict(layer=layer, kind=kind, note=note, target_axis=target, W=W, H=H, days=req["days"], agents=ag, spots=spots,
             brands=brands, s=req["s"], phi=req["phi"], busy=req["busy"], jam=jam, t=req["t"], traffic=traffic)
    c["terrain"] = [round(a + (b - a) * req["t"], 4) for a, b in zip(TERRAIN_A, TERRAIN_B)]
    c["rho"], c["sigma"], c["gap"] = round(brands / spots, 4), round(spots / max(W, H), 4), jam - req["busy"]
    adj = []

    def rec(axis, reqv, real, tol, reason):
        if abs(real - reqv) > 1e-9:
            adj.append(dict(axis=axis, requested=reqv, realized=round(real, 4),
                            type="rounding" if abs(real - reqv) <= tol + 1e-9 else "adjusted", reason=reason))
    rec("sigma", req["sigma"], c["sigma"], 0.5 / max(W, H),
        "spots = round(sigma * max(W,H))" + ("; raised to number of agents" if spots != sp_raw else ""))
    rec("rho", req["rho"], c["rho"], 0.5 / spots,
        "brands = round(rho * spots)" + ("; clamped to [2, spots]" if brands != br_raw else ""))
    if jam != jam_req:
        adj.append(dict(axis="gap", requested=req["gap"], realized=c["gap"], type="adjusted", reason="jam threshold capped at 10"))
    c["requested"] = {"side": (W + H) / 2, "days": req["days"], "agents": ag, "rho": req["rho"], "sigma": req["sigma"], "s": req["s"],
                      "phi": req["phi"], "busy": req["busy"], "gap": req["gap"], "t": req["t"]}
    c["adjustments"] = adj
    c["out_of_domain_axes"] = [n for n, v, (_, lo, hi) in zip(NAMES, vec(c), AXES) if v < lo - 1e-9 or v > hi + 1e-9]
    return c


def valid(c):
    return (c["spots"] >= c["agents"] and 2 <= c["brands"] <= c["spots"] and 4 <= c["days"] <= 10 and 1 <= c["busy"] <= 5
            and 2 <= c["jam"] <= 10 and c["jam"] > c["busy"] and 1.0 <= c["s"] <= 4.0 and 1.0 <= c["phi"] <= 3.0
            and c["spots"] <= max(c["W"], c["H"]) and 16 <= min(c["W"], c["H"]) and max(c["W"], c["H"]) <= 32)


def vec(c):
    return [(c["W"] + c["H"]) / 2, c["days"], c["agents"], c["brands"] / c["spots"], c["spots"] / max(c["W"], c["H"]),
            c["s"], c["phi"], c["busy"], c["jam"] - c["busy"], c["t"]]


def norm(v):
    return np.array([(x - lo) / (hi - lo) for x, (_, lo, hi) in zip(v, AXES)])


def pair_cover(vs):
    B = np.array([[min(2, max(0, int(3 * (x - lo) / (hi - lo)))) for x, (_, lo, hi) in zip(v, AXES)] for v in vs])
    seen = sum(len({(a, b) for a, b in B[:, [i, j]]}) for i, j in itertools.combinations(range(len(AXES)), 2))
    return seen / (9 * 45)


def central(c):
    return int(np.sum((norm(vec(c)) >= 1 / 3 - 1e-9) & (norm(vec(c)) <= 2 / 3 + 1e-9))) >= CENTRAL_AXES


def real_cases():
    out, seen = [], set()
    for src in ("questions", "mock"):
        for p in sorted(glob.glob(str(ROOT / "data" / src / "*.json"))):
            pl = json.loads(Path(p).read_text(encoding="utf-8")); x = pl["data"]; m = x["map"]
            key = hashlib.sha256(json.dumps(m, sort_keys=True).encode() + json.dumps(x["spots"], sort_keys=True).encode()).hexdigest()
            if key in seen:
                continue
            seen.add(key)
            W, H, st = m["width"], m["height"], x["daySteps"]
            flat = [c for row in m["cells"] for c in row]
            t = min(1.0, max(0.0, (flat.count(0) / len(flat) - .21) / .25))
            sp, br = len(x["spots"]), len({q["brand"] for q in x["spots"]})
            starts = {tuple(tm["agents"]) for tm in x["teams"]}
            ag = len(next(iter(starts)))
            c = dict(layer="L1", kind="real", note=f"real {src}:{pl.get('name') or Path(p).stem[:3]}", target_axis=None, W=W, H=H, days=len(st),
                     agents=ag, spots=sp, brands=br, s=round(sum(st) / len(st) / (W + H), 3), phi=round(x["fuelLimits"] / st[0], 3),
                     busy=x["busyThreshold"], jam=x["jammedThreshold"], t=round(t, 3), traffic="all4",
                     source_file=f"data/{src}/{Path(p).name}", map_spots_sha256=key[:16], config_sha256=config_hash(x), distinct_start_lists=len(starts),
                     start_cells=list(next(iter(starts))), teams=len(x["teams"]))
            c["terrain"] = [round(a + (b - a) * c["t"], 4) for a, b in zip(TERRAIN_A, TERRAIN_B)]
            c["rho"], c["sigma"], c["gap"] = round(br / sp, 4), round(sp / max(W, H), 4), c["jam"] - c["busy"]
            c["requested"] = dict(zip(NAMES, vec(c)))
            c["adjustments"] = []
            c["out_of_domain_axes"] = [n for n, v, (_, lo, hi) in zip(NAMES, vec(c), AXES) if v < lo - 1e-9 or v > hi + 1e-9]
            out.append(c)
    return out


def dev_cases():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "instances" / "dev" / "*.json"))):
        pl = json.loads(Path(p).read_text(encoding="utf-8")); x = pl["data"]; m = x["map"]
        name = pl.get("name") or ""
        if name.split("_")[1][:1] == "S":
            continue
        W, H, st = m["width"], m["height"], x["daySteps"]
        flat = [c for row in m["cells"] for c in row]
        t = min(1.0, max(0.0, (flat.count(0) / len(flat) - .21) / .25))
        out.append(dict(W=W, H=H, days=len(st), agents=max(len(tm["agents"]) for tm in x["teams"]), spots=len(x["spots"]),
                        brands=len({q["brand"] for q in x["spots"]}), s=sum(st) / len(st) / (W + H), phi=x["fuelLimits"] / st[0],
                        busy=x["busyThreshold"], jam=x["jammedThreshold"], t=t))
    return out


def draw(rng, layer="L3", kind="space-filling", u=None):
    """one valid random case: u is a vector of 10 uniforms (Latin hypercube row) or None (iid); u[8] picks the (busy, gap) pair"""
    u = rng.random(10) if u is None else u
    W = 16 + min(16, int(u[0] * 17)); H = int(min(32, max(16, W + int(round((u[1] - .5) * 10)))))
    req = dict(size=(W, H), days=4 + min(6, int(u[2] * 7)), agents=4 + min(3, int(u[3] * 4)), rho=round(.5 + .4 * u[4], 3),
               sigma=round(.5 + .5 * u[5], 3), s=round(1.2 + 2.6 * u[6], 3), phi=round(1 + 2 * u[7], 3),
               busy=PAIRS[min(len(PAIRS) - 1, int(u[8] * len(PAIRS)))][0], gap=PAIRS[min(len(PAIRS) - 1, int(u[8] * len(PAIRS)))][1], t=round(float(u[9]), 3))
    return make(layer, kind, "random valid case", req, "mid")


def select(cand, cvec, base_vecs, n, rng, mode):
    """choose n cases from the pool in three phases so the quotas are always reachable:
    1) the central quota, 2) unmet day and agent quotas, 3) the rest. Within a phase: maximin (or random for the baseline)."""
    base = np.array(base_vecs)
    mind = np.min(np.linalg.norm(cvec[:, None, :] - base[None], axis=2), axis=1)
    taken = np.zeros(len(cand), bool); chosen = []
    days_n = {d: 0 for d in range(4, 11)}; ag_n = {a: 0 for a in range(4, 8)}; cen_n = 0
    cen = np.array([central(c) for c in cand])

    def pick(ok):
        nonlocal mind, cen_n
        idx = np.flatnonzero(ok & ~taken)
        i = int(rng.choice(idx)) if mode == "random" else int(idx[np.argmax(mind[idx])])
        taken[i] = True; chosen.append(i)
        c = cand[i]; days_n[c["days"]] += 1; ag_n[c["agents"]] += 1; cen_n += int(cen[i])
        mind = np.minimum(mind, np.linalg.norm(cvec - cvec[i], axis=1))

    while len(chosen) < n and cen_n < QUOTA_CENTRAL:
        pick(cen)
    while len(chosen) < n and (any(v < QUOTA_DAYS for v in days_n.values()) or any(v < QUOTA_AGENTS for v in ag_n.values())):
        need_d = {d for d, v in days_n.items() if v < QUOTA_DAYS}; need_a = {a for a, v in ag_n.items() if v < QUOTA_AGENTS}
        pick(np.array([c["days"] in need_d or c["agents"] in need_a for c in cand]))
    while len(chosen) < n:
        pick(np.ones(len(cand), bool))
    return chosen


def quota_report(cs):
    return {"days_min_count": min(sum(1 for c in cs if c["days"] == d) for d in range(4, 11)),
            "agents_min_count": min(sum(1 for c in cs if c["agents"] == a) for a in range(4, 8)),
            "central_count": sum(central(c) for c in cs),
            "met": all(sum(1 for c in cs if c["days"] == d) >= QUOTA_DAYS for d in range(4, 11))
            and all(sum(1 for c in cs if c["agents"] == a) >= QUOTA_AGENTS for a in range(4, 8))
            and sum(central(c) for c in cs) >= QUOTA_CENTRAL}


def probe_stats(P, D):
    d = np.min(np.linalg.norm(P[:, None, :] - D[None], axis=2), axis=1)
    return {"median": float(np.median(d)), "p90": float(np.percentile(d, 90)), "p95": float(np.percentile(d, 95)), "max": float(d.max())}


def dump(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")


def main():
    rng = np.random.default_rng(SEED)
    cases = real_cases()
    for bn, base in BASE.items():          # L2: one axis at a time, from each base
        bc = make("L2", "base", "base", base, "all4")
        for ax, lv in LEVELS.items():
            for v in lv:
                if v == base[ax]:
                    continue
                p = dict(base); p[ax] = v
                c = make("L2", "ofat", f"OFAT base {bn}: {ax}={v}", p, "all4", target=ax)
                bad = [a for a in c["adjustments"] if a["type"] == "adjusted"]
                if bad:
                    c["kind"] = "interaction"
                changed = [ax] + [a["axis"] for a in bad if a["axis"] != ax]
                c["changed_axes"] = changed
                c["rounded_axes"] = [a["axis"] for a in c["adjustments"] if a["type"] == "rounding" and a["axis"] != ax]
                if valid(c):
                    cases.append(c)
    for side, d, phi, s in itertools.product((16, 32), (4, 10), (1.0, 3.0), (1.2, 3.8)):   # L4 corners
        p = dict(BASE["A"]); p.update(size=(side, side), days=d, phi=phi, s=s)
        c = make("L4", "corner", f"corner side={side} days={d} phi={phi} s={s}", p, "mid")
        c["changed_axes"] = ["side", "days", "phi", "s"]
        if valid(c):
            cases.append(c)
    fixed = [c for c in cases]
    fixed_vecs = [norm(vec(c)) for c in fixed]
    # L3: Latin hypercube pool (10 columns: W, H offset, days, agents, rho, sigma, s, phi, (busy,gap) pair, t), realized values, then quota + maximin selection
    u = np.stack([(rng.permutation(N_CAND) + rng.random(N_CAND)) / N_CAND for _ in range(10)], axis=1)
    pool = [c for c in (draw(rng, u=r) for r in u) if valid(c)]
    pvec = np.array([norm(vec(c)) for c in pool])
    picked = select(pool, pvec, fixed_vecs, N_L3, rng, "maximin")
    l3 = [pool[i] for i in picked]
    for c in l3:
        c["kind"] = "space-filling"; c["changed_axes"] = []
    cases += l3
    for k, c in enumerate(cases):
        c["id"] = f"K{k+1:03d}"
    D = np.array([norm(vec(c)) for c in cases])
    # validation probes: iid uniform valid cases, different seed from the pool. This is a validation set, not a final holdout.
    prng = np.random.default_rng(PROBE_SEED)
    probes = []
    while len(probes) < N_PROBE:
        c = draw(prng, layer="probe")
        if valid(c):
            probes.append(c)
    P = np.array([norm(vec(c)) for c in probes])
    mine = probe_stats(P, D)
    brng = np.random.default_rng(SEED + 7)
    base_stats = []
    for _ in range(N_BASELINE):
        ids = select(pool, pvec, fixed_vecs, N_L3, brng, "random")
        DD = np.vstack([np.array(fixed_vecs), pvec[ids]])
        base_stats.append(probe_stats(P, DD))
    pct = {k: float(np.percentile([b[k] for b in base_stats], ACCEPT_PCT)) for k in ("p95", "max")}
    beat = {k: float(np.mean([mine[k] <= b[k] for b in base_stats])) for k in ("median", "p90", "p95", "max")}
    dev = dev_cases()
    dev_stats = probe_stats(P, np.array([norm(vec(c)) for c in dev]))
    by = lambda L: [c for c in cases if c["layer"] in L]
    l2 = by(["L2"])
    summ = {
        "seeds": {"design": SEED, "validation_probes": PROBE_SEED, "holdout_probes_registered_not_generated": HOLDOUT_PROBE_SEED},
        "n_cases": len(cases), "by_layer": {L: len(by([L])) for L in ("L1", "L2", "L3", "L4")},
        "l2_kinds": {k: sum(1 for c in l2 if c["kind"] == k) for k in ("ofat", "interaction")},
        "l2_with_rounding_only_other_axes": sum(1 for c in l2 if c["kind"] == "ofat" and c["rounded_axes"]),
        "cases_with_out_of_domain_realized_axes": sorted({c["id"]: c["out_of_domain_axes"] for c in cases if c["out_of_domain_axes"]}.items()),
        "instances": sum(4 if c["traffic"] == "all4" else 1 for c in cases),
        "l3_quotas": {"required": {"days_each": QUOTA_DAYS, "agents_each": QUOTA_AGENTS, "central": QUOTA_CENTRAL, "central_def": f">= {CENTRAL_AXES} of 10 normalized axes in [1/3, 2/3]"},
                      "achieved_on_realized_values": quota_report(l3),
                      "days_counts": {d: sum(1 for c in l3 if c["days"] == d) for d in range(4, 11)},
                      "agents_counts": {a: sum(1 for c in l3 if c["agents"] == a) for a in range(4, 8)}},
        "pair_bin_coverage_realized_secondary": {"dev (A,B; 48 maps)": round(pair_cover([vec(c) for c in dev]), 3),
                                                  "L1 real": round(pair_cover([vec(c) for c in by(['L1'])]), 3),
                                                  "L1+L2": round(pair_cover([vec(c) for c in by(['L1', 'L2'])]), 3),
                                                  "all four layers": round(pair_cover([vec(c) for c in cases]), 3)},
        "validation_probe_distance": {"n_probes": N_PROBE, "design": {k: round(v, 3) for k, v in mine.items()},
                                      "dev": {k: round(v, 3) for k, v in dev_stats.items()},
                                      "random_L3_baseline_percentile_%d" % ACCEPT_PCT: {k: round(v, 3) for k, v in pct.items()},
                                      "share_of_random_designs_the_design_is_at_least_as_good_as": {k: round(v, 3) for k, v in beat.items()}},
        "acceptance_rule": f"accept if design p95 and max probe distance are both <= the {ACCEPT_PCT}th percentile of {N_BASELINE} random L3 designs "
                           "(same L1, L2, L4, same pool, same quotas). Fixed before running; the probe set is validation, not holdout.",
        "accepted": bool(mine["p95"] <= pct["p95"] and mine["max"] <= pct["max"]),
    }
    meta = {"revision": 2, "python": platform.python_version(), "numpy": np.__version__, "fixed_factors": FIXED_FACTORS,
            "rounding_rule": "realized sigma may differ from requested by at most 0.5/max(W,H), realized rho by at most 0.5/spots (half_up rounding of an integer). "
                             "Larger deviations or a capped jam threshold make the adjustment type 'adjusted' and the L2 case kind 'interaction'.",
            "sources": "experiments/E022_cases/constraints_sources.md"}
    summ["meta"] = meta
    canon = json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    summ["cases_sha256_canonical"] = hashlib.sha256(canon).hexdigest()
    (HERE / "results").mkdir(exist_ok=True)
    dump(HERE / "results" / "cases_draft.json", {"meta": meta, "cases": cases})
    dump(HERE / "results" / "coverage_summary.json", summ)
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
