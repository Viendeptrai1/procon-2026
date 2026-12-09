#!/bin/sh
# E062 P3 (escalation, PROTOCOL.md): waits for P2, then runs.
cd "$(dirname "$0")/../.." || exit 1
R=experiments/E062_stress_maps/results
while pgrep -f "stress_arena.py.*label p2_v521" >/dev/null; do sleep 30; done
PYTHONUNBUFFERED=1 python3 scripts/stress_arena.py --profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard \
  --scenario escalate --reps 3 --teams 4 --field strong --champion --param threads=8 --jobs 3 \
  --label p3_v521 --out $R > $R/p3_v521.log 2>&1
