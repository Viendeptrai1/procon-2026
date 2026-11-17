# E024 — Joint-day baseline: implementation handoff

Date: 2026-11-17. Status: implemented and technically verified; no claim of superiority or solver promotion.

## Delivered

- `src/solvers/joint_day_beam.py`, registry key `joint_day`: independent one-day objective, synchronous team state, in-flight move state, shared stocks/per-agent masks, automatic refuelling and collection. No E013/E019 planning calls.
- Joint actions assigned incrementally at the SAME physical time; all cars advance together only after dispatch is complete. Rotation of assignment order is deterministic by tick/seed. Partial-action preview defaults unassigned agents to wait for ranking; it is not an admissible bound on other assignments.
- Relaxed reverse Dijkstra uses SOURCE-cell step/fuel costs. Bounds include in-flight source pickup and destination arrival. A proven optimistic upper bound can prune only full joint actions. Fast ranking is a separate, approximate heuristic; it does not prove top-K optimality.
- All-wait feasible incumbent plus independent greedy completions and beam checkpoints. Only remainder-of-TODAY completion, no tomorrow rollout and no hidden replacement by a legacy solver. Emitted actions and scores are rechecked with the existing simulator; mismatch raises an explicit error.
- Frozen role policy: exactly one refuel agent, last agent. Verified to match E013/E019 selection on all current 400 instances. Fleet selection optimization remains out of scope.
- Default fixed search counts: width16/partial_width16, completion every16 ticks on up to4 beam prefixes, two initial completion orders. Soft safety cap 80% of daySeconds. Record capped_days. This is not equal-compute comparison with old profiles and not a hard real-time guarantee.

## Validation

- New differential/oracle tests: **35 passed**. Every-frame comparison with simulator over random mixed terrain/traffic; unequal action durations, refuelling while an action is pending, source-vs-target edge costs, shared stock, daily memory, emitted plans, caps; exhaustive tiny-horizon optimum also validates upper bounds at visited states including pending moves.
- Full project: `python -m pytest -q -p no:cacheprovider`: **350 passed, 1 existing dependency warning, 207.90 seconds**. No production simulator or legacy planner implementation changed.
- Extracted portable archive: **35 passed**, 400-instance verification succeeded; one-instance wait profile checkpoint and resume both succeeded. It is a technical partial run, not quality evidence for joint_day.
- Technical pilot: **24/24 valid days**, 12 selected dev maps, including complete K085 mid and K091 mid matches, seed0/jobs1. No caps. Fixed selection/params and all rows in `results/PILOT_PLAN.json`, `results/PILOT.json`.

Slowest pilot day: **16.669s**. This exceeds the earlier suggested 9s/30% margin; no claim of satisfying that margin. More instance coverage is required before timing acceptance.

| Complete technical pilot | Daily type sum | Servings |
|---|---:|---:|
| CASE_K085_mid | 32 | 100 |
| CASE_K091_mid | 80 | 247 |

These selected pilots check mechanics; do not extrapolate ranking from them. The full baseline 400-instance run has not been executed locally, and server runs have not been launched from this machine. Run instructions are in `SERVER_RUN.md`.

## Server package

`data/exports/hexudon_joint_day_seed0.tar.gz`: approximately 1.6 MB; archive digest in `BUNDLE_SHA256.txt`. Includes 400 DEV instances (148 cases), manifest, source, baseline tests, bounds cache, protocol hash, runner, requirements and Vietnamese instructions. Explicit allowlist was checked: no credentials, .env, .git, holdout/lowho/final/fresh or sealed probes.

The runner verifies per-file hashes and protocol, writes PLAN/STATUS/checkpoints, refuses changed resumes, stamps `--limit` runs partial, and compares completed full runs at 148-case level with layer/traffic sensitivity reports. E013/E019 are included with their ORIGINAL configuration; remeasure on same host/Python/jobs1 rather than treating historical cross-host scores as pure algorithm differences. T4/CUDA is unused. Three profiles ×400×one solver seed =1200 total match runs.

Rebuild on local project root: `python experiments/E024_joint_day_baseline/build_bundle.py`. Generated runner/package lives under `experiments/E024_joint_day_baseline/remote/`. Do not change source/parameters and resume an existing output directory; use a new output directory.

## Limits and next measurements

The baseline is deliberately approximate. Partial-action pruning by width and shallow distance-based ranking can discard coordinated refuel plans before completions see them. Completion is a greedy feasible lower bound, not the optimum. Reachability upper bounds ignore competing demands/fuel and can be loose. Supplier chase policy is heuristic. One-day scoring does not value fuel or placement for tomorrow, so a whole-match run measures this weakness too. End-of-day road occupancy is handled by the actual simulator, not used as a future forecast.

Next: run smoke, then all400/seed0 on server; report validity, high-priority type losses, per-case servings, runtime and caps. Keep all original results even if poor. No tuning or holdout opening has been done. Only after observing these measurements should we choose a heuristic revision under a new protocol/configuration.

## Display-only logging update

Added fleet-aware theoretical goal_bound, remaining shortfall and human-readable ETA. No solver/score schema change.11 display tests, smoke/resume and read-only viewer of old checkpoints passed. Viewer allows existing jobs to continue without modifying their frozen runner; do not relax runner hash checks. See SERVER_RUN.md for commands.
