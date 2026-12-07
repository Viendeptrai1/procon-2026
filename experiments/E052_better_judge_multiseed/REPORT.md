# E052 — Better Multi-Day Judge (3-Seed Parallel Phase 2b) — REJECTED on Blind `ood_sealed` N4

## 1. Results
- **Official 2026 6-Profile Arena (`contest_2026`, 12 matches vs frozen `v5.1` rivals, M2 8t):**
  - `12/12 valid`, `#1 = 7/12` (0× `#3`), `C2 = 2156/2156` (100%), `C3 = 7985`, `cap = 0`, `maxDay = 6.50s`.
- **Sealed Blind `ood_sealed` Arena N4 (40 matches vs frozen `v5.0` rivals, M2 8t symmetric):**
  - **`14 W / 22 L / 4 T`** (`p = 0.243`) vs `v5.1` (`cpp_e046b`).
  - **`#1: 21/40 → 17/40`**, **`dC2 = -4`** (`7708 → 7704`: `OS_AR10 160→159`, `OS_EX08 195→192`), **`C3/Bnd: 0.7816 → 0.7792`** (`OS_EX01: 873→821 (-52)`, `OS_AR09: 559→539 (-20)`).
  - (Also note: E051 `adaptive_depth` on `ood_sealed` N4 had `21W/18L/1T` but also dipped `-4 C2` and `#1: 21→19/40`.)

## 2. Root Cause & Decision
- In multi-team matches (`multi_team=true`), tomorrow's traffic is exogenous (driven by 3–9 other teams), while `rollout_future` persists today's observed `ds0.traffic`. Making the rollout deeper (`320 → 480` iters) or 3-seed over-optimizes against a stale exogenous traffic assumption, hurting unseen multi-team maps (`OS_EX01`, `OS_AR09`, `OS_EX08`).
- **Decision: REJECTED.** Reverted Phase 2b 3-seed code in `hex_engine.cpp` cleanly back to `v5.1`, and set `CHAMPION` in `scripts/run_lab.py` to **`("cpp_planner", {"val_mode": 4, "val_alpha": 1.5, "val_root": 0.15})`**:
  - **Multi-team (`N4 / N6 / N8 / N10`):** exact sealed-blind-verified **`v5.1` (`E046b`)** engine (`21/40 #1`, `C2=7708`, `C3=26308` on `ood_sealed` N4, `maxDay ~1.5–3s` on M2, `~1s` on M5).
  - **SOLO (`!multi_team`):** sealed-blind-verified **`E050` Stockfish-NNUE `Clean10` Value Head** (`35W/18L/12T, p=0.027, +9 C2, +192 C3` on 65 dev SOLO maps; **`10W/8L/2T, +2 C2, +45 C3`** on 20 blind `tight_ho` maps).
  - **Live Match-Day Hardening:** all 5 safety fixes in `models.py`, `live.py`, `run_lab.py`, `cpp_planner.py` retained (`24/24` tests passing).
