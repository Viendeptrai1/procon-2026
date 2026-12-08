#!/usr/bin/env bash
# E061 overnight queue on the M5: wait for the main gate runs, score them, run the no-harm blocks, then a
# champion-only measurement on the two round-1 profiles that are not 32x32. Commits results locally (no push).
# Run from the repo root:  nohup caffeinate -dims bash experiments/E061_deep_big_maps/overnight.sh > experiments/E061_deep_big_maps/overnight.out 2>&1 &
set -u
cd "$(dirname "$0")/../.."
E=experiments/E061_deep_big_maps
CH=(--param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param last_day_turbo=true)
DEEP=(--param adaptive_depth=true)
export PYTHONUNBUFFERED=1

echo "== $(date '+%H:%M') waiting for the main gate runs"
while pgrep -f "final_arena.py.*E061_deep_big_maps/results" >/dev/null; do sleep 30; done
python3 $E/analyze.py $E/results | tee $E/results/GATE.txt

echo "== $(date '+%H:%M') no-harm blocks (4 runs in parallel)"
N=$E/noharm; mkdir -p $N
run() { local label=$1; shift; nice -n 10 python3 scripts/final_arena.py "$@" --label "$label" --out $N "${CH[@]}" > $N/$label.log 2>&1; }
run v521_nhweak --profile V1_easy --profile V3_hard --rep-start 101 --reps 12 --field weak &
run deep_nhweak --profile V1_easy --profile V3_hard --rep-start 101 --reps 12 --field weak "${DEEP[@]}" &
run v521_nhfuel --profile V1_easy --profile V3_hard --rep-start 201 --reps 12 --fuel-range 1.0 1.3 &
run deep_nhfuel --profile V1_easy --profile V3_hard --rep-start 201 --reps 12 --fuel-range 1.0 1.3 "${DEEP[@]}" &
wait
python3 $E/noharm_check.py $N | tee $N/GATE.txt

echo "== $(date '+%H:%M') measurement: champion on V1_med and V1_hard (round 1, not 32x32)"
M=$E/v1rest; mkdir -p $M
nice -n 10 python3 scripts/final_arena.py --profile V1_med --profile V1_hard --reps 12 --label v521_v1rest --out $M "${CH[@]}" \
  > $M/v521_v1rest.log 2>&1
grep "^===\|^FA_V1" $M/v521_v1rest.log | tail -4

git add $E/results $E/noharm $E/v1rest $E/overnight.sh
git commit -q -m "E061: main gate, no-harm blocks and V1_med/V1_hard measurement from the M5 (overnight)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log -1 --oneline
echo "== $(date '+%H:%M') done"
