#!/usr/bin/env python3
"""Wait read-only for a frozen baseline to finish, then launch a separate benchmark."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time


def prerequisite_complete(status):
    state=status.get('state')
    if state=='complete':
        if not status.get('total_runs') or status.get('completed_runs')!=status['total_runs']:
            raise RuntimeError('Prerequisite says complete but counts disagree')
        return True
    if state=='running':
        return False
    raise RuntimeError(f'Prerequisite is {state!r}; not starting another solver')


def wait_for_completion(folder,poll=30):
    path=folder/'STATUS.json'
    while True:
        status=json.loads(path.read_text(encoding='utf8'))
        if prerequisite_complete(status):
            print('PREREQUISITE_COMPLETE; starting separate candidate run',flush=True)
            return
        print(f'WAIT baseline {status.get("completed_runs",0)}/{status.get("total_runs","?")}: {path}',flush=True)
        time.sleep(poll)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--wait-for',type=Path,required=True)
    ap.add_argument('--poll-seconds',type=float,default=30)
    ap.add_argument('--compare-baseline',action='store_true',help='Compare finished joint_day vs joint_day_pw32 automatically')
    args,rest=ap.parse_known_args()
    if not 0<args.poll_seconds<=60:ap.error('poll-seconds must be in (0,60]')
    if '--out' not in rest:ap.error('Pass an explicit new --out for the candidate')
    try:new_out=Path(rest[rest.index('--out')+1]).resolve()
    except IndexError:ap.error('--out requires a path')
    old=args.wait_for.resolve()
    if old==new_out or old in new_out.parents:ap.error('Candidate output must be separate from baseline output')
    wait_for_completion(old,args.poll_seconds)
    if args.compare_baseline and not (old/'joint_day.json').is_file():
        raise RuntimeError('Completed prerequisite has no joint_day.json; not launching candidate')
    here=Path(__file__).resolve().parent
    rc=subprocess.run([sys.executable,'-u',str(here/'remote_bench.py'),*rest]).returncode
    if rc==0 and args.compare_baseline:
        rc=subprocess.run([sys.executable,str(here/'compare_saved.py'),'--baseline',str(old/'joint_day.json'),
                           '--candidate',str(new_out/'joint_day_pw32.json'),'--out',str(new_out/'comparison')]).returncode
    raise SystemExit(rc)


if __name__=='__main__':main()
