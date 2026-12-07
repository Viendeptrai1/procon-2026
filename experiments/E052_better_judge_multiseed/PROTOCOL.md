# E052 — Better Multi-Day Judge (3-Seed Parallel Phase 2b, Zero Winner's Curse)

## 1. Root-Cause Diagnosis from E051 Blind `ood_sealed` N4
- On 40 sealed blind `ood_sealed` N4 matches (`v52_m2` vs `v5.1`), doubling Phase 1 (`iterations: 4000 → 8000`) won `21W / 18L / 1T` head-to-head but dipped `C2` by `-4` (`7708 → 7704`) and `#1: 21 → 19/40`.
- Two mechanisms caused the C2 dip (consistent with E043 & E049a):
  1. Greedier Phase 1 single-day C3 search triggers truncated-rollout winner's curse.
  2. Longer Phase 1 pushed `elapsed` past `0.55 * P.time_limit`, skipping Phase 2b's 2nd rollout verification seed on hard maps (`OS_AR02`, `OS_EX03`).
- Meanwhile, **E050 SOLO (`val_mode=4`, `4000/400`)** PASSED blind `tight_ho` (20 maps): **`10W / 8L / 2T`, `+2 C2`, `+45 C3`**, faster than `v5.1` (`4.05s < 4.56s`).

## 2. Exact Design (Zero Winner's Curse)
1. **Keep Phase 1 at proven `v5.1` (`4000 / 400`) on `30s`** (gentle `4800 / 440` @ `45s`, `5600 / 480` @ `60s`), preserving `v5.1`'s exact candidate pool balance and C2 defense.
2. **Upgrade ONLY Phase 2 Judge (`rollout_future` + Phase 2b):**
   - `rollout_iters = 480` (`600` @ 45s, `720` @ 60s), `rollout_beam = 150` (`180` @ 45s, `200` @ 60s).
   - Raise Phase 2b verification threshold from `0.55` → `0.75 * P.time_limit`.
   - When `P.rollout_iters >= 450` and `elapsed < 0.65 * P.time_limit`, run **2 extra independent rollout seeds (`P.seed + 31`, `P.seed + 67`) on `top2 = 4` = 8 parallel tasks** (saturating all 8 cores on M2 / M5 in one wave, yielding a **3-seed rollout ensemble** with zero extra wall-time on 8+ core CPUs!).
3. **Keep verified SOLO-gated E050 Value Head (`val_mode=4, val_alpha=1.5, val_root=0.15`, `!multi_team` only).**

## 3. Acceptance Gate
- Must beat `v5.1` on `contest_2026` 6-profile Arena (12 matches, `N4/N8/N10`) AND on `ood_dev` N4 (40 matches) with `dC1 = 0, dC2 >= 0`, improved `#1` rate and `dC3 > 0`, `cap = 0`, `fb = 0`.
- Then verify on `ood_sealed` N4 (`dC2 >= 0`, `#1 >= 21/40`, `W > L`) before promoting.
