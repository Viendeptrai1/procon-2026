# E051 — Contest 2026 Ready Upgrade (`cpp_planner` v5.2 Candidate)

## 1. Evidence & Motivation
1. **Official 2026 BTC Spec ([context/contest_2026_config.md](../../context/contest_2026_config.md)):**
   - Real matches are 100% multi-team (`N4` Round 1, `N6` Repechage, `N8` Round 2, `N10` Finals).
   - Clocks are **`30s`** (`easy V1-V2`), **`45s`** (`medium/hard/very_hard V1-V2`), and **`60s`** (`medium/hard V3 Finals`), with `agent_selection_seconds = 30s / 45s / 90s / 120s`.
   - `v5.1` (`iterations=4000, beam=400, rollout=320/120`, `kind_time=8s`) finishes in `2–7s`, leaving `75–90%` of the live clock idle.
   - Dissection of `v5.1`'s 20 non-`#1` finishes on `ood_dev` N4 (Xeon-vs-Xeon) proved **19/20 were C3-only losses, 13/19 by only `1–3` servings**.
   - On `OD_CH` N4 (10 matches), scaling search depth (`8000 / 500 / 500 / 160`, `maxDay = 9.37s / 30s`, `0` caps) lifted `#1` from **`0/10` → `7/10`**.
2. **E050 Learned Value Head (Stockfish-NNUE, `Clean10 × tot_stock`):**
   - Passed strict Leave-One-Family-Out CV across all 8 unseen dev families (`r = +0.391`, `R² = +0.147`, 10/10 physically coherent signs).
   - On 65 dev SOLO maps (`practice_m28` 5 + `tight_dev` 20 + `ood_dev` SOLO 40), `m4_a15_r015` won **`35W / 18L / 12T` (`p = 0.027`), `+9 C2`, `+192 C3`**.
   - On `ood_dev` N4 (`multi_team=true`), `val_root=0.15` double-counted Day `d+1` fuel/Voronoi (`13W/23L`), and uncapped `tot_stock/50` exploded to `5.9×` on `OD_EX08` (`tot_stock=296`, `-59 C3`).
   - Therefore, E050 value head is enabled **strictly on SOLO (`!multi_team`)** with `scale = min(3.2, tot_stock / 50.0)`.

## 2. Exact Design (`v5.2` Candidate)
1. **Adaptive Clock-Aware Search Scaling (`src/solvers/cpp_planner.py`):**
   - Default `budget = 0.42` (safe >55% network/verification margin: `12.6s / 30s`, `18.9s / 45s`, `25.2s / 60s`).
   - When using default search depth (`adaptive_depth=True`):
     - `scale = min(2.0, max(1.0, day_sec / 30.0))`
     - `iterations = round(8000 * scale)` (`8000 @ 30s`, `12000 @ 45s`, `16000 @ 60s`)
     - `beam_width = round(500 + 100 * (scale - 1.0))` (`500 / 550 / 600`)
     - `rollout_iters = round(500 * (1.0 + 0.5 * (scale - 1.0)))` (`500 / 625 / 750`)
     - `rollout_beam = round(160 + 40 * (scale - 1.0))` (`160 / 180 / 200`)
   - Adaptive `select_agent_types`: `eff_kind_time = min(24.0, max(self.kind_time, 0.30 * win_lim))` (`9s @ 30s`, `13.5s @ 45s`, `24s @ 90s–120s`), `n_seeds = 6` when `time_limit >= 12.0`.
2. **Multi-Seed Phase-1 Diversity (`src/solvers/cpp_core/hex_engine.cpp`):**
   - When `P.multi_team && P.iterations >= 6000`, add 4 extra diverse-seed MEET starts (`seed+101..104`, step-first & balanced) to eliminate single-seed order-statistic losses in N4/N8/N10.
3. **SOLO-Gated Capped E050 Value Head (`src/solvers/cpp_core/hex_engine.cpp`):**
   - Default `val_mode = 4, val_alpha = 1.5, val_root = 0.15` applied **ONLY when `!multi_team`**, with `scale = std::min(3.2, tot_stock / 50.0)`.
   - Zero change to `C1` / `C2` lexicographic priority.

## 3. Acceptance Gates
1. **Dev + Official 2026 Contest Stress Gate (before touching ANY blind set):**
   - `contest_2026` 6-profile Arena (12 matches, `N4/N8/N10`, `7` agents, `256` steps, `cap=7`, `30s/45s/60s`): `12/12` valid, `0` fallbacks, beat frozen `v5.1` rivals cleanly on `#1` rate and `C2/C3` with `maxDay < 0.45 * day_sec`.
   - `ood_dev` N4 (40 matches vs frozen `v5.0` rivals): beat `v5.1` (`base` `#1 = 20/40`) on `#1` rate, `W > L`, `dC1 = 0, dC2 >= 0`, `dC3 > 0`, `maxDay < 12.6s`.
   - `practice_m28` (5) + `tight_dev` (20) + `ood_dev` SOLO (40): preserve or beat E050 SOLO's `35W/18L/12T (+9 C2, +192 C3)`.
2. **Sealed Blind Verification Gate (logged in `experiments/HOLDOUT_LOG.md`, ONE look only):**
   - `holdout` (72) + `tight_ho` (20) + `ood_sealed` SOLO (40) + `ood_sealed` N4 (40):
   - `0` invalid, `dC1 = 0`, `dC2 >= 0` across all sets, net `W > L` and `dC3 > 0` on both SOLO blind (132 maps) and Multi-team `ood_sealed` N4 (40 matches, higher `#1` rate vs `v5.1`).
   - Verified `pytest -q tests/test_cpp_planner.py` + Apple M2 timing check (`maxDay < 10s / 30s`).
