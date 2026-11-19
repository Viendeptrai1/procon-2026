"""Sendai (nitsc-proclub/procon37_kyogi_public, C++20 + Python client) on our simulator.

Sendai's solvers are driven by its own client.py, which talks to the Procon 37 HTTP API. We run the
client unmodified against a local fake server that keeps the JP API and clock (startsAt, endsAt,
403 AccessTimeError before the start) but plays every day with our simulator under VN rules.

Endpoints served (header Procon-Token is accepted and ignored):
  GET  /setting  static problem               GET  /   day state (403 before startsAt)
  POST /agent    kinds, before startsAt only  POST /   actions -> {"revision": n}
A day closes at its endsAt: the last plan posted that day is applied (repaired under VN rules if the
VN simulator rejects it), or all agents wait if nothing was posted."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional

from src.core.simulator import HexudonSimulator

import math

from .common import jp_problem, jp_state, make_record, repair, road_cells, scaled_seconds, wait_plan, write_progress


class FakeJPServer:
    def __init__(self, board, team, traffic, *, time_scale: float = 1.0, kind_seconds: Optional[float] = None,
                 name: str = "", workdir=None):
        self.name, self.workdir = name, workdir
        self.board, self.team, self.traffic = board, team, traffic
        self.sim = HexudonSimulator(board, team, traffic=traffic)
        self.roads = road_cells(board)
        self.scale = time_scale
        self.lock = threading.RLock()
        kind = (kind_seconds if kind_seconds is not None else board.agent_selection_time_limit) * time_scale
        self.starts_at = math.ceil(time.time() + kind)      # the JP API uses whole unix seconds
        self.day_len = scaled_seconds(board, time_scale)
        self.day_end = []
        t = self.starts_at
        for L in self.day_len:
            t += L
            self.day_end.append(t)
        self.day_open = [e - L for e, L in zip(self.day_end, self.day_len)]   # fixed; never moved
        self.D = len(board.day_steps)
        self.problem = jp_problem(board, team, starts_at=self.starts_at, day_seconds=self.day_len)
        self.kinds: Optional[list[int]] = None
        self.started = False
        self.finished = threading.Event()
        self.pending: Optional[list] = None
        self.pending_at: Optional[float] = None
        self.revision = 0
        self.stats = {"jp_team": "sendai", "kinds": None, "invalid_days": 0, "repaired_days": 0, "late_days": 0,
                      "posts": 0, "rejected_posts": 0, "repair_log": []}

    # ------------------------------------------------------------ clock
    def tick(self):
        """Advance the match to the current time (idempotent)."""
        with self.lock:
            now = time.time()
            if not self.started and now >= self.starts_at:
                n = len(self.team.agents)
                if self.kinds is None:
                    self.kinds = [0] * (n - 1) + [1]
                    self.stats["kind_fallback"] = True
                self.stats["kinds"] = list(self.kinds)
                self.sim.initialize_match(self.kinds)
                self.started = True
                self._progress()
            while self.started and not self.finished.is_set() and now >= self.day_end[self.sim.current_day]:
                self._close_day()

    def _close_day(self):
        d = self.sim.current_day
        if self.pending is None:
            plan, how = wait_plan(self.sim), "late"
            self.stats["late_days"] += 1
            elapsed = self.day_len[d]
        else:
            plan, how = repair(self.sim, self.pending)
            elapsed = max(0.0, self.pending_at - self.day_open[d])
            if how == "repaired":
                self.stats["repaired_days"] += 1
            elif how == "wait":
                self.stats["invalid_days"] += 1
        if how != "ok":
            self.stats["repair_log"].append({"day": d, "how": how})
        res = self.sim.simulate_day(plan, response_time_sec=elapsed)
        if not res.valid:
            raise RuntimeError(f"day {d}: VN simulator rejected a checked plan: {res.error_message}")
        self.pending, self.pending_at = None, None
        if self.sim.current_day >= self.D:
            self.finished.set()
        self._progress()

    def _progress(self):
        if self.workdir is not None:
            done = self.sim.current_day >= self.D
            write_progress(self.workdir, self.name, min(self.sim.current_day + 1, self.D), self.D, self.sim,
                           phase="done" if done else "day")

    # ------------------------------------------------------------ API
    def state(self) -> tuple[int, Any]:
        self.tick()
        with self.lock:
            if not self.started:
                return 403, {"code": "AccessTimeError", "message": "match has not started"}
            if self.finished.is_set():
                st = jp_state(self.sim, self.roads, self.day_end[-1], status="finished")
                st["day"] = self.D
                return 200, st
            return 200, jp_state(self.sim, self.roads, self.day_end[self.sim.current_day])

    def post_agent(self, body) -> tuple[int, Any]:
        self.tick()
        with self.lock:
            n = len(self.team.agents)
            if self.started:
                return 403, {"code": "AccessTimeError", "message": "agent selection is closed"}
            if not (isinstance(body, list) and len(body) == n and all(k in (0, 1) for k in body)):
                return 400, {"code": "InvalidAgents", "message": "need one kind (0/1) per agent"}
            self.kinds = list(body)
            return 200, None

    def post_actions(self, body) -> tuple[int, Any]:
        self.tick()
        with self.lock:
            self.stats["posts"] += 1
            if not self.started or self.finished.is_set():
                return 403, {"code": "AccessTimeError", "message": "no day is open"}
            n = len(self.sim.agents)
            if not (isinstance(body, list) and len(body) == n and
                    all(isinstance(a, list) and all(isinstance(x, int) for x in a) for a in body)):
                self.stats["rejected_posts"] += 1
                return 200, {"revision": -1}
            self.pending, self.pending_at = body, time.time()
            self.revision += 1
            return 200, {"revision": self.revision}

    # ------------------------------------------------------------ HTTP
    def serve(self) -> int:
        srv = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):            # quiet
                pass

            def _send(self, code: int, obj):
                data = b"" if obj is None else json.dumps(obj, separators=(",", ":")).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _body(self):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                try:
                    return json.loads(raw or b"null")
                except ValueError:
                    return None

            def do_GET(self):
                path = self.path.split("?")[0]
                if path == "/setting":
                    self._send(200, srv.problem)
                elif path == "/":
                    self._send(*srv.state())
                else:
                    self._send(404, {"code": "NotFound"})

            def do_POST(self):
                path, body = self.path.split("?")[0], self._body()
                if path == "/agent":
                    self._send(*srv.post_agent(body))
                elif path == "/":
                    self._send(*srv.post_actions(body))
                else:
                    self._send(404, {"code": "NotFound"})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

        def ticker():
            while not self.finished.is_set():
                try:
                    self.tick()
                except Exception as exc:          # surface in the record, stop the match
                    self.stats["server_error"] = repr(exc)
                    self.finished.set()
                time.sleep(0.05)
        threading.Thread(target=ticker, daemon=True).start()
        return self.httpd.server_address[1]

    def shutdown(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass


def _fresh_copy(src: Path, dst: Path):
    """A private copy of the Sendai tree (client.py keeps history.json next to itself); bin/ is shared."""
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, symlinks=True, ignore=shutil.ignore_patterns("bin", ".meta-runs", "history.json",
                                                                          "*.o", "build", "__pycache__"))
    os.symlink((src / "bin").resolve(), dst / "bin")


def run_one(name: str, board, team, traffic, *, sendai_dir: str, workdir: Path, workers: int = 4,
            time_scale: float = 1.0, key: Optional[str] = None, keep_copy: bool = False,
            extra_config: Optional[dict] = None) -> dict[str, Any]:
    workdir = Path(workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    srv = FakeJPServer(board, team, traffic, time_scale=time_scale, name=name, workdir=workdir)
    write_progress(workdir, name, 0, len(board.day_steps), phase="select")
    port = srv.serve()
    tree = workdir / "sendai"
    _fresh_copy(Path(sendai_dir), tree)
    # client.py refuses an existing workDir (mkdir exist_ok=False): clear what an earlier attempt left
    shutil.rmtree(workdir / "run", ignore_errors=True)
    # client.py sends at min(dayStart + dayBudgetSeconds, endsAt - 4) and skips the day once that reaches
    # its cutoff min(dayStart + budget + 15, endsAt - 4), so the budget must stay below every day's length - 4.
    max_day = max(1.0, min(srv.day_len) - 5.0)
    kind_budget = board.agent_selection_time_limit * time_scale
    cfg = {"token": "jpbench", "serverUrl": f"http://127.0.0.1:{port}", "maxWorkers": workers,
           "kindBudgetSeconds": kind_budget, "dayBudgetSeconds": max_day,
           "workDir": str((workdir / "run").resolve()),
           "selectionLog": str((workdir / "selection_history.jsonl").resolve()),
           "pollInterval": 0.25}
    cfg.update(extra_config or {})
    (workdir / "config.json").write_text(json.dumps(cfg, indent=1))
    t_start = time.time()
    total = (srv.starts_at - time.time()) + sum(srv.day_len)
    log = open(workdir / "client.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(tree / "client.py"), "--config", str(workdir / "config.json")],
                            cwd=str(tree), stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        deadline = time.time() + total + 60
        while not srv.finished.is_set() and time.time() < deadline:
            if proc.poll() is not None:
                with srv.lock:
                    submitted = srv.started and srv.pending is not None and srv.sim.current_day == srv.D - 1
                if submitted:
                    # normal end: client.py sent the last day and exited; let that day close on its own clock
                    srv.stats["client_exit_after_last_submit"] = True
                    srv.finished.wait(max(0.0, srv.day_end[-1] - time.time()) + 2.0)
                    break
                # client died: play the rest as all-wait at once
                srv.stats["client_died_day"] = srv.sim.current_day if srv.started else -1
                with srv.lock:
                    srv.starts_at = min(srv.starts_at, time.time())
                    srv.day_end = [min(e, time.time()) for e in srv.day_end]
                srv.tick()
                break
            srv.finished.wait(1.0)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            pass
    finally:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        log.close()
        srv.shutdown()
        if not keep_copy:
            shutil.rmtree(tree, ignore_errors=True)
    if srv.stats["posts"] == 0 and "client_died_day" in srv.stats:
        tail = (workdir / "client.log").read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
        raise RuntimeError("Sendai client.py exited before submitting anything; last lines of client.log:\n"
                           + "\n".join(tail))
    extra = dict(srv.stats)
    extra["client_exit"] = proc.returncode
    extra["wall_seconds"] = round(time.time() - t_start, 1)
    extra["time_scale"] = time_scale
    if not srv.finished.is_set() or srv.sim.current_day < srv.D:
        extra["incomplete"] = f"match stopped at day {srv.sim.current_day}/{srv.D}"
    return make_record(name, board, team, srv.sim, extra, traffic=traffic, key=key)
