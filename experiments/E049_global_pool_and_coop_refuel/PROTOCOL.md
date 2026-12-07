# E049 — Global Cross-Start Route-Pool Set Packing & Cooperative Tail-Rendezvous

- **Date:** 2026-12-07
- **Baseline:** `cpp_planner` v5.1 (`5eb428e` / `36bedd6`)
- **Motivation:**
  - Dissecting the 17/40 non-#1 matches of `cpp_v5.1` on `ood_dev` Arena N4 showed **16/17 losses were by C3** (only 1 by C2), and **12/16 were by just `-1` to `-3` servings** over an entire 10-day match — while `cpp_v5.1` uses only `2–5s / 30s` of live contest budget.
  - Currently, `pack_route_pool` runs strictly *inside* each individual `run_single_plan` start; the 25–30 parallel starts across diverse `(lam_scale, kappa, seed, SA, beam_order)` discard their single-patrol route pools upon return and never cross-combine strong patrol routes discovered by different starts.
  - Similarly, `build_proactive_refuel` only chases frozen patrol routes; it cannot use a low-fuel patrol's own trailing wait slack (`pad`) to meet the refueler partway or at a shared hub (`sameRef = 2`, a recurring signature of Top-#1 `HUIT 1` / `IUH 4` replays).

---

## 1. Two Strictly-Dominant Stages (Pure Candidate Augmentation)

Both stages **only add verified new candidates to `uniq`** (never modifying or deleting existing `cpp_v5.1` starts or rollout logic), guaranteeing minimal regression risk across BOTH Solo and Multi-Team!

### Stage 1 (`E049a` — Global Cross-Start Route-Pool Set Packing)
1. Have each non-`stop_after_brands` `MEET` start in Phase 1 export its top `~24` distinct single-patrol spot sequences (`vector<int>` of spot indices `0..K-1`, completely graph-agnostic!) into a lock-free per-job slot `exported_pools[idx]`.
2. After Phase 1 joins (if time remains `< 0.72 * time_limit`), merge all exported patrol routes across all 25–30 starts into a single **Global Cross-Start Route Pool** `global_pool[P]` (deduplicated by `Mask128` spot mask per patrol).
3. Run `pack_route_pool` (expanded to `max_cands = 128`, `beam_w = 1000`, checking top `20` combinations + `local_search()` + `fill(false)`) in parallel across **3 clean `MEET` graphs**:
   - `(kappa=0.0, lam_scale=0.0)` (pure step-maximizing packing)
   - `(kappa=0.0, lam_scale=0.35)` (balanced fast packing)
   - `(kappa=0.0, lam_scale=1.0)` (fuel-balanced packing)
   - Plus on `!multi_team && busy_th <= 3`: `(kappa=0.6, lam_scale=0.5, kappa_load=1.6)` (traffic-aware packing)
4. Convert each resulting `RoutePlan` via `build_actions` + exact `simulate_day`, and append valid unique super-candidates directly into `uniq` before `detour_polish`, `decongest_candidate`, and Phase 2 rollout!

### Stage 2 (`E049b` — Cooperative Tail-Rendezvous Polish, `!last_day`)
1. On top unique candidates in `uniq` (same best `(C1, C2)`), if any patrol ends with `end_fuel < 0.40 * tank` AND has trailing wait `pad >= 2` (or can meet the refueler at a nearby non-road cell within `pad` steps while the refueler uses its own trailing slack / idle steps), construct a **cooperative rendezvous twin** where both the low-fuel patrol and refueler move toward the highest-utility meeting cell (preferring unvisited spot or plain cell with 0 extra road traffic) to top the patrol to `100%` fuel (and potentially pair 2 patrols at one hub `sameRef = 2`!).
2. Verify 100% via `simulate_day` with non-decreasing `(C1, C2, C3)` and keep **BOTH** the original and the cooperative-refuel twin in `uniq` so multi-day rollout judges any endpoint trade-off.

---

## 2. Verification Plan & Promotion Gates (on 32-vCPU GPU Server)

1. **Unit & Speed Gate:** `pytest -q tests/test_cpp_planner.py` 100% pass; `valid = 100%`, `capped_days = 0`, `max_day < 10s` (strictly `< 30s` live limit, verified on laptop M2 before promotion).
2. **Dev Gate (fast parallel on 32 vCPU):**
   - `ood_dev` Arena N4 (40 maps): `#1 > 23/40` OR net `W > L` with `dC2 >= 0` and positive `dC3` vs `cpp_v5.1`.
   - `ood_dev` SOLO (40 maps) + `tight_dev` (20 maps) + `practice_m28` (5 maps): net `W > L`, `dC1 = 0`, `dC2 >= 0`, positive `dC3`.
3. **Blind Promotion Gate (only if Dev Gate passes):**
   - `ood_sealed` Arena N4 (40 maps) + `ood_sealed` SOLO (40 maps) + `holdout` (72 maps) + `tight_ho` (20 maps) — logged in `experiments/HOLDOUT_LOG.md`:
     - Zero C1 regression, non-negative C2 across all 4 blind sets, clear net W-L and C3 gain, and improved Arena N4 `#1` rate.
