#!/usr/bin/env python3
"""Main CLI for Procon 2026 HEXUDON Solution Lab.

Commands:
  test-conn               Verify connection, credentials, and server ping.
  fetch                   Download all questions from active match to local disk.
  list-maps               List all downloaded questions with dimensions and player counts.
  bench                   Run offline benchmark of solvers on an instance set (practice, dev, holdout).
  compare BASE CAND       Paired lexicographic comparison of two saved bench results.
  submit --question Q01   Execute a solver and submit actions live to the practice server.
"""

from __future__ import annotations
import sys
import json
import argparse
from pathlib import Path

# Add repo root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.infra.client import ProconClient
from src.infra.storage import QuestionStorage
from src.solvers import SOLVERS, make_solver
from src.lab.runner import LabRunner
from src.lab.benchmark import run_benchmark, format_table, summary_line
from src.lab.compare import compare, format_comparison
from src.lab.instances import load_set, load_meta, SETS


def cmd_test_conn(args):
    print("Testing connection to Procon Server...")
    client = ProconClient()
    info = client.signin()
    print("Successfully connected!")
    print(f"Team ID:    {info.get('id')}")
    print(f"Team Role:  {info.get('group_role')}")
    print(f"Token:      {info.get('token')[:25]}... (valid)")

    matches = client.get_matches()
    print(f"\nActive Matches ({len(matches)}):")
    for m in matches:
        print(f" - #{m['id']} {m['name']} | Practice: {m.get('is_practice')} | Active: {m.get('is_active')}")


def cmd_fetch(args):
    from scripts.fetch_questions import main as fetch_main
    fetch_main()


def cmd_list_maps(args):
    storage = QuestionStorage()
    maps = storage.list_saved_questions()
    if not maps:
        print("No maps saved yet. Run `python scripts/run_lab.py fetch` first.")
        return

    print(f"=== Cached Question Maps ({len(maps)}) ===")
    from tabulate import tabulate
    rows = [
        [m["name"], m["id"], f"{m['width']}x{m['height']}", m["players"], Path(m["file_path"]).name]
        for m in maps
    ]
    print(tabulate(rows, headers=["Name", "Question ID", "Dimensions", "Players", "File"], tablefmt="github"))


def _parse_params(items):
    params = {}
    for item in items or []:
        k, _, v = item.partition("=")
        try:
            params[k] = json.loads(v)
        except json.JSONDecodeError:
            params[k] = v
    return params


def cmd_bench(args):
    if args.set == "practice" and not QuestionStorage().list_saved_questions():
        print("No maps found in local storage. Running fetch first...")
        cmd_fetch(args)
    if args.set == "holdout" and not args.reason:
        print("Error: --set holdout needs --reason (every look at holdout is logged in experiments/HOLDOUT_LOG.md)")
        sys.exit(1)

    instances, fingerprint, skipped = load_set(args.set, args.question)
    if skipped:
        print(f"Skipped duplicate instances: {', '.join(skipped)}")
    solvers = args.solver or list(SOLVERS)
    seeds = [int(x) for x in args.seeds.split(",")] if args.seeds else [None]
    params = _parse_params(args.param)
    print(f"\nRunning benchmark on {len(instances)} instance(s) of set '{args.set}' with {len(solvers)} solver(s)...\n")

    for name in solvers:
        result = run_benchmark(name, instances, args.set, fingerprint, params=params, seeds=seeds,
                               verbose=args.verbose, jobs=args.jobs, label=args.label)
        result["label"] = args.label or result["solver"]
        print(format_table(result))
        print(summary_line(result) + "\n")
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            path = out / f"{args.set}__{result['label']}.json"
            path.write_text(json.dumps(result, indent=1), encoding="utf-8")
            print(f"Saved {path}")
        if args.set == "holdout":
            log = Path(__file__).resolve().parent.parent / "experiments" / "HOLDOUT_LOG.md"
            with log.open("a", encoding="utf-8") as f:
                f.write(f"| {result['created']} | {result['git']['sha']}{'+dirty' if result['git']['dirty'] else ''} "
                        f"| {result['label']} | {json.dumps(params)} | {args.reason} |\n")


def cmd_compare(args):
    base = json.loads(Path(args.base).read_text(encoding="utf-8"))
    cand = json.loads(Path(args.cand).read_text(encoding="utf-8"))
    groups = None
    if args.by:
        meta = load_meta(base["set"]) if base["set"] in SETS else {}
        groups = {}
        for name, m in meta.items():
            pins = m.get("pins", {})
            label = ",".join(f"{k}={pins[k]}" for k in args.by if k in pins)
            groups[name] = f"{m.get('profile', '-')} {label}".strip()
    print(format_comparison(compare(base, cand, prefix=tuple(args.prefix or ()), groups=groups)))


def cmd_submit(args):
    if not args.question:
        print("Error: --question is required (e.g. --question Q01 or question UUID)")
        sys.exit(1)

    client = ProconClient()
    solver = make_solver(args.solver or "greedy", **_parse_params(args.param))

    storage = QuestionStorage()
    target_id = args.question

    # Try resolving question name to ID if needed
    for m in storage.list_saved_questions():
        if m["name"].lower() == args.question.lower():
            target_id = m["id"]
            break

    print(f"=== LIVE PRACTICE RUN: {solver.name} on {target_id} ===")
    res = LabRunner.run_online(
        solver=solver,
        client=client,
        question_id=target_id,
        reset_practice=not args.no_reset,
        verbose=True,
    )
    print("\n=== RUN COMPLETED ===")
    print(f"Total Response Time: {res['total_response_time']:.3f}s")
    print(f"Official Score Data: {res['score_data']}")


def main():
    parser = argparse.ArgumentParser(description="Procon 2026 HEXUDON Solution Lab CLI")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    subparsers.add_parser("test-conn", help="Test server connection and authentication")
    subparsers.add_parser("fetch", help="Fetch and cache questions from server")
    subparsers.add_parser("list-maps", help="List cached questions and map dimensions")

    bench_parser = subparsers.add_parser("bench", help="Run offline benchmarks")
    bench_parser.add_argument("--set", default="practice", choices=sorted(SETS), help="Instance set (default practice)")
    bench_parser.add_argument("-q", "--question", help="Only this instance name or ID (e.g. Q01, DEV_O03)")
    bench_parser.add_argument("-s", "--solver", action="append", choices=sorted(SOLVERS),
                              help="Solver key; repeat for several (default: all registered)")
    bench_parser.add_argument("--seeds", help="Comma-separated seeds, e.g. 0,1,2 (passed to solvers that take `seed`)")
    bench_parser.add_argument("--param", action="append", metavar="KEY=VALUE", help="Solver constructor parameter (JSON value)")
    bench_parser.add_argument("--out", help="Directory for <set>__<label>.json result files")
    bench_parser.add_argument("--label", help="Name for this configuration in files and reports (default: solver key); "
                                              "use it when the same solver runs with different --param")
    bench_parser.add_argument("--reason", help="Required for --set holdout; recorded in experiments/HOLDOUT_LOG.md")
    bench_parser.add_argument("--jobs", type=int, default=1, help="Parallel processes (per-day times are then measured under load)")
    bench_parser.add_argument("-v", "--verbose", action="store_true", help="Print per-day simulation details")

    compare_parser = subparsers.add_parser("compare", help="Compare two saved bench results (baseline first)")
    compare_parser.add_argument("base", help="Baseline result JSON")
    compare_parser.add_argument("cand", help="Candidate result JSON")
    compare_parser.add_argument("--prefix", action="append",
                                help="Only instances whose name starts with this; repeatable (e.g. DEV_A, DEV_B, DEV_S)")
    compare_parser.add_argument("--by", action="append", choices=["fuel_bin", "agents", "brands"],
                                help="Also report W/L per stratum of the generated sets; repeatable")

    submit_parser = subparsers.add_parser("submit", help="Run solver live on practice server")
    submit_parser.add_argument("-q", "--question", required=True, help="Question name or ID (e.g. Q01)")
    submit_parser.add_argument("-s", "--solver", choices=sorted(SOLVERS), help="Solver key (default greedy)")
    submit_parser.add_argument("--param", action="append", metavar="KEY=VALUE", help="Solver constructor parameter (JSON value)")
    submit_parser.add_argument("--no-reset", action="store_true", help="Do not reset practice session before run")

    args = parser.parse_args()

    if args.command == "test-conn":
        cmd_test_conn(args)
    elif args.command == "fetch":
        cmd_fetch(args)
    elif args.command == "list-maps":
        cmd_list_maps(args)
    elif args.command == "bench":
        cmd_bench(args)
    elif args.command == "compare":
        cmd_compare(args)
    elif args.command == "submit":
        cmd_submit(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
