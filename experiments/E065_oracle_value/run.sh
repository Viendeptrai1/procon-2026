#!/bin/sh
# E065: waits for the E064 gate queue, then runs the oracle arms on the E063 gate maps and prints the decision.
cd "$(dirname "$0")/../.." || exit 1
R=experiments/E065_oracle_value/results
mkdir -p $R
while pgrep -f "E064_penult_exact/run_gate.sh" >/dev/null; do sleep 30; done
export PYTHONUNBUFFERED=1
C="--champion --param threads=8 --oracle --jobs 3 --out $R --label"
python3 scripts/stress_arena.py --profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard \
  --scenario base --scenario steps_swing --rep-start 101 --reps 8 --teams 4 --field strong $C g1_oracle > $R/g1_oracle.log 2>&1
python3 scripts/stress_arena.py --profile V3_med --profile V3_hard --scenario base --rep-start 101 --reps 4 \
  --field default $C g3_oracle > $R/g3_oracle.log 2>&1
python3 experiments/E065_oracle_value/analyze.py | tee $R/VERDICT.txt
