# E050 — Stockfish-NNUE Pairwise Learned Value Function (`Clean10 × tot_stock`)

## 1. Dataset & Leave-One-Family-Out CV (Zero Leakage)
- Collected **1,552** counterfactual post-Day-`d` states → **2,216** within-`(map, day)` pairs across all 8 dev families (`DEV_A`, `DEV_B`, `DEV_S`, `TD`, `OD_AR`, `OD_CH`, `OD_CL`, `OD_EX`) in both Solo (`1,776` pairs) and Multi-team (`440` pairs), via [scripts/collect_value_data.py](../../scripts/collect_value_data.py).
- Trained & evaluated via strict **Leave-One-Family-Out CV** on GTX 1080 Ti CUDA ([scripts/train_value_fn.py](../../scripts/train_value_fn.py)):
  - `All18` Linear (`l2=25`): `r = +0.332`, `R² = +0.095`, `Acc2 = 0.650`, `Acc5 = 0.680` (Solo `r=+0.320`, Multi `r=+0.405`).
  - `MLP13 × tot_stock` (3-seed Siamese MLP, leak-free internal 85/15 early stopping): `r = +0.350`, `R² = +0.100`, `Acc2 = 0.677`, `Acc5 = 0.696`.
  - **Winner — `Clean10 × tot_stock` (`l2=25`, `val_mode=4`):**
    - **`r = +0.391`** (Solo `+0.380`, Multi `+0.430`), **`R² = +0.147`**, `Acc2 = 0.659`, `Acc5 = 0.680`.
    - Positive `r` on **8/8 unseen families** (`+0.285` to `+0.513`) and positive `R²` on **7/8 unseen families** (`DEV_A +0.063`, `DEV_B +0.140`, `OD_AR +0.125`, `OD_CH +0.194`, `OD_CL +0.054`, `OD_EX +0.136`, `TD +0.093`).
    - All **10/10 weights** have physically coherent signs (`mean_fuel_ratio +1.42`, `starv_50 -18.60`, `voronoi_mean -7.43`, `voronoi_max -1.49`, `ref_to_lowf_dist -1.34`, `jam_frac -6.86`, `busy_frac -5.52`, `jam_near_spot -2.81`, `cur_d2_jam_risk -2.13`, `cur_d2_busy_risk -4.02`).
    - Embedded directly as 10 `constexpr float` weights in [src/solvers/cpp_core/hex_engine.cpp](../../src/solvers/cpp_core/hex_engine.cpp) (`< 0.001 ms` evaluation, zero runtime ML dependency), strictly touching `disc_c3` only (never overriding `C1`/`C2`).

## 2. Controlled Dev Benchmark Results (`m4_a15_r015` vs `v5.1` base, same 32-vCPU server)
| Set | Result | `ΔC1` | `ΔC2` | `ΔC3` | Notes |
|---|---|---:|---:|---:|---|
| `practice_m28` (5 unseen maps) | **3W / 2L / 0T** | `0` | `-2` | **`+23`** | `Q2: 524→534`, `Q4: 318→319` |
| `tight_dev` (20 maps) | **12W / 6L / 2T** | `0` | **`+10`** | **`+21`** | `TD_C09: 306→313 (+7 C2)` |
| `ood_dev` SOLO (40 maps) | **20W / 10L / 10T** (`p=0.099`) | `0` | **`+1`** | **`+148`** | Won all 4 OOD families; `maxDay 9.91s < 11.74s` |
| **Total SOLO Dev (65 maps)** | **35W / 18L / 12T (`p=0.027`)** | **`0`** | **`+9`** | **`+192`** | Statistically significant 2:1 win ratio |
| `ood_dev` Arena N4 (40 multi-team) | 13W / 23L / 4T (`#1: 20→20`) | `0` | `-3` | `-` | `val_root` double-counts Day `d+1` fuel/Voronoi when traffic features are zeroed; `tot_stock` up to 296 over-amplified on `OD_CL`/`OD_EX` |

## 3. Conclusion
- **SOLO-gated (`!multi_team`) + scale cap `min(3.2, tot_stock / 50.0)`** promoted into **E051 (`cpp_planner` v5.2)**.
- Multi-team (`multi_team=true`) disables `val_mode=4` to avoid double-counting.
