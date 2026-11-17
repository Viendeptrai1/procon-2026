# E025 — isolated partial-action width32 experiment

Date:2026-11-17. Status: implemented, verified and ready for a separate exploratory server run. Frozen E024 run/package are not changed. No claim of score improvement or promotion.

## Change

Only algorithm parameter: partial_width16→32. Final width16; same heuristic, exact transition, stock/fuel rules, role selection, completion frequency and budget. The original joint_day_beam.py, route_planner.py, greedy_bfs.py and simulator.py hashes are unchanged. A thin subclass records diagnostics; bookkeeping adds overhead and may affect wall-clock caps. Do not call this an equal-work or isolated timing measurement.

Per-day evidence includes exact observed state, prior brands, selected actions, true selected score, best initial completion score, origin of selected plan, winning prefix step, all completion scores, expanded/pruned counts and caps/time. Benchmark JSON adds daily_diagnostics only for this new solver. No additional tomorrow information, no ruin/recreate, no new fleet optimization.

## Validation

- Full project: **355 passed**, one existing dependency warning,238.82 seconds.
- Extracted portable package tests: **42 passed**, including original35, new5 and queue2.
- Verify-only confirms exact400 DEV instances and fingerprint d36d904f404db87c.
- Queue smoke launches a partial wait-only run after a synthetic prerequisite completes. Complete/interrupted/failed states and count consistency tested; no baseline files modified.
- Comparison helper smoke: synthetic copies of historical400-record data paired into148 ties. This is schema/aggregation verification, NOT E025 quality evidence.
- Fixed technical pilot:36 valid days over6 cases for two profiles;18 days per profile, including two full matches. No tuning based on this pilot.

## Pilot outcome — no observed gain yet

| Case | Scope | E024 types/servings | E025 types/servings | E024 time(s) | E025 time(s) | E025 caps |
|---|---|---|---|---:|---:|---:|
| CASE_K012_heavy | day1 | 16/20 | 16/20 | 1.29 | 2.17 | 0 |
| CASE_K023_heavy | day1 | 15/33 | 15/33 | 4.39 | 8.31 | 0 |
| CASE_K024_heavy | day1 | 15/48 | 15/48 | 5.35 | 9.85 | 0 |
| CASE_K026_heavy | day1 | 15/140 | 15/140 | 18.87 | 24.03 | 1 |
| CASE_K085_mid | full match | 32/100 | 32/100 | 3.26 | 5.90 | 0 |
| CASE_K091_mid | full match | 80/247 | 80/247 | 8.74 | 16.07 | 0 |

E025 winning origins: {'initial_greedy': 15, 'beam_completion': 3}. Beam improves over initial completion on3/18 pilot days;15/18 retain initial greedy. Wider partial search has not improved pilot scores and is slower; K026 day1 hits the24s soft cap. This suggests heuristic/partial-preview ordering may be the stronger bottleneck, but does not establish the all400 outcome. Preserve the candidate as an ablation and record negative outcomes.

## Server delivery

Archive: data/exports/hexudon_joint_day_pw32_seed0.tar.gz, separate E025 folder, DEV only, no credentials/sealed data. Run only joint_day_pw32 on400 instances ×seed0/jobs1, after existing baseline completes. queue_bench.py reads baseline STATUS without writing it; on success it starts the candidate, then compare_saved.py reads both complete result files, validates400-instance manifest/seed/parameter pair, compares148 cases/layers and writes REPORT.md, INSTANCES.csv and DAYS.csv. Raw selected actions support later exact replay.

Do not rerun E013/E019 or baseline; do not modify/re-extract over the running E024 directory. Run instructions in SERVER_RUN.md. Freeze code/parameters/output for resume. If baseline is interrupted or its STATUS says failed, queue refuses to start until handled; it never treats failure as completion.

## Interpretation limits

Pilot is post-development diagnostic selection, not promotion evidence. Whole-match comparisons include different states inherited from prior days even though the solver optimizes one day. Diagnose same-state day replay separately. Time-cap frequency and diagnostic overhead can change scores, so partial-width is the only intentional algorithm parameter difference, not a guarantee of equal computation. No proof this change is beneficial; full exploratory results are needed. No holdout/fresh/final access.
