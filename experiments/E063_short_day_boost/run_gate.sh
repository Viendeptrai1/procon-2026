#!/bin/sh
# E063 gate: waits for E062 P2/P3 and the probe, then runs the 3 blocks x 2 arms of PROTOCOL.md and prints the verdict.
cd "$(dirname "$0")/../.." || exit 1
R=experiments/E063_short_day_boost/results
mkdir -p $R
while pgrep -f "stress_arena.py.*label p[123]_v521|E062_stress_maps/run_p3.sh|E063_short_day_boost/probe.py" >/dev/null; do sleep 30; done
export PYTHONUNBUFFERED=1
V1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard"
COMMON="--champion --param threads=8 --jobs 3 --out $R"
for arm in champ boost; do
  extra=""; [ $arm = boost ] && extra="--param short_boost=1.5"
  python3 scripts/stress_arena.py $V1 --scenario base --scenario steps_swing --rep-start 101 --reps 8 \
    --teams 4 --field strong $COMMON $extra --label g1_$arm > $R/g1_$arm.log 2>&1
  python3 scripts/stress_arena.py --profile V1_easy --profile V1_vhard --scenario base --scenario steps_swing \
    --rep-start 201 --reps 8 --teams 4 --field weak $COMMON $extra --label g2_$arm > $R/g2_$arm.log 2>&1
  python3 scripts/stress_arena.py --profile V3_med --profile V3_hard --scenario base --rep-start 101 --reps 4 \
    --field default $COMMON $extra --label g3_$arm > $R/g3_$arm.log 2>&1
done
python3 experiments/E063_short_day_boost/gate.py | tee $R/GATE.txt
