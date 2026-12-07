# E050 — Stockfish-NNUE Pairwise Learned Value Function (`V_theta(state)`)

- **Date:** 2026-12-07
- **Baseline:** `cpp_planner` v5.1 (`5eb428e` / `36bedd6`)
- **Motivation:**
  - E041, E042, E043, E048, and E049a consistently proved that `cpp_v5.1`'s single-day route generator already matches or exceeds Top-#1 peers, and adding extra single-day candidates causes **rollout selection overfitting ("winner's curse")** because `rollout_future` truncates after 2–3 days with zero valuation of the residual end-of-horizon state (`V(s_leaf) = 0`).
  - Hand-crafted terminal heuristics (`E048`: `-0.04 * starv + 0.003 * sum_ef - 0.10 * jam`) helped tight 32-brand maps (`tight_dev`, `tight_ho +3 C2`) but hurt standard `holdout` (`-4 C2, -50 C3`) because raw unnormalized penalties do not generalize across map regimes.
  - **Solution:** Learn a compact, scale-invariant, cross-family-regularized **Pairwise Value Function `V_theta(x(s))`** (Stockfish-NNUE style) from counterfactual full-match trajectories across **all dev map families** (`dev` 60 + `tight_dev` 20 + `ood_dev` 40 Solo + Multi-team), validate strictly via **Leave-One-Family-Out CV**, and export as pure C++17 `constexpr` float math (`< 0.01 ms`, zero ML runtime dependencies on contest day).

---

## 1. Universal Dimensionless State Feature Schema (`D = 18`)

Computed identically in Python (training) and C++ (`rollout_future` leaf, verified to `< 1e-5` discrepancy):

| # | Feature | Definition |
|---:|---|---|
| 0 | `mean_fuel_ratio` | `mean_p(end_fuel[p] / tank)` |
| 1 | `min_fuel_ratio` | `min_p(end_fuel[p] / tank)` |
| 2 | `starv_25` | `mean_p(max(0, 0.25 - end_fuel[p] / tank))` |
| 3 | `starv_50` | `mean_p(max(0, 0.50 - end_fuel[p] / tank))` |
| 4 | `fuel_runway` | `min(2.0, sum_p(end_fuel[p]) / max(1.0, P * next_S))` |
| 5 | `voronoi_mean` | `mean_sp(min_p hex_dist(sp, end_pos[p])) / max(1.0, next_S * 0.5)` |
| 6 | `voronoi_max` | `max_sp(min_p hex_dist(sp, end_pos[p])) / max(1.0, next_S * 0.5)` |
| 7 | `on_spot_frac` | fraction of patrols ending on a spot cell |
| 8 | `uniq_brand_start` | distinct brands among patrol end cells / `P` |
| 9 | `ref_to_lowf_dist` | `hex_dist(ref_pos, argmin_p end_fuel[p]) / max(1.0, next_S * 0.5)` (0 if no refueler) |
| 10 | `jam_frac` | `jammed_next / max(1, n_roads)` (0 if `multi_team`) |
| 11 | `busy_frac` | `congested_next / max(1, n_roads)` (0 if `multi_team`) |
| 12 | `jam_near_spot` | fraction of jammed road cells within hex-dist ≤ 3 of any spot (0 if `multi_team`) |
| 13 | `cur_d2_jam_risk` | fraction of road cells with `cur_road_stays >= max(1, jam_th - 1)` (0 if `multi_team`) |
| 14 | `cur_d2_busy_risk` | fraction of road cells with `cur_road_stays >= busy_th` (0 if `multi_team`) |
| 15 | `rem_days_norm` | `rem_days / 10.0` (remaining days strictly after state `s`) |
| 16 | `tight_c2_ratio` | `min(3.0, (n_brands / max(1, n_spots)) * (n_spots / max(1.0, P * next_S / 8.0)))` |
| 17 | `is_multi_team` | `1.0` if `multi_team` else `0.0` |

---

## 2. Counterfactual Pairwise Training Protocol (Zero Leakage)

- **Training maps (STRICTLY dev-only, ZERO blind leakage):**
  - `dev` (`DEV_A01..36`, `DEV_B01..12`, `DEV_S01..12` = 60 maps)
  - `tight_dev` (`TD_C01..20` = 20 maps)
  - `ood_dev` (`OD_AR/CH/CL/EX` = 40 maps, collected in BOTH Solo AND Multi-Team exogenous-traffic regimes!)
  - **NEVER** include `holdout`, `tight_ho`, `ood_sealed`, `final`, or `practice_m28` in training!
- **Counterfactual branching:**
  - At each day `d` with `>= 2` remaining days, extract 4–6 genuinely diverse candidate end-of-day states from the solver's candidate pool (max-C3, decongested/low-jam, high-fuel, spread/Voronoi, DEPOT).
  - Roll out the **entire remaining match** (`d+1 .. total_days - 1`) from each candidate state `s_i` using our real C++ engine (`cpp_v5.1` fast rollout mode) to record exact `(C2_rem(s_i), C3_rem(s_i))`.
- **Pairwise training objective:**
  - For every pair `(i, j)` from the same `(map, day, mode)`:
    - Target `y_c3 = (C3_rem(s_i) - C3_rem(s_j))` (actual serving delta!)
    - Target `y_c2 = (C2_rem(s_i) - C2_rem(s_j))` (actual remaining C2 delta!)
  - Train two compact models with **Huber loss + L2 weight decay**:
    1. **Pairwise Linear (`18` weights)** for `V_C3` and `V_C2`
    2. **Pairwise Tiny MLP (`18 → 16 Tanh → 1`, 321 params)** for `V_C3` and `V_C2`
- **Cross-Validation Gate (Leave-One-Family-Out across 8 families):**
  - Must achieve positive out-of-family pairwise accuracy (`> 58%` on non-trivial `|dC3| >= 3` pairs) and positive out-of-family `R²` across **all** major families (`DEV_A`, `DEV_B`, `TD`, `OD_*`) before embedding in C++.

---

## 3. Integration & Verification Gates

- **Integration:** Evaluate `V_C3(s_leaf)` (scaled conservatively by `alpha * gamma^(H+1)`, testing `alpha in {0.5, 1.0}` on dev only) at the leaf of `rollout_future` when `cur_ds.day < B.total_days` — **never** overriding hard simulated `C1`/`C2` (except optionally breaking ties or adding conservative `V_C2` only if CV confirms high `C2` AUROC).
- **Dev Gate:** Net win on `tight_dev`, `practice_m28`, `ood_dev` SOLO, AND non-regression / win on `ood_dev` Arena N4 (`#1 >= 23/40`).
- **Blind Promotion Gate:** Must pass `holdout` (72) + `tight_ho` (20) + `ood_sealed` SOLO (40) + `ood_sealed` Arena N4 (40) with `dC1 = 0`, `dC2 >= 0`, positive net `W - L` and `dC3`, `100% valid`, `cap = 0`, `max_day < 10s`.
