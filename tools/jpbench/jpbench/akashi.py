"""Akashi (Kyopronitac/procon37-public, Rust) on our simulator.

The solver binary speaks JSON Lines v1 on stdin/stdout (see its README): one `select` request, then one
`plan` request per day. This driver plays the server: it builds the requests from our simulator, applies
the answer under VN rules (repairing or replacing an answer the VN simulator rejects), and records the
match in the benchmark schema."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Optional

from src.core.simulator import HexudonSimulator

import math

from .common import jp_problem, jp_state, make_record, repair, road_cells, scaled_seconds, wait_plan, write_progress


class _Proc:
    def __init__(self, cmd: list[str], log_path: Path):
        self.log = open(log_path, "w", encoding="utf-8")
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log,
                                  text=True, bufsize=1)
        self.q: "queue.Queue[str]" = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        for line in self.p.stdout:
            self.q.put(line)
        self.q.put("")                               # EOF

    def ask(self, req: dict[str, Any], timeout: float) -> Optional[dict[str, Any]]:
        """Send one request, wait for the reply with the same requestId; None on timeout/EOF/garbage."""
        try:
            self.p.stdin.write(json.dumps(req, separators=(",", ":")) + "\n")
            self.p.stdin.flush()
        except (BrokenPipeError, OSError):
            return None
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            try:
                line = self.q.get(timeout=left)
            except queue.Empty:
                return None
            if line == "":
                return None
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                self.log.write(f"[jpbench] non-JSON stdout: {line[:200]}\n")
                continue
            if isinstance(msg, dict) and msg.get("requestId") == req["requestId"]:
                return msg
            self.log.write(f"[jpbench] stale reply ignored: {line[:200]}\n")

    def close(self):
        try:
            self.p.stdin.close()
        except OSError:
            pass
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.p.kill()
        self.log.close()


def run_one(name: str, board, team, traffic, *, binary: str, workdir: Path, seed: int = 117,
            time_scale: float = 1.0, grace: float = 1.0, key: Optional[str] = None,
            solver_args: Optional[list[str]] = None) -> dict[str, Any]:
    """Play one instance. `time_scale` shrinks every time limit (1.0 = the VN board's own limits).
    A reply later than limit + `grace` seconds counts as late: the day is played as all-wait."""
    workdir = Path(workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    sim = HexudonSimulator(board, team, traffic=traffic)
    roads = road_cells(board)
    proc = _Proc([binary, str(seed), *(solver_args or [])], workdir / "solver.stderr.log")
    extra = {"jp_team": "akashi", "kinds": None, "invalid_days": 0, "repaired_days": 0, "late_days": 0,
             "repair_log": []}
    t_start = time.time()
    try:
        write_progress(workdir, name, 0, len(board.day_steps), phase="select")
        kind_ms = int(board.agent_selection_time_limit * 1000 * time_scale)
        secs = scaled_seconds(board, time_scale)
        problem = jp_problem(board, team, starts_at=math.ceil(time.time() + kind_ms / 1000), day_seconds=secs)
        t0 = time.perf_counter()
        rep = proc.ask({"protocolVersion": 1, "requestId": 0, "phase": "select", "timeLimitMs": kind_ms,
                        "problem": problem}, timeout=kind_ms / 1000 + grace)
        kind_time = time.perf_counter() - t0
        n = len(team.agents)
        kinds = rep.get("answer") if rep else None
        if not (isinstance(kinds, list) and len(kinds) == n and all(k in (0, 1) for k in kinds)):
            extra["kind_fallback"] = True
            kinds = [0] * (n - 1) + [1]             # what most teams pick; logged as a fallback
        extra["kinds"] = list(kinds)
        extra["kind_time"] = round(kind_time, 3)
        sim.initialize_match(kinds)
        previous_ok = True
        for d in range(len(board.day_steps)):
            write_progress(workdir, name, d + 1, len(board.day_steps), sim)
            limit = float(secs[d])
            ends_at = time.time() + limit
            req = {"protocolVersion": 1, "requestId": d + 1, "phase": "plan", "timeLimitMs": int(limit * 1000),
                   "state": jp_state(sim, roads, ends_at), "steps": board.day_steps[d],
                   "previousAccepted": previous_ok}
            req["state"].pop("status")
            t0 = time.perf_counter()
            rep = proc.ask(req, timeout=limit + grace)
            elapsed = time.perf_counter() - t0
            if rep is None or "answer" not in rep:
                extra["late_days"] += 1
                plan, how = wait_plan(sim), "late"
            else:
                plan, how = repair(sim, rep["answer"])
            if how == "repaired":
                extra["repaired_days"] += 1
            elif how == "wait":
                extra["invalid_days"] += 1
            if how != "ok":
                extra["repair_log"].append({"day": d, "how": how})
            previous_ok = how == "ok"
            res = sim.simulate_day(plan, response_time_sec=min(elapsed, limit))
            if not res.valid:                          # cannot happen: repair() checked it
                raise RuntimeError(f"day {d}: VN simulator rejected a checked plan: {res.error_message}")
    finally:
        proc.close()
    extra["wall_seconds"] = round(time.time() - t_start, 1)
    extra["time_scale"] = time_scale
    return make_record(name, board, team, sim, extra, traffic=traffic, key=key)
