#!/usr/bin/env bash
# E027: our Python rebuilds of the Japan workflows (src/solvers/jp_akashi.py, jp_sendai.py) on the 400
# instances, one after the other, with jpbench's progress log (every 30 s) and a DONE line vs E019 per match.
#   ./run_e027.sh                 # both; JOBS=30 by default; re-run the same command to resume
#   ./run_e027.sh akashi          # one of them
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${REPO:-$(cd "$HERE/../.." && pwd)}"
PY="${PY:-python3}"
JOBS="${JOBS:-30}"
cd "$HERE"
mkdir -p results
for S in ${@:-akashi sendai}; do
  echo "[e027] solver=$S jobs=$JOBS"
  PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.run --team repo --solver "$S" --set case_batch_v3_seed0 \
    --expect-fingerprint d36d904f404db87c --jobs "$JOBS" --out "results/e027_${S}_v3_seed0.json"
done
PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.compare refs/e019_v3_seed0.json results/e027_*_v3_seed0.json || true
