#!/usr/bin/env bash
# E028 (experiments/E028_kinds_rollout/PROTOCOL.md): E019 vs E019 + kinds_rollout, same seeds, same load.
#   ./run_e028.sh pilot           # tune, seed 0: measure selection time and h; choose k before the decision run
#   ./run_e028.sh decide          # dev + lowtune, seeds 0 1 2, both arms
#   ./run_e028.sh noise           # E019 again with seeds 3 4 5 on dev + lowtune (run-to-run noise)
# K=<screen days> overrides kinds_screen_days (default 2). Re-running the same command resumes.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${REPO:-$(cd "$HERE/../.." && pwd)}"
PY="${PY:-python3}"; JOBS="${JOBS:-30}"; K="${K:-2}"
cd "$HERE"; mkdir -p results/e028
CH=(--param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true
    --param beam=200 --param 'starts="0:0,0.5:0,0:1,0:0m"' --param rollout=40 --param admit=1.25
    --param mobile_gate=1.3 --param complete=8)
run() {  # set seed arm extra...
  local set=$1 seed=$2 arm=$3; shift 3
  echo "[e028] set=$set seed=$seed arm=$arm"
  PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.run --team repo --solver planner "${CH[@]}" "$@" \
    --repo-seed "$seed" --set "$set" --jobs "$JOBS" --out "results/e028/${set}__${arm}__s${seed}.json"
}
case "${1:-}" in
  pilot)  run tune 0 e019; run tune 0 e028 --param kinds_rollout=true --param kinds_screen_days="$K" ;;
  decide) for set in dev lowtune; do for seed in 0 1 2; do
            run "$set" "$seed" e019
            run "$set" "$seed" e028 --param kinds_rollout=true --param kinds_screen_days="$K"
          done; done ;;
  noise)  for set in dev lowtune; do for seed in 3 4 5; do run "$set" "$seed" e019; done; done ;;
  *) echo "usage: $0 pilot|decide|noise"; exit 2 ;;
esac
