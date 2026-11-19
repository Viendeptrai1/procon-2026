# PROTOCOL v3 — one bounded L3 selection round (written before any v3 code was run)

Goal: see whether choosing the 48 L3 cases against a *reference probe set* (instead of maximin on the pool alone) closes the R-033 gap
(design p95 ≈ control p10; max fails). Nothing below may change after results are seen. Gate thresholds are not changed:
the rule stays "design p95 and max <= 10th percentile of 200 random L3 designs, on the same probe set".

## Fixed (unchanged from v2)
Domain, 10 axes and normalisation, metrics, quotas (days 4, agents 6, central 12), L1/L2/L4 cases, 48 L3 cases, the candidate pool
(design seed 20261114, 3000 LHS candidates) and therefore the baseline pool and the 200 random controls (rebuilt by `baseline_designs`).

## Variants (at most these three, no others)
Greedy facility-location with the same three-phase quota structure as `design.select`. Reference set R = 2000 fresh probes, seed 20261118.
At each pick, among the allowed candidates choose the one minimising the objective over R of the nearest distance to fixed+chosen cases:
- V3a: mean of nearest distances
- V3b: mean of the worst 5% of nearest distances
- V3c: mean of the worst 1% of nearest distances
Ties: lowest candidate index.

## Stage dev (probe seed 20261115, the development set)
score(design) = mean(p95 / control_p10_p95, max / control_p10_max) on 20261115, control p10 from the 200 random designs on that same set.
v2 score = mean(0.9960, 1.0500) ≈ 1.023. The variant with the lowest score is selected, **only if its score < v2's score**.
If none is lower the round stops: v2 stays, "no improvement" is reported, the confirmation stage is not run.

## Stage lock
Write `results/cases_v3_draft.json` (selected variant, 48 L3 case vectors, canonical hash). No change allowed afterwards.

## Stage confirm (run once)
New probe seeds 20261201, 20261202, 20261203, 20261204, 20261205 (2000 probes each, never generated before). On each set, 200 random
controls, p10 for p95 and for max on that set. Accepted iff on at least 4 of the 5 sets both design p95 and design max are <= that set's
control p10. v2 is reported on the same sets for comparison. Every set is reported, passes and fails.
Probe seed 20261116 stays sealed. Seeds 9001–9005 are reference/regression only (seen). If any later tuning uses the confirmation sets, they become validation sets.

## Outputs
Each stage writes its own file under results/ and refuses to overwrite an existing one. No new map batch is generated unless v3 is accepted.
