#!/usr/bin/env bash
# E060: run the final-like arena for the champion and two candidates, one after another.
# Run from the repo root:  bash experiments/E060_final_arena/run_all.sh
# Each variant writes results/<label>.json and results/<label>.log; a variant that fails does not stop the next.
set -u
cd "$(dirname "$0")/../.."
OUT=experiments/E060_final_arena/results
mkdir -p "$OUT"
REPS="${REPS:-12}"
CHAMP=(--param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param last_day_turbo=true)

echo "== smoke test (1 small match, tiny rival budgets) =="
python3 scripts/final_arena.py --profile V3_med --reps 1 --rival-budget fast --label smoke "${CHAMP[@]}" || {
  echo "SMOKE TEST FAILED: stop here and send the output above"; exit 1; }

run() {
  local label="$1"; shift
  echo "== $label ($(date '+%H:%M')) =="
  python3 scripts/final_arena.py --profile V3_med --profile V3_hard --reps "$REPS" \
    --label "$label" --out "$OUT" "$@" 2>&1 | tee "$OUT/$label.log"
}

run v521      "${CHAMP[@]}"                                   # champion, most important
run v521_deep "${CHAMP[@]}" --param adaptive_depth=true      # uses more of the 60 s per day
run v521_sab  "${CHAMP[@]}" --param sabotage_mode='"refuel_tail"'   # refuel agent idles on rivals' roads
echo "== done $(date '+%H:%M') =="
