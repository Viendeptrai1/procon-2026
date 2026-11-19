# E025 — partial-action beam width16 →32

Date:2026-11-17. User requests a small separate candidate while frozen E024 baseline keeps running.

Hypothesis: keeping more partial joint-action assignments can reduce premature coordination loss. The ONLY algorithm parameter changed from E024 is partial_width16→32. Final beam width16, same primitive transition/heuristic, completion every16 ticks on4 prefixes, same two initial completion policies, one last-agent supplier, seed0 and soft cap0.8*daySeconds. No ruin/recreate, tomorrow rollout, fleet tuning or hidden legacy fallback.

Candidate label/solver key joint_day_pw32. Subclass calls original implementation; original joint_day_beam.py stays byte-for-byte unchanged. Diagnostic overhead is new and can affect wall-clock caps, so this is NOT an equal-runtime or deterministic equal-work comparison. Record capped_days and per-day completion/expansion counts. No claim of dominance.

Diagnostics per day: exact observation, prior brands, selected actions, score, source (all-wait / initial-greedy / beam-prefix completion), winning prefix length, best initial score, completion-score list, expansions/UB prunes/cap and elapsed time. Captures only observations, not future external traffic. Optional benchmark field daily_diagnostics is added only for solvers exposing it; existing solver outputs unchanged.

Validation: wrapper with explicit partial_width16 must match original on tiny uncapped problems; default32 must preserve exact simulator behavior and diagnostic truth. Verify profile differs ONLY in partial_width. Small fixed technical pilot at day0 for K012 heavy,K023 heavy,K024 heavy,K026 heavy and complete matches K085 mid,K091 mid for both profiles. These are diagnostics, not tuning/ranking. Keep all pilot results even if weak. Then full pytest/integration and portable package verification.

Server:400-instance DEV v3 fingerprint d36d904f404db87c, seed0/jobs1, candidate ONLY. New archive/folder/output. Never overwrite or restart baseline. New runner may wait for old STATUS state=complete before launching candidate, avoiding CPU contention. Failure/interruption of prerequisite must stop queue, not assume completion. Capture original baseline results and compare both complete batches by148 cases and layer. Report type losses before servings, runtime/caps separately. Any provisional acceptance is exploratory only; no promotion or holdout/fresh/final access.

This task delivers a runnable experiment, not a guaranteed better algorithm. Do not select a new parameter based on this pilot. Larger width can cost more and hit caps earlier, causing worse results. Same-state day replay plus selected-action traces will distinguish search quality from bad states inherited across days.
