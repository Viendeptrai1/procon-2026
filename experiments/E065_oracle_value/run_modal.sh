#!/bin/sh
# E065 on Modal: oracle G1 (champion G1 = E067 g1_champ_modal), champion and oracle G3, then the verdict.
cd "$(dirname "$0")/../.." || exit 1
R=experiments/E065_oracle_value/results
mkdir -p $R
export PYTHONUNBUFFERED=1
V1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard"
G1="$V1 --scenario base --scenario steps_swing --rep-start 101 --reps 8 --teams 4 --field strong"
G3="--profile V3_med --profile V3_hard --scenario base --rep-start 101 --reps 4 --field default"
C="--champion --param threads=8 --modal --out $R"
python3 scripts/stress_arena.py $G1 $C --oracle --label g1_oracle_modal > $R/g1_oracle_modal.log 2>&1 &
python3 scripts/stress_arena.py $G3 $C --label g3_champ_modal > $R/g3_champ_modal.log 2>&1 &
python3 scripts/stress_arena.py $G3 $C --oracle --label g3_oracle_modal > $R/g3_oracle_modal.log 2>&1 &
wait
python3 experiments/E065_oracle_value/analyze.py | tee $R/VERDICT.txt
