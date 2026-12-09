#!/bin/sh
# E064 gate: waits for the E063 gate queue (whose champion arms it reuses) and the E064 probe, runs the penult arms.
cd "$(dirname "$0")/../.." || exit 1
R=experiments/E064_penult_exact/results
mkdir -p $R
while pgrep -f "E063_short_day_boost/run_gate.sh|E064_penult_exact/probe.py" >/dev/null; do sleep 30; done
export PYTHONUNBUFFERED=1
V1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard"
C="--champion --param threads=8 --param penult_iters=2000 --param penult_beam=300 --jobs 3 --out $R --label"
python3 scripts/stress_arena.py $V1 --scenario base --scenario steps_swing --rep-start 101 --reps 8 \
  --teams 4 --field strong $C g1_penult > $R/g1_penult.log 2>&1
python3 scripts/stress_arena.py --profile V1_easy --profile V1_vhard --scenario base --scenario steps_swing \
  --rep-start 201 --reps 8 --teams 4 --field weak $C g2_penult > $R/g2_penult.log 2>&1
python3 scripts/stress_arena.py --profile V3_med --profile V3_hard --scenario base --rep-start 101 --reps 4 \
  --field default $C g3_penult > $R/g3_penult.log 2>&1
python3 experiments/E064_penult_exact/gate.py | tee $R/GATE.txt
