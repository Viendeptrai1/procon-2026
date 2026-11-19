#!/usr/bin/env bash
# E029-E032: each experiment is one independent arm, E019 + one feature, against E019 (same seeds, same sets).
#   ./run_arms.sh e029            # dev + lowtune, seeds 0 1 2 (decision run of that experiment)
#   ./run_arms.sh all             # e029, e030, e031, e032 one after another
#   ./run_arms.sh pilot e031      # tune, seed 0 only (probe, never decides)
#   SEEDS="0 1 2 3 4 5" ./run_arms.sh e033   # more seeds (E019 base for seeds 3-5 comes from run_e028.sh noise)
# Run one arm at a time with the same JOBS as the E019 base: a busier machine lowers time-capped scores.
# The E019 arm is reused from results/e028/ (E028 decide/noise) when it exists, otherwise it is run once here.
# JOBS=<matches in parallel> (default 30). Re-running the same command resumes. Analysis:
#   PYTHONPATH="$REPO:." python3 -m jpbench.arms results/arms   (map-level gates of the PROTOCOLs)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${REPO:-$(cd "$HERE/../.." && pwd)}"
PY="${PY:-python3}"; JOBS="${JOBS:-30}"; SEEDS="${SEEDS:-0 1 2}"
cd "$HERE"; mkdir -p results/arms results/e028
CH=(--param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true
    --param beam=200 --param 'starts="0:0,0.5:0,0:1,0:0m"' --param rollout=40 --param admit=1.25
    --param mobile_gate=1.3 --param complete=8)
arm_params() {
  case "$1" in
    e029) echo "--param judge=true" ;;
    e030) echo "--param reach=true" ;;
    e031) echo "--param alns=true --param regret=true" ;;
    e032) echo "--param multi_stop=3" ;;
    e033) echo "--param meet=true" ;;
    e034) echo "--param steady=true" ;;
    e035a) echo "--param meet=true --param rollout_meet=true" ;;
    e035b) echo "--param meet=true --param rollout_meet=true --param rollout=100 --param rollout_beam=50" ;;
    *) echo "unknown arm $1" >&2; exit 2 ;;
  esac
}
run() {  # set seed out extra...
  local set=$1 seed=$2 out=$3; shift 3
  echo "[arms] $(date +%H:%M:%S) set=$set seed=$seed -> $out"
  PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.run --team repo --solver planner "${CH[@]}" "$@" \
    --repo-seed "$seed" --set "$set" --jobs "$JOBS" --out "$out"
}
base() {  # set seed: E019 arm, shared with E028
  local f="results/e028/${1}__e019__s${2}.json"
  if [ ! -s "$f" ] || ! "$PY" -c "import json,sys;json.load(open(sys.argv[1]))" "$f" 2>/dev/null; then run "$1" "$2" "$f"; fi
}
one() {  # arm sets seeds
  local arm=$1 sets=$2 seeds=$3
  # shellcheck disable=SC2046
  for set in $sets; do for seed in $seeds; do
    base "$set" "$seed"
    run "$set" "$seed" "results/arms/${arm}__${set}__s${seed}.json" $(arm_params "$arm")
  done; done
}
case "${1:-}" in
  e029|e030|e031|e032|e033|e034|e035a|e035b) one "$1" "dev lowtune" "$SEEDS" ;;
  all) for a in e029 e030 e031 e032; do one "$a" "dev lowtune" "$SEEDS"; done ;;
  pilot) one "${2:?arm}" "tune" "0" ;;
  *) echo "usage: $0 e029|e030|e031|e032|all|pilot <arm>"; exit 2 ;;
esac
