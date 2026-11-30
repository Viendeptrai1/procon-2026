#!/usr/bin/env bash
# E033 (planner + meet=true) against cpp_planner v4.5 on the case benchmark case_batch_v3_seed0 (400 instances,
# 148 cases, fingerprint d36d904f404db87c), with a detailed log of every day and every agent (jpbench/detail.py).
#
#   bash run_e033_cpp.sh smoke      # 12 instances, seed 0, both arms; checks the logs and estimates the full run
#   bash run_e033_cpp.sh e033       # full run of E033, seeds $SEEDS
#   bash run_e033_cpp.sh cpp        # full run of cpp_planner, seeds $SEEDS
#   bash run_e033_cpp.sh all        # e033 then cpp (never both at once)
#   bash run_e033_cpp.sh analyze    # REPORT.md + CSV in $OUT/analysis
#   bash run_e033_cpp.sh timing     # time gate on a laptop: the 12 smoke instances, --jobs 1, both arms
#
# Settings (environment):
#   SEEDS="0 1 2"        seeds of both arms (E023 section 5)
#   JOBS_E033=...        matches in parallel for E033 (one thread each); default: cores - 2
#   JOBS_CPP=1           matches in parallel for cpp_planner; keep JOBS_CPP * CPP_THREADS <= cores
#   CPP_THREADS=8        threads inside cpp_planner (default of the solver is every core: set it explicitly)
#   CPP_BUDGET=          optional cpp_planner time budget as a share of daySeconds (solver default 0.35);
#                        decide it BEFORE the full run (E023 time gate is 30%)
#   OUT=results/e033_cpp
#
# Rules (README section 2): run ONE arm at a time on an otherwise idle machine, same machine for both arms.
# Re-running a command resumes where it stopped (results/*.jsonl). Logs: $OUT/logs/<arm>__s<seed>.log
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${REPO:-$(cd "$HERE/../.." && pwd)}"
PY="${PY:-python3}"
SET="${SET:-case_batch_v3_seed0}"
FP="${FP-d36d904f404db87c}"
SEEDS="${SEEDS:-0 1 2}"
NCPU="$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
JOBS_E033="${JOBS_E033:-$(( NCPU > 3 ? NCPU - 2 : 1 ))}"
JOBS_CPP="${JOBS_CPP:-1}"
CPP_THREADS="${CPP_THREADS:-8}"
OUT="${OUT:-results/e033_cpp}"
SMOKE_NAMES="${SMOKE_NAMES:-sets/e033_cpp_smoke.txt}"
cd "$HERE"
mkdir -p "$OUT/logs"

# E019 = CHAMPION of scripts/run_lab.py before the C++ engine; E033 = E019 + meet=true (run_arms.sh)
CH=(--param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true
    --param beam=200 --param 'starts="0:0,0.5:0,0:1,0:0m"' --param rollout=40 --param admit=1.25
    --param mobile_gate=1.3 --param complete=8)
E033=(--solver planner "${CH[@]}" --param meet=true --label e033)
CPP=(--solver cpp_planner --param "threads=$CPP_THREADS" --label cpp_v45)
if [ -n "${CPP_BUDGET:-}" ]; then CPP+=(--param "budget=$CPP_BUDGET"); fi

if (( JOBS_CPP * CPP_THREADS > NCPU )); then
  echo "[e033_cpp] JOBS_CPP * CPP_THREADS = $(( JOBS_CPP * CPP_THREADS )) > $NCPU cores: cpp_planner would compete for cores" >&2
  exit 2
fi

run() {  # arm seed jobs [extra args...]
  local arm=$1 seed=$2 jobs=$3; shift 3
  local args; if [ "$arm" = e033 ]; then args=("${E033[@]}"); else args=("${CPP[@]}"); fi
  local out="$OUT/${arm}__s${seed}.json"
  echo "[e033_cpp] $(date '+%F %T') arm=$arm seed=$seed jobs=$jobs -> $out" | tee -a "$OUT/logs/${arm}__s${seed}.log"
  PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.run --team repo "${args[@]}" --repo-seed "$seed" \
    --set "$SET" --expect-fingerprint "$FP" --jobs "$jobs" \
    --detail-dir "$OUT/detail/$arm/s$seed" --out "$out" "$@" 2>&1 | tee -a "$OUT/logs/${arm}__s${seed}.log"
}

full() {  # arm jobs
  for seed in $SEEDS; do
    if [ -s "$OUT/${1}__s${seed}.json" ] && ! grep -q '"partial"' "$OUT/${1}__s${seed}.json"; then
      echo "[e033_cpp] $1 seed $seed already complete ($OUT/${1}__s${seed}.json)"; continue
    fi
    run "$1" "$seed" "$2"
  done
}

files() {  # arm -> list of result files for $SEEDS
  for seed in $SEEDS; do echo "$OUT/${1}__s${seed}.json"; done
}

case "${1:-}" in
  smoke)
    OUT="$OUT/smoke"; mkdir -p "$OUT/logs"
    run e033 0 "$JOBS_E033" --names "@$SMOKE_NAMES"
    run cpp 0 "$JOBS_CPP" --names "@$SMOKE_NAMES"
    PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.analyze_e033_cpp estimate --a "$OUT/e033__s0.json" --b "$OUT/cpp__s0.json"
    PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.analyze_e033_cpp --partial-ok \
      --a "$OUT/e033__s0.json" --b "$OUT/cpp__s0.json" --out "$OUT/analysis" > /dev/null
    echo "[e033_cpp] smoke report: $OUT/analysis/REPORT.md" ;;
  timing)
    OUT="$OUT/timing"; mkdir -p "$OUT/logs"
    run e033 0 1 --names "@$SMOKE_NAMES"
    run cpp 0 1 --names "@$SMOKE_NAMES"
    PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.analyze_e033_cpp --partial-ok \
      --a "$OUT/e033__s0.json" --b "$OUT/cpp__s0.json" --out "$OUT/analysis" > /dev/null
    echo "[e033_cpp] timing report (section 3): $OUT/analysis/REPORT.md" ;;
  e033) full e033 "$JOBS_E033" ;;
  cpp)  full cpp "$JOBS_CPP" ;;
  all)  full e033 "$JOBS_E033"; full cpp "$JOBS_CPP" ;;
  analyze)
    # shellcheck disable=SC2046
    PYTHONPATH="$REPO:$HERE" "$PY" -m jpbench.analyze_e033_cpp --a $(files e033) --b $(files cpp) \
      --name-a E033 --name-b cpp_v45 --out "$OUT/analysis" ;;
  *) echo "usage: bash $0 smoke | e033 | cpp | all | analyze | timing"; exit 2 ;;
esac
