#!/usr/bin/env python3
"""E021 step 1b: how well does dev cover the official boards? Reads results/features.json.

    python experiments/E021_coverage/analyze.py

For every official map (practice + mock, duplicates removed) it measures
  (a) which features fall outside the range of the dev maps of the same template (A or B),
  (b) the distance to the nearest dev map in the standardized feature space, against the distance
      between dev maps of the same template (leave one out).
Distances use features that vary; each feature is divided by its standard deviation over real + dev A/B.
Writes results/coverage.json and figures/pca.png.
"""

from __future__ import annotations
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DEV = ("dev_A", "dev_B")


def main() -> None:
    raw = json.loads((HERE / "results" / "features.json").read_text(encoding="utf-8"))
    keys = [k for k, _ in raw["features"]]
    labels = dict(raw["features"])
    recs = raw["instances"]
    real = [r for r in recs if r["family"] in ("practice", "mock")]
    dev = [r for r in recs if r["family"] in DEV]
    stress = [r for r in recs if r["family"] == "dev_S"]

    def mat(rs):
        return np.array([[r["features"][k] for k in keys] for r in rs], dtype=float)

    pool = np.vstack([mat(real), mat(dev)])
    sd = pool.std(axis=0)
    used = [i for i, s in enumerate(sd) if s > 1e-9]
    drop = [keys[i] for i in range(len(keys)) if i not in used]
    mu = pool.mean(axis=0)

    def z(rs):
        return (mat(rs) - mu)[:, used] / sd[used]

    Zr, Zd, Zs = z(real), z(dev), z(stress)

    def template(r):  # the two templates differ in day count and map size
        return "B" if r["features"]["days"] <= 7 else "A"

    # leave-one-out nearest neighbour distance inside dev, per template
    base = {}
    for t in "AB":
        idx = [i for i, r in enumerate(dev) if template(r) == t]
        d = []
        for i in idx:
            others = [j for j in idx if j != i]
            d.append(float(np.min(np.linalg.norm(Zd[others] - Zd[i], axis=1))))
        base[t] = {"n": len(idx), "median": float(np.median(d)), "p90": float(np.percentile(d, 90)), "max": float(np.max(d))}

    rows = []
    for i, r in enumerate(real):
        t = template(r)
        idx = [j for j, x in enumerate(dev) if template(x) == t]
        dist = np.linalg.norm(Zd[idx] - Zr[i], axis=1)
        nn = int(np.argmin(dist))
        near = dev[idx[nn]]
        outside = []
        for k_i, k in enumerate(keys):
            vals = [dev[j]["features"][k] for j in idx]
            v = r["features"][k]
            if v < min(vals) - 1e-9 or v > max(vals) + 1e-9:
                outside.append({"feature": k, "value": round(v, 4), "dev_min": round(min(vals), 4), "dev_max": round(max(vals), 4)})
        rows.append({
            "name": r["name"], "source": r["source"], "also_in": r["also_in"], "template": t,
            "nearest_dev": near["name"], "distance": round(float(dist[nn]), 3),
            "within_p90": bool(dist[nn] <= base[t]["p90"]), "outside_dev_range": outside,
        })

    out = {"dropped_constant_features": drop, "n_real": len(real), "n_dev": len(dev), "n_stress": len(stress),
           "dev_leave_one_out_nn": base, "real": rows}
    (HERE / "results" / "coverage.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("constant features dropped:", drop)
    print("dev LOO nearest-neighbour distance:", {t: {k: round(v, 2) for k, v in b.items()} for t, b in base.items()})
    for r in rows:
        print(f"{r['source']}:{r['name']:4} T={r['template']} nearest={r['nearest_dev']:8} d={r['distance']:5.2f} "
              f"{'in ' if r['within_p90'] else 'OUT'} outside={[o['feature'] for o in r['outside_dev_range']]}")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        print("no matplotlib, figure skipped")
        return
    # Axes come from the official + dev A/B maps; stress maps are projected onto them and the ones
    # that fall outside the frame are counted, not drawn.
    Z0 = np.vstack([Zr, Zd])
    c = Z0.mean(axis=0)
    u, s, vt = np.linalg.svd(Z0 - c, full_matrices=False)
    proj = lambda M: (M - c) @ vt[:2].T
    Pr, Pd, Ps = proj(Zr), proj(Zd), proj(Zs)
    expl = s[:2] ** 2 / np.sum(s ** 2)
    lo = np.minimum(Pr.min(axis=0), Pd.min(axis=0))
    hi = np.maximum(Pr.max(axis=0), Pd.max(axis=0))
    pad = (hi - lo) * 0.25
    lo, hi = lo - pad, hi + pad
    inside = np.all((Ps >= lo) & (Ps <= hi), axis=1)
    fig, ax = plt.subplots(figsize=(7.2, 5.2), dpi=140)
    ax.scatter(Ps[inside, 0], Ps[inside, 1], s=26, marker="s", facecolors="none", edgecolors="#8a8f98", label=f"dev S (stress), {int(inside.sum())}/{len(Ps)} trong khung")
    ax.scatter(Pd[:, 0], Pd[:, 1], s=22, c=["#2b6cb0" if template(r) == "A" else "#2f9e6b" for r in dev], alpha=.75, label="dev A (xanh dương), B (xanh lá)")
    ax.scatter(Pr[:, 0], Pr[:, 1], s=70, marker="*", c="#d6453d", edgecolors="black", linewidths=.5, label="map thật (practice + mock)")
    ax.set_xlim(lo[0], hi[0])
    ax.set_ylim(lo[1], hi[1])
    ax.set_xlabel(f"PC1 ({expl[0]*100:.0f}% phương sai)")
    ax.set_ylabel(f"PC2 ({expl[1]*100:.0f}% phương sai)")
    ax.set_title("Không gian đặc trưng của đề")
    ax.legend(loc="best", fontsize=8)
    ax.grid(alpha=.2)
    fig.tight_layout()
    (HERE / "figures").mkdir(exist_ok=True)
    fig.savefig(HERE / "figures" / "pca.png")
    print("figure saved; explained variance", [round(float(x), 3) for x in expl], "stress inside frame", int(inside.sum()), "of", len(Ps))


if __name__ == "__main__":
    main()
