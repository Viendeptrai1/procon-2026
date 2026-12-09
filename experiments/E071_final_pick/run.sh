#!/bin/sh
# E071 on the M5: A (main, v5.2.1) and C (worktree, v5.3-A full) per block, arms in parallel, then the gate.
MAIN=/Users/tnhatnguyendev2805/Documents/procon-2026
WT=/private/tmp/claude-501/s/558888701925/scratchpad/wt-e067
R=$MAIN/experiments/E071_final_pick/results
export PYTHONUNBUFFERED=1
V1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard"
C="--champion --param threads=4 --jobs 2 --out $R"
CARM="--param adaptive_depth=true --param arch_k=2 --param arch_cap=6 --param arch_slack=3"
blk() { name=$1; shift
  (cd $MAIN && nice -n 10 python3 scripts/stress_arena.py "$@" $C --label ${name}_A > $R/${name}_A.log 2>&1) &
  (cd $WT && nice -n 10 python3 scripts/stress_arena.py "$@" $C $CARM --label ${name}_C > $R/${name}_C.log 2>&1) &
  wait; }
blk R1S $V1 --scenario base --scenario fuel_low --rep-start 301 --reps 4 --teams 4 --field strong
blk R1W $V1 --scenario base --rep-start 311 --reps 4 --teams 4 --field weak
blk R2 $V1 --scenario base --rep-start 321 --reps 2 --teams 8 --field default
blk F --profile V3_med --profile V3_hard --scenario base --rep-start 331 --reps 4 --field default
python3 $MAIN/experiments/E071_final_pick/gate.py | tee $R/GATE.txt
