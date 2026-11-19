#!/usr/bin/env bash
# Sendai with 8 workers vs 2 workers on the same 20 instances, same parallel load (7 matches at a time).
# The 2-worker rerun is the control: it measures run-to-run noise on these already-lost instances.
#   ./run_workers_ab.sh            # both arms, 8 workers first; ~45 min on 64 cores
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${REPO:-$(cd "$HERE/../.." && pwd)}"
PY="${PY:-python3}"
JOBS="${JOBS:-7}"
cd "$HERE"
mkdir -p results
for W in 8 2; do
  OUT="results/sendai_l12_w${W}.json"
  echo "[ab] workers=$W jobs=$JOBS -> $OUT"
  PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.run --team sendai --set case_batch_v3_seed0 \
    --names @sets/l12_lost_20.txt --workers "$W" --jobs "$JOBS" --out "$OUT"
done
echo "[ab] compare (base = 2 workers rerun):"
PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.compare results/sendai_l12_w2.json results/sendai_l12_w8.json refs/e019_v3_seed0.json
