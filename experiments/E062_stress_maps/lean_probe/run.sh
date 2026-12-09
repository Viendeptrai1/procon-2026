#!/bin/sh
# Lean follow-up probe on fresh lean maps (rep 4-9): champion vs traffic_mode=self. Diagnostic only.
cd "$(dirname "$0")/../../.." || exit 1
R=experiments/E062_stress_maps/lean_probe
export PYTHONUNBUFFERED=1
A="--profile V1_hard --profile V1_vhard --scenario lean --rep-start 4 --reps 6 --teams 4 --field strong --champion --param threads=8 --jobs 2 --out $R"
python3 scripts/stress_arena.py $A --label lean_champ > $R/lean_champ.log 2>&1
python3 scripts/stress_arena.py $A --param traffic_mode=self --label lean_self > $R/lean_self.log 2>&1
