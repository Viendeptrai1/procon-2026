#!/bin/sh
# E068 on Modal: 4 blocks x 2 arms in parallel, then the gate.
cd /Users/tnhatnguyendev2805/Documents/procon-2026 || exit 1
R=experiments/E068_jam_self_router/results
mkdir -p $R
export PYTHONUNBUFFERED=1
V1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard"
C="--champion --param threads=8 --modal --out $R"
run() { tag=$1; shift; python3 scripts/stress_arena.py "$@" $C --label ${tag}_champ > $R/${tag}_champ.log 2>&1 &
        python3 scripts/stress_arena.py "$@" $C --param jam_self=1.5 --label ${tag}_jam > $R/${tag}_jam.log 2>&1 & }
run T $V1 --scenario lean --rep-start 101 --reps 12 --teams 4 --field strong
run B $V1 --scenario jam_short --rep-start 101 --reps 8 --teams 4 --field strong
run W --profile V1_easy --profile V1_vhard --scenario lean --rep-start 201 --reps 8 --teams 4 --field weak
run F --profile V3_med --profile V3_hard --scenario lean --rep-start 101 --reps 4 --field default
wait
python3 experiments/E068_jam_self_router/gate.py | tee $R/GATE.txt
