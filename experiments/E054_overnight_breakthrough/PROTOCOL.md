# E054–E056: Overnight Systematic Breakthrough Protocol (Same-Machine Apple M2)

- **Date:** 2026-12-08
- **Branch:** `exp/overnight-breakthrough` (branched from locked safe production commit `e224e41` on `docs-kb-and-traffic-fix`)
- **Control Baseline (Same Machine):** `e224e41` (`v5.2-clean`: `val_mode=4, val_alpha=1.5, val_root=0.15`, `md_starts=0, meet_v2=0, ref_flags=0, sel_v2=0`) compiled & run on the **EXACT SAME Apple M2 (`clang++` / `libc++`)** so every dev and blind comparison eliminates cross-compiler/RNG drift (`libstdc++` vs `libc++`).

---

## 1. Hypotheses (4 Orthogonal, Flag-Toggleable Upgrades)

### H1 — `E054` (`md_starts=1`): Multi-Day Value-Guided Phase-1 Starts on ALL Non-Final Days
- **Evidence:** `hex_engine.cpp:4243` only enables `spread_mode > 0` when `next_S <= 95` or `next_S <= 0.78 * S` or `tight_c2_regime`. On >75% of days (`contest_2026`, `Q2`/`Q4`, `OD_CH/CL/EX`), 100% of Phase-1 starts are 1-day myopic (`servings`-only) with zero awareness of end-of-day patrol fuel health or step-Voronoi dispersion.
- **Design:** On every non-final day (`!last_day && B.n_spots >= 6`), append 3 non-crowding starts (`spread_mode = 6, 7, 8`) optimizing `(C1, C2, weighted C3 + end-of-day fuel health + step-Voronoi)` while keeping all existing `e224e41` starts 100% intact. Guarantee at least 1 `md_start` candidate in Phase 2b when `rank_idx.size() > top_k`. Phase 2 multi-day rollout judges them strictly head-to-head against pure-C3 starts (anti-winner's-curse: only selected when Day `d+1..d+2` gain strictly outweighs any `0..2` serving trade today).

### H2 — `E055a` (`meet_v2=1`): Upgraded Multi-Patrol `compile_meet` Scheduler (5–7 Agents & 256-Step Days)
- **Evidence:** On Apple M2 `contest_2026` control (`e224e41`: `#1=8/12, C3=7981`), **3 out of 4 losses** were on 7-agent maps (`V1_easy_01`, `V1_easy_02`, `V3_hard_01 -6 C3`). In `hex_engine.cpp:1259`, when `m_cnt >= 5` patrols need refueling (`!any_two`), `compile_meet` only tests 2 static orders (`o1, o2`). When `any_two && m_cnt >= 4`, it only tests 5 orders.
- **Design:** Add nearest-neighbor greedy, earliest-empty-deadline, largest-truncation-risk, reverse-`o1`, plus 1-pass adjacent-swap refinement for `m_cnt >= 5`, and nearest-neighbor + interleaved-early orders for `any_two && m_cnt >= 4`. Strictly enlarges the feasible scheduling space at `< 0.05 ms` overhead.

### H3 — `E055b` (`ref_flags=1` vs `ref_flags=5`): Surgical Multi-Team Road Interception (Without Corner Tail Drift)
- **Evidence:** In E053b, `ref_flags=3` (`road_intercept + corner_tail`) gained `+70 C3` vs rivals on blind `ood_sealed` N4 and hit `7997` record C3 on `contest_2026`, but `ref_flags & 2` dragged the refueler to a corner patrol and cost `-6 C2` on tight blind maps (`OS_EX03`, `OS_EX08`).
- **Design:** Isolate `ref_flags=1` (multi-team ROAD interception ONLY, zero end-of-day corner drift) and compare against `ref_flags=5` (`road_intercept + strictly center-inward patrol centroid positioning`). Both strictly `multi_team`-gated so SOLO remains bit-for-bit identical to blind-verified E050.

### H4 — `E056` (`sel_v2=1..3`): Multi-Team Traffic-Aware Agent Selection (`select_types_mt`)
- **Evidence:** In `hex_engine.cpp:4741`, `select_types_mt` keeps `ds.traffic = all 0` across all 6–10 days when `multi_team == true`.
- **Design:** Test mild self-consistent exogenous traffic inside `select_types_mt` (`sel_v2 & 1`: `0.75 * (cur + prev)` load) and clean selection-window budget scaling (`sel_v2 & 2`) on `contest_2026` and `ood_dev` N4.

---

## 2. Controlled Experimental Plan (All on Same Apple M2)
1. **Unit & Live Safety Gate:** `pytest -q tests/test_cpp_planner.py tests/test_live.py tests/test_live_faults.py` (`24/24` pass).
2. **Dev Suite A — Official 2026 6-Profile Arena (`contest_2026`, 12 maps vs frozen `v5.1`, baseline `ctrl_e224e41` = `#1=8/12, C2=2156/2156, C3=7981`):**
   - Test `E054` (`md_starts=1`), `E055a` (`meet_v2=1`), `E055b` (`ref_flags=1` and `ref_flags=5`), `E056` (`sel_v2=1`), and winning combinations.
3. **Dev Suite B — `ood_dev` Arena N4 (40 matches vs frozen `v5.0`, same Apple M2):**
   - Run exact Apple M2 Control `ctrl_e224e41` on `ood_dev` N4 AND our top candidate(s) from Suite A.
4. **Dev Suite C — SOLO Dev (`practice_m28` 5 maps + `tight_dev` 20 maps):**
   - If `md_starts=1` or `meet_v2=1` affects SOLO, verify it strictly preserves or beats `v5.2-clean (E050)` on SOLO (`dC1 = 0, dC2 >= 0, dC3 >= 0`); otherwise gate to `multi_team` if SOLO regresses.

---

## 3. Strict Blind Promotion Gate (Same-Machine Apple M2!)
1. Run **Control `e224e41`** AND our **single locked winner** on **`ood_sealed` Arena N4 (40 blind matches, Apple M2 `threads=8`, logged in `HOLDOUT_LOG.md`)** (plus `tight_ho` 20 blind maps if SOLO changed).
2. **Promote to `docs-kb-and-traffic-fix` ONLY IF** on same-machine blind `ood_sealed` N4:
   - `valid = 40/40`, `fb = 0`, `cap = 0`
   - `dC1 == 0`, `dC2 >= 0` (strictly no C2 regression vs M2 `e224e41`!)
   - Strictly higher `#1` count OR equal `#1` with clear `Margin-vs-BestRival` win (`W > L`) and `dC3 > 0`
   - If SOLO modified: `dC1 == 0`, `dC2 >= 0`, `dC3 >= 0` on blind `tight_ho` (20 maps).
3. If no candidate clears the blind gate, **keep `e224e41` untouched** as our verified Contest Champion and report honestly.
