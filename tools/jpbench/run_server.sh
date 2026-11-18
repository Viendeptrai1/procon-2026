#!/usr/bin/env bash
# Run one Japanese team over case_batch_v3_seed0 (400 instances) in the background, resumable.
#   ./run_server.sh akashi [--jobs N] [other jpbench.run args]
#   ./run_server.sh sendai [--jobs N] [--workers W]
# Env: REPO = VN repo copy holding src/ and data/instances/case_batch/v3_seed0
#      PY   = python interpreter (default: the E026 venv if present, else python3)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TEAM="${1:?usage: run_server.sh akashi|sendai [args]}"; shift
REPO="${REPO:-/data/hoangha/hexudon_mcts_e026/hexudon_mcts_e026/repo}"
if [ -z "${PY:-}" ]; then
  for c in "$REPO/../.venv/bin/python" "$REPO/.venv/bin/python" "$HOME/procon-benchmark/.venv/bin/python"; do
    [ -x "$c" ] && PY="$c" && break
  done
  PY="${PY:-python3}"
fi
OUT="$HERE/results/${TEAM}_v3_seed0.json"
mkdir -p "$HERE/results"
echo "[run] team=$TEAM repo=$REPO py=$PY out=$OUT"
cd "$HERE"
PYTHONPATH="$REPO:$HERE" nohup "$PY" -m jpbench.run --team "$TEAM" --set case_batch_v3_seed0 \
  --expect-fingerprint d36d904f404db87c --out "$OUT" "$@" > "$HERE/results/${TEAM}.log" 2>&1 &
echo "[run] pid $! ; follow with: tail -f $HERE/results/${TEAM}.log"
