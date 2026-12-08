# E058: Pure Multi-Team Stockfish-NNUE Leaf Value Head (`MT-Clean`)

- **Date:** 2026-12-08
- **Branch:** `exp/e058-mt-value-head` (branched from locked `6344eec` `v5.2.1` on `docs-kb-and-traffic-fix`)
- **Control Baseline (Same Machine Apple M2):** `v5.2.1` (`val_mode=4, val_alpha=1.5, val_root=0.15, last_day_turbo=True`; on multi-team, `val_mode=4` is currently disabled -> `eff_val_mode = 0`).

---

## 1. Motivation & Hypothesis
- `E050` (`Clean10 × min(3.2, tot_stock / 50.0)`) proved that a tiny embedded linear value function significantly improves multi-day play on blind SOLO (`+2 C2, +45 C3` on blind `tight_ho`, `35W/18L p=0.027` on 65 dev maps).
- Currently `E050` is **disabled** on `multi_team` because:
  1. `E050` was trained 80% on SOLO data (`1,776` Solo pairs vs only `440` synthetic-traffic MT pairs).
  2. When tested on `ood_dev` N4 in E050, it used `val_root = 0.15` (double-counting Day `d+1` fuel/Voronoi) and uncapped `tot_stock / 50.0` (up to `5.92×`!).
- **Hypothesis:** Training a dedicated **pure Multi-Team, traffic-invariant, LEAF-ONLY (`val_root = 0.0` on multi-team)** linear value head on **~1,200+ counterfactual states collected under REAL C++-rival exogenous multi-team traffic** across `ood_dev` (`OD_AR/CH/CL/EX`), `contest_2026` (`V1/V3 N4/N8/N10`), and `dev` (`DEV_A/B/S`) (strictly ZERO leakage from `ood_sealed`, `holdout`, `tight_ho`, `final`, `practice_m28`) will generalize across unseen multi-team families (positive Leave-One-Family-Out CV `r` & `R²`) and improve `#1`, `Margin`, and `C3` on blind `ood_sealed` N4 without losing C1 or C2.

---

## 2. Protocol & Acceptance Gate (Locked BEFORE Blind Run)
1. **Data Collection (`scripts/collect_mt_value_data.py`):**
   - Strictly dev-only maps: `ood_dev` (40 maps, N4), `contest_2026` (12 maps, N4/N8/N10), `dev` (24 maps `DEV_A01..10, DEV_B01..10, DEV_S01..04`, N4).
   - For each map, first run a fast reference multi-team match (`2` C++ rivals) to record REAL exogenous road-stay load `ext_load[d][u]`.
   - Hold `ext_load` fixed as exact `ExtTraffic` while sampling up to 4 non-final days (`d <= total_days - 3`) and 4 diverse Day-`d` candidate states per day, rolling out remaining days `d+1 .. total_days - 1` to compute exact `disc_c3_rem` (`gamma = 0.85`).
2. **Training & LOFO CV:**
   - Strictly traffic-invariant features (`mean_fuel_ratio`, `min_fuel_ratio`, `starv_25`, `starv_50`, `fuel_runway`, `voronoi_mean`, `voronoi_max`, `on_spot_frac`, `uniq_brand_start`, `ref_to_lowf_dist`, `ref_to_centroid_dist`) × `min(3.2, tot_stock / 50.0)`.
   - Must achieve positive Leave-One-Family-Out `r` and `R²` across unseen families AND 100% physically coherent weight signs.
3. **Dev Benchmarks (Apple M2):**
   - Sweep leaf-only `mt_alpha` (`0.35`, `0.65`, `1.0`) on `contest_2026` (12 matches) and best candidate on `ood_dev` N4 (40 matches) vs same-machine `ctrl_m2`.
4. **Sealed Blind Gate (`ood_sealed` Arena N4, 40 matches, Apple M2, logged in `HOLDOUT_LOG.md`):**
   - **Promote to `docs-kb-and-traffic-fix` ONLY IF** vs same-machine `ctrl_m2` (`#1 = 19/40`, `C2 = 7705`):
     - `valid = 40/40`, `fb = 0`, `cap = 0`
     - `dC1 == 0`, `dC2 >= 0`
     - `#1 >= 19/40` AND strictly positive `Margin-vs-BestRival` (`W > L`) AND `dC3 > 0`
   - SOLO behavior (`!multi_team`) remains 100% bit-for-bit identical to `v5.2.1` (`6344eec`).
