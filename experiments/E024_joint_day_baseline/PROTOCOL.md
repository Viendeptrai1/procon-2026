# E024 — Joint-day baseline, frozen initial configuration

Date: 2026-11-17. User explicitly requests Codex implement this baseline, overriding reviewer-only workflow for this task. No solver promotion, no holdout/fresh/final or live competition API.

Goal: implement exact synchronous one-step state transitions, primitive actions/CONTINUE, and approximate joint-action beam with per-assignment truncation. Test as a one-day objective (new match brands, daily brands, servings), no tomorrow rollout. These are separate from the E013/E019 code paths.

Heuristics: a safe isolated-reachability upper bound ignores fuel and contention; per-cell reverse Dijkstra supplies step/fuel relaxed distances with SOURCE-cell costs. UB can prune only COMPLETE joint actions against a feasible complete incumbent. Partial-action previews fill unassigned agents with WAIT for ranking only, never safe pruning. Fast rank discounts fuel-poor visits and includes supplier proximity; it is NOT a bound. Feasible greedy completions provide lower bounds and checkpoint ranking. Two initial completion orders and fixed checkpoint counts; heuristic quality/beam truncation are not optimality guarantees.

Initial profile joint_day: width=16, partial_width=16, rollout_every=16, rollout_candidates=4, refuel_count=1 (last agent), seed=0, time_fraction=0.8, time_limit=None. Fixed search counts plus soft wall-clock safety cap; record capped_days. This is original-configuration comparison, NOT equal compute. Same role assignment as E013/E019 on current 148 dev cases; test it rather than assume for future maps. No hidden planner fallback: all-wait valid incumbent, then independent completions/search. The returned plan must agree with existing simulator including scores.

Meaningful verification: every-frame differential simulator tests with unequal move durations, automatic pickup, per-car masks, shared stocks, in-flight refills and waiting; brute-force tiny horizon verifies UB never below attainable optimum including pending moves. Test emitted plans, caps, daily reset, distinct/daily scoring, registry integration. Then a fixed technical dev pilot (not for tuning/ranking), then full pytest. Preserve E013/E019 implementation hashes.

Server comparison: same packaged 400 DEV instances/fingerprint d36d904f404db87c; same CPU host/Python, seed0/jobs1; rerun joint_day,e013,e019, compare on 148 case means and per layer. Partial smoke is stamped partial, never promotion evidence. Run no full solver suite locally unless requested. Existing server E019 may be viewed as historical only; same-environment remeasurement is preferred. T4 GPU unused.

Acceptance here means correct baseline and runnable reproducible package, NOT superior scores. Report validity, high-priority type losses, servings, caps and runtime separately. Timing cap can change results with load; do not call them pure deterministic iteration comparisons.
