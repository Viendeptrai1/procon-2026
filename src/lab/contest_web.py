"""Run the existing competition CLI from the local web interface."""

from __future__ import annotations

import json
import subprocess
import sys
from collections import deque
from pathlib import Path
from threading import Lock, Thread
from uuid import UUID

from requests import RequestException

from .live import LIVE_PROGRESS_PREFIX, LIVE_RESULT_PREFIX, board_score_ceilings, official_team_score
from .practice_web import server_name


def parse_contest_id(value) -> int | str:
    if type(value) is int and 0 < value <= 2**53 - 1:
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text.isascii() and text.isdigit() and len(text) <= 16:
            return parse_contest_id(int(text))
        if len(text) == 36:
            try:
                if str(UUID(text)) == text:
                    return text
            except ValueError:
                pass
    raise ValueError("Nhập ID trận dạng số hoặc game_id dạng UUID.")


def contest_match(client, match_id: int):
    match = next((m for m in client.get_matches() if str(m.get("id")) == str(match_id)), None)
    if not match or match.get("is_practice") is not False:
        raise ValueError("ID này không phải trận thi đấu mà tài khoản hiện tại nhìn thấy.")
    questions = sorted(client.get_questions(match_id), key=lambda q: q.get("order") or 0)
    return {
        "id": match_id, "name": match.get("name") or str(match_id), "server": server_name(client),
        "questions": [{"id": q["id"], "name": q.get("name") or q["id"]} for q in questions if q.get("id")],
    }


def contest_game(client, game_id: str):
    status, state = client.game_state(game_id)
    if status != 200 or not isinstance(state, dict):
        raise ValueError(f"Không đọc được câu thi đấu này (HTTP {status}). Kiểm tra ID, server và tài khoản.")
    if str(client.team_id) not in (state.get("teams") or {}):
        raise ValueError("Tài khoản hiện tại không nằm trong câu thi đấu này.")

    status, board = client.game_board(game_id)
    mode = board.get("is_practice") if status == 200 and isinstance(board, dict) else None
    if mode is True:
        raise ValueError("Đây là câu luyện tập. Mở trang Luyện tập để chạy.")
    if mode is not False:
        # /board may be withheld during agent selection. Verify the game against the team manager
        # instead of treating a bare ID as proof: practice IDs can also be resolved from the token.
        competitions = (match for match in client.get_matches() if match.get("is_practice") is False)
        if not any(str(q.get("id")) == game_id for match in competitions for q in client.get_questions(match["id"])):
            raise ValueError("Chưa xác nhận được chế độ thi của UUID này. Dùng ID trận dạng số hoặc kiểm tra lại khi server mở câu.")

    phase = state.get("status")
    name = "Câu thi đấu"
    game = {"id": game_id, "name": name, "server": server_name(client), "status": phase,
            "questions": [{"id": game_id, "name": game_id}]}
    if phase == "finished":
        try:
            code, result = client.game_result(game_id)
        except RequestException:
            return game
        score = official_team_score(result, client.team_id) if code == 200 else None
        if score is not None:
            game["result"] = {"id": game_id, "name": name, "score": score,
                              "ceilings": board_score_ceilings(board) if status == 200 else None}
    return game


class ContestRun:
    """Own one CLI process and keep a bounded log for polling from the browser."""

    def __init__(self, repo: Path, gate: Lock, results_path: Path | None = None):
        self.repo = repo
        self.gate = gate
        self._results_path = results_path
        self._lock = Lock()
        self._process = None
        self._state = {"status": "idle"}
        self._lines = deque(maxlen=160)
        self._results = {}
        self._progress = {}
        if results_path is not None:
            try:
                saved = json.loads(results_path.read_text(encoding="utf-8"))
                target = parse_contest_id(saved["target_id"])
                results = {row["id"]: row for row in saved["results"]
                           if isinstance(row.get("id"), str) and isinstance(row.get("score"), dict)}
                if results:
                    self._results.update(results)
                    self._state = {"status": "finished", "target_id": target, "restored": True}
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass

    def snapshot(self):
        with self._lock:
            return {**self._state, "lines": list(self._lines), "results": list(self._results.values()),
                    "progress": list(self._progress.values())}

    def start(self, target: int | str) -> bool:
        if not self.gate.acquire(blocking=False):
            return False
        command = [sys.executable, "-X", "utf8", "-u", str(self.repo / "scripts" / "run_lab.py"),
                   "play", "--web-events", "--match" if isinstance(target, int) else "-g", str(target)]
        with self._lock:
            self._lines.clear()
            self._results.clear()
            self._progress.clear()
            self._state = {"status": "running", "target_id": target}
            try:
                self._process = subprocess.Popen(command, cwd=self.repo, stdout=subprocess.PIPE,
                                                 stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
                Thread(target=self._watch, args=(self._process,), daemon=True).start()
            except (OSError, RuntimeError):
                if self._process is not None:
                    self._process.terminate()
                    self._process = None
                self._state["status"] = "failed"
                self.gate.release()
                raise
        return True

    def _watch(self, process):
        with process.stdout as output:
            for line in output:
                with self._lock:
                    if line.startswith(LIVE_PROGRESS_PREFIX):
                        try:
                            progress = json.loads(line[len(LIVE_PROGRESS_PREFIX):])
                            game_id = progress["id"]
                            if progress["phase"] == "finished":
                                self._progress.pop(game_id, None)
                            else:
                                self._progress[game_id] = progress
                        except (ValueError, TypeError, KeyError):
                            pass
                        continue
                    if line.startswith(LIVE_RESULT_PREFIX):
                        try:
                            result = json.loads(line[len(LIVE_RESULT_PREFIX):])
                            if isinstance(result.get("id"), str) and isinstance(result.get("score"), dict):
                                self._results[result["id"]] = result
                        except (ValueError, AttributeError):
                            pass
                        continue
                    self._lines.append(line.rstrip()[:1000])
        code = process.wait()
        with self._lock:
            stopped = self._state["status"] == "stopping"
            self._state.update(status="stopped" if stopped else ("finished" if code == 0 else "failed"), exit_code=code)
            self._progress.clear()
            if self._results and self._results_path is not None:
                snapshot = {"target_id": self._state["target_id"], "results": list(self._results.values())}
                temporary = self._results_path.with_suffix(".tmp")
                try:
                    self._results_path.parent.mkdir(parents=True, exist_ok=True)
                    temporary.write_text(json.dumps(snapshot), encoding="utf-8")
                    temporary.replace(self._results_path)
                except OSError as exc:
                    self._lines.append(f"Could not save contest results locally: {exc}")
            self._process = None
            self.gate.release()

    def stop(self):
        with self._lock:
            process = self._process
            if process is not None and process.poll() is None:
                self._state["status"] = "stopping"
                process.terminate()
            return process

    def close(self):
        process = self.stop()
        if process is not None:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
