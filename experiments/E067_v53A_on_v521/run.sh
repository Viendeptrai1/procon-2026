#!/bin/sh
# E067: waits for E065 and the lean probe, runs the v5.3-A arm of G1 from the E067 worktree; G2/G3 only if G1 passes.
MAIN=/Users/tnhatnguyendev2805/Documents/procon-2026
WT=/private/tmp/claude-501/s/558888701925/scratchpad/wt-e067
R=$MAIN/experiments/E067_v53A_on_v521/results
mkdir -p $R
while pgrep -f "E065_oracle_value/run.sh|lean_probe/run.sh" >/dev/null; do sleep 30; done
cd $WT || exit 1
export PYTHONUNBUFFERED=1 HEX_ENGINE_RIVAL_LIB=$MAIN/src/solvers/cpp_core/libhex_engine_v50.dylib
V1="--profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard"
A="--champion --param threads=10 --param arch_k=2 --param arch_cap=6 --param arch_slack=3 --jobs 3"
python3 scripts/stress_arena.py $V1 --scenario base --scenario steps_swing --rep-start 101 --reps 8 \
  --teams 4 --field strong $A --out $R --label g1_arch > $R/g1_arch.log 2>&1
python3 $MAIN/experiments/E067_v53A_on_v521/gate.py G1 | tee $R/G1.txt
