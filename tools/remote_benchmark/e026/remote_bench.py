#!/usr/bin/env python3
"""Portable, CPU-parallel, seed-0 DEV benchmark; no server or GPU calls."""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import importlib.metadata
import itertools
import json
import multiprocessing as mp
import os
import platform
from pathlib import Path
import sys
import time

from progress_log import format_progress, goal_bounds

HERE = Path(__file__).resolve().parent
SET = 'case_batch_v3_seed0'
FINGERPRINT = 'd36d904f404db87c'
BASE = dict(iterations=200, depot=True, rescue=True, guard=True, depot_lam=True, beam=200)
PROFILES = {'mcts_greedy': ('mcts_greedy', {'iterations': 128, 'beam_width': 3, 'beam_depth': 2, 'branching': 3, 'exploration': 0.2, 'refuel_count': 1, 'time_fraction': 0.3, 'time_limit': 3.0}), 'mcts_beam_rollout': ('mcts_beam_rollout', {'iterations': 128, 'beam_width': 3, 'beam_depth': 2, 'branching': 3, 'exploration': 0.2, 'refuel_count': 1, 'time_fraction': 0.3, 'time_limit': 3.0}), 'mcts_beam_polish': ('mcts_beam_polish', {'iterations': 128, 'beam_width': 3, 'beam_depth': 2, 'branching': 3, 'exploration': 0.2, 'refuel_count': 1, 'time_fraction': 0.3, 'time_limit': 3.0})}
def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')

def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    tmp.replace(path)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def init_worker(repo):
    sys.path.insert(0, repo)
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[key] = '1'

def worker(task):
    from src.lab.benchmark import _run_one
    return _run_one(*task)

def cpu_budget():
    caps = [os.cpu_count() or 1]
    if hasattr(os, 'sched_getaffinity'):
        caps.append(len(os.sched_getaffinity(0)))
    try:
        quota, period = Path('/sys/fs/cgroup/cpu.max').read_text().split()
        if quota != 'max':
            caps.append(max(1, int(quota) // int(period)))
    except (OSError, ValueError):
        pass
    return max(1, min(caps))

def read_checkpoint(path):
    records = {}
    if not path.exists():
        return records
    raw = path.read_bytes()
    if raw and not raw.endswith(b'\n'):
        raise ValueError(f'{path}: unfinished last line; preserve a copy and remove only that line before resuming')
    for line in raw.splitlines():
        r = json.loads(line)
        key = (r['instance'], r['seed'])
        if key in records:
            raise ValueError(f'{path}: duplicate checkpoint record {key}')
        records[key] = r
    return records

def same_plan(old, new):
    # Run order and code/environment are frozen; interrupted runs may only resume identically.
    for key in ('set', 'fingerprint', 'source_hashes', 'runner_sha256', 'params', 'solver',
                'seed', 'jobs', 'host', 'instances', 'dependencies'):
        if old[key] != new[key]:
            raise ValueError(f'Resume refused: {key} changed. Use a new --out folder.')

def verify_bundle(repo):
    meta = json.loads((HERE / 'BUNDLE.json').read_text(encoding='utf-8'))
    for rel, wanted in meta['repo_hashes'].items():
        path = repo / rel
        if not path.is_file() or sha(path) != wanted:
            raise ValueError(f'Bundle file missing or modified: {rel}')
    if sha(HERE / 'bounds.json') != meta['bounds_sha256']:
        raise ValueError('Bounds cache modified')
    for name, wanted in meta.get('logging_hashes', {}).items():
        if sha(HERE / name) != wanted:
            raise ValueError(f'Logging helper modified: {name}')
    if sha(HERE / 'PROTOCOL.md') != meta['protocol_sha256']:
        raise ValueError('Protocol modified')
    return meta

def run_profile(label, args, loaded, meta, bounds_cache, status):
    from src.lab.compare import check_complete, check_result
    from src.lab.instances import batch_reference
    solver, params = PROFILES[label]
    out = args.out
    selected = loaded['instances'][:args.limit] if args.limit else loaded['instances']
    names = [n for n, _, _ in selected]
    goals = goal_bounds(solver, params, selected, seed=0)
    plan = dict(created=stamp(), set=SET, fingerprint=FINGERPRINT,
                source_hashes=meta['source_hashes'], runner_sha256=sha(Path(__file__)),
                params=params, solver=solver, seed=0, jobs=args.jobs,
                host=dict(name=platform.node(), system=platform.platform(), python=platform.python_version()),
                instances=names, dependencies={k:importlib.metadata.version(k) for k in ('requests', 'python-dotenv', 'tabulate')},
                origin=meta['origin'], partial=bool(args.limit),
                note='Original configurations, not equal-compute. CPU parallel scores/times depend on caps/admission and host load. Not a promotion run.')
    path = out / (label + '_PLAN.json')
    if path.exists():
        old = json.loads(path.read_text(encoding='utf-8'))
        same_plan(old, plan)
        plan = old
    else:
        save(path, plan)
    records = read_checkpoint(out / (label + '_checkpoint.jsonl'))
    if set(records) - {(n, 0) for n in names}:
        raise ValueError('Checkpoint includes unexpected instance or seed')
    for (name, seed), rec in records.items():
        if rec.get('benchmark_instance_key') != loaded['keys'][name]:
            raise ValueError('Checkpoint benchmark key differs from manifest')
    tasks = []
    for name, board, team in selected:
        if (name, 0) not in records:
            tasks.append((solver, name, board, team, params, 0, bounds_cache[name], False, loaded['traffic'][name]))
    started = time.monotonic()
    n_new = 0
    print(f'START {label}: {len(records)}/{len(names)}, seed=0, jobs={args.jobs}', flush=True)
    prior = args.profiles.index(label) * len(names)
    status.update(current=label, completed_runs=len(records), total_runs=len(names),
                  suite_completed_runs=prior+len(records), suite_total_runs=len(names)*len(args.profiles), updated=stamp())
    save(out / 'STATUS.json', status)
    def accept(rec, stream):
        nonlocal n_new
        rec['benchmark_instance_key'] = loaded['keys'][rec['instance']]
        stream.write(json.dumps(rec, ensure_ascii=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
        records[(rec['instance'], 0)] = rec
        n_new += 1
        elapsed = time.monotonic() - started
        eta = elapsed / n_new * (len(names) - len(records))
        status.update(suite_completed_runs=prior+len(records), completed_runs=len(records), elapsed_seconds=round(elapsed), eta_seconds=round(eta), updated=stamp())
        save(out / 'STATUS.json', status)
        print(format_progress(label, len(records), len(names), rec, goals[rec['instance']], eta), flush=True)
    with (out / (label + '_checkpoint.jsonl')).open('a', encoding='utf-8', newline='\n') as stream:
        if args.jobs == 1:
            for task in tasks:
                accept(worker(task), stream)
        elif tasks:
            with cf.ProcessPoolExecutor(max_workers=args.jobs, mp_context=mp.get_context('spawn'),
                                        initializer=init_worker, initargs=(str(args.repo),)) as pool:
                futures = [pool.submit(worker, task) for task in tasks]
                try:
                    for future in cf.as_completed(futures):
                        accept(future.result(), stream)
                except BaseException:
                    for future in futures:
                        future.cancel()
                    raise
    verify_bundle(args.repo)
    result = dict(created=stamp(), git=meta['origin'], set=SET, set_fingerprint=FINGERPRINT,
                  solver=solver, label=label, params=params, seeds=[0], partial=bool(args.limit),
                  records=[records[(n, 0)] for n in names],
                  batch=dict(name=SET, n_instances=len(names), fingerprint=FINGERPRINT, partial=bool(args.limit)),
                  execution=dict(jobs=args.jobs, host=plan['host'], plan=str(path), source_hashes=meta['source_hashes']))
    check_result(result, allow_partial=bool(args.limit))
    if not args.limit:
        check_complete(result, batch_reference(SET))
    save(out / (label + '.json'), result)
    print(f'COMPLETE {label}', flush=True)

def report(args):
    from src.lab.instances import batch_reference
    from src.lab.compare import check_complete, check_result, collapse_by, compare, format_comparison
    ref = batch_reference(SET)
    results = []
    for label in args.profiles:
        path = args.out / (label + '.json')
        if path.exists():
            r = json.loads(path.read_text(encoding='utf-8'))
            check_result(r, allow_partial=bool(args.limit))
            if not args.limit:
                check_complete(r, ref)
            results.append(r)
    text = ['# DEV seed-0 CPU benchmark' + (' — PARTIAL TECHNICAL SMOKE' if args.limit else ''), '',
            'E026 event MCTS variants; legacy solvers are not rerun. T4/CUDA is not used. Server/parallel times are not the laptop timing gate.',
            'Wall-clock caps and start-admission can affect scores. This is dev screening, not promotion.', '',
            '| Solver | Valid | Daily types / ceiling | Servings / bound | Slowest day (s) | Capped days | Skipped starts |',
            '|---|---:|---:|---:|---:|---:|---:|']
    rows, comparisons = [], []
    for r in results:
        groups = {}
        for x in r['records']:
            groups.setdefault(ref['unit_of'][x['instance']], []).append(x)
        avg = lambda k,d: sum(sum(x[k]/max(x[d],1) for x in rs)/len(rs) for rs in groups.values())/len(groups)
        row = dict(label=r['label'], runs=len(r['records']), valid=sum(x['valid'] for x in r['records']),
                   daily=avg('cumulative','cumulative_ceiling'), servings=avg('servings','servings_bound'),
                   max_day=max(x['runtime_max_day'] for x in r['records']),
                   capped_days=sum(x.get('capped_days',0) for x in r['records']),
                   skipped_starts=sum(x.get('skipped_starts',0) for x in r['records']))
        daily=[d for x in r['records'] for d in x.get('daily_diagnostics',[])]
        row['days_with_initial']=sum(d.get('best_initial_score') is not None for d in daily)
        row['days_improved_initial']=sum(d.get('best_initial_score') is not None and tuple(d['score'])>tuple(d['best_initial_score']) for d in daily)
        row['mcts_iterations']=sum(d['iterations'] for d in daily)
        row['beam_completions']=sum(d['beam_completions'] for d in daily)
        rows.append(row)
        text.append(f'| {row["label"]} | {row["valid"]}/{row["runs"]} | {row["daily"]:.2%} | {row["servings"]:.2%} | '
                    f'{row["max_day"]:.4f} | {row["capped_days"]} | {row["skipped_starts"]} |')
    text += ['', '## Search diagnostics', '', '| Solver | Days with initial greedy | Days improved | MCTS iterations | Beam completions |', '|---|---:|---:|---:|---:|']
    for row in rows:
        text.append(f"| {row['label']} | {row['days_with_initial']} | {row['days_improved_initial']} | {row['mcts_iterations']} | {row['beam_completions']} |")
    for a,b in itertools.combinations(results,2):
        if args.limit:
            # Smoke is explicitly instance-level, partial and not evidence; a case can be incomplete.
            c = compare(a,b,allow_partial=True)
        else:
            c = compare(collapse_by(a,ref['unit_of']),collapse_by(b,ref['unit_of']),groups=ref['layer_of'])
        comparisons.append({k:v for k,v in c.items() if k!='rows'})
        text += ['',format_comparison(c)]
        if not args.limit:
            for mode in ('without_heavy','without_7_stress_cases'):
                excluded={'K004','K005','K019','K024','K033','K034','K053'}
                keep=lambda x: x.get('scenario')!='heavy' if mode=='without_heavy' else ref['unit_of'][x['instance']] not in excluded
                aa,bb=({**r,'records':[x for x in r['records'] if keep(x)]} for r in (a,b))
                names={x['instance'] for x in aa['records']}
                unit={n:u for n,u in ref['unit_of'].items() if n in names}
                cc=compare(collapse_by(aa,unit),collapse_by(bb,unit),groups=ref['layer_of'])
                comparisons.append(dict(sensitivity=mode,**{k:v for k,v in cc.items() if k!='rows'}))
                text += ['',f'Sensitivity: {mode}: {cc["wins"]}W / {cc["losses"]}L / {cc["ties"]}T.']
    save(args.out / 'SUMMARY.json',dict(partial=bool(args.limit),rows=rows,comparisons=comparisons))
    (args.out / 'SUMMARY.md').write_text('\n'.join(text)+'\n',encoding='utf-8',newline='\n')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,default=HERE/'repo')
    ap.add_argument('--out',type=Path,default=HERE/'results_cpu')
    ap.add_argument('--profiles',nargs='+',choices=PROFILES,default=['mcts_greedy','mcts_beam_rollout','mcts_beam_polish'])
    ap.add_argument('--jobs',type=int,default=1)
    ap.add_argument('--limit',type=int,help='Technical smoke only: first N instances, stamped partial')
    ap.add_argument('--verify-only',action='store_true')
    ap.add_argument('--report-only',action='store_true')
    args=ap.parse_args()
    if args.jobs<1 or (args.limit is not None and args.limit<1) or len(set(args.profiles))!=len(args.profiles):
        ap.error('jobs/limit must be positive; profiles must be unique')
    args.repo=args.repo.resolve(); args.out=args.out.resolve()
    if args.repo==args.out or args.repo in args.out.parents:
        ap.error('--out must be outside the packaged repo')
    init_worker(str(args.repo))
    meta=verify_bundle(args.repo)
    from src.lab.instances import load_for_runner
    loaded=load_for_runner(SET)
    if loaded['fingerprint']!=FINGERPRINT or len(loaded['instances'])!=400:
        raise ValueError('Unexpected dataset fingerprint or size')
    if args.verify_only:
        print(f'VERIFIED 400 instances, fingerprint {FINGERPRINT}; effective CPUs={cpu_budget()}; GPU unused')
        return
    args.out.mkdir(parents=True,exist_ok=True)
    if args.report_only:
        report(args); return
    lock=args.out/'RUNNING.lock'
    try:
        fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError(f'{lock} already exists. Verify its PID is stopped before removing a stale lock.') from None
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        json.dump(dict(pid=os.getpid(),host=platform.node(),created=stamp()),f)
    status=dict(state='running',pid=os.getpid(),started=stamp(),jobs=args.jobs,seed=0,profiles=args.profiles)
    suite_started=time.monotonic()
    try:
        cache=json.loads((HERE/'bounds.json').read_text(encoding='utf-8'))
        if cache['fingerprint']!=FINGERPRINT or set(cache['records'])!=set(loaded['keys']):
            raise ValueError('Bounds cache does not cover the dataset')
        for label in args.profiles:
            run_profile(label,args,loaded,meta,cache['records'],status)
            report(args)
        status.update(state='complete',current=None,finished=stamp(),suite_elapsed_seconds=round(time.monotonic()-suite_started))
        save(args.out/'STATUS.json',status)
    except BaseException as exc:
        status.update(state='interrupted' if isinstance(exc,KeyboardInterrupt) else 'failed',error=repr(exc),updated=stamp())
        save(args.out/'STATUS.json',status)
        raise
    finally:
        lock.unlink(missing_ok=True)

if __name__=='__main__':
    main()
