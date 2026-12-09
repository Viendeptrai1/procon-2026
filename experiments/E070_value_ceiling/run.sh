#!/bin/sh
# E070 on the M5: champion vs full-horizon rollout on `tune`, both arms in parallel at low priority.
cd "$(dirname "$0")/../.." || exit 1
R=experiments/E070_value_ceiling/results
export PYTHONUNBUFFERED=1
CH="--param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param last_day_turbo=true --param time_limit=50 --param threads=3"
nice -n 10 python3 scripts/run_lab.py bench --set tune -s cpp_planner $CH --jobs 3 --label tune_champ_m5 --out $R > $R/tune_champ_m5.log 2>&1 &
nice -n 10 python3 scripts/run_lab.py bench --set tune -s cpp_planner $CH --param full_horizon=true --jobs 3 --label tune_full_m5 --out $R > $R/tune_full_m5.log 2>&1 &
wait
python3 scripts/run_lab.py compare $R/tune__tune_champ_m5.json $R/tune__tune_full_m5.json > $R/COMPARE.txt 2>&1
