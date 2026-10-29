#!/usr/bin/env python3
"""Đấu trường HEXUDON: cho nhiều chiến lược đấu cùng trận, so theo 4 tiêu chí BTC.

Ví dụ:
  # 1 trận trên Q01, tự lấp đủ số đội = players của đề bằng bộ chiến lược mặc định
  python scripts/run_arena.py match -q Q01

  # 1 trận với danh sách đội tự chọn (lặp lại cho đủ số đội)
  python scripts/run_arena.py match -q Q03 -t dijkstra:k=1 anneal:k=auto greedy_bfs

  # Giải đấu trên mọi đề (bỏ đề trùng), 2 tiến trình song song, luyện kim 1.5 giây/ngày
  python scripts/run_arena.py tournament --cap 1.5 --jobs 2

Tuỳ chọn luật (xem src/arena/rules.py):
  --count per_agent|per_cell     đếm lưu lượng theo xe (mặc định, theo đề) hay theo ô
  --divisor players|teams        chia cho players của đề (mặc định) hay số đội trong trận
"""

from __future__ import annotations
import argparse
import json
import sys
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tabulate import tabulate  # noqa: E402

from src.arena.board import load_question, list_questions  # noqa: E402
from src.arena.engine import run_match, TeamEntry  # noqa: E402
from src.arena.rules import RuleConfig  # noqa: E402
from src.arena.teams import make_team, DEFAULT_POOL  # noqa: E402
from src.arena.report import write_run  # noqa: E402


def build_lineup(specs: list[str], num_teams: int, offset: int, seed: int) -> list[TeamEntry]:
    """Lấy num_teams đội từ danh sách chiến lược, xoay vòng từ vị trí offset."""
    entries, used = [], defaultdict(int)
    for i in range(num_teams):
        spec = specs[(offset + i) % len(specs)]
        used[spec] += 1
        name = spec if used[spec] == 1 else f"{spec}#{used[spec]}"
        solver, strat = make_team(spec, seed=seed * 1000 + i, name=name)
        strat = dict(strat, spec=spec)
        entries.append(TeamEntry(name, solver, strat))
    return entries


def _run_one(job: dict) -> dict:
    board = load_question(job["question"])
    n = job["num_teams"] or board.players
    entries = build_lineup(job["specs"], n, job["offset"], job["seed"])
    rules = RuleConfig(traffic_count=job["count"], traffic_divisor=job["divisor"])
    t0 = time.time()
    res = run_match(board, entries, rules=rules, time_cap=job["cap"], save_plans=job.get("save_plans", False))
    out = res.to_dict()
    out["seconds"] = round(time.time() - t0, 1)
    out["round"] = job["round"]
    return out


def match_text(m: dict) -> str:
    rows = []
    for t in sorted(m["teams"], key=lambda t: t["rank"]):
        k = sum(t["kinds"])
        rows.append([
            t["rank"], t["name"], f"{len(t['kinds']) - k}+{k}", t["distinct_types"],
            t["cumulative_daily_types"], t["total_servings"], t["invalid_days"],
            f"{t['response_time']:.2f}", f"{t['max_day_time']:.2f}",
        ])
    jam = [d["jammed"] for d in m["traffic_by_day"]]
    busy = [d["congested"] for d in m["traffic_by_day"]]
    return "\n".join([
        f"\n=== {m['question']} lượt {m['round']} | {m['num_teams']} đội | chia lưu lượng cho {m['divisor']} | {m['rules']}",
        tabulate(rows, headers=["Hạng", "Đội", "Tuần tra+Tiếp NL", "Số loại", "Tổng loại/ngày",
                                "Số phần", "Ngày sai", "Tổng giây", "Giây max/ngày"]),
        f"Ô đường đông theo ngày: {busy}\nÔ đường tắc theo ngày:  {jam}",
    ])


def report(matches: list[dict]) -> str:
    lines = []
    by_spec = defaultdict(list)
    for m in matches:
        n = m["num_teams"]
        for t in m["teams"]:
            by_spec[t["strategy"]["spec"]].append((m, t, n))

    rows = []
    for spec, items in by_spec.items():
        ranks = [t["rank"] for _, t, _ in items]
        rel = [(t["rank"] - 1) / max(1, n - 1) for _, t, n in items]
        rows.append([
            spec, len(items), round(mean(ranks), 2), f"{100 * mean(rel):.0f}%",
            f"{100 * sum(r == 1 for r in ranks) / len(ranks):.0f}%",
            f"{100 * sum(r <= 3 for r in ranks) / len(ranks):.0f}%",
            round(mean(t["distinct_types"] for _, t, _ in items), 2),
            round(mean(t["cumulative_daily_types"] for _, t, _ in items), 1),
            round(mean(t["total_servings"] for _, t, _ in items), 1),
            sum(t["invalid_days"] for _, t, _ in items),
            round(max(t["max_day_time"] for _, t, _ in items), 2),
        ])
    rows.sort(key=lambda r: r[2])
    lines.append("\n### Theo chiến lược (sắp theo hạng trung bình)")
    lines.append(tabulate(rows, headers=[
        "Chiến lược", "Số lần", "Hạng TB", "Vị trí TB (0%=nhất)", "Nhất", "Top 3",
        "Số loại TB", "Tổng loại/ngày TB", "Số phần TB", "Ngày sai", "Giây max/ngày"]))

    def factor_table(title: str, keyfn):
        groups = defaultdict(list)
        for m in matches:
            n = m["num_teams"]
            for t in m["teams"]:
                groups[keyfn(t)].append(((t["rank"] - 1) / max(1, n - 1), t))
        rows = []
        for k, items in sorted(groups.items(), key=lambda kv: str(kv[0])):
            rows.append([k, len(items), f"{100 * mean(r for r, _ in items):.0f}%",
                         round(mean(t["cumulative_daily_types"] for _, t in items), 1),
                         round(mean(t["total_servings"] for _, t in items), 1)])
        rows.sort(key=lambda r: float(r[2][:-1]))
        lines.append(f"\n### Theo yếu tố: {title}")
        lines.append(tabulate(rows, headers=[title, "Số lần", "Vị trí TB (0%=nhất)",
                                             "Tổng loại/ngày TB", "Số phần TB"]))

    factor_table("Thuật toán", lambda t: t["strategy"]["algo"])
    factor_table("Số xe tiếp NL thực tế", lambda t: sum(t["kinds"]))
    factor_table("Thuật toán + số xe tiếp NL", lambda t: f"{t['strategy']['algo']} k={sum(t['kinds'])}")

    rows = []
    for m in sorted(matches, key=lambda m: (m["question"], m["round"])):
        top = sorted(m["teams"], key=lambda t: t["rank"])[:3]
        rows.append([m["question"], m["round"]] + [
            f"{t['name']} ({t['cumulative_daily_types']}/{t['total_servings']})" for t in top])
    lines.append("\n### Top 3 mỗi trận (tổng loại/ngày / số phần)")
    lines.append(tabulate(rows, headers=["Đề", "Lượt", "Nhất", "Nhì", "Ba"]))
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("match", "tournament"):
        p = sub.add_parser(name)
        p.add_argument("-q", "--questions", nargs="*", default=None, help="Đề (mặc định: mọi đề, bỏ đề trùng)")
        p.add_argument("-t", "--teams", nargs="*", default=None, help="Danh sách chiến lược (mặc định: bộ mặc định)")
        p.add_argument("-n", "--num-teams", type=int, default=0, help="Số đội mỗi trận (mặc định: players của đề)")
        p.add_argument("--cap", type=float, default=1.5, help="Giới hạn giây/ngày cho mỗi đội (mặc định 1.5)")
        p.add_argument("--count", choices=["per_agent", "per_cell"], default="per_agent")
        p.add_argument("--divisor", choices=["players", "teams"], default="players")
        p.add_argument("--seed", type=int, default=0)
        p.add_argument("--out", type=str, default=None, help="Tên thư mục trong results/ (mặc định: <lệnh>_<thời gian>)")
        p.add_argument("--no-plans", action="store_true",
                       help="Không lưu kế hoạch từng ngày (mặc định có lưu, để xem lại trận trên giao diện web)")
        if name == "tournament":
            p.add_argument("--rounds", type=int, default=1, help="Số lượt mỗi đề (mỗi lượt đổi seed và vị trí xoay vòng)")
            p.add_argument("--jobs", type=int, default=1, help="Số trận chạy song song")
    args = ap.parse_args()

    specs = args.teams or DEFAULT_POOL
    questions = args.questions or list_questions()
    if args.cmd == "match":
        questions = questions[:1]
        rounds = 1
    else:
        rounds = args.rounds

    jobs = []
    for qi, q in enumerate(questions):
        for r in range(rounds):
            jobs.append({
                "question": q, "specs": specs, "num_teams": args.num_teams,
                "offset": qi * 3 + r * 7, "seed": args.seed + r, "round": r,
                "cap": args.cap, "count": args.count, "divisor": args.divisor,
                "save_plans": not args.no_plans,
            })

    print(f"Chạy {len(jobs)} trận trên {len(questions)} đề, {len(specs)} chiến lược, "
          f"giới hạn {args.cap}s/ngày, đếm lưu lượng {args.count}, chia cho {args.divisor}")
    t0 = time.time()
    results = []
    n_jobs = getattr(args, "jobs", 1)
    if n_jobs > 1 and len(jobs) > 1:
        with Pool(n_jobs) as pool:
            for m in pool.imap_unordered(_run_one, jobs):
                results.append(m)
                print(f"  xong {m['question']} lượt {m['round']} ({m['seconds']}s) — {len(results)}/{len(jobs)}")
    else:
        for job in jobs:
            m = _run_one(job)
            results.append(m)
            print(f"  xong {m['question']} lượt {m['round']} ({m['seconds']}s) — {len(results)}/{len(jobs)}")

    parts = [match_text(m) for m in sorted(results, key=lambda m: (m["question"], m["round"]))]
    if args.cmd == "tournament" or len(results) > 1:
        parts.append(report(results))
    summary = "\n".join(parts)
    print(summary)
    print(f"\nTổng thời gian: {time.time() - t0:.0f}s")

    name = args.out or f"{args.cmd}_{time.strftime('%Y%m%d_%H%M%S')}"
    folder = Path(name) if Path(name).is_absolute() else ROOT / "results" / name
    write_run(folder, results, summary, vars(args))
    print(f"\nĐã lưu thư mục kết quả: {folder}")
    print(f"  Đọc trước: {folder / 'flags.txt'}  và  {folder / 'summary.txt'}")


if __name__ == "__main__":
    main()
