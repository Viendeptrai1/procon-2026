#!/usr/bin/env python3
"""Train & Leave-One-Family-Out cross-validate Stockfish-NNUE Pairwise Value Function (E050).

Runs on CUDA GPU (GTX 1080 Ti / T4) or CPU, compares:
  1. Pairwise Ridge Linear (18 weights)
  2. Pairwise Siamese MLP (18 -> 16 Tanh -> 1, 321 params, Huber loss + L2)
Evaluates strict Leave-One-Family-Out CV across all 8 map families (DEV_A, DEV_B, DEV_S, TD, OD_AR, OD_CH, OD_CL, OD_EX)
and exports pure C++17 header `value_net_weights.hpp` (<0.005 ms evaluation, zero ML dependencies at contest time).
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

FEATURE_NAMES = [
    "mean_fuel_ratio", "min_fuel_ratio", "starv_25", "starv_50", "fuel_runway",
    "voronoi_mean", "voronoi_max", "on_spot_frac", "uniq_brand_start", "ref_to_lowf_dist",
    "jam_frac", "busy_frac", "jam_near_spot", "cur_d2_jam_risk", "cur_d2_busy_risk",
    "rem_days_norm", "tight_c2_ratio", "is_multi_team",
]


def load_pairs(jsonl_path: Path, target: str = "disc_c3_rem"):
    rows = [json.loads(line) for line in open(jsonl_path) if line.strip()]
    seen_row = set()
    groups = defaultdict(list)
    for r in rows:
        rk = (r["set"], r["instance"], r["multi_team"], r["day"], r["tag"])
        if rk in seen_row:
            continue
        seen_row.add(rk)
        key = (r["set"], r["instance"], r["multi_team"], r["day"])
        groups[key].append(r)

    X1, X2, Y, fams, multis = [], [], [], [], []
    for key, g in groups.items():
        if len(g) < 2:
            continue
        fam = g[0]["family"]
        mt = int(g[0]["multi_team"])
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                # Normalize delta by rem_days? Keep raw serving delta (exact Bellman units!)
                dy = float(g[i][target] - g[j][target])
                X1.append(g[i]["features"])
                X2.append(g[j]["features"])
                Y.append(dy)
                fams.append(fam)
                multis.append(mt)
    return (
        np.asarray(X1, dtype=np.float32),
        np.asarray(X2, dtype=np.float32),
        np.asarray(Y, dtype=np.float32),
        np.asarray(fams),
        np.asarray(multis),
        len(rows),
    )


def fit_ridge_pairwise(X1, X2, Y, l2: float = 10.0):
    D = X1 - X2
    # Standardize using combined X1, X2 scale
    all_x = np.vstack([X1, X2])
    mu = all_x.mean(axis=0)
    sd = np.maximum(all_x.std(axis=0), 1e-4)
    Dn = D / sd
    A = Dn.T @ Dn + l2 * np.eye(Dn.shape[1], dtype=np.float32)
    b = Dn.T @ Y
    w_n = np.linalg.solve(A, b)
    w_raw = w_n / sd
    return w_raw, mu, sd


class PairwiseMLP(nn.Module):
    def __init__(self, d_in: int = 18, hidden: int = 16):
        super().__init__()
        self.fc1 = nn.Linear(d_in, hidden)
        self.act = nn.Tanh()
        self.fc2 = nn.Linear(hidden, 1, bias=False)

    def value(self, x: torch.Tensor) -> torch.Tensor:
        return self.fc2(self.act(self.fc1(x))).squeeze(-1)

    def forward(self, x1: torch.Tensor, x2: torch.Tensor) -> torch.Tensor:
        return self.value(x1) - self.value(x2)


def train_mlp(
    X1_tr, X2_tr, Y_tr, X1_te, X2_te,
    hidden=16, wd=1e-2, epochs=250, seed=0, device="cpu",
):
    torch.manual_seed(seed)
    np.random.seed(seed)
    # Honest internal 85/15 split of training fold for early stopping (zero leakage from held-out family!)
    rng = np.random.default_rng(seed + 1009)
    n_all = len(Y_tr)
    perm_all = rng.permutation(n_all)
    cut = max(1, int(0.85 * n_all))
    ti, vi = perm_all[:cut], perm_all[cut:]
    if len(vi) == 0:
        vi = ti

    all_x = np.vstack([X1_tr, X2_tr])
    mu = all_x.mean(axis=0).astype(np.float32)
    sd = np.maximum(all_x.std(axis=0), 1e-4).astype(np.float32)

    t_x1 = torch.tensor((X1_tr[ti] - mu) / sd, device=device)
    t_x2 = torch.tensor((X2_tr[ti] - mu) / sd, device=device)
    t_y = torch.tensor(Y_tr[ti], device=device)

    v_x1 = torch.tensor((X1_tr[vi] - mu) / sd, device=device)
    v_x2 = torch.tensor((X2_tr[vi] - mu) / sd, device=device)
    v_y = torch.tensor(Y_tr[vi], device=device)

    te_x1 = torch.tensor((X1_te - mu) / sd, device=device)
    te_x2 = torch.tensor((X2_te - mu) / sd, device=device)

    model = PairwiseMLP(X1_tr.shape[1], hidden).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=wd)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    loss_fn = nn.HuberLoss(delta=5.0)

    best_loss = 1e18
    best_state = None
    n = len(ti)
    bs = 256
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(n, device=device)
        for s in range(0, n, bs):
            idx = perm[s : s + bs]
            opt.zero_grad()
            pred = model(t_x1[idx], t_x2[idx])
            loss = loss_fn(pred, t_y[idx])
            loss.backward()
            opt.step()
        sched.step()
        model.eval()
        with torch.no_grad():
            vl = loss_fn(model(v_x1, v_x2), v_y).item()
            if vl < best_loss:
                best_loss = vl
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        pred_te = model(te_x1, te_x2).cpu().numpy()
    return model.cpu(), mu, sd, pred_te


def metrics(y_true: np.ndarray, y_pred: np.ndarray, thresh: float = 2.0):
    mask = np.abs(y_true) >= thresh
    acc = float(np.mean((y_pred[mask] > 0) == (y_true[mask] > 0))) if mask.any() else 0.5
    mask5 = np.abs(y_true) >= 5.0
    acc5 = float(np.mean((y_pred[mask5] > 0) == (y_true[mask5] > 0))) if mask5.any() else 0.5
    corr = float(np.corrcoef(y_true, y_pred)[0, 1]) if np.std(y_pred) > 1e-8 and np.std(y_true) > 1e-8 else 0.0
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - y_true.mean()) ** 2)) + 1e-9
    r2 = 1.0 - ss_res / ss_tot
    return acc, acc5, corr, r2, int(mask.sum()), int(mask5.sum())


def export_cpp_header(out_hpp: Path, mode: str, w_lin: np.ndarray, mu: np.ndarray, sd: np.ndarray, mlp_models: list | None = None):
    lines = [
        "// Auto-generated by scripts/train_value_fn.py (E050 Stockfish-NNUE Value Function)",
        "#pragma once",
        "#include <cmath>",
        "namespace hex_val {",
        f"static constexpr int kNumFeats = {len(w_lin)};",
        "static constexpr float kLinearW[kNumFeats] = {",
        "    " + ", ".join(f"{float(v):.6f}f" for v in w_lin),
        "};",
        "static inline double eval_linear_c3(const float f[kNumFeats]) {",
        "    double s = 0.0;",
        "    for (int i = 0; i < kNumFeats; ++i) s += (double)kLinearW[i] * (double)f[i];",
        "    return s;",
        "}",
    ]
    if mlp_models:
        # Export ensemble average of MLPs (or single best MLP)
        H = mlp_models[0].fc1.out_features
        lines.append(f"static constexpr int kHidden = {H};")
        lines.append(f"static constexpr int kNumNets = {len(mlp_models)};")
        lines.append("static constexpr float kMu[kNumFeats] = { " + ", ".join(f"{float(v):.6f}f" for v in mu) + " };")
        lines.append("static constexpr float kSd[kNumFeats] = { " + ", ".join(f"{float(v):.6f}f" for v in sd) + " };")
        for ni, m in enumerate(mlp_models):
            W1 = m.fc1.weight.detach().numpy()  # (H, D)
            b1 = m.fc1.bias.detach().numpy()    # (H,)
            W2 = m.fc2.weight.detach().numpy().reshape(-1)  # (H,)
            lines.append(f"static constexpr float kW1_{ni}[kHidden][kNumFeats] = {{")
            for h in range(H):
                lines.append("    { " + ", ".join(f"{float(v):.6f}f" for v in W1[h]) + " },")
            lines.append("};")
            lines.append(f"static constexpr float kB1_{ni}[kHidden] = {{ " + ", ".join(f"{float(v):.6f}f" for v in b1) + " };")
            lines.append(f"static constexpr float kW2_{ni}[kHidden] = {{ " + ", ".join(f"{float(v):.6f}f" for v in W2) + " };")
        lines.append("static inline double eval_mlp_c3(const float f[kNumFeats]) {")
        lines.append("    float xn[kNumFeats];")
        lines.append("    for (int i = 0; i < kNumFeats; ++i) xn[i] = (f[i] - kMu[i]) / kSd[i];")
        lines.append("    double tot = 0.0;")
        for ni in range(len(mlp_models)):
            lines.append(f"    {{ double out = 0.0; for (int h = 0; h < kHidden; ++h) {{ float z = kB1_{ni}[h]; for (int i = 0; i < kNumFeats; ++i) z += kW1_{ni}[h][i] * xn[i]; out += (double)kW2_{ni}[h] * std::tanh((double)z); }} tot += out; }}")
        lines.append("    return tot / (double)kNumNets;")
        lines.append("}")
    lines.append("} // namespace hex_val")
    out_hpp.write_text("\n".join(lines) + "\n")
    print(f"Exported C++ value header to {out_hpp} (mode={mode})")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="experiments/E050_learned_value_function/data/counterfactual_dev.jsonl")
    p.add_argument("--target", default="disc_c3_rem", choices=["disc_c3_rem", "c3_rem", "c2_rem"])
    p.add_argument("--out-hpp", default="experiments/E050_learned_value_function/value_net_weights.hpp")
    args = p.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Training on device={device} (CUDA avail={torch.cuda.is_available()})")

    X1, X2, Y, fams, multis, n_states = load_pairs(Path(args.data), args.target)
    print(f"Loaded {n_states} states -> {len(Y)} counterfactual within-(map,day) pairs across families: {sorted(set(fams))}")
    print(f"Target {args.target}: std={Y.std():.2f}, |dy|>=2: {(np.abs(Y)>=2).sum()}, |dy|>=5: {(np.abs(Y)>=5).sum()}")

    # Leave-One-Family-Out CV
    unique_fams = sorted(set(fams))
    oof_lin = np.zeros_like(Y)
    oof_mlp = np.zeros_like(Y)
    print("\n=== LEAVE-ONE-FAMILY-OUT CROSS-VALIDATION ===")
    print(f"{'Family':8s} {'Pairs':>6s} | {'Lin Acc2':>8s} {'Lin Acc5':>8s} {'Lin r':>7s} {'Lin R2':>7s} | {'MLP Acc2':>8s} {'MLP Acc5':>8s} {'MLP r':>7s} {'MLP R2':>7s}")
    for fam in unique_fams:
        va = (fams == fam)
        tr = ~va
        w_lin, _, _ = fit_ridge_pairwise(X1[tr], X2[tr], Y[tr], l2=25.0)
        p_lin = (X1[va] - X2[va]) @ w_lin
        oof_lin[va] = p_lin

        # 3-seed MLP ensemble on GPU (strictly zero leakage from held-out family!)
        preds = []
        for sd_i in range(3):
            _, _, _, pm = train_mlp(X1[tr], X2[tr], Y[tr], X1[va], X2[va], hidden=16, wd=2e-2, epochs=200, seed=sd_i, device=device)
            preds.append(pm)
        p_mlp = np.mean(preds, axis=0)
        oof_mlp[va] = p_mlp

        la2, la5, lr, lr2, n2, n5 = metrics(Y[va], p_lin)
        ma2, ma5, mr, mr2, _, _ = metrics(Y[va], p_mlp)
        print(f"{fam:8s} {va.sum():6d} | {la2:8.3f} {la5:8.3f} {lr:+7.3f} {lr2:+7.3f} | {ma2:8.3f} {ma5:8.3f} {mr:+7.3f} {mr2:+7.3f}")

    la2, la5, lr, lr2, n2, n5 = metrics(Y, oof_lin)
    ma2, ma5, mr, mr2, _, _ = metrics(Y, oof_mlp)
    print("-" * 92)
    print(f"{'OVERALL':8s} {len(Y):6d} | {la2:8.3f} {la5:8.3f} {lr:+7.3f} {lr2:+7.3f} | {ma2:8.3f} {ma5:8.3f} {mr:+7.3f} {mr2:+7.3f}")

    # Also check Solo vs Multi-team OOF separately
    for mt_val, label in [(0, "SOLO"), (1, "MULTI")]:
        m = (multis == mt_val)
        if m.sum() < 10:
            continue
        la2, la5, lr, lr2, _, _ = metrics(Y[m], oof_lin[m])
        ma2, ma5, mr, mr2, _, _ = metrics(Y[m], oof_mlp[m])
        print(f"{label:8s} {m.sum():6d} | {la2:8.3f} {la5:8.3f} {lr:+7.3f} {lr2:+7.3f} | {ma2:8.3f} {ma5:8.3f} {mr:+7.3f} {mr2:+7.3f}")

    # Fit final models on all dev pairs and print linear weights
    w_all, mu_all, sd_all = fit_ridge_pairwise(X1, X2, Y, l2=25.0)
    print("\n=== LEARNED LINEAR WEIGHTS (raw & standardized effect) ===")
    for name, w, s in zip(FEATURE_NAMES, w_all, sd_all):
        print(f"  {name:18s}: w={w:+9.4f}  (1-std effect = {w*s:+7.3f} C3)")

    # Fit final 3-seed MLP ensemble on all dev pairs (each seed uses its own internal 85/15 early-stopping split)
    final_mlps = []
    # Use shared global standardization for exported ensemble
    for sd_i in range(3):
        m, mu_m, sd_m, _ = train_mlp(X1, X2, Y, X1[:4], X2[:4], hidden=16, wd=2e-2, epochs=220, seed=sd_i, device=device)
        final_mlps.append(m)

    export_cpp_header(Path(args.out_hpp), "linear+mlp3", w_all, mu_m, sd_m, final_mlps)


if __name__ == "__main__":
    main()
