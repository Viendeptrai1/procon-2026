# E059 Report — Final-Day Global Cross-Start Route-Pool Packing

- **Date:** 2026-12-08
- **Branch:** `exp/e059-final-pool` (not merged)
- **Decision:** **DROPPED (`+0` extra C3 beyond `E057 last_day_turbo`, `+0.84s` slower).**

## Summary
Tested strictly monotonic final-day (`last_day && P.last_day_turbo`) global cross-start route-pool packing (`beam_w = 1000`, `check_lim = 24`, across 3 canonical `MEET` graphs `lam = 0.0, 0.35, 1.0`), appended AFTER `E057`'s `+8` deep `8000/550` starts and `detour_polish 18×8`.

- `pytest`: `26/26` passed (`35s`).
- `practice_m28` SOLO (5 maps): `1W/0L/4T (+1 C3)` — identical to `E057` alone (`+0` extra).
- `tight_ho` blind SOLO (20 maps, logged in `HOLDOUT_LOG.md`): `3W/0L/17T (+3 C3)` — identical to `E057` alone (`+0` extra).
- `contest_2026` (12 matches vs frozen `v5.1`): `#1 = 8/12, C2 = 2156/2156, C3 = 7981` — identical to `E057` alone (`+0` extra), while increasing `maxDay` from `3.83s` to `4.67s`.

Confirms that `E057 last_day_turbo` in locked `v5.2.1` (`6344eec`) already saturates final-day single-day optimality.
