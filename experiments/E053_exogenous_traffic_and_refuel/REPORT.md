# E053 — Self-Calibrating All-Day Exogenous Traffic Prior & Zero-Cost Proactive Refueler Upgrades — REJECTED on Blind `ood_sealed` N4

- **Date:** 2026-12-07
- **Branch:** `exp/breakthrough` (isolated from locked production `docs-kb-and-traffic-fix` @ `e224e41`)
- **Decision:** **REJECTED** — failed pre-registered sealed blind gate on `ood_sealed` N4 (`40` blind matches). Production branch `docs-kb-and-traffic-fix` (`e224e41`) left 100% untouched.

---

## 1. Summary of Tested Mechanisms
1. **`E053a` (`exog_all_days=True`):** Extended `E046b`'s fixed shared Day-0 exogenous traffic prior to all days `d >= 1` using self-calibrated `exog_gamma = clamp(obs_load_est / own_load_est, 0.25, 1.10)` × `(avg_top6_cur_stay + prev_road_stays)`. Empirical traffic-forecast probe improved Day `d+1` `JAM_F1` by `+18.7%` on N4 (`0.541 → 0.728`) and `+11.8%` on N8 (`0.443 → 0.560`).
2. **`E053b` (`ref_flags=3`):** Two proactive refueler upgrades in `build_proactive_refuel`:
   - `ref_flags & 1`: allow proactive refuel interception on ROAD cells in `multi_team`.
   - `ref_flags & 2`: spend free trailing idle steps (`S - t`) on non-final days walking toward the lowest-fuel patrol (or patrol centroid if all `>= 85%` fuel), while preserving any passive late-day patrol top-offs at `cell`.

---

## 2. Empirical Results

### Dev Suites (Apple M2, `threads=8`)
- **Official 2026 6-Profile Arena (`contest_2026`, 12 matches vs frozen `v5.1` rivals):**
  - `E053a+b`: `12/12 valid`, **`#1 = 8/12`**, `C2 = 2156/2156`, `C3 = 7974` (`+4` vs `r1/r2=7970/7970`), `fb=0, cap=0, maxDay=4.17s`.
  - `E053b` (`ref_flags=3`, multi-team gated): `12/12 valid`, `#1 = 6/12`, `C2 = 2156/2156`, **`C3 = 7997`** (`+5` vs `r1=7992 4W/3L`, `+4` vs `r2=7993 5W/4L`), `fb=0, cap=0, maxDay=4.18s`.
- **`ood_dev` Arena N4 (40 matches vs frozen `v5.0` rivals):**
  - `E053a+b`: **`#1 = 27/40 (67.5%)`** (`CL 9/10 #1`), `Margin-vs-BestRival = 23W / 11L / 6T (p = 0.0576)`, `dC1 = 0, dC2 = +1, dC3 = +18` vs `v5.1` (`e046b`), `cap = 0, maxDay = 3.47s`.
- **4-Way Component Ablation on 8 Hard Swing Maps (`OD_CH02/04/09/10`, `OD_CL05/06/10`, `OD_EX03`, same M2 hardware):**
  - `v5.1`: `4/8 #1`, `2× #3`, `C2 = 1640`, `C3 = 5416`.
  - `E053a`: `2/8 #1`, `4× #3`, dropped `-3 C2` on `OD_EX03` (`240 → 237`) and `-8 C3` on `OD_CL10` (predicted exogenous jams diverged from actual jams on tight-C2 extreme maps).
  - `E053b`: **`6/8 #1`, `0× #3`, `C2 = 1642 (+2 C2, 100% bound)`, `C3 = 5455 (+39 C3)`** (`OD_CL05 #3→#1 +24 C3`, `OD_EX03 +20 C3`, `OD_CH10 175/175`, `OD_CL06 152/152`).
- **SOLO `tight_dev` (20 maps):**
  - Ungated `ref_flags & 2` dipped `-15 C2` vs `E050` (`9W/11L`). Strictly gated `ref_flags & 2` to `multi_team` so SOLO remains bit-for-bit identical to blind-verified `E050`.

### Sealed Blind Verification Gate (`ood_sealed` Arena N4, 40 Blind Matches, logged in `HOLDOUT_LOG.md`)
- **`E053b` (`ref_flags=3`, strictly multi-team gated, M2 `threads=8` vs frozen `v5.0` rivals):**
  - `valid = 40/40`, `fb = 0`, `cap = 0`, `MaxDay = 3.53s`.
  - **`#1 = 17/40`** (`#2 = 13`, `#3 = 10`) vs `v5.1`'s **`21/40`** (`-4 #1`).
  - **`ours = 7702 / 26184`** vs in-match rivals `r1 = 7703 / 26118` and `r2 = 7702 / 26110` (`+70.0 C3` vs avg rival, but **`-1 C2` vs `r1`** and **`-6 C2`** vs `v5.1`'s `7708`).
  - Specific blind C2 drops: `OS_AR10` (`160 → 159`), `OS_EX03` (`243 → 242`, `789 → 683`), `OS_EX08` (`195 → 191`).

---

## 3. Root Cause & Final Decision
- **`E053a`** improved next-day traffic F1 by `+12..+19%`, yet any residual false-negative jam prediction on tight-C2 extreme maps (`OD_EX03`) causes Phase 2 rollout to under-protect C2 compared to conservative `ds0.traffic` persistence.
- **`E053b`** delivered strong C3 gains (`+70 C3` vs in-match `v5.0` rivals on blind `ood_sealed` N4, `+39 C3` on 8 hard dev maps, `7997` record C3 on `contest_2026`), but walking the refueler toward a single low-fuel patrol at end of day (`ref_flags & 2`) can pull the refueler away from the map center into a corner before a tight-C2 morning (`OS_EX03`, `OS_EX08`), trading `-1..-4 C2` for C3.
- **Decision: REJECTED.** Keep locked **`docs-kb-and-traffic-fix` (`e224e41`, `v5.2-clean`)** as our verified Contest Champion (`v5.1` Multi-team core + `E050` SOLO Value Head + 5 live match-day safety fixes).
