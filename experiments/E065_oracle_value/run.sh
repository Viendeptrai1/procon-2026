#!/bin/sh
# E065 (amended order): waits for E062 P3, runs the champion and oracle arms of G1 and G3, prints the decision.
cd "$(dirname "$0")/../.." || exit 1
R=experiments/E065_oracle_value/results
CR=experiments/E063_short_day_boost/results
mkdir -p $R $CR
while pgrep -f "E062_stress_maps/run_p3.sh" >/dev/null; do sleep 20; done
export PYTHONUNBUFFERED=1
V1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard"
G1="$V1 --scenario base --scenario steps_swing --rep-start 101 --reps 8 --teams 4 --field strong"
G3="--profile V3_med --profile V3_hard --scenario base --rep-start 101 --reps 4 --field default"
C="--champion --param threads=8 --jobs 3"
python3 scripts/stress_arena.py $G1 $C --out $CR --label g1_champ > $CR/g1_champ.log 2>&1
python3 scripts/stress_arena.py $G1 $C --oracle --out $R --label g1_oracle > $R/g1_oracle.log 2>&1
python3 scripts/stress_arena.py $G3 $C --out $CR --label g3_champ > $CR/g3_champ.log 2>&1
python3 scripts/stress_arena.py $G3 $C --oracle --out $R --label g3_oracle > $R/g3_oracle.log 2>&1
python3 experiments/E065_oracle_value/analyze.py | tee $R/VERDICT.txt
