# E049 Report — Global Cross-Start Route-Pool Set Packing (`E049a`)

- **Date:** 2026-12-07
- **Decision:** **REJECTED** (failed Dev Gate across `tight_dev`, `ood_dev` SOLO, and `ood_dev` Arena N4; `hex_engine.cpp` cleanly reverted to `cpp_v5.1` at `5eb428e`).

## Dev Results (`E049a` vs `cpp_v5.1`, seed 0 on Modal `kotorikotorii0`)

| Set | Maps | W / L / T | `dC1` | `dC2` | `dC3` | Max day | Notes |
|---|---:|---|---:|---:|---:|---:|---|
| `practice_m28` | 5 | `3W / 2L / 0T` | 0 | -1 | +17 | 2.89s | `Q4: 400→416`, `Q3: 492→496`, `Q5: 451→454`; `Q1 -1 C2`, `Q2 -5 C3` |
| `tight_dev` | 20 | `10W / 9L / 1T` | 0 | **-13** | **+135** | 4.31s | `TD_C17: 302→288` (-14 C2!) |
| `ood_dev` SOLO | 40 | `15W / 14L / 11T` | 0 | -1 | **-176** | 7.77s | Severe negative C3 drift despite stronger single-day candidates |
| `ood_dev` Arena N4 | 40 | `14W / 15L / 11T` | 0 | 0 | -10 | 7.15s | `#1: 23/40 → 22/40` |

## Root-Cause Takeaway (Crucial Architectural Signal)

Adding strictly stronger single-day candidates into `uniq` (`E049a`, like `E041`/`E042`/`E043`) suffers from **rollout selection overfitting ("winner's curse")**: the noisy 2-day `rollout_future` picks newly injected candidates that score +2..+4 higher over the truncated 2-day window while leaving worse long-term residual states (fuel, positions, traffic) for Days `d+3..d+9`.

**Conclusion:** Breaking beyond `cpp_v5.1` requires upgrading **candidate evaluation (`Value Function V_theta(state)` — E050)** rather than adding more single-day candidate generators.
