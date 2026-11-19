#!/usr/bin/env python3
"""Read-only richer progress for an existing run; does not restart or resume a solver."""
import argparse
import json
from pathlib import Path
import sys
import time

from progress_log import format_progress, goal_bounds


def current_eta(folder, label, completed):
    try:
        status = json.loads((folder / 'STATUS.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if status.get('completed_runs') == completed and status.get('current') in (label, None):
        return status.get('eta_seconds')
    return None


def read_complete_lines(stream):
    rows = []
    while True:
        offset = stream.tell()
        line = stream.readline()
        if not line or not line.endswith('\n'):
            stream.seek(offset)  # writer may still be appending this line
            break
        rows.append(json.loads(line))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, default=Path(__file__).resolve().parent / 'repo')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--profile', default='joint_day')
    ap.add_argument('--follow', action='store_true')
    args = ap.parse_args()
    sys.path.insert(0, str(args.repo.resolve()))
    folder = args.out.resolve()
    plan = json.loads((folder / f'{args.profile}_PLAN.json').read_text(encoding='utf-8'))
    from src.lab.instances import load_for_runner
    loaded = load_for_runner(plan['set'])
    if loaded['fingerprint'] != plan['fingerprint']:
        raise ValueError('Dataset differs from the existing run')
    by_name = {row[0]: row for row in loaded['instances']}
    selected = [by_name[name] for name in plan['instances']]
    goals = goal_bounds(plan['solver'], plan['params'], selected, plan['seed'])
    total = len(selected)
    count, seen = 0, set()
    path = folder / f'{args.profile}_checkpoint.jsonl'
    if not path.exists():
        print(f'Waiting for first checkpoint: {path}', flush=True)
        if not args.follow:
            return
        while not path.exists():
            time.sleep(0.5)
    print('goal_bound = theoretical ceiling for this fleet; may be unattainable. '
          'remaining = shortfall of the COMPLETED match, not bowls still to collect. '
          'Read-only viewer; no solver is started.', flush=True)
    with path.open(encoding='utf-8') as stream:
        initial = True
        while True:
            rows = read_complete_lines(stream)
            for row in rows:
                key = row['instance'], row['seed']
                if key in seen or row['instance'] not in goals or row['seed'] != plan['seed']:
                    raise ValueError(f'Duplicate/unexpected checkpoint: {key}')
                seen.add(key)
                count += 1
            # On startup show only the newest completed match. No fabricated
            # historical ETAs; STATUS is meaningful only for its current count.
            show = rows[-1:] if initial else rows
            for offset, row in enumerate(show):
                done = count if initial else count - len(show) + offset + 1
                eta = 0 if done == total else current_eta(folder, args.profile, done)
                print(format_progress(args.profile, done, total, row, goals[row['instance']], eta), flush=True)
            initial = False
            if not args.follow or count >= total:
                break
            if not rows:
                try:
                    status = json.loads((folder / 'STATUS.json').read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    status = {}
                if status.get('state') in ('failed', 'interrupted'):
                    print(f'Run state: {status["state"]}; viewer exits without changing it.', flush=True)
                    break
            time.sleep(0.5)


if __name__ == '__main__':
    main()
