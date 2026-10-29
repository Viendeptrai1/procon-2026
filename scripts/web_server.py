#!/usr/bin/env python3
"""Lightweight HTTP server providing Web UI and REST API for Procon 2026 HEXUDON."""

from __future__ import annotations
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
from src.solvers.baseline_wait import WaitSolver
from src.solvers.greedy_bfs import GreedyBfsSolver
from src.core.simulator import HexudonSimulator
from src.lab.runner import LabRunner
from src.arena import replay as arena_replay
from urllib.parse import urlparse, parse_qs

WEB_DIR = REPO_ROOT / "web"


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class HexudonWebHandler(BaseHTTPRequestHandler):
    storage = QuestionStorage()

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
            self._send_json(maps)
            return

        if path.startswith("/api/maps/"):
            q_id = path[len("/api/maps/"):]
            try:
                board, team_config = self.storage.load_question(q_id)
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
                self._send_json(data)
            except Exception as e:
                self._send_json({"error": str(e)}, status=404)
            return

        if path.startswith("/api/arena/"):
            self._handle_arena(path)
            return

        if path == "/api/solvers":
            self._send_json(["GreedyBFS", "WaitBaseline"])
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

    def _handle_arena(self, path: str):
        """Xem lại trận đấu trường: /api/arena/runs | /api/arena/match | /api/arena/replay"""
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        try:
            if path == "/api/arena/runs":
                self._send_json(arena_replay.list_runs())
            elif path == "/api/arena/match":
                m = arena_replay.load_match(q["run"], q["match"])
                self._send_json(arena_replay.match_summary(m))
            elif path == "/api/arena/replay":
                m = arena_replay.load_match(q["run"], q["match"])
                data = arena_replay.build_replay(m, q["team"])
                if q.get("compare") and q["compare"] != q["team"]:
                    other = arena_replay.build_replay(m, q["compare"])
                    data["compare"] = {
                        "name": q["compare"], "rank": other["rank"], "agent_types": other["agent_types"],
                        "score": other["score"],
                        "days": [
                            {"positions": [[a["pos"] for a in f["agents"]] for f in d["timeline_trace"]],
                             "servings": [f["servings"] for f in d["timeline_trace"]],
                             "types": [f["types"] for f in d["timeline_trace"]]}
                            for d in other["days"]
                        ],
                    }
                self._send_json(data)
            else:
                self._send_json({"error": "không có API này"}, status=404)
        except (KeyError, FileNotFoundError, ValueError) as e:
            self._send_json({"error": str(e)}, status=404)

    def do_POST(self):
        content_len = int(self.headers.get("Content-Length", 0))
        post_body = self.rfile.read(content_len).decode("utf-8")
        payload = json.loads(post_body) if post_body else {}

        if self.path == "/api/simulate":
            question_id = payload.get("question_id")
            solver_name = payload.get("solver", "GreedyBFS")

            if not question_id:
                self._send_json({"error": "question_id is required"}, status=400)
                return

            try:
                board, team_config = self.storage.load_question(question_id)
            except Exception as e:
                self._send_json({"error": f"Failed to load map: {e}"}, status=404)
                return

            solver = GreedyBfsSolver() if solver_name == "GreedyBFS" else WaitSolver()
            sim = HexudonSimulator(board, team_config)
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
            solver_name = payload.get("solver", "GreedyBFS")
            if not question_id:
                self._send_json({"error": "question_id is required"}, status=400)
                return

            try:
                client = ProconClient()
                solver = GreedyBfsSolver() if solver_name == "GreedyBFS" else WaitSolver()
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
