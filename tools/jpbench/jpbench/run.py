"""Run a Japanese team's solver over a VN instance set and write a benchmark result JSON.

  PYTHONPATH=<repo> python -m jpbench.run --team akashi --set case_batch_v3_seed0 --jobs 8 \
      --akashi-bin ext/akashi/target/release/solver --out results/akashi_v3.json
  PYTHONPATH=<repo> python -m jpbench.run --team sendai --set case_batch_v3_seed0 --jobs 4 --workers 4 \
      --sendai-dir ext/sendai --out results/sendai_v3.json

Records go to <out>.jsonl as they finish (resume by re-running the same command); the final JSON has the
same shape as `run_lab.py bench --out`, so `run_lab.py compare BASE.json CAND.json` works on it."""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import subprocess
import sys
import time
import threading
import traceback
from pathlib import Path

from src.lab.instances import load_for_runner

HERE = Path(__file__).resolve().parent


def load_file(path: str):
    """One instance JSON (question payload, with or without a traffic block), no batch verification."""
    from src.core.models import ExtTraffic
    from src.lab.instances import _board_team
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    data = payload.get("data", payload)
    board, team = _board_team(data)
    traffic = ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None
    return board, team, traffic


def _task(args_d: dict, name: str, key):
    """Runs in a worker process: reload the one instance (boards are cheap to load) and play it."""
    os.environ.setdefault("RAYON_NUM_THREADS", str(args_d["workers"]))
    os.environ.setdefault("OMP_NUM_THREADS", str(args_d["workers"]))
    meta = {}
    if args_d.get("files"):
        board, team, traffic = load_file(args_d["files"][name])
    else:
        loaded = load_for_runner(args_d["set"], only=name)
        (_n, board, team), = [i for i in loaded["instances"] if i[0] == name]
        traffic = loaded["traffic"].get(name)
        meta = loaded.get("meta", {}).get(name, {})
    work = Path(args_d["workroot"]) / name
    try:
        if args_d["team"] == "repo":
            from .repo import run_one
            rec = run_one(name, board, team, traffic, solver=args_d["solver"], params=args_d["params"],
                          seed=args_d["repo_seed"], workdir=work, key=key, detail_dir=args_d.get("detail_dir"),
                          meta=meta, keep_trace=args_d.get("trace", False), label=args_d.get("label"))
        elif args_d["team"] == "akashi":
            from .akashi import run_one
            rec = run_one(name, board, team, traffic, binary=args_d["akashi_bin"], workdir=work,
                          seed=args_d["seed"], time_scale=args_d["time_scale"], key=key,
                          solver_args=args_d["solver_args"])
        else:
            from .sendai import run_one
            rec = run_one(name, board, team, traffic, sendai_dir=args_d["sendai_dir"], workdir=work,
                          workers=args_d["workers"], time_scale=args_d["time_scale"], key=key,
                          keep_copy=args_d["keep"])
    except Exception:
        return {"instance": name, "fatal": traceback.format_exc()}
    return rec


def _git(path: Path) -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=path, capture_output=True,
                              text=True).stdout.strip() or "-"
    except OSError:
        return "-"


def _dirty(path: Path) -> bool:
    try:
        out = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=path, capture_output=True, text=True)
        return bool(out.stdout.strip())
    except OSError:
        return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--team", choices=["akashi", "sendai", "repo"], required=True,
                    help="akashi / sendai = the teams' original code; repo = a solver of src/solvers (--solver)")
    ap.add_argument("--solver", default=None, help="with --team repo: solver key, e.g. akashi, sendai, planner")
    ap.add_argument("--param", action="append", default=[], metavar="KEY=VALUE",
                    help="with --team repo: solver constructor argument (JSON value), repeatable")
    ap.add_argument("--repo-seed", type=int, default=None, help="with --team repo: seed passed to the solver")
    ap.add_argument("--set", default="case_batch_v3_seed0")
    ap.add_argument("--expect-fingerprint", default=None, help="abort if the loaded set has another fingerprint")
    ap.add_argument("--files", nargs="+", default=None,
                    help="run these instance JSON files instead of --set (smoke tests; no batch verification)")
    ap.add_argument("--only", default=None, help="one instance / case id (load_for_runner semantics)")
    ap.add_argument("--names", default=None,
                    help="only these instances: comma-separated names, or @file with one name per line")
    ap.add_argument("--limit", type=int, default=None, help="first N instances (sorted by name)")
    ap.add_argument("--shard", default=None, help="i/k: run every k-th instance starting at i (0-based)")
    ap.add_argument("--jobs", type=int, default=None, help="matches in parallel (default: cores // workers)")
    ap.add_argument("--workers", type=int, default=4,
                    help="threads per match: Sendai maxWorkers; for Akashi sets RAYON_NUM_THREADS/OMP_NUM_THREADS")
    ap.add_argument("--time-scale", type=float, default=1.0,
                    help="multiply every time limit (1.0 = the board's own VN limits; <1 only for smoke tests)")
    ap.add_argument("--seed", type=int, default=117, help="Akashi solver seed")
    ap.add_argument("--solver-arg", action="append", default=[], help="extra argv for the Akashi binary")
    bin_txt = HERE.parent / "ext/akashi_bin.txt"
    ap.add_argument("--akashi-bin", default=(bin_txt.read_text().strip() if bin_txt.exists()
                                             else str(HERE.parent / "ext/akashi/target/release/solver")))
    ap.add_argument("--sendai-dir", default=str(HERE.parent / "ext/sendai"))
    ap.add_argument("--workroot", default=None, help="per-instance logs (default: <out>.work/)")
    ap.add_argument("--keep", action="store_true", help="keep the per-match Sendai tree (debug)")
    ap.add_argument("--log-every", type=float, default=30.0, help="seconds between progress lines")
    ap.add_argument("--detail-dir", default=None,
                    help="with --team repo: write one gzip JSON per match with every day / agent (jpbench/detail.py)")
    ap.add_argument("--trace", action="store_true", help="with --detail-dir: also keep every agent position per step")
    ap.add_argument("--label", default=None, help="label stored in the result (default: solver key)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    if a.team == "repo" and not a.solver:
        print("--team repo needs --solver", file=sys.stderr)
        return 2
    params = {}
    for kv in a.param:
        k, v = kv.split("=", 1)
        try:
            params[k] = json.loads(v)
        except ValueError:
            params[k] = v
    if a.team == "repo" and "--workers" not in (argv or sys.argv):
        a.workers = 1
    if a.jobs is None:
        a.jobs = max(1, (os.cpu_count() or 2) // max(1, a.workers))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    ckpt = out.with_suffix(out.suffix + "l") if out.suffix == ".json" else Path(str(out) + ".jsonl")
    workroot = Path(a.workroot or str(out) + ".work").resolve()   # absolute: client.py runs with another cwd

    files = None
    if a.files:
        files = {Path(f).stem: str(Path(f).resolve()) for f in a.files}
        loaded = {"instances": [(n, None, None) for n in files], "fingerprint": "files", "keys": {}}
        a.set = "files"
    else:
        loaded = load_for_runner(a.set, only=a.only)
    fp = loaded["fingerprint"]
    if a.expect_fingerprint and fp != a.expect_fingerprint:
        print(f"set fingerprint {fp} != expected {a.expect_fingerprint}", file=sys.stderr)
        return 2
    names = sorted(i[0] for i in loaded["instances"])
    if a.names:
        raw = Path(a.names[1:]).read_text(encoding="utf-8") if a.names.startswith("@") else a.names.replace(",", "\n")
        wanted = [x.strip() for x in raw.splitlines() if x.strip() and not x.strip().startswith("#")]
        unknown = [x for x in wanted if x not in names]
        if unknown:
            print(f"unknown instances: {unknown}", file=sys.stderr)
            return 2
        names = [n for n in names if n in set(wanted)]
    if a.shard:
        i, k = map(int, a.shard.split("/"))
        names = names[i::k]
    if a.limit:
        names = names[:a.limit]

    done: dict[str, dict] = {}
    if ckpt.exists():
        for line in ckpt.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if "fatal" not in r:
                    done[r["instance"]] = r
    todo = [n for n in names if n not in done]
    print(f"[jpbench] team={a.team} set={a.set} ({fp}) instances={len(names)} done={len(names) - len(todo)} "
          f"todo={len(todo)} jobs={a.jobs} time_scale={a.time_scale}", flush=True)

    args_d = {"team": a.team, "set": a.set, "akashi_bin": a.akashi_bin, "sendai_dir": a.sendai_dir,
              "workers": a.workers, "time_scale": a.time_scale, "seed": a.seed, "solver_args": a.solver_arg,
              "workroot": str(workroot), "keep": a.keep, "files": files,
              "solver": a.solver, "params": params, "repo_seed": a.repo_seed,
              "detail_dir": str(Path(a.detail_dir).resolve()) if a.detail_dir else None, "trace": a.trace,
              "label": a.label}
    t0 = time.time()
    stop = threading.Event()
    finished: set[str] = set()

    def heartbeat():
        """Every --log-every seconds: overall progress plus the day each running match is on."""
        while not stop.wait(a.log_every):
            running = []
            for pf in workroot.glob("*/progress.json"):
                try:
                    pr = json.loads(pf.read_text())
                except (OSError, ValueError):
                    continue
                if pr.get("instance") in finished or pr.get("phase") == "done" or pr["instance"] not in todo_set:
                    continue
                running.append(pr)
            k = len(finished)
            el = time.time() - t0
            eta = f"{el / k * (len(todo) - k) / 60:.0f}min" if k else "?"
            days = sorted(f"{p['instance'].replace('CASE_', '')}:{'kind' if p['phase'] == 'select' else str(p['day']) + '/' + str(p['days'])}"
                          for p in running)
            print(f"[{time.strftime('%H:%M:%S')}] {a.team} done {k}/{len(todo)} "
                  f"({100 * k / max(1, len(todo)):.0f}%) running {len(running)} elapsed {el / 60:.0f}min "
                  f"eta {eta} | " + " ".join(days[:12]) + (" ..." if len(days) > 12 else ""), flush=True)

    ref = {}
    ref_path = HERE.parent / "refs" / "e019_v3_seed0.json"
    if ref_path.exists():
        ref = {r["instance"]: r for r in json.loads(ref_path.read_text())["records"]}
    tally = {"W": 0, "L": 0, "T": 0}
    todo_set = set(todo)
    fatals, aborted = 0, False
    threading.Thread(target=heartbeat, daemon=True).start()
    with cf.ProcessPoolExecutor(max_workers=a.jobs) as pool, open(ckpt, "a", encoding="utf-8") as fh:
        futs = {pool.submit(_task, args_d, n, loaded["keys"].get(n)): n for n in todo}
        for k, f in enumerate(cf.as_completed(futs), 1):
            r = f.result()
            finished.add(r["instance"])
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            if "fatal" in r:
                fatals += 1
                print(f"[{time.strftime('%H:%M:%S')}] FATAL [{k}/{len(todo)}] {r['instance']}\n{r['fatal']}", flush=True)
                if fatals >= 3 and len(finished) == fatals:
                    print("[jpbench] 3 trận đầu đều lỗi -> dừng. Sửa lỗi ở trên rồi chạy lại cùng lệnh.", flush=True)
                    for ff in futs:
                        ff.cancel()
                    aborted = True
                    break
                continue
            done[r["instance"]] = r
            eta = (time.time() - t0) / k * (len(todo) - k)
            vs = ""
            e = ref.get(r["instance"])
            if e:
                a_, b_ = (r["distinct"], r["cumulative"], r["servings"]), (e["distinct"], e["cumulative"], e["servings"])
                res = "W" if a_ > b_ else "L" if a_ < b_ else "T"
                tally[res] += 1
                vs = (f" | E019 {e['distinct']}/{e['cumulative']}/{e['servings']} -> {res} "
                      f"(tổng W{tally['W']} L{tally['L']} T{tally['T']})")
            print(f"[{time.strftime('%H:%M:%S')}] DONE [{k}/{len(todo)}] {r['instance']} {r['distinct']}/{r['brands_total']} "
                  f"{r['cumulative']}/{r['cumulative_ceiling']} serv={r['servings']} valid={r.get('valid')} "
                  f"kinds={r.get('kinds')} rep={r.get('repaired_days')} wait={r.get('invalid_days')} "
                  f"late={r.get('late_days')} eta={eta / 60:.0f}min{vs}", flush=True)

    stop.set()
    if aborted:
        return 3
    recs = [done[n] for n in names if n in done]
    label = a.label or {"akashi": "jp_akashi", "sendai": "jp_sendai"}.get(a.team) or f"{a.solver}"
    result = {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "git": {"sha": "jpbench-" + _git(HERE.parent), "dirty": _dirty(HERE.parent)},
        "host": {"hostname": __import__("socket").gethostname(), "cpu_count": os.cpu_count(), "jobs": a.jobs,
                 "python": sys.version.split()[0],
                 "sendai_commit": _git(Path(a.sendai_dir)) if a.team == "sendai" else None,
                 "akashi_commit": _git(Path(a.akashi_bin).parent) if a.team == "akashi" else None},
        "set": a.set + (f"/{a.only}" if a.only else "") + ("/names" if a.names else ""),
        "names_arg": a.names,
        "set_fingerprint": fp if (len(recs) == len(loaded["instances"])) else fp + "-partial",
        "solver": label,
        "label": label,
        "params": ({"team": "repo", "solver": a.solver, **params, "seed": a.repo_seed} if a.team == "repo" else
                   {"team": a.team, "time_scale": a.time_scale, "seed": a.seed, "workers": a.workers,
                    "solver_args": a.solver_arg}),
        "seeds": [None],
        "records": recs,
        **({"partial": True} if len(recs) < len(loaded["instances"]) else {}),
    }
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    n = len(recs) or 1
    print(f"[jpbench] wrote {out}: runs={len(recs)} "
          f"distinct/brands={sum(r['distinct'] / r['brands_total'] for r in recs) / n:.3f} "
          f"cumulative/ceiling={sum(r['cumulative'] / r['cumulative_ceiling'] for r in recs) / n:.3f} "
          f"servings/bound={sum(r['servings'] / max(1, r['servings_bound']) for r in recs) / n:.3f} "
          f"repaired_days={sum(r.get('repaired_days', 0) for r in recs)} "
          f"wait_days={sum(r.get('invalid_days', 0) + r.get('late_days', 0) for r in recs)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
