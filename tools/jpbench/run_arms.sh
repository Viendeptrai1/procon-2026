#!/usr/bin/env bash
# Benchmark RoutePlannerSolver variants ("arms") against the champion E019 on the same sets and seeds.
#
#   bash run_arms.sh base        # E019 itself (the comparison base), once per set and seed
#   bash run_arms.sh e033        # one arm: E019 + the parameters listed in arm_params below
#   bash run_arms.sh probe       # E035 step 0: how often the rollout picks what a strong judge would (tune)
#
# Settings (environment): SETS (default "dev lowtune"), SEEDS (default "0 1 2 3 4 5"), JOBS (matches in
# parallel, default 30), BASE_DIR (default results/e019; an older results/e028 is used if it is all there is).
# An arm runs `base` first for any missing set/seed. Re-running a command resumes where it stopped.
#
# Run ONE arm at a time with the same JOBS as the base: the solver is time-limited, so a busier machine
# lowers its scores (E029-E032 lost on heavy maps only because two arms shared the machine).
#
# Score the arms (map-level gates of the PROTOCOLs):
#   PYTHONPATH="$REPO:." python3 -m jpbench.arms results/arms [--base-arm e033] [--only e035a,e035b]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${REPO:-$(cd "$HERE/../.." && pwd)}"
PY="${PY:-python3}"; JOBS="${JOBS:-30}"; SEEDS="${SEEDS:-0 1 2 3 4 5}"; SETS="${SETS:-dev lowtune}"
cd "$HERE"
if [ -z "${BASE_DIR:-}" ]; then
  if [ ! -d results/e019 ] && [ -d results/e028 ]; then BASE_DIR=results/e028; else BASE_DIR=results/e019; fi
fi
mkdir -p results/arms "$BASE_DIR"

# E019, the champion (CHAMPION in scripts/run_lab.py)
CH=(--param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true
    --param beam=200 --param 'starts="0:0,0.5:0,0:1,0:0m"' --param rollout=40 --param admit=1.25
    --param mobile_gate=1.3 --param complete=8)

arm_params() {
  case "$1" in
    e032)  echo "--param multi_stop=3" ;;                    # 3-station refuel schedules
    e033)  echo "--param meet=true" ;;                       # rendezvous refuelling
    e035a) echo "--param meet=true --param rollout_meet=true" ;;
    e035b) echo "--param meet=true --param rollout_meet=true --param rollout=100 --param rollout_beam=50" ;;
    *) echo "unknown arm $1 (see arm_params in $0)" >&2; exit 2 ;;
  esac
}

run() {  # set seed out [extra params...]
  local set=$1 seed=$2 out=$3; shift 3
  echo "[arms] $(date +%H:%M:%S) set=$set seed=$seed -> $out"
  PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.run --team repo --solver planner "${CH[@]}" "$@" \
    --repo-seed "$seed" --set "$set" --jobs "$JOBS" --out "$out"
}

base() {  # set seed
  local f="$BASE_DIR/${1}__e019__s${2}.json"
  if [ ! -s "$f" ] || ! "$PY" -c "import json,sys;json.load(open(sys.argv[1]))" "$f" 2>/dev/null; then
    run "$1" "$2" "$f"
  fi
}

case "${1:-}" in
  base)
    for set in $SETS; do for seed in $SEEDS; do base "$set" "$seed"; done; done ;;
  probe)
    PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.rollout_probe --set tune --seeds 0 1 --jobs "$JOBS" \
      --out results/rollout_probe.json ;;
  e0*)
    arm_params "$1" >/dev/null
    # shellcheck disable=SC2046
    for set in $SETS; do for seed in $SEEDS; do
      base "$set" "$seed"
      run "$set" "$seed" "results/arms/${1}__${set}__s${seed}.json" $(arm_params "$1")
    done; done ;;
  *) echo "usage: bash $0 base | probe | <arm>   (arms: e032 e033 e035a e035b)"; exit 2 ;;
esac
