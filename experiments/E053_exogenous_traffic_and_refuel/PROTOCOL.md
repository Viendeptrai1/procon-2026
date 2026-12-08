# E053: Self-Calibrating All-Day Exogenous Traffic Prior & Zero-Cost Proactive Refueler Upgrades

- **Date:** 2026-12-07
- **Branch:** `exp/breakthrough` (branched from locked safe production commit `e224e41` on `docs-kb-and-traffic-fix`)
- **Baseline:** `v5.2-clean` (`cpp_planner`, `val_mode=4, val_alpha=1.5, val_root=0.15`, identical to `v5.1` on multi-team, E050 SOLO-gated on 1-team)

---

## 1. Hypotheses

### H1 (`E053a` — Self-Calibrating All-Day Shared Exogenous Traffic Prior)
In multi-team matches (`multi_team == true`), `v5.1` currently predicts tomorrow's traffic (`Day d+1`) using:
- Day 0: fixed shared exogenous prior `0.75 * avg_top6_cur_stay[c]` (from `E046b`, proven on blind `ood_sealed` N4).
- Day `d >= 1`: raw persistence `cur_ds.traffic = ds0.traffic`.

Empirical traffic-forecast probe on `ood_dev` multi-team matches (`d >= 1`) showed that `persist` (`ds0.traffic`) only achieves `exact = 0.719 / JAM_F1 = 0.541` on `N=4` and `exact = 0.799 / JAM_F1 = 0.443` on `N=8`, whereas `auto_scaled_own2d`:
- Estimates dimensionless global-to-own traffic multiplier every morning (`d >= 1`):
  `exog_gamma = clamp(obs_load_est / own_load_est, 0.25, 1.10)`
  where `obs_load_est = sum(1.15 * jam_th for JAM) + sum(0.5 * (busy_th + jam_th) for BUSY)` from `day_state.traffics`, and `own_load_est = sum(road_stays[u][d-1] + road_stays[u][d-2])` (only `d-1` when `d == 1`).
- Predicts a **single fixed shared Day `d+1` exogenous traffic map** across all Phase 2a/2b candidates using top-6 Phase-1 plans' `avg_cur_stay[c] + prev_road_stays[c]` multiplied by `exog_gamma` (skipping cleanly back to `ds0.traffic` if `own_load_est == 0`, e.g., after a mid-match restart).
- Empirical probe accuracy jumped to **`exact = 0.828 (+10.9%), JAM_F1 = 0.728 (+18.7%)` on N4** and **`exact = 0.888 (+8.9%), BUSY+JAM_F1 = 0.808 (+15.2%), JAM_F1 = 0.560 (+11.8%)` on N8**.
- Because `shared_d1_traffic` is **fixed and identical across all candidates** (unlike E044 `self`), it introduces zero self-avoidance bias while eliminating stale-traffic rollout drift.

**Hypothesis:** Enabling `exog_all_days=True` improves multi-team Phase 2 rollout accuracy and raises `#1` finish rate and `C3` without hurting `C1`/`C2`.

### H2 (`E053b` — Zero-Cost Proactive Refueler Upgrades)
Inspection of `build_proactive_refuel` (`hex_engine.cpp:2357–2604`) revealed two strictly zero-cost missed opportunities on non-final days (`ds.day + 1 < B.total_days`):
1. **Multi-team Road Interception (`ref_flags & 1`):** Line 2426 excludes ROAD cells (`B.cells[c] == 1`) from `allowed[c]` even when `multi_team == true`, blocking 50–70% of mid-route patrol stays. Allowing `B.cells[c] == 1` when `multi_team == true` multiplies zero-detour mid-route refuel interceptions with negligible road-load impact (`~1/N`).
2. **End-of-Day Free Refueler Positioning (`ref_flags & 2`):** Line 2602 parks the refueler idle (`-(S - t)`) after its final stop instead of spending free trailing steps (`S - t`) walking toward the lowest-fuel patrol's end position (or patrol end-position centroid if all patrols end at `>= 85%` fuel), while preserving any passive late-day patrol top-offs at `cell` and strictly enforcing zero extra BUSY/JAM roads when `!multi_team`. E050 proved `-ref_to_low_patrol_dist` is worth `+1.28 C3/std` and `-ref_to_patrol_centroid` is worth `+0.68 C3/std`.

**Hypothesis:** `ref_flags = 3` (`road_intercept + tail_position`) strictly increases end-of-day fuel health and Day `d+1` refueler readiness at 0 cost to today's `(C1, C2, C3)` or runtime, improving both multi-team and SOLO performance.

### H3 (`E053a + E053b` Synergy & Optional Judge Re-check)
Combined `exog_all_days=True, ref_flags=3` compounds better multi-day traffic foresight with higher patrol fuel reserves and closer morning refueler starts. If `E053a` fixes stale traffic forecasting, we may also test whether stronger Phase 2 rollout (`rollout_iters=400..480`) now wins on top of `E053a+b`.

---

## 2. Experimental Plan & Controlled Ablation Matrix

All dev runs executed locally on Apple M2 (`threads=8`) against frozen rival libraries (`/tmp/libhex_engine_v51.dylib` and `/tmp/libhex_engine_v50.dylib`):
1. **Unit & safety gate:** `pytest -q tests/test_cpp_planner.py tests/test_live.py tests/test_live_faults.py` (`24/24` pass, `0` invalid moves, `0` fallback).
2. **Dev Suite A — Official 2026 6-Profile Arena (`scripts/bench_contest_2026.py`, 12 matches: N4/N8/N10, `cap=7`, `steps<=256`, vs frozen `v5.1`):**
   - `Control` (`v5.2-clean`: `exog_all_days=False, ref_flags=0`)
   - `A` (`exog_all_days=True, ref_flags=0`)
   - `B` (`exog_all_days=False, ref_flags=3`)
   - `AB` (`exog_all_days=True, ref_flags=3`)
3. **Dev Suite B — `ood_dev` Arena N4 (40 matches, vs frozen `v5.0`, `threads=8`):**
   - Top variant(s) from Suite A vs `v5.1` baseline (`ood_dev_N4__cpp_e046b.json`).
4. **Dev Suite C — SOLO `tight_dev` (20 maps, `val_mode=4, val_alpha=1.5, val_root=0.15`):**
   - Verify `ref_flags=3` (tail positioning) preserves or improves E050 SOLO (`dC1 = 0`, `dC2 >= 0`, `dC3 >= 0`).

---

## 3. Acceptance Gate (Locked BEFORE Blind Run)

Promote a locked candidate to `docs-kb-and-traffic-fix` **ONLY IF**:
1. Beats `v5.2-clean` on Dev Suite A (`contest_2026`) AND Dev Suite B (`ood_dev` N4) with `0` invalid, `0` fallback, `0` capped days.
2. On a **single sealed blind run** on **`ood_sealed` Arena N4 (40 matches, logged in `HOLDOUT_LOG.md`)**:
   - `valid = 40/40`, `fb = 0`, `cap = 0`
   - `dC1 == 0`, `dC2 >= 0` (vs `v5.1`'s `7708`)
   - Strictly higher `#1` count (`> 21/40`, or `>= 21/40` with strong `W > L` and `dC3 > +20`)
3. If SOLO behavior is modified (`ref_flags & 2`), also passes single blind check on `tight_ho` (20 maps) with `dC1 == 0`, `dC2 >= 0`, `dC3 >= 0` vs `v5.2-clean` (`E050`).
