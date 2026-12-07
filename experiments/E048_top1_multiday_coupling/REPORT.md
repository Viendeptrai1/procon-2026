# E048 Report — Top-#1 Multi-Day Coupling (Verified C2-Guard, Soft Fuel Floor, 2-Day Rolling Traffic Control)

- **Date:** 2026-12-07
- **Decision:** **REJECTED** (failed blind verification on `holdout` + `ood_sealed`; `hex_engine.cpp` cleanly reverted to blind-verified champion `cpp_planner` v5.1 at `36bedd6`).
- **Compute:** Modal (`MODAL_PROFILE=kotorikotorii0`), total spend < \$0.40.

---

## 1. Key Diagnostic Discovery (Match `#28` Peer Replay Analysis)

Public practice replays (`GET /api/game/practice/peer`, saved in [docs/evidence/2026-12-04_m28_peers/](../../docs/evidence/2026-12-04_m28_peers/)) of Top-#1 teams `HUIT 1` (`83`) and `IUH 4` (`91`) on Match `#28` (`Q1..Q5`) were analyzed alongside a 4-way causal state-swap ablation:

1. **Single-day router is already at or above Top-#1:**
   - Day 0 (identical start): `cpp_v5.1` ties or beats Top-#1 on all 5 maps (`Q1 32=32`, `Q2 52>51`, `Q3 54=54`, `Q4 47>46`, `Q5 62>60`).
   - Starting `cpp_v5.1` from Top-#1's exact mid-match day-start states: `Q1 D6` `31/34` (+3 over HUIT 1), `Q2 D6` `32/61` (+1 over IUH 4), `Q3 D3` `32/55` (+1 over IUH 4), `Q4 D3` `32/44` (1-day max `32/47`, +3 over HUIT 1).
2. **All gaps came from 4 multi-day coupling factors:**
   - Weak-rollout false-alarm `stop_after_brands` (`Q4 D3`: `46 → 32`, `-14 C3`).
   - 2-day rolling road congestion (`Q4` 170 vs 81 jams, `Q5` 25 vs 4, `Q1` 427 vs 333, `Q2` 84 vs 53; peer traffic swap = `+3..+6 C3/day`).
   - End-of-day fuel starvation (`Q4 D6` `minF=1` → D7 36-step wait; peer fuel swap = `+2..+5 C3/day`).
   - End-of-day positioning & cooperative multi-patrol refueling (`sameRef = 2`, peer pos swap = `+2..+4 C3/day`).

---

## 2. Dev Progression (`E048a → E048g`, seed 0 on Modal)

| Variant | Key Changes | `practice_m28` (5 maps vs `v5.1`) | `tight_dev` (20 maps vs `v5.1`) | `ood_dev` SOLO (40 maps vs `v5.1`) | `ood_dev` N4 (40 maps vs `v5.1`) |
|---|---|---|---|---|---|
| `E048a` | Verified C2-Guard + `spread_mode=5` Solo + Soft Fuel Floor + Terminal Value | `3W/1L/1T`, `dC2=-1`, `dC3=+22` (`Q2=538`, `Q3=499`, `Q4=406`) | `10W/9L/1T`, `dC2=-8`, `dC3=+81` (lost C2 on `busy_th<=2`) | — | — |
| `E048b` | + Multi-seg Day-0 `decongest_candidate` (`risk2`) + `kappa_load` in rollout + `traffic_3d` (`busy_th<=4`) + guarded `sff`/`C2-Guard` | `3W/2L/0T`, `dC2=-3`, `dC3=+40` (`Q3=500`, `Q4=411`, `Q5=455`) | **`14W/6L/0T`, `dC2=+4`, `dC3=+47`** | — | — |
| `E048c` | `E048b` with 2-day default horizon + strict `jammed_next` + `busy_th>=2` guard | `4W/1L/0T`, `dC2=-2`, `dC3=+45` (**`Q4=424`**, `Q2=538`) | `10W/10L/0T`, `dC2=-2`, `dC3=+106` | — | — |
| `E048d` | `traffic_3d` only for `busy_th<=2` + stronger `j_pen=0.22` | `3W/2L/0T`, `dC2=-5`, `dC3=+25` | `12W/8L/0T`, `dC2=-2`, `dC3=+88` | — | — |
| `E048e` | Ablation removing `term_bonus` + rollout `kappa_load` + `traffic_3d` | `4W/1L/0T`, `dC2=-3`, `dC3=+37` | `10W/10L/0T`, `dC2=-7`, `dC3=+42` (`TD_C17` 294) | — | — |
| `E048f` | Exact `E048b` with `traffic_3d` for `busy_th<=3` + `busy_th>=2` guard | `4W/1L/0T`, `dC2=-4`, `dC3=+21` (`Q2=538`, `Q4=411`, `Q5=455`) | **`14W/6L/0T`, `dC2=0`, `dC3=+84`** | **`21W/15L/4T`, `dC2=-2` (`OD_EX08`), `dC3=+156`** | `18W/16L/6T`, `dC2=-2`, `#1: 23→17/40` (**regressed N4!**) |
| `E048g` | `E048f` scoped cleanly via `solo_e48_enabled` (keeps `multi_team` AND `busy_th==1 && jam_th<=3` 100% bit-identical to `v5.1`) | **`4W/0L/1T`, `dC2=0`, `dC3=+20`** | **`14W/5L/1T`, `dC2=+2`, `dC3=+87`** | **`21W/14L/5T`, `dC2=0`, `dC3=+106`** | Bit-identical to `v5.1` (`23/40`) |

---

## 3. Blind Verification Results (`E048g` vs `cpp_v5.1`, 132 Unseen Maps)

Logged in [experiments/HOLDOUT_LOG.md](../HOLDOUT_LOG.md):

| Blind Set | Maps | W / L / T | Sign-test `p` | `dC1` | `dC2` | `dC3` | Valid / Cap / MaxDay |
|---|---:|---|---:|---:|---:|---:|---|
| `holdout` (Tier A/B/S) | 72 | **23W / 32L / 17T** | 0.2806 | 0 | **-4** (`HO_S10`) | **-50** | 72/72, `cap=0`, 9.62s |
| `tight_ho` (M28-like) | 20 | **10W / 9L / 1T** | 1.0000 | 0 | **+3** | -14 | 20/20, `cap=0`, 4.59s |
| `ood_sealed` SOLO | 40 | **11W / 16L / 13T** | 0.4421 | 0 | **-2** (`OS_EX03`, `OS_EX08`) | **+90** | 40/40, `cap=0`, 5.96s |
| **TOTAL BLIND** | **132** | **44W / 57L / 31T** | **0.2323** | **0** | **-3** | **+26** | **132/132, `cap=0`** |

### Why `E048g` Failed Blind Generalization
1. **Regime trade-off between tight 32-brand maps and standard Tier A/B/S maps:** `E048g` genuinely improved `tight_ho` (`+3 C2`, matching `tight_dev` `+2 C2` and `practice_m28` `4W/0L`), but hurt standard `holdout` (`23W/32L, -4 C2, -50 C3`) because `traffic_3d` (`busy_th<=3`), `term_bonus`, and `sff_val` overwriting 2 core starts degraded clean 2-day Tier A/B optimization.
2. **Verified C2-Guard over-rode genuine C2 saves on stress/extreme maps:** `HO_S10` (`326→322`), `OS_EX03` (`243→242, +76 C3`), and `OS_EX08` (`194→192, +36 C3`) all show the exact signature of overriding `stop_after_brands` for extra C3 at the cost of later-day C2.
3. **Practice vs Live Contest Insight:** Offline practice (`cumulative_response_time = 0.0`, 1-team deterministic 10 days) permits unlimited multi-day beam/global planning or multi-seed resets, whereas live contest matches run under a 30s clock with exogenous multi-team traffic where `cpp_v5.1` (`E046b`) remains our blind-verified champion.

---

## 4. Cleanup & Verification

- Reverted `src/solvers/cpp_core/hex_engine.cpp` cleanly to `36bedd6` (`cpp_planner` v5.1), rebuilt `libhex_engine.dylib`.
- Confirmed `pytest -q tests/test_cpp_planner.py` passes `10/10`.
