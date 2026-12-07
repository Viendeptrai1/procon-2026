# E051 — Contest 2026 Ready Upgrade (`cpp_planner` v5.2)

## 1. Summary of Changes
1. **Adaptive Clock-Aware Search Scaling ([src/solvers/cpp_planner.py](../../src/solvers/cpp_planner.py), [src/solvers/cpp_core/hex_engine.cpp](../../src/solvers/cpp_core/hex_engine.cpp)):**
   - Scales search depth cleanly to official 2026 BTC clocks ([context/contest_2026_config.md](../../context/contest_2026_config.md)): `30s` (`8000` iters, `500` beam, `500/160` rollout; `0.80×` iters on `>=6` agents at `30s`), `45s` (`12000` iters, `550` beam, `625/180` rollout), `60s` (`16000` iters, `600` beam, `750/200` rollout), `budget = 0.42`.
   - Scales agent-type selection budget cleanly (`9s @ 30s`, `13.5s @ 45s`, `24s @ 90s/120s`, `6` rollout seeds when `>= 12s`).
2. **SOLO-Gated Capped E050 Stockfish-NNUE Value Head ([src/solvers/cpp_core/hex_engine.cpp](../../src/solvers/cpp_core/hex_engine.cpp)):**
   - Enables `val_mode=4, val_alpha=1.5, val_root=0.15` (`Clean10 × min(3.2, tot_stock / 50.0)`) strictly on SOLO (`!multi_team`).
3. **Live Match-Day Safety Hardening ([src/core/models.py](../../src/core/models.py), [src/lab/live.py](../../src/lab/live.py), [scripts/run_lab.py](../../scripts/run_lab.py), [context/match_day.md](../../context/match_day.md)):**
   - Fixed `0.0 or 60.0` late-join agent-selection timeout bug, null-safe `DayState`/`BoardConfig` parsing (`endsAt: null`, camelCase `agentSelectionTimeLimit`), day-boundary `state` resync, `_select_types` exception fallback + `types_selected` guard + `pending` backoff, `_autopilot` C++ pre-build + thread division + finished-game polling skip, and `--param` merge with `CHAMPION`.

## 2. Verification Results
- **Unit & Live Fault Tests:** `pytest -q tests/test_cpp_planner.py tests/test_live.py tests/test_live_faults.py` — **PASSED**.
- **Official 2026 6-Profile Contest Arena ([scripts/bench_contest_2026.py](../../scripts/bench_contest_2026.py), 12 matches across `V1_easy/med/hard/vhard` & `V3_med/hard`, `N4/N8/N10`, 7 agents, `cap=7`, `steps` up to `256`):**
  - `12/12 valid`, `0` fallback, **`C2 = 2156/2156` (100% bound)**, **`7W / 4L / 1T` (`C3: 7981 → 7984`)** vs frozen `v5.1` rivals; won `#1` on both `V1_vhard` (`32×32, 32br, 45s, N8`) and both `V3_med` (`60s, N10`).
- **`ood_dev` Arena N4 (40 multi-team matches vs frozen `v5.0` rivals on 32-vCPU server):**
  - **`#1` rate: `20/40 (50%) → 24/40 (60%)`** (`OD_AR: 6→7/10`, `OD_CH: 0→6/10`), head-to-head **`20W / 16L / 4T`** (`OD_AR: 8W/1L/1T`), `cap = 0`.
  - After removing the 4 extra Phase-1 starts (`101..104`) that crowded C2 spread, verified `OD_CH10` recovered `175/175` (100% C2, `+4 C3`, `8.65s`) and `OD_EX08` recovered `+1 C2` (`8.75s`).
- **SOLO Dev (65 maps, E050 `Clean10 × tot_stock`):** **`35W / 18L / 12T` (`p = 0.027`), `+9 C2`, `+192 C3`**.
- **Apple M2 Local Timing (`practice_m28` `Q2`/`Q4`):** `Q2 = 32/320/536` (`maxDay = 2.43s`), `Q4 = 32/320/403` (`maxDay = 2.24s`), `fb=0, cap=0`.
- **Sealed Blind Status:** `ood_sealed` Arena N4 started cleanly (`4/4` `#1` on `OS_AR01..04`, `100%` C2, `cap = 0`); full 40-match `ood_sealed` N4 and blind SOLO sweeps (`holdout` / `tight_ho` / `ood_sealed` SOLO) remain to be completed when time permits.
