# E058 Report — Pure Multi-Team Stockfish-NNUE Leaf Value Head (`MT-Clean` / `MT-Starv25`)

- **Date:** 2026-12-08
- **Branch:** `exp/e058-mt-value-head` (branched from locked `6344eec` `v5.2.1`)
- **Decision:** **REJECTED on Dev (`contest_2026`); sealed blind `ood_sealed` N4 NOT touched.** `v5.2.1` (`6344eec`) remains locked Contest Champion.

---

## 1. Pure Multi-Team Counterfactual Dataset (Zero Blind Leakage)
Collected via [scripts/collect_mt_value_data.py](file:///Users/kotori/Documents/procon/scripts/collect_mt_value_data.py) across **76 strictly dev-only maps (`13` families)** under **authentic C++-rival exogenous road traffic** (`ood_dev` 40 N4 + `contest_2026` 12 N4/N8/N10 + `dev` 24 N4):
- **Total collected:** `1,038` states, `294` `(map, day)` groups, **`1,382` pairwise Bellman deltas** (`disc_c3_rem`, `gamma = 0.85`).
- **Zero leakage:** `ood_sealed`, `holdout`, `tight_ho`, `final`, and `practice_m28` were strictly excluded.

## 2. Strict Leave-One-Family-Out (LOFO) Cross-Validation (`13` Families)
Evaluated via [scripts/train_mt_value_head.py](file:///Users/kotori/Documents/procon/scripts/train_mt_value_head.py) with exact `min(3.2, tot_stock / 50.0)` scaling:

| Model (Traffic-Invariant Features) | LOFO `r` (All 1,382) | LOFO `R²` (All) | LOFO `r` (OOD 4 fams) | LOFO `R²` (OOD) | `r(c2_rem)` | LOFO `r` (`CON` V1/V3) |
|---|---:|---:|---:|---:|---:|---:|
| **`MT-Starv25` (`-91.1 * starv_25`, 1 param)** | **`+0.336`** | **`+0.0917`** | **`+0.420`** | **`+0.1141`** | `+0.132` | `-0.052` |
| `MT2` (`starv_25, starv_50`) | `+0.319` | `+0.0890` | `+0.393` | `+0.1141` | `+0.113` | `-0.092` |
| `MT3` (`starv_25, starv_50, voronoi_mean`) | `+0.264` | `+0.0629` | `+0.326` | `+0.0850` | `+0.180` | `-0.083` |
| `MT5` (`Clean10` non-traffic refit) | `+0.233` | `+0.0480` | `+0.285` | `+0.0674` | `+0.191` | `-0.094` |
| Zero-shot `E050_Clean5` (`kClean10W[0..9]`) | `+0.312` | `+0.0926` | `+0.36+` | `+0.11+` | `+0.191` | `-0.09` |

Key physics discoveries:
1. **Acute `< 25%` fuel starvation (`starv_25`, `n = 68/1382 = 4.9%` of pairs)** carries virtually ALL clean multi-team signal: `r = +0.517, R² = +0.242` on `NZ25` (`OD_CL`: `r = -0.811, acc = 93.3% (14/15)`; `OD_EX`: `r = -0.502, acc = 68.8%`; `OD_CH/AR`: `100%`), while returning exact `0.0` on loose-fuel families (`DEV_A, DEV_B, V1_hard, V1_med, V3_med`).
2. **Moderate `25–50%` fuel band (`d_starv_50 != 0` & `d_starv_25 == 0`, `n = 273`)** is counterproductive noise (`acc_all = 0.476`, `acc(|Y|>=2) = 0.431 < 0.50`) because burning tank down to `30–49%` to collect high-C3 servings is normal and optimal.
3. **`voronoi_mean`** flips sign on loose-fuel `cap=5/7` multi-team contest maps (`V1_hard r = +0.307`, `V3_hard r = +0.328`), confirming why pushing patrols apart hurts dense multi-team scoring.

## 3. Dev Benchmark Results (Same-Machine Apple M2, vs `v5.2.1` Control)
Implemented cleanly in `hex_engine.cpp` (`val_mode = 5` `MT-Starv25` leaf-only; `val_mode = 6` `MT-Clean5` leaf-only; SOLO bit-for-bit identical to `v5.2.1`; `26/26` pytest passed in `35.18s`):

### A. Full `contest_2026` (12 Official BTC Profiles vs frozen `v5.1`)
| Candidate | Valid | `#1` | `#3` | `C2` | `C3` | `cap` | Verdict vs `ctrl_m2` |
|---|---:|---:|---:|---:|---:|---:|---|
| **`ctrl_m2` (`v5.2.1` locked)** | `12/12` | **`8/12`** | **`1`** | `2156/2156` | **`7981`** | `0` | Baseline |
| `e058_m5_a10` (`MT-Starv25`, `alpha=1.0`, leaf-only) | `12/12` | `7/12` | `1` | `2156/2156` | `7979` (`-2`) | `0` | `8/12` identical; `V1_vhard +2/+1`, `V3_hard_01 +7 (#3→#1)`, `V3_hard_02 -12 (#1→#3)` |
| `e058_m6_a050` (`MT-Clean5`, `alpha=0.5`, leaf-only) | `12/12` | `6/12` | `4` | `2156/2156` | `7977` (`-4`) | `0` | `V1_vhard_01/02 +11/+9 (#1/#1)`, but lost on `V1_med_02 -4`, `V1_easy_02 -5`, `V3_med #3/#3`, `V3_hard_02 -10` |

### B. 4-Map Tight-Fuel Alpha Sweep (`V1_vhard_01/02, V3_hard_01/02`)
- `m5_a025` (`alpha=0.25`): `dC3 = -5` (`V3_hard_02 -5`), `#1 = 2/4` (ctrl `2/4`).
- `m5_a050` (`alpha=0.50`): `dC3 = -4` (`V3_hard_01 +1, V3_hard_02 -5`), `#1 = 2/4` (ctrl `2/4`).
- `m6_a050` (`alpha=0.50`): `dC3 = +7` (`+11, 0, +1, -5`), `#1 = 3/4` on those 4 maps, but regressed to `#1 = 6/12, #3 = 4, C3 = 7977` on the full 12-map suite.

## 4. Conclusion
In Multi-Team matches (`N4/N8/N10`), exogenous rival traffic zeros out the deterministic multi-day road memory features that power SOLO's `E050` value head, while our existing exact 2-day rollout (`rollout_days=2`, `0.72 / 0.32`) already prices fuel and positioning accurately. Adding even a 1-parameter leaf fuel penalty (`MT-Starv25`) fails to beat `v5.2.1` across the 12 official 2026 profiles (`#1: 8→7/12`, `C3: 7981→7979`). Per our pre-registered gate, **E058 is cleanly rejected without opening sealed blind `ood_sealed`**, keeping locked `v5.2.1` (`6344eec`) untouched.
