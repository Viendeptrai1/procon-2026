"""Practice server discovery and the local web runner's current run."""

from __future__ import annotations

import logging
from subprocess import CalledProcessError
from threading import Lock, Thread
from urllib.parse import urlsplit

import requests

from .runner import LabRunner
from ..core.models import AgentKind
from ..solvers import make_solver, solver_labels


E019_PARAMS = {
    "iterations": 200, "depot": True, "rescue": True, "guard": True, "depot_lam": True,
    "beam": 200, "starts": "0:0,0.5:0,0:1,0:0m", "rollout": 40, "admit": 1.25,
    "mobile_gate": 1.3, "complete": 8,
}
PRACTICE_PRESETS = {"e019": E019_PARAMS, "e033": {**E019_PARAMS, "meet": True}}


def practice_solvers():
    labels = {"greedy": "Greedy BFS", "cpp_planner": "C++ v4.5", "e019": "E019 · Python", "e033": "E033 · Python"}
    for key, name in solver_labels().items():
        labels.setdefault(key, name)
    return [{"key": key, "name": name} for key, name in labels.items()]


def make_practice_solver(key: str):
    if key in PRACTICE_PRESETS:
        return make_solver("planner", **PRACTICE_PRESETS[key])
    return make_solver(key)


def practice_matches(client):
    return [
        {"id": match["id"], "name": match.get("name") or str(match["id"])}
        for match in client.get_matches()
        if match.get("is_practice") is True
    ]


def practice_questions(client, match_id: int):
    if not any(str(match["id"]) == str(match_id) for match in practice_matches(client)):
        raise ValueError("Chọn một trận luyện tập từ danh sách của server.")
    questions = sorted(client.get_questions(match_id), key=lambda question: question.get("order") or 0)
    return [
        {"id": str(question["id"]), "name": question.get("name") or str(question["id"])}
        for question in questions if question.get("id") and ":" not in str(question["id"])
    ]


def _practice_question(client, match_id: int, question_id: str):
    question = next((q for q in practice_questions(client, match_id) if q["id"] == question_id), None)
    if question is None:
        raise ValueError("Đề đã chọn không nằm trong trận luyện tập này.")
    return question


def _board_info(board, team):
    days = len(board.day_steps)
    stocks = [spot.max_stocks for spot in board.spots]
    return {
        "width": board.width, "height": board.height, "agents": len(team.agents), "total_days": days,
        "day_steps": board.day_steps, "day_seconds": board.day_seconds,
        "fuel": board.fuel_limits, "spots": len(board.spots), "stock_per_day": sum(stocks),
        "selection_seconds": board.agent_selection_time_limit,
        "busy_threshold": board.busy_threshold, "jammed_threshold": board.jammed_threshold,
        "ceilings": board.score_ceilings(),
        "servings_by_patrols": [days * sum(min(stock, patrols) for stock in stocks) for patrols in range(len(team.agents) + 1)],
    }


def _replay_summary(client, game_id: str):
    try:
        status, replay = client.get_practice_replay(game_id)
    except (requests.RequestException, ValueError):
        return [], None
    if status != 200 or not isinstance(replay, dict):
        return [], None
    scores = []
    patrols = None
    for day in replay.get("days") or []:
        team = next((t for t in (day.get("teams") or [])
                     if str(t.get("team_id")) == str(client.team_id) and t.get("submitted")), None)
        if not team:
            continue
        kinds = team.get("kinds")
        if patrols is None and isinstance(kinds, list) and kinds and all(kind in (AgentKind.PATROL, AgentKind.REFUEL) for kind in kinds):
            patrols = kinds.count(AgentKind.PATROL)
        if all(type(value) is int for value in (day.get("day"), team.get("types"), team.get("servings"))):
            scores.append({"day": day["day"] + 1, "types": team["types"], "servings": team["servings"], "official": True})
    return sorted(scores, key=lambda row: row["day"]), patrols


def practice_config(client, match_id: int, question_id: str):
    question = _practice_question(client, match_id, question_id)
    game_id = client.format_game_id(question_id)
    board = client.get_board(game_id, require_practice=True)
    team = client.get_config(game_id)
    try:
        score = client.get_score(game_id)
    except (requests.RequestException, ValueError):
        score = None  # An untouched practice board may have no result yet.
    days, patrols = _replay_summary(client, game_id) if score else ([], None)
    return {**_board_info(board, team), "question": question["name"], "team_id": client.team_id, "score": score,
            "day_results": days, "patrols": patrols}


def server_name(client) -> str:
    return urlsplit(client.base_url).hostname or ""


def practice_error(exc: Exception) -> str:
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return f"Server luyện tập trả HTTP {exc.response.status_code}. Kiểm tra kết nối, quyền và trạng thái đề."
    if isinstance(exc, requests.RequestException):
        return "Không kết nối được server luyện tập. Kiểm tra mạng và PROCON_BASE_URL."
    if isinstance(exc, (FileNotFoundError, CalledProcessError)):
        return "Không nạp được solver. Với C++ cần compiler phù hợp hoặc thư viện đã biên dịch. Chi tiết ở terminal."
    if isinstance(exc, ValueError):
        if str(exc) == "Account and password are required to sign in.":
            return "Thiếu tài khoản luyện tập. Cấu hình .env hoặc khởi động web với --env-file."
        return str(exc)
    return "Không hoàn tất được lượt chạy. Xem chi tiết ở terminal."


class PracticeRun:
    """Keep at most one mutation of the practice board running from this web server."""

    def __init__(self):
        self.gate = Lock()
        self._lock = Lock()
        self._state = {"status": "idle", "days": []}

    def snapshot(self):
        with self._lock:
            return self._state.copy()

    def _progress(self, phase: str, **data):
        if phase == "selecting":
            data = _board_info(data["board"], data["team"])
        with self._lock:
            if phase == "accepted":
                data["days"] = [*self._state["days"], data.copy()]
            self._state.update(phase=phase, **data)

    def start(self, *, match_id, question_id, solver_key, client_factory, solver_factory):
        if not self.gate.acquire(blocking=False):
            return False
        with self._lock:
            self._state = {"status": "running", "phase": "connecting", "days": [], "solver": solver_key}
        worker = Thread(target=self._run, args=(match_id, question_id, solver_key, client_factory, solver_factory),
                        daemon=True)
        try:
            worker.start()
        except RuntimeError:
            self.gate.release()
            with self._lock:
                self._state.update(status="failed", error="Không khởi động được lượt chạy.")
            raise
        return True

    def _run(self, match_id, question_id, solver_key, client_factory, solver_factory):
        try:
            client = client_factory()
            question = _practice_question(client, match_id, question_id)
            self._progress("preparing", question=question["name"], question_id=question_id,
                           team_id=client.team_id, server=server_name(client))
            solver = solver_factory(solver_key)
            result = LabRunner.run_online(solver, client, question_id, verbose=False,
                                          practice_only=True, progress=self._progress)
            self._progress("reading_replay")
            replay, _ = _replay_summary(client, result["game_id"])
            official = {row["day"]: row for row in replay}
            with self._lock:
                days = [{**row, **official.get(row["day"], {})} for row in self._state["days"]]
                self._state.update(status="finished", score=result["score_data"],
                                   solve_time=result["total_response_time"], days=days)
        except Exception as exc:
            error = practice_error(exc)
            logging.getLogger(__name__).warning("Practice run failed (%s): %s", type(exc).__name__, error)
            with self._lock:
                self._state.update(status="failed", error=error)
        finally:
            self.gate.release()
