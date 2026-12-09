#!/usr/bin/env python3
"""E071 contest rehearsal: one clock-driven FakeServer match per official profile (real 30/45/60 s days and the
profile's agent-kind window), played by LiveMatch exactly as `play` does (safe plan first, then the main solver).

Usage: python3 experiments/E071_final_pick/rehearse.py [--profile V1_easy ...] [--param key=value ...]
Prints per profile: days played by the main plan, safe-only days, late or failed main days, the slowest main
solve as a share of the day window, and the final score.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import stress_arena as st  # noqa: E402
from run_lab import CHAMPION, SAFE, _parse_params  # noqa: E402
from src.lab.fake_server import FakeServer  # noqa: E402
from src.lab.live import LiveMatch  # noqa: E402
from src.solvers import make_solver  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", action="append", default=None)
    ap.add_argument("--param", action="append", default=[])
    ap.add_argument("--rep", type=int, default=401)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "rehearsal"))
    a = ap.parse_args()
    profiles = a.profile or list(st.fa.PROFILES)
    params = {**CHAMPION[1], **_parse_params(a.param)}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for tag in profiles:
        name, board, team, _ = st.make_stress_board(tag, "base", a.rep)
        sel = st.fa.PROFILES[tag][9]
        board.is_practice = False
        server = FakeServer(board, team, selection_seconds=sel)
        solver = make_solver(CHAMPION[0], **params)
        safe = make_solver(SAFE[0], **SAFE[1])
        log_dir = out / f"{tag}_{time.strftime('%H%M%S')}"
        t0 = time.time()
        summary = LiveMatch(server, name, 58, solver, safe, log_dir=log_dir, out=lambda s: None).play()
        days = summary["days"]
        n = len(board.day_steps)
        main_days = sum(1 for d in days.values() if d.get("final") == "main")
        late = sum(1 for d in days.values() if (d.get("main") or {}).get("error") or
                   (d.get("main") or {}).get("secs", 0) > board.day_seconds[0] - 1)
        worst = max(((d.get("main") or {}).get("secs", 0) / board.day_seconds[k]) for k, d in days.items())
        detail = ((summary["result"] or {}).get("detail") or {}).get("58") or {}
        row = {"profile": tag, "days": f"{len(days)}/{n}", "main_days": main_days, "late_or_failed": late,
               "worst_main_share": round(worst, 3), "players": board.players, "wall_s": round(time.time() - t0),
               "result": detail}
        rows.append(row)
        print(json.dumps(row), flush=True)
        (out / "rehearsal.json").write_text(json.dumps(rows, indent=1))
    ok = all(r["days"].split("/")[0] == r["days"].split("/")[1] and r["late_or_failed"] == 0
             and r["worst_main_share"] <= 0.5 for r in rows)
    print("REHEARSAL:", "OK" if ok else "CHECK")


if __name__ == "__main__":
    main()
