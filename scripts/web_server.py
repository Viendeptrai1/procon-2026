#!/usr/bin/env python3
"""Lightweight HTTP server providing Web UI and REST API for Procon 2026 HEXUDON."""

from __future__ import annotations
import os
import sys
import json
import mimetypes
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

# Add repo root to path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.infra.storage import QuestionStorage
from src.infra.client import ProconClient
from src.solvers import SOLVERS, make_solver
from src.core.simulator import HexudonSimulator
from src.lab.runner import LabRunner
from src.lab.instances import BATCHES, BatchError, load_batch_full

# Draft case batch (E022): simulated maps with a fixed outside road load. Shown next to the practice maps; never sent to the live server.
# v3 is the current batch; HEXUDON_WEB_BATCH=case_batch_draft1_seed0 shows the older v2 draft instead (instance names repeat across batches).
BATCH_NAME = os.environ.get("HEXUDON_WEB_BATCH", "case_batch_v3_seed0")

WEB_DIR = REPO_ROOT / "web"


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def _load_batch():
    from src.lab.holdout import is_protected_batch
    if is_protected_batch(BATCH_NAME):                     # a protected holdout is never shown or simulated by the viewer (R-054)
        print(f"[web] {BATCH_NAME} is a protected holdout: not loaded")
        return {}
    try:
        return load_batch_full(BATCH_NAME) if BATCHES[BATCH_NAME].exists() else {}
    except (BatchError, OSError, ValueError) as e:       # a broken batch must not take the practice maps down
        print(f"[web] case batch not loaded: {e}")
        return {}


def is_batch_question(question_id) -> bool:
    """True for any simulated case-batch map, whether or not a batch loaded (R-053): the live-server route must fail closed.
    Names are `CASE_<case>_<scenario>`; the manifests of every registered batch are also consulted, read directly with no
    verification, so a missing or corrupt batch cannot open the online branch."""
    q = str(question_id or "")
    if q.startswith("CASE_"):
        return True
    for path in BATCHES.values():
        try:
            if any(a.get("instance_name") == q for a in json.loads(path.read_text(encoding="utf-8")).get("attempts", [])):
                return True
        except (OSError, ValueError):
            pass
    return False


class HexudonWebHandler(BaseHTTPRequestHandler):
    storage = QuestionStorage()
    batch = _load_batch()                                  # instance name -> {board, team, traffic, meta}

    @classmethod
    def _resolve(cls, question_id):
        """(board, team, traffic, meta) for a batch instance name, else for a practice question (no outside traffic)."""
        b = cls.batch.get(question_id)
        if b is not None:
            return b["board"], b["team"], b["traffic"], b["meta"]
        board, team = cls.storage.load_question(question_id)
        return board, team, None, None

    def _send_json(self, data: any, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]

        if path == "/api/maps":
            maps = self.storage.list_saved_questions()
            for name, b in sorted(self.batch.items()):
                m = b["meta"]
                maps.append({"id": m["benchmark_instance_key"], "name": name, "file_path": None, "width": b["board"].width,
                             "height": b["board"].height, "players": b["board"].players, "group": m["layer"],
                             "case_id": m["case_id"], "scenario": m["scenario"], "source": "case_batch"})
            self._send_json(maps)
            return

        if path.startswith("/api/maps/"):
            q_id = path[len("/api/maps/"):]
            try:
                board, team_config, _traffic, meta = self._resolve(q_id)
                data = {
                    "game_id": board.game_id,
                    "width": board.width,
                    "height": board.height,
                    "cells": board.cells,
                    "players": board.players,
                    "day_steps": board.day_steps,
                    "day_seconds": board.day_seconds,
                    "fuel_limits": board.fuel_limits,
                    "spots": [
                        {"pos": s.pos, "brand": s.brand, "stocks": s.stocks, "max_stocks": s.max_stocks}
                        for s in board.spots
                    ],
                    "agents": team_config.agents,
                    "busy_threshold": board.busy_threshold,
                    "jammed_threshold": board.jammed_threshold,
                }
                if meta is not None:
                    data["case_batch"] = {"case_id": meta["case_id"], "layer": meta["layer"], "scenario": meta["scenario"],
                                          "origin_kind": meta["origin_kind"], "map_seed": meta["map_seed"],
                                          "key": meta["benchmark_instance_key"], "realized": meta["realized"]}
                self._send_json(data)
            except Exception as e:
                self._send_json({"error": str(e)}, status=404)
            return

        if path == "/api/solvers":
            self._send_json([{"key": k, "name": cls().name} for k, cls in SOLVERS.items()])
            return

        # Static files in web/
        if path == "/" or path == "":
            file_path = WEB_DIR / "index.html"
        else:
            file_path = WEB_DIR / path.lstrip("/")

        if file_path.exists() and file_path.is_file():
            mime_type, _ = mimetypes.guess_type(str(file_path))
            mime_type = mime_type or "application/octet-stream"
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime_type}; charset=utf-8" if "text" in mime_type or "javascript" in mime_type else mime_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def do_POST(self):
        content_len = int(self.headers.get("Content-Length", 0))
        post_body = self.rfile.read(content_len).decode("utf-8")
        payload = json.loads(post_body) if post_body else {}

        if self.path == "/api/simulate":
            question_id = payload.get("question_id")
            solver_name = payload.get("solver", "greedy")

            if not question_id:
                self._send_json({"error": "question_id is required"}, status=400)
                return

            try:
                board, team_config, traffic, meta = self._resolve(question_id)
            except Exception as e:
                self._send_json({"error": f"Failed to load map: {e}"}, status=404)
                return

            try:
                solver = make_solver(solver_name)
            except KeyError as e:
                self._send_json({"error": str(e)}, status=400)
                return
            sim = HexudonSimulator(board, team_config, traffic=traffic)
            agent_types = solver.select_agent_types(board, team_config.agents)
            sim.initialize_match(agent_types)

            days_data = []
            for d_idx in range(len(board.day_steps)):
                day_state = sim.get_day_state()
                actions = solver.solve_day(d_idx, day_state, board, team_config)
                day_res = sim.simulate_day(actions)

                days_data.append({
                    "day": d_idx + 1,
                    "valid": day_res.valid,
                    "error_message": day_res.error_message,
                    "brands_collected_today": sorted(list(day_res.brands_collected_today)),
                    "servings_collected_today": day_res.servings_collected_today,
                    "refuel_events": day_res.refuel_events,
                    "timeline_trace": day_res.timeline_trace,
                    "traffics": {pos: int(status) for pos, status in day_state.traffics.items()},
                })

                if not day_res.valid:
                    break

            match_res = sim.get_match_result()

            res_data = {
                "solver": solver.name,
                "question_id": question_id,
                "case_batch": None if meta is None else {"case_id": meta["case_id"], "scenario": meta["scenario"], "outside_traffic": traffic is not None},
                "agent_types": [int(t) for t in agent_types],
                "score": match_res.score.to_dict(),
                "all_brands_collected": sorted(list(match_res.brands_collected_all_days)),
                "valid": match_res.valid,
                "error_message": match_res.error_message,
                "days": days_data,
            }
            self._send_json(res_data)
            return

        if self.path == "/api/submit-live":
            question_id = payload.get("question_id")
            solver_name = payload.get("solver", "greedy")
            if not question_id:
                self._send_json({"error": "question_id is required"}, status=400)
                return

            if question_id in self.batch or is_batch_question(question_id):
                self._send_json({"error": "Map giả lập của lô case_batch không có trên server thật; chỉ chạy Offline Simulation."}, status=400)
                return
            try:
                client = ProconClient()
                solver = make_solver(solver_name)
                res = LabRunner.run_online(
                    solver=solver,
                    client=client,
                    question_id=question_id,
                    reset_practice=True,
                    verbose=False,
                )
                self._send_json(res)
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        self.send_response(404)
        self.end_headers()


def run_server(port: int = 8000):
    server = ThreadedHTTPServer(("127.0.0.1", port), HexudonWebHandler)
    print(f"\n🚀 Procon 2026 HEXUDON Web Lab is running at: http://127.0.0.1:{port}/\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    run_server(port)
