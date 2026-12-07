# E048 — Top-#1 Multi-Day Coupling Upgrade (Verified C2-Guard, Soft Fuel Floor, 2-Day Rolling Traffic Control)

- **Date:** 2026-12-07
- **Baseline:** `cpp_planner` v5.1 (`36bedd6`, promoted in E046)
- **Target:** Close the remaining Top-#3 → Top-#1 gap observed on Match `#28` Practice (`HUIT 1`, `IUH 4`) while strictly improving or preserving performance on `tight_dev`, `ood_dev` (Solo + Arena N4), and unseen blind sets (`holdout`, `tight_ho`, `ood_sealed`).

---

## 1. Empirical Root-Cause Diagnosis (from Match `#28` Peer Replay & 4-Way Factor Ablation)

Starting `cpp_v5.1` directly from Top-#1 (`HUIT 1` / `IUH 4`) exact day-start states proved that our **single-day router already ties or beats Top-#1** across all 5 maps:
- **Day 0 (identical start):** `Q1` 32=32, `Q2` 52>51, `Q3` 54=54, `Q4` 47>46, `Q5` 62>60.
- **Mid-match from Top-#1 exact state:** `Q1 D6` 31/34 (+3), `Q2 D6` 32/61 (+1), `Q3 D3` 32/55 (+1), `Q4 D3` 32/44 (1-day max 32/47, +3).

The 4-way causal ablation (`Rollout sacrifice`, `Traffic`, `Fuel`, `Positions`) identified **4 concrete multi-day coupling weaknesses** in `src/solvers/cpp_core/hex_engine.cpp`:

1. **Weak-rollout false-alarm `stop_after_brands` collapse:**
   - On `Q4 D3` (`S=98`), `cpp_v5.1` generated a `32/46` plan, yet weak 120-iter/60-beam `rollout_future` falsely missed 1 brand on D4 (`S=70`), causing lexicographic C2 selection to pick `stop_after_brands=true` (`32/32`, patrol 3 waited 52/98 steps) — sacrificing **`-14 C3`** in a single day.
2. **2-Day rolling road congestion (~2× more jammed cells than Top-#1):**
   - Total jammed cells across 10 days: `Q1` 427 vs 333 (`-2 C2`), `Q2` 84 vs 53, `Q4` 170 vs 81, `Q5` 25 vs 4.
   - Swapping only peer traffic gave `+3..+6 C3/day` (`Q3 D3` 51→54, `Q3 D8` 44→47, `Q4 D8` 37→42, `Q4 D9` 40→46).
   - Causes: Day 0 skips `kappa_load`, `decongest_candidate` stops after 1 segment per agent per pass and ignores Day `d+2` load buildup (`cur_road_stays`), and `rollout_future` does not use `kappa_load`.
3. **End-of-day fuel starvation (`minF = 0, 1, 12` vs Top-#1 `minF >= 30..55`):**
   - Swapping only peer fuel gave `+2..+5 C3/day` (`Q3 D6` 44→47, `Q4 D7` 38→43).
   - On `Q4 D6`, Patrol 0 ended with `fuel=1`, then waited `36/92` steps on D7 for refuel.
   - Causes: `compile_meet` only schedules patrols that run out of fuel *today* (`fs.back() > fuel0[p]`), never coordinating zero-loss slack-shifted meetings for patrols ending with `fuel < 0.28 * tank`; `build_proactive_refuel` only chases frozen patrol routes and uses a narrow 3-point pareto filter.
4. **No terminal state valuation at rollout horizon:**
   - Truncated 2-day `RolloutScore` ignores end-of-horizon patrol fuel starvation and residual jams, allowing near-ties to pick fragile states.

---

## 2. Two-Stage Design & Pre-Registered Changes

### Stage 1 (`E048a` — Solo + Multi-Team Universal Upgrades)
1. **Verified C2-Guard + `spread_mode=5` in Solo (`solve_day_mt`):**
   - Add 1 `spread_mode=5` (high-C3 Voronoi dispersion, `stop_after_brands=false`) start in Solo `tight_c2_regime`, with protected Phase 2b slot.
   - After Phase 2b picks `best_t`, if a higher-C3 candidate `j` in `top_k` (`servings >= best_t.servings + 3`, same today C1/C2) lost solely because its weak rollout had lower future `c2`, run a targeted strong C2-verification rollout (`iters=420, beam=200, hard_brand=true, pool_pack=true`) on the top 1–2 such candidates (within `0.85 * time_limit`). Promote `j` only if verified `(c1, c2, disc_c3, raw_c3)` strictly beats `best_t`.
2. **Soft Fuel Floor (`compile_meet`) + `build_proactive_refuel` polish:**
   - Add optional `soft_fuel_floor` to `SearchConfig` / `RoutePlan` (enabled at `0.28 * fuel_limit` on 3–4 non-final-day starts in both Solo and Multi-team).
   - In `compile_meet`, patrols with `fuel0[p] - fs.back() < soft_fuel_floor` are included as soft-need patrols (`no_meet_keep = L`, so zero forced route cuts!) so the refueler can coordinate zero-loss meetings by shifting patrol trailing slack to meeting spots.
   - In `build_proactive_refuel`, keep up to 4 pareto points per patrol and allow `fast_dist` fallback for low-fuel patrols (`< 0.50 * tank`) when `load_rlegs` misses the stay window.
3. **Calibrated Terminal Value in `rollout_future`:**
   - Only when future days remain after the rollout horizon (`cur_ds.day < B.total_days`), add mild terminal shaping to `disc_c3` (never affecting `c1`/`c2`):
     - Starvation penalty: `-0.04 * max(0, 0.30 * tank - end_fuel)` per patrol.
     - Fleet fuel bonus: `+0.003 * sum_end_fuel`.
     - Residual jam penalty (`!multi_team`): `-0.10 * final_jammed_next`.

### Stage 2 (`E048b` — 2-Day Rolling Traffic Control, `!multi_team`)
1. **Day-0 + Multi-Segment `decongest_candidate`:**
   - Remove the 1-segment-per-agent `break` bottleneck (re-trace cleanly and optimize multiple hot segments per agent, up to 4 passes).
   - Trigger `decongest_candidate` also when `cur_road_stays` has high Day `d+2` buildup (`>= busy_th - 1` on `busy_th <= 4`, including Day 0!), and include a convex Day `d+2` risk score in the acceptance criterion alongside `jammed_next * 5 + congested_next` so zero-loss road-to-plain/parallel-road detours are accepted even on Day 0.
2. **Day-0 Mild Road Spreading & `rollout_future` Load Awareness:**
   - Add Day-0 `kappa` spread coverage on `busy_th <= 4` and enable light `kappa_load` inside `rollout_future` when `!multi_team && busy_th <= 4` so rollout accurately reflects load-aware routing.
   - Expand Phase 2b horizon to 3 days when `!multi_team && busy_th <= 4 && B.total_days - ds.day >= 4` (if within time budget) so Day `d+2` jam savings are measured directly.

---

## 3. Pass / Fail Criteria & Compute Plan (`MODAL_PROFILE=kotorikotorii0`)

1. **Unit & Validity Gate:** `pytest tests/test_cpp_planner.py` 100% pass; `valid = 100%`, `capped_days = 0`, `max_day_time < 12s` on Modal `cpu=4` (strictly `< 30s` live `daySeconds`).
2. **Stage 1 (`E048a`) Dev Gate:**
   - `practice_m28` (5 maps, seed 0): strict net gain in `C2` or `C3` over `cpp_v5.1` (`316/391`, `320/535`, `320/492`, `320/400`, `320/451`), zero C2 regression on any map.
   - `tight_dev` (20 maps, seed 0): net `W > L`, no C1/C2 drop.
3. **Stage 2 (`E048b`) Dev Gate:**
   - `practice_m28` (5 maps, seed 0): further C2/C3 improvement and substantial `sumJam` reduction; target challenging/beating Top-#1 (`HUIT 1` / `IUH 4`).
   - `tight_dev` (20 maps) + `ood_dev` Solo (40 maps) + `ood_dev` Arena N4 (40 maps): net win on Solo sets and non-regression (or win!) on Arena N4 vs frozen `v5.0` and `v5.1`.
4. **Blind Promotion Gate (only if Dev Gates pass):**
   - `holdout` (72 maps) + `tight_ho` (20 maps) + `ood_sealed` N4 (40 maps), logged in `experiments/HOLDOUT_LOG.md`:
     - Zero C1 regression, non-negative net C2, positive net W-L and C3 on Solo (`holdout` + `tight_ho`), and non-regression (or win) on `ood_sealed` N4 (`>= 21/40 #1` or higher net C2/C3 vs `v5.1`).
