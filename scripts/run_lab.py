#!/usr/bin/env python3
"""Main CLI for Procon 2026 HEXUDON Solution Lab.

Commands:
  test-conn               Verify connection, credentials, and server ping.
  fetch                   Download all questions from active match to local disk.
  list-maps               List all downloaded questions with dimensions and player counts.
  bench                   Run offline benchmark comparing solvers on cached questions.
  submit --question Q01   Execute a solver and submit actions live to the practice server.
"""

from __future__ import annotations
import sys
import argparse
from pathlib import Path

# Add repo root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.infra.client import ProconClient
from src.infra.storage import QuestionStorage
from src.solvers.baseline_wait import WaitSolver
from src.solvers.greedy_bfs import GreedyBfsSolver
from src.lab.runner import LabRunner
from src.lab.benchmark import BenchmarkHarness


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


def cmd_bench(args):
    storage = QuestionStorage()
    maps = storage.list_saved_questions()
    if not maps:
        print("No maps found in local storage. Running fetch first...")
        cmd_fetch(args)
        maps = storage.list_saved_questions()

    solvers = [WaitSolver(), GreedyBfsSolver()]
    if args.solver:
        if args.solver.lower() == "wait":
            solvers = [WaitSolver()]
        elif args.solver.lower() == "greedy":
            solvers = [GreedyBfsSolver()]

    # Filter target questions if specified
    target_names = [args.question] if args.question else [m["name"] for m in maps]
    loaded_questions = []

    for name in target_names:
        try:
            board, team_config = storage.load_question(name)
            loaded_questions.append((name, board, team_config))
        except Exception as e:
            print(f"Warning: could not load question '{name}': {e}")

    print(f"\nRunning Benchmark on {len(loaded_questions)} questions with {len(solvers)} solver(s)...\n")
    harness = BenchmarkHarness(solvers)
    records = harness.run_suite(loaded_questions, verbose=args.verbose)
    print(harness.format_table(records, fmt="github"))


def cmd_submit(args):
    if not args.question:
        print("Error: --question is required (e.g. --question Q01 or question UUID)")
        sys.exit(1)

    client = ProconClient()
    solver = GreedyBfsSolver()
    if args.solver and args.solver.lower() == "wait":
        solver = WaitSolver()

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
    bench_parser.add_argument("-q", "--question", help="Specific question name or ID (e.g. Q01)")
    bench_parser.add_argument("-s", "--solver", help="Solver to benchmark (wait, greedy)")
    bench_parser.add_argument("-v", "--verbose", action="store_true", help="Print per-day simulation details")

    submit_parser = subparsers.add_parser("submit", help="Run solver live on practice server")
    submit_parser.add_argument("-q", "--question", required=True, help="Question name or ID (e.g. Q01)")
    submit_parser.add_argument("-s", "--solver", help="Solver to run (wait, greedy)")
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
    elif args.command == "submit":
        cmd_submit(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
