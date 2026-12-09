#!/bin/sh
# E067 on Modal: champion (main) and v5.3-A (worktree) G1 arms in parallel, then the G1 gate.
MAIN=/Users/tnhatnguyendev2805/Documents/procon-2026
WT=/private/tmp/claude-501/s/558888701925/scratchpad/wt-e067
R=$MAIN/experiments/E067_v53A_on_v521/results
mkdir -p $R
export PYTHONUNBUFFERED=1
G1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard --scenario base --scenario steps_swing --rep-start 101 --reps 8 --teams 4 --field strong --champion --param threads=8 --modal --out $R"
(cd $MAIN && python3 scripts/stress_arena.py $G1 --label g1_champ_modal > $R/g1_champ_modal.log 2>&1) &
(cd $WT && python3 scripts/stress_arena.py $G1 --param arch_k=2 --param arch_cap=6 --param arch_slack=3 --label g1_arch_modal > $R/g1_arch_modal.log 2>&1) &
wait
python3 $MAIN/experiments/E067_v53A_on_v521/gate.py G1 | tee $R/G1.txt
