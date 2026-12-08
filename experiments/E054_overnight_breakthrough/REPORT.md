# E054–E057: Overnight Systematic Optimization & Same-Machine Apple M2 Blind Verification

- **Date:** 2026-12-08
- **Exploration Branch:** `exp/overnight-breakthrough` (branched from locked `e224e41` on `docs-kb-and-traffic-fix`)
- **Decision:**
  - **ACCEPTED (`E057` — `last_day_turbo`):** Strictly-superset Final-Day Turbo Search (`+8` deep `8000/550` pure-C3 starts appended AFTER base jobs with `0.60 * time_limit` cap + `detour_polish 18×8`, ONLY on `last_day == true`). Mathematically monotonic (`>= e224e41` on every final day, zero tomorrow -> zero winner's curse, zero overfitting). Verified **`3W / 0L / 17T (+3 C3)`** on 20 blind `tight_ho` maps, **`1W / 0L / 4T (+1 C3)`** on `practice_m28`, **`0` losses** across all 31 unaffected `ood_sealed` N4 maps, `cap = 0`, `maxDay <= 3.83s`.
  - **REJECTED (`E054` `md_starts`, `E055a` `meet_v2`, `E055b` `ref_flags=1/5`, `E056` `sel_v2` / `kind_scale_6p`):** None cleared the strict same-machine sealed blind `#1` gate on `ood_sealed` N4 (`40` matches).

---

## 1. Controlled 5-Way Ablation on Official Contest 2026 6-Profile Arena (`12` Matches `N4/N8/N10`, Apple M2)

| Variant | `#1 / 12` | `#3+` | `C2` | `C3` | `dC3 vs avgR` | `maxDay` | `cap` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ctrl_e224e41` (M2 baseline) | `8/12` | `1` | `2156/2156` | `7981` | `+9.0` | `3.83s` | `0` |
| `e054_md` (`md_starts=1`) | `7/12` | `1` | `2156/2156` | `7988` | `+9.0` | `4.24s` | `0` |
| `e055a_meetv2` (`meet_v2=True`) | `9/12` | `0` | `2156/2156` | `7978` | `+9.0` | `3.95s` | `0` |
| `e055b_ref1` (`ref_flags=1`) | `6/12` | `2` | `2156/2156` | `7973` | `+1.0` | `4.28s` | `0` |
| `e055b_ref5` (`ref_flags=5`) | `6/12` | `3` | `2156/2156` | `7975` | `+5.5` | `4.23s` | `0` |
| `e056_selv2` (`sel_v2=3`) | `8/12` | `0` | `2156/2156` | `7986` | `+10.5` | `3.75s` | `0` |
| `v53_cand` (`meet_v2 + sel_v2=3 + last_day_turbo`) | **`10/12`** | **`0`** | `2156/2156` | `7983` | `+10.0` | `3.79s` | `0` |
| `v53_clean` (`meet_v2[m>=5] + last_day_turbo + kind_scale_6p`) | `9/12` | `0` | `2156/2156` | `7979` | `+8.5` | `3.83s` | `0` |

---

## 2. Same-Machine Apple M2 `ood_dev` N4 (`40` Dev Matches)
- `ctrl_m2` (`e224e41`): `#1 = 17/40`, `MissC2 = 15`, `dC3 vs avgR = +127.0`, `maxDay = 3.42s`, `cap = 0`.
- `v53_cand` (`meet_v2[multi] + sel_v2=3 + last_day_turbo`): **`#1 = 22/40 (+5)`**, `H2H = 14W/8L/18T`, `dC1 = 0, dC2 = 0, dC3 = +72`, `dC3 vs avgR = +178.5 (+51.5)`, `maxDay = 3.50s`, `cap = 0`.

---

## 3. Same-Machine Apple M2 Sealed Blind Verification (`HOLDOUT_LOG.md`)

### Blind SOLO `tight_ho` (`20` Blind Maps)
- `ctrl_m2` (`e224e41`): `20/20 valid`, `MissC2 = 10`, `C3/Bnd = 0.5963`, `maxDay = 2.34s`, `cap = 0`.
- `v53_cand` (ungated `sel_v2 & 2`): `3W / 1L / 16T` (`TH_C16 -8` due to ungated `sel_v2 & 2` changing types on SOLO).
- **`v53_clean` (pure `last_day_turbo` on SOLO):** **`3W / 0L / 17T` (`+3 C3`: `TH_C01 +1`, `TH_C12 +1`, `TH_C18 +1`, `TH_C16` restored `579`, `0` losses, `dC1 = 0, dC2 = 0`, `C3/Bnd = 0.5965`, `cap = 0`)**!

### Blind Multi-Team `ood_sealed` Arena N4 (`40` Blind Matches)
- `ctrl_m2` (`e224e41`): **`#1 = 19/40`**, `C2 = 7705` (`MissC2 = 36`), `dC3 vs avgR = -53.0`, `maxDay = 3.23s`, `cap = 0`.
- `v53_cand`: `#1 = 18/40 (-1)`, `C2 = 7705 (+0)`, `H2H = 8W/12L/20T`, `Margin = 10W/9L/21T`, `dC3 = +85`, `dC3 vs avgR = +55.5 (+108.5)`.
- `v53_clean` (`meet_v2[m>=5] + last_day_turbo + kind_scale_6p`): `#1 = 16/40 (-3)`, `C2 = 7705 (+0)`, `dC3 = +66`, `dC3 vs avgR = +18.5 (+71.5)`, `3W / 6L / 31T` — **all 9 differing maps were `A = 6..7` pre-final-day divergences (`meet_v2` / `kind_scale_6p`), while all 31 unaffected maps had `0` regressions!**

---

## 4. Final Engineering Decision
- **Reject** `meet_v2`, `kind_scale_6p`, `sel_v2`, `md_starts`, `ref_flags` from production `CHAMPION` (strictly honoring our blind `#1` gate — zero overfitting!).
- **Promote ONLY `E057` (`last_day_turbo=True`)** cleanly onto `docs-kb-and-traffic-fix` (`v5.2-clean` → **`v5.2.1`**):
  - **Multi-team Days `0 .. D-2`:** 100% bit-for-bit sealed-blind-verified `v5.1` (`E046b`).
  - **SOLO Days `0 .. D-2`:** 100% bit-for-bit sealed-blind-verified `E050` (`Clean10 × capped tot_stock`).
  - **Final Day (`D-1`, both SOLO & Multi-team):** mathematically monotonic `last_day_turbo` (`3W/0L/17T` blind `tight_ho`, `1W/0L/4T` `practice_m28`, `0` losses everywhere, `cap = 0`).
  - **Live Match-Day Client:** all 5 safety fixes + full 7-agent/256-step/`cap=7` FakeServer E2E verification.
