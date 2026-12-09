#!/usr/bin/env python3
"""Main CLI for Procon 2026 HEXUDON Solution Lab.

Commands:
  test-conn               Verify connection, credentials, and server ping.
  fetch                   Download all questions from active match to local disk.
  list-maps               List all downloaded questions with dimensions and player counts.
  bench                   Run offline benchmark of solvers on an instance set (practice, dev, holdout).
  compare BASE CAND       Paired lexicographic comparison of two saved bench results.
  submit --question Q01   Execute a solver and submit actions live to the practice server.
  play -q Q06 --set mock  Play a real, clock-driven match (or rehearse one offline with --fake).
  games --match 14        List a match's games and their live status (read-only).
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
from src.lab.compare import collapse_by, IncompleteResult, PairMismatch, check_complete, check_result, check_same_pair, generalization_gap, format_gap
from src.lab import holdout as hold
from src.lab.benchmark import git_fingerprint
from src.lab.instances import batch_reference, load_set, load_meta, load_traffic, load_batch_meta, load_for_runner, BatchError, BATCHES, SETS
from src.lab.live import LiveMatch
from src.lab.fake_server import FakeServer
from src.core.models import BoardConfig, TeamConfig

CHAMPION = ("cpp_planner", {"val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "last_day_turbo": True})  # E057+E050+E046b (C++17 v5.2.1: blind-verified v5.1 Multi-Team core + blind-verified E050 SOLO Value Head + monotonic E057 Final-Day Turbo + live safety fixes)
CHAMPION_LABEL = "cpp_planner v5.2.1"  # shown by the contest dashboard; update together with CHAMPION
SAFE = ("greedy", {"refuel_policy": "need", "path_metric": "steps_fuel"})

# Main solvers the contest dashboard offers (key -> (label, solver, params)). "champion" always follows CHAMPION;
# the others pin other versions for machine tests. "v50" runs the frozen v5.0 engine (FROZEN_RIVAL_COMMIT in
# scripts/final_arena.py) through the current wrapper; "v51" is the v5.1 core on the current engine (value head,
# final-day turbo and adaptive depth off); "v53a" is the v5.3-A engine (E067 branch, archive on v5.2.1) with the
# configuration of its author (rejected as champion in E067 and E071, kept for comparison).
SOLVER_CHOICES = {
    "champion": (f"Champion (bản cuối) · {CHAMPION_LABEL}", CHAMPION[0], CHAMPION[1]),
    "v521": ("v5.2.1", "cpp_planner", {"val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "last_day_turbo": True}),
    "v51": ("v5.1", "cpp_planner", {}),
    "v53a": ("v5.3-A (archive + adaptive depth)", "cpp_planner",
             {"engine": "v53a", "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "last_day_turbo": True,
              "adaptive_depth": True, "arch_k": 2, "arch_cap": 6, "arch_slack": 3}),
    "v50": ("v5.0 (engine đóng băng)", "cpp_planner", {"engine": "v50"}),
}
# Engines pinned to a commit (built once next to the champion library, gitignored): dashboard choices above.
FROZEN_ENGINES = {"v53a": "da7a80ef6d482a37dfe51eae3ad87d9f0be2fea1"}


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
    if args.set in ("holdout", "final", "lowho", "ood_sealed") and not args.reason:
        print(f"Error: --set {args.set} needs --reason (every look at holdout/final/ood_sealed is logged in experiments/HOLDOUT_LOG.md)")
        sys.exit(1)

    if hold.is_protected_batch(args.set):
        # R-054: a protected holdout opens only after holdout-lock, on a clean commit, whole, once per (round, candidate)
        cands = [{"solver": n, "label": args.label or n, "params": _parse_params(args.param),
                  "seeds": [int(x) for x in args.seeds.split(",")] if args.seeds else [None]} for n in (args.solver or list(SOLVERS))]
        try:
            hold.authorize_open(args.set, args.round, args.reason, git_fingerprint(), cands, partial=bool(args.question))
        except hold.HoldoutError as e:
            print(f"Error: {e}")
            sys.exit(1)
    try:
        loaded = load_for_runner(args.set, args.question)
    except BatchError as e:
        print(f"Error: {e}")
        sys.exit(1)
    instances, fingerprint, skipped = loaded["instances"], loaded["fingerprint"], loaded["skipped"]
    if skipped:
        print(f"Skipped duplicate instances: {', '.join(skipped)}")
    solvers = args.solver or list(SOLVERS)
    seeds = [int(x) for x in args.seeds.split(",")] if args.seeds else [None]
    params = _parse_params(args.param)
    print(f"\nRunning benchmark on {len(instances)} instance(s) of set '{args.set}' with {len(solvers)} solver(s)...\n")

    for name in solvers:
        result = run_benchmark(name, instances, args.set, fingerprint, params=params, seeds=seeds,
                               verbose=args.verbose, jobs=args.jobs, label=args.label, remote=args.modal,
                               traffic=loaded["traffic"], keys=loaded["keys"])
        result["partial"] = bool(args.question)               # a filtered run is never evidence (compare/gap refuse it)
        if loaded["keys"]:
            result["batch"] = {"name": args.set, "n_instances": len(instances), "fingerprint": fingerprint, "partial": bool(args.question)}
        result["label"] = args.label or result["solver"]
        print(format_table(result))
        print(summary_line(result) + "\n")
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            path = out / f"{args.set}__{result['label']}.json"
            path.write_text(json.dumps(result, indent=1), encoding="utf-8")
            print(f"Saved {path}")
        if args.set in ("holdout", "final", "lowho", "ood_sealed"):
            log = Path(__file__).resolve().parent.parent / "experiments" / "HOLDOUT_LOG.md"
            prefix = (
                "[FINAL] " if args.set == "final"
                else "[LOWHO] " if args.set == "lowho"
                else "[OOD_SEALED] " if args.set == "ood_sealed"
                else ""
            )
            with log.open("a", encoding="utf-8") as f:
                f.write(f"| {result['created']} | {result['git']['sha']}{'+dirty' if result['git']['dirty'] else ''} "
                        f"| {result['label']} | {json.dumps(params)} | {prefix}{args.reason} |\n")


def cmd_holdout_lock(args):
    """Lock the candidate(s) before a protected holdout is opened (src/lab/holdout.py)."""
    default = [int(x) for x in args.seeds.split(",")] if args.seeds else [None]
    per = {k: [int(x) for x in v.split(",")] for k, _, v in (item.partition("=") for item in args.seeds_for or [])}
    cands = [{"solver": n, "label": args.label or n, "params": _parse_params(args.param), "seeds": per.get(n, default)} for n in args.solver]
    try:
        rows = hold.lock(args.set, args.round, args.reason, git_fingerprint(), cands)
    except hold.HoldoutError as e:
        print(f"Error: {e}")
        sys.exit(1)
    for r in rows:
        print(f"locked {r['label']} for {args.set}, round {args.round}, commit {r['sha']}, candidate {r['cand']}")


def _load_pair(args_base, args_cand, partial_ok):
    """Both results, checked against the manifest of their batch (H3): every instance of the set, its fingerprint, no `-q` stamp."""
    base = json.loads(Path(args_base).read_text(encoding="utf-8"))
    cand = json.loads(Path(args_cand).read_text(encoding="utf-8"))
    ref = None
    if base["set"] in BATCHES:
        ref = batch_reference(base["set"])
        if not partial_ok:
            for label, r in (("base", base), ("cand", cand)):
                check_result(r, label)
                check_complete(r, ref, label)
    return base, cand, ref


def cmd_compare(args):
    if args.unit == "case" and args.by and set(args.by) != {"layer"}:
        # after the traffic levels of a map are merged, only the layer is still a property of the unit (R-057)
        print("--unit case only supports --by layer: scenario and the other factors do not exist per case")
        sys.exit(1)
    try:
        base, cand, ref = _load_pair(args.base, args.cand, args.partial_ok)
        groups = None
        if args.by and args.unit == "instance":
            meta = load_batch_meta(base["set"]) if base["set"] in BATCHES else (load_meta(base["set"]) if base["set"] in SETS else {})
            groups = {}
            for name, m in meta.items():
                pins = m.get("pins", {})
                # A factor is a generator pin (fuel_bin, agents, brands) or a metadata field (scenario, layer).
                label = ",".join(f"{k}={pins[k] if k in pins else m[k]}" for k in args.by if k in pins or k in m)
                groups[name] = f"{m.get('profile', '-')} {label}".strip()
        if args.unit == "case":
            # one paired unit per case: the traffic levels of a map are not independent samples (they share the geometry)
            if ref is None:
                print("--unit case needs a manifest batch (--set case_batch_...)")
                sys.exit(1)
            unit = ref["unit_of"]
            base = collapse_by(base, unit, require_all=not args.partial_ok, allow_partial=args.partial_ok)
            cand = collapse_by(cand, unit, require_all=not args.partial_ok, allow_partial=args.partial_ok)
            groups = {c: ref["layer_of"][c] for c in ref["layer_of"]} if args.by else None
        seeds = [int(x) for x in args.cand_seeds.split(",")] if args.cand_seeds else None
        out = format_comparison(compare(base, cand, prefix=tuple(args.prefix or ()), groups=groups, require_seeds=seeds,
                                        allow_partial=args.partial_ok))
        print(("**PARTIAL: not evidence (filtered or incomplete result)**\n\n" if args.partial_ok else "") + out)
    except (IncompleteResult, PairMismatch) as e:
        print(f"Error: {e}")
        sys.exit(1)


def cmd_gap(args):
    """Generalization gap: the same champion/candidate pair on dev, practice (+mock), holdout and fresh. No partial result, no
    incomplete batch, and champion and candidate must be the same configuration in every tier (H3, H4)."""
    try:
        raw = {}
        for name, b, c in args.tier:
            base, cand, ref = _load_pair(b, c, partial_ok=False)
            for label, r in (("base", base), ("cand", cand)):
                check_result(r, f"{name} {label}")          # also covers plain sets: the runner stamps `partial`
            raw[name] = (base, cand, ref)
        check_same_pair({n: (b, c) for n, (b, c, _) in raw.items()})
        tiers = {}
        for name, (base, cand, ref) in raw.items():
            git = ("+dirty" if (base["git"]["dirty"] or cand["git"]["dirty"]) else "") 
            sha = f"{base['git']['sha']}/{cand['git']['sha']}{git}"
            groups = None
            if ref is not None:                                # a batch is compared per case, the layer as stratum
                base, cand = collapse_by(base, ref["unit_of"]), collapse_by(cand, ref["unit_of"])
                groups = dict(ref["layer_of"])
            c = compare(base, cand, groups=groups)
            c["git"] = sha
            tiers[name] = c
        print(format_gap(generalization_gap(tiers)))
    except (IncompleteResult, PairMismatch, ValueError) as e:
        print(f"Error: {e}")
        sys.exit(1)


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


def _find_question(name: str, set_name: str) -> tuple[str, dict]:
    """(question id, raw board data) of a cached question in data/questions or data/mock."""
    folder = {"practice": "questions", "mock": "mock"}[set_name]
    root = Path(__file__).resolve().parent.parent / "data" / folder
    for f in sorted(root.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if name.lower() in (d["name"].lower(), d["id"].lower()):
            return d["id"], d["data"]
    print(f"Error: question {name} not found in {root}")
    sys.exit(1)


def _match_games(client: ProconClient, match_id: int) -> list[tuple[str, str]]:
    """(question name, game id) of every question in a match, in the organisers' order."""
    qs = sorted(client.get_questions(match_id), key=lambda q: q.get("order") or 0)
    return [(q.get("name", "?"), q["id"]) for q in qs]


def cmd_games(args):
    client = ProconClient()
    client.ensure_authenticated()
    for m in client.get_matches():
        print(f"match #{m['id']} {m['name']} practice={m.get('is_practice')} active={m.get('is_active')}")
    if args.match is None:
        return
    for name, gid in _match_games(client, args.match):
        status, st = client.game_state(gid)
        st = st if status == 200 and isinstance(st, dict) else {}
        ours = (st.get("teams") or {}).get(str(client.team_id)) or {}
        print(f"  {name:6} {gid}  {st.get('status', status)!s:17} day {st.get('day')}  "
              f"deadline_in {st.get('day_deadline_in') or st.get('selection_deadline_in')}  "
              f"ours: selected={ours.get('types_selected')} missed={ours.get('missed_selection')} days={ours.get('days_submitted')}")


def _autopilot(args, solver_name, params):
    """Join every game of the match as soon as it opens (games can overlap), one thread per game."""
    import os, threading, time
    if solver_name == "cpp_planner":
        from src.solvers.cpp_planner import build_and_load_lib
        build_and_load_lib()
    client = ProconClient()
    client.ensure_authenticated()
    games: list[tuple[str, str]] = []
    for _ in range(5):
        try:
            games = _match_games(client, args.match)
            break
        except Exception as exc:
            print(f"[autopilot] initial fetch failed ({type(exc).__name__}: {exc}), retrying...", flush=True)
            time.sleep(2.0)
    started: dict[str, threading.Thread] = {}
    finished: set[str] = set()
    print(f"=== AUTOPILOT match #{args.match}: {len(games)} games; Ctrl-C to stop ===")

    def run(name, gid):
        c = ProconClient(token=client.token, team_id=client.team_id)
        log_dir = Path(__file__).resolve().parent.parent / "runs" / f"{time.strftime('%Y%m%d_%H%M%S')}_{name}_{gid[:8]}"
        p_run = dict(params)
        if solver_name == "cpp_planner" and "threads" not in p_run:
            active = max(1, sum(1 for t in started.values() if t.is_alive()))
            p_run["threads"] = max(2, (os.cpu_count() or 8) // active)
        try:
            LiveMatch(c, gid, client.team_id, make_solver(solver_name, **p_run), make_solver(SAFE[0], **SAFE[1]),
                      margin=args.margin, log_dir=log_dir, out=lambda m: print(f"[{name}] {m}", flush=True)).play()
            finished.add(gid)
        except Exception:
            print(f"[{name}] CRASHED, will rejoin while the game is open:\n{__import__('traceback').format_exc()}", flush=True)

    while True:
        try:
            games = _match_games(client, args.match)
        except Exception as exc:
            print(f"[autopilot] refresh questions failed ({type(exc).__name__}: {exc}), keeping {len(games)} cached", flush=True)
        for name, gid in games:
            if gid in finished:
                continue
            if gid in started and started[gid].is_alive():
                continue
            try:
                status, st = client.game_state(gid)
            except Exception as exc:
                print(f"[{name}] poll error ({type(exc).__name__}: {exc}), will retry", flush=True)
                continue
            if status == 200 and isinstance(st, dict):
                if st.get("status") == "finished":
                    finished.add(gid)
                elif st.get("status") in ("selecting_agents", "in_progress"):
                    print(f"[{name}] {st['status']} -> joining", flush=True)
                    started[gid] = threading.Thread(target=run, args=(name, gid), daemon=True)
                    started[gid].start()
        time.sleep(2.0)


def cmd_play(args):
    if args.solver:
        solver_name, params = args.solver, _parse_params(args.param)
    else:
        solver_name, params = CHAMPION[0], {**CHAMPION[1], **_parse_params(args.param)}
    if args.match is not None:
        return _autopilot(args, solver_name, params)
    solver = make_solver(solver_name, **params)
    safe = make_solver(SAFE[0], **SAFE[1])
    if args.game_id:
        game_id, data = args.game_id, None
    else:
        game_id, data = _find_question(args.question, args.set)
    stamp = __import__("time").strftime("%Y%m%d_%H%M%S")
    log_dir = Path(__file__).resolve().parent.parent / "runs" / f"{stamp}_{'fake_' if args.fake else ''}{game_id[:8]}"
    print(f"=== {'FAKE ' if args.fake else 'LIVE '}MATCH {game_id}: main={solver.name} {params}, safe=greedy_sf, "
          f"margin {args.margin}s; log {log_dir} ===")
    if args.fake:
        if data is None:
            print("Error: --fake needs -q (a cached question) for the board")
            sys.exit(1)
        board = BoardConfig.from_dict(data)
        if args.day_seconds:
            board.day_seconds = [args.day_seconds] * len(board.day_steps)
        team = TeamConfig(game_id=game_id, agents=data["teams"][0]["agents"])
        client, team_id = FakeServer(board, team, selection_seconds=8.0), 58
    else:
        client = ProconClient()
        client.ensure_authenticated()
        team_id = client.team_id
    summary = LiveMatch(client, game_id, team_id, solver, safe, margin=args.margin, log_dir=log_dir).play()
    print("\n=== MATCH FINISHED ===")
    print(json.dumps((summary["result"] or {}).get("detail", {}).get(str(team_id)), indent=1))


def main():
    parser = argparse.ArgumentParser(description="Procon 2026 HEXUDON Solution Lab CLI")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    subparsers.add_parser("test-conn", help="Test server connection and authentication")
    subparsers.add_parser("fetch", help="Fetch and cache questions from server")
    subparsers.add_parser("list-maps", help="List cached questions and map dimensions")

    bench_parser = subparsers.add_parser("bench", help="Run offline benchmarks")
    bench_parser.add_argument("--set", default="practice", choices=sorted(SETS) + sorted(BATCHES),
                              help="Instance set or manifest batch (default practice)")
    bench_parser.add_argument("-q", "--question", help="Only this instance name or ID (e.g. Q01, DEV_O03)")
    bench_parser.add_argument("-s", "--solver", action="append", choices=sorted(SOLVERS),
                              help="Solver key; repeat for several (default: all registered)")
    bench_parser.add_argument("--seeds", help="Comma-separated seeds, e.g. 0,1,2 (passed to solvers that take `seed`)")
    bench_parser.add_argument("--param", action="append", metavar="KEY=VALUE", help="Solver constructor parameter (JSON value)")
    bench_parser.add_argument("--out", help="Directory for <set>__<label>.json result files")
    bench_parser.add_argument("--label", help="Name for this configuration in files and reports (default: solver key); "
                                              "use it when the same solver runs with different --param")
    bench_parser.add_argument("--reason", help="Required for --set holdout; recorded in experiments/HOLDOUT_LOG.md")
    bench_parser.add_argument("--round", help="Promotion round id (e.g. E024), required for a protected holdout batch (see src/lab/holdout.py)")
    bench_parser.add_argument("--jobs", type=int, default=1, help="Parallel processes (per-day times are then measured under load)")
    bench_parser.add_argument("--modal", action="store_true",
                              help="Run every (instance, seed) in its own Modal container (needs `modal` set up); "
                                   "scores match local runs unless a day hits the time cap, so measure time gates locally")
    bench_parser.add_argument("-v", "--verbose", action="store_true", help="Print per-day simulation details")

    lock_parser = subparsers.add_parser("holdout-lock", help="Lock the candidate(s) on a clean commit BEFORE a protected holdout is opened")
    lock_parser.add_argument("--set", required=True, choices=sorted(b for b in BATCHES if hold.is_protected_batch(b)))
    lock_parser.add_argument("--round", required=True, help="Promotion round id")
    lock_parser.add_argument("--reason", required=True)
    lock_parser.add_argument("-s", "--solver", action="append", required=True, choices=sorted(SOLVERS), help="Repeat for champion and candidate")
    lock_parser.add_argument("--label", help="Label (only with one solver)")
    lock_parser.add_argument("--seeds", help="Comma-separated seeds for every solver, as the holdout run will use")
    lock_parser.add_argument("--seeds-for", action="append", metavar="SOLVER=0,1,2", help="Seeds of one solver (overrides --seeds); repeatable")
    lock_parser.add_argument("--param", action="append", metavar="KEY=VALUE")

    compare_parser = subparsers.add_parser("compare", help="Compare two saved bench results (baseline first)")
    compare_parser.add_argument("base", help="Baseline result JSON")
    compare_parser.add_argument("cand", help="Candidate result JSON")
    compare_parser.add_argument("--unit", choices=["instance", "case"], default="instance",
                                help="case: one paired unit per case of a manifest batch (traffic levels of a map are not independent)")
    compare_parser.add_argument("--partial-ok", action="store_true",
                                help="Allow a filtered (-q) or incomplete result; the output is then NOT evidence and is labelled PARTIAL")
    compare_parser.add_argument("--cand-seeds", help="Seeds the candidate result must have exactly, e.g. 0,1,2 (a stochastic candidate)")
    compare_parser.add_argument("--prefix", action="append",
                                help="Only instances whose name starts with this; repeatable (e.g. DEV_A, DEV_B, DEV_S)")
    compare_parser.add_argument("--by", action="append", choices=["fuel_bin", "agents", "brands", "scenario", "layer"],
                                help="Also report W/L per stratum of the generated sets; repeatable")

    gap_parser = subparsers.add_parser("gap", help="Generalization gap: one champion/candidate pair on dev, practice, holdout and fresh")
    gap_parser.add_argument("--tier", nargs=3, action="append", required=True, metavar=("TIER", "BASE", "CAND"),
                            help="TIER is dev, practice, holdout or fresh; BASE and CAND are result files; repeat per tier")

    submit_parser = subparsers.add_parser("submit", help="Run solver live on practice server")
    submit_parser.add_argument("-q", "--question", required=True, help="Question name or ID (e.g. Q01)")
    submit_parser.add_argument("-s", "--solver", choices=sorted(SOLVERS), help="Solver key (default greedy)")
    submit_parser.add_argument("--param", action="append", metavar="KEY=VALUE", help="Solver constructor parameter (JSON value)")
    submit_parser.add_argument("--no-reset", action="store_true", help="Do not reset practice session before run")

    play_parser = subparsers.add_parser("play", help="Play a real clock-driven match (LIVE unless --fake)")
    target = play_parser.add_mutually_exclusive_group(required=True)
    target.add_argument("-q", "--question", help="Cached question name or ID (e.g. Q06)")
    target.add_argument("-g", "--game-id", help="Raw game id from the server")
    target.add_argument("--match", type=int, help="Autopilot: join every game of this match as it opens")
    play_parser.add_argument("--set", default="practice", choices=["practice", "mock"], help="Where -q is cached")
    play_parser.add_argument("-s", "--solver", choices=sorted(SOLVERS), help="Main solver (default: CHAMPION)")
    play_parser.add_argument("--param", action="append", metavar="KEY=VALUE", help="Main solver parameter (JSON value)")
    play_parser.add_argument("--margin", type=float, default=3.0, help="Seconds kept free before each day's deadline")
    play_parser.add_argument("--fake", action="store_true", help="Rehearse offline against FakeServer with the real clock")
    play_parser.add_argument("--day-seconds", type=float, help="--fake only: override every day's response window")

    games_parser = subparsers.add_parser("games", help="List matches, and a match's games with live status (read-only)")
    games_parser.add_argument("--match", type=int, help="Match id (from the listing)")

    args = parser.parse_args()

    if args.command == "test-conn":
        cmd_test_conn(args)
    elif args.command == "fetch":
        cmd_fetch(args)
    elif args.command == "list-maps":
        cmd_list_maps(args)
    elif args.command == "bench":
        cmd_bench(args)
    elif args.command == "holdout-lock":
        cmd_holdout_lock(args)
    elif args.command == "gap":
        cmd_gap(args)
    elif args.command == "compare":
        cmd_compare(args)
    elif args.command == "submit":
        cmd_submit(args)
    elif args.command == "play":
        cmd_play(args)
    elif args.command == "games":
        cmd_games(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
