"""Exercise the local browser-to-practice flow without contacting the organizer."""

import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

from scripts import web_server
from src.lab import contest_web
from src.core.models import BoardConfig, TeamConfig
from src.core.simulator import HexudonSimulator
from src.lab.practice_web import PracticeRun


class PracticeClient:
    base_url = "https://practice.example"
    team_id = 1

    def __init__(self):
        self.calls = []
        self.board = BoardConfig.from_dict({
            "map": {"cells": [[0, 0], [0, 0]]}, "daySteps": [4, 5],
            "daySeconds": [30, 45], "is_practice": True,
            "spots": [{"pos": 1, "brand": 7, "stocks": 1}, {"pos": 2, "brand": 7, "stocks": 1},
                      {"pos": 3, "brand": 8, "stocks": 1}],
        })
        self.team = TeamConfig(game_id="question:1", agents=[0])
        self.sim = HexudonSimulator(self.board, self.team)
        self.resume = threading.Event()

    def ensure_authenticated(self):
        return "test-token"

    def get_matches(self):
        return [{"id": 1, "name": "Practice", "is_practice": True},
                {"id": 2, "name": "Competition", "is_practice": False}]

    def get_questions(self, match_id):
        if match_id == 2:
            return [{"id": "contest-question", "name": "Thi Q1", "order": 1}]
        assert match_id == 1
        return [{"id": "question", "name": "Q01", "order": 1}]

    def format_game_id(self, question_id):
        return f"{question_id}:1"

    def get_board(self, game_id, *, require_practice=False):
        assert game_id == self.team.game_id
        assert require_practice
        return self.board

    def get_config(self, game_id):
        return self.team

    def practice_reset(self, game_id):
        self.calls.append(("reset", game_id))
        return {"ok": True}

    def select_agent_types(self, game_id, types):
        self.sim.initialize_match(types)
        self.calls.append(("types", types))
        return {"ok": True}

    def get_day(self, game_id):
        if self.sim.current_day == 1:
            assert self.resume.wait(timeout=3)
        return self.sim.get_day_state()

    def submit_actions(self, game_id, day, actions, is_practice=True):
        assert game_id == self.team.game_id and is_practice
        self.sim.simulate_day(actions)
        self.calls.append(("submit", day, actions))
        return {"ok": True}

    def get_score(self, game_id):
        self.calls.append(("score", game_id))
        return {"total_servings": 0}

    def get_practice_replay(self, game_id):
        assert game_id == self.team.game_id
        return 200, {"days": [{"day": 0, "teams": [
            {"team_id": 99, "types": 19, "servings": 25, "submitted": True},
            {"team_id": "1", "types": 2, "servings": 3, "submitted": True, "kinds": [0]},
        ]}]}


@pytest.fixture
def practice_server(monkeypatch):
    client = PracticeClient()
    monkeypatch.setattr(web_server, "ProconClient", lambda: client)

    class Handler(web_server.HexudonWebHandler):
        practice = PracticeRun()
        contest = contest_web.ContestRun(web_server.REPO_ROOT, practice.gate)

    with web_server.ThreadedHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", client
        finally:
            client.resume.set()
            Handler.contest.close()
            server.shutdown()
            worker.join()


def request(base, path, payload=None, **headers):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data, {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)


def wait_until(base, predicate):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        _, state = request(base, "/api/practice/run")
        if predicate(state):
            return state
        time.sleep(.02)
    pytest.fail(f"Run did not reach expected state: {state}")


def test_practice_run_lists_remote_questions_and_reports_each_submission(practice_server):
    base, client = practice_server
    assert request(base, "/api/practice/matches") == (
        200, {"server": "practice.example", "matches": [{"id": 1, "name": "Practice"}]},
    )
    assert request(base, "/api/practice/questions?match_id=1") == (200, {"questions": [{"id": "question", "name": "Q01"}]})
    _, solvers = request(base, "/api/practice/solvers")
    assert {"cpp_planner", "e019", "e033"} <= {solver["key"] for solver in solvers}

    payload = {"match_id": 1, "question_id": "question", "solver": "wait", "reset": True}
    assert request(base, "/api/practice/run", payload)[0] == 202
    state = wait_until(base, lambda result: len(result["days"]) == 1 or result["status"] == "failed")
    assert state["status"] == "running" and state["total_days"] == 2
    assert state["patrols"] == 1
    assert state["days"][0]["types"] == 0 and state["days"][0]["servings"] == 0
    assert request(base, "/api/practice/run", payload)[0] == 409
    client.resume.set()

    state = wait_until(base, lambda result: result["status"] != "running")
    assert state["status"] == "finished" and state["score"] == {"total_servings": 0}
    assert state["days"][0]["official"] and state["days"][0]["types"] == 2 and state["days"][0]["servings"] == 3
    assert "official" not in state["days"][1] and state["days"][1]["servings"] == 0
    assert client.calls == [("reset", "question:1"), ("types", [0]), ("submit", 0, [[-4]]),
                            ("submit", 1, [[-5]]), ("score", "question:1")]


def test_practice_checks_board_before_reset(practice_server):
    base, client = practice_server
    client.board.is_practice = False
    payload = {"match_id": 1, "question_id": "question", "solver": "wait", "reset": True}
    assert request(base, "/api/practice/run", payload)[0] == 202
    state = wait_until(base, lambda result: result["status"] != "running")
    assert state["status"] == "failed" and client.calls == []


@pytest.mark.parametrize("solver", ["e019", "e033"])
def test_python_presets_finish_from_the_web(practice_server, solver):
    base, client = practice_server
    client.resume.set()
    payload = {"match_id": 1, "question_id": "question", "solver": solver, "reset": True}
    assert request(base, "/api/practice/run", payload)[0] == 202
    state = wait_until(base, lambda result: result["status"] != "running")
    assert state["status"] == "finished", state
    assert [day["day"] for day in state["days"]] == [1, 2]


def test_practice_config_reads_the_board_and_computes_ceiling_without_reset(practice_server):
    base, client = practice_server
    client.board.spots[0].max_stocks = 2
    code, cfg = request(base, "/api/practice/config?match_id=1&question_id=question")
    assert code == 200
    assert cfg["question"] == "Q01" and cfg["team_id"] == 1 and cfg["agents"] == 1
    assert cfg["day_steps"] == [4, 5] and cfg["day_seconds"] == [30, 45]
    assert cfg["ceilings"] == {"distinct_types": 2, "cumulative_daily_types": 4, "total_servings": 8}
    assert cfg["patrols"] == 1 and cfg["servings_by_patrols"] == [0, 6]
    assert cfg["score"] == {"total_servings": 0}
    assert cfg["day_results"] == [{"day": 1, "types": 2, "servings": 3, "official": True}]
    assert client.calls == [("score", "question:1")]


def test_run_needs_a_local_request_and_explicit_reset(practice_server):
    base, client = practice_server
    payload = {"match_id": 1, "question_id": "question", "solver": "wait"}
    assert request(base, "/api/practice/run", payload)[0] == 400
    assert request(base, "/api/practice/run", {**payload, "reset": True}, Origin="https://example.org")[0] == 403
    assert client.calls == []


def test_contest_page_checks_match_and_controls_the_cli(practice_server, monkeypatch):
    base, client = practice_server
    with urllib.request.urlopen(base + "/contest/", timeout=5) as page:
        html = page.read().decode("utf-8")
        assert 'id="contest-id"' in html and 'id="contest-results"' in html
        assert 'id="contest-progress"' in html
    assert request(base, "/api/contest/match?match_id=1")[0] == 400
    assert request(base, "/api/contest/match?match_id=2") == (
        200, {"id": 2, "name": "Competition", "server": "practice.example",
              "questions": [{"id": "contest-question", "name": "Thi Q1"}]},
    )
    assert request(base, "/api/contest/run", {"match_id": 2})[0] == 400
    assert client.calls == []

    spawn = subprocess.Popen
    progress = {"phase": "waiting", "day": 7, "total_days": 10, "deadline": 1234,
                "final": "main", "solver_seconds": .52}

    def offline_runner(args, **kwargs):
        assert args[-4:] == ["play", "--web-events", "--match", "2"]
        command = (
            "import time\n"
            "from scripts.run_lab import _web_game_progress\n"
            f"_web_game_progress('contest-question', 'Thi Q1', {progress!r})\n"
            "print('waiting for game')\n"
            "time.sleep(20)"
        )
        return spawn([sys.executable, "-X", "utf8", "-u", "-c", command], **kwargs)

    monkeypatch.setattr(contest_web.subprocess, "Popen", offline_runner)
    assert request(base, "/api/contest/run", {"match_id": 2, "live": True})[0] == 202
    practice = {"match_id": 1, "question_id": "question", "solver": "wait", "reset": True}
    assert request(base, "/api/practice/run", practice)[0] == 409
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        _, state = request(base, "/api/contest/run")
        if state["lines"][-1:] == ["waiting for game"]:
            break
        time.sleep(.02)
    else:
        pytest.fail("CLI log was not available in the web status")
    assert state["progress"] == [{"id": "contest-question", "name": "Thi Q1", **progress}]
    assert request(base, "/api/contest/stop", {})[0] == 200
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        _, state = request(base, "/api/contest/run")
        if state["status"] == "stopped":
            break
        time.sleep(.02)
    else:
        pytest.fail("Contest runner did not stop")
    assert state["progress"] == []


def test_contest_accepts_bare_uuid_and_blocks_finished_games(practice_server, monkeypatch):
    base, client = practice_server
    game_id = "ea9f6a92-a657-471b-83ac-8bb3d20271ea"
    state = {"status": "finished", "teams": {"1": {}}}
    client.game_state = lambda game: (200, state) if game == game_id else (404, {})
    client.game_board = lambda _: (200, {"is_practice": False, "daySteps": [10, 20], "spots": [
        {"pos": 1, "brand": 4, "stocks": 2}, {"pos": 2, "brand": 4, "stocks": 3},
        {"pos": 3, "brand": 8, "stocks": 1},
    ]})
    metrics = {"distinct_types": 1, "cumulative_daily_types": 2, "total_servings": 5,
               "cumulative_response_time": 0, "missed_selection": True}
    official_result = {"ranking": [8, "1"], "detail": {"1": metrics}}
    client.game_result = lambda _: (200, official_result)
    ceilings = {"distinct_types": 2, "cumulative_daily_types": 4, "total_servings": 12}
    code, game = request(base, f"/api/contest/match?id={game_id}")
    assert code == 200 and game["id"] == game_id and game["status"] == "finished"
    assert game["result"] == {"id": game_id, "name": "Câu thi đấu", "score": {"rank": 2, "teams": 2, **metrics},
                              "ceilings": ceilings}

    spawned = []
    spawn = subprocess.Popen

    def offline_runner(args, **kwargs):
        spawned.append(args[-4:])
        command = (
            "from scripts.run_lab import _web_game_result\n"
            "print('ok')\n"
            f"_web_game_result({game_id!r}, 'Câu thi đấu', {official_result!r}, 1, {ceilings!r})"
        )
        return spawn([sys.executable, "-X", "utf8", "-c", command], **kwargs)

    monkeypatch.setattr(contest_web.subprocess, "Popen", offline_runner)
    payload = {"id": game_id, "live": True}
    assert request(base, "/api/contest/run", payload)[0] == 400
    assert spawned == []
    state["status"] = "in_progress"
    assert request(base, "/api/contest/run", payload)[0] == 202
    assert spawned == [["play", "--web-events", "-g", game_id]]
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        _, run = request(base, "/api/contest/run")
        if run["status"] in ("finished", "failed"):
            break
        time.sleep(.02)
    assert run["status"] == "finished", run["lines"]
    assert run["lines"][-1] == "ok"
    assert run["results"] == [game["result"]]
