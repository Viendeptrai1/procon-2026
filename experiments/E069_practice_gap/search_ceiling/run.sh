#!/bin/sh
# E069 follow-up: search ceiling. Champion vs the same engine with ~4x search (iterations, beam, rollout),
# solo on `tune` and in the N4 G1 arena. Diagnostic only, Modal for every arm.
cd "$(dirname "$0")/../../.." || exit 1
R=experiments/E069_practice_gap/search_ceiling
export PYTHONUNBUFFERED=1
CH="--param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param last_day_turbo=true"
BIG="--param iterations=16000 --param beam_width=800 --param rollout_iters=960 --param rollout_beam=240 --param time_limit=40"
python3 scripts/run_lab.py bench --set tune -s cpp_planner $CH --modal --label tune_champ --out $R > $R/tune_champ.log 2>&1 &
python3 scripts/run_lab.py bench --set tune -s cpp_planner $CH $BIG --modal --label tune_big --out $R > $R/tune_big.log 2>&1 &
G1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard --scenario base --scenario steps_swing --rep-start 101 --reps 8 --teams 4 --field strong --champion --param threads=8 --modal --out $R"
python3 scripts/stress_arena.py $G1 $BIG --label g1_big > $R/g1_big.log 2>&1 &
wait
