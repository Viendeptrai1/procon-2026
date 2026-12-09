"""Match control, restart, settings, demo load and local HTTP regressions without a BTC connection."""

import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import requests

from scripts.contest_server import Handler, ThreadingHTTPServer
from src.core.models import BoardConfig, TeamConfig
from src.infra.client import ProconClient
from src.lab import contest
from src.lab.fake_server import FakeServer
from src.solvers import make_solver


def test_two_overlapping_games_stop_and_refresh(tmp_path, monkeypatch):
    app = contest.Contest(tmp_path)
    app.observe_stagger = 0.0
    app.client = SimpleNamespace(team_id=58)
    app.matches = [{"id": 14, "is_practice": False}]
    entered = threading.Barrier(3)
    release = threading.Event()
    calls = []

    class Client:
        team_id = 58

        def get_questions(self, _):
            return [{"id": g, "order": i} for i, g in enumerate(["a", "b", "pending"])]

        def game_state(self, gid):
            if gid == "pending":
                return 200, {"status": "pending", "selection_opens_in": 42.0}
            return 200, {
                "status": "in_progress",
                "day": 0,
                "day_deadline_in": 25.0,
                "teams": {
                    "58": {"types_selected": True, "distinct_types": [1, 2], "total_servings": 5, "days_submitted": 0}
                },
            }

    def play(c, g, mode):
        calls.append(g["id"])
        entered.wait(8)
        release.wait(8)
        g.update(result={"ranking": []}, status="finished")

    monkeypatch.setattr(app, "_client_copy", Client)
    monkeypatch.setattr(app, "_play", play)
    try:
        app.select(14)
        app.arm(14)
        entered.wait(8)
        app.arm(14)
        app.arm(14, "a")
        for _ in range(3):
            st = app.state()
            assert len(st["games"]) == 3
            by_gid = {g["id"]: g for g in st["games"]}
            assert by_gid["a"]["playing"] is True
            assert by_gid["b"]["playing"] is True
            assert by_gid["pending"]["playing"] is False
            assert by_gid["pending"]["deadline"] is not None
        app.stop()
        assert sorted(app.running) == ["a", "b"]
        assert sorted(calls) == ["a", "b"]
        assert not app.state()["auto"]
        assert not any(g["armed"] for g in app.state()["games"])
    finally:
        release.set()
        app.generation.set()


def test_arm_and_disarm_single_game_after_observe_creates_run(tmp_path, monkeypatch):
    """Regression: observing an open game creates g['run'], which must NOT block arming it."""
    app = contest.Contest(tmp_path)
    app.client = SimpleNamespace(team_id=58)
    app.matches = [{"id": 14, "is_practice": False}]
    app.match_id = 14
    g = app.games["g1"] = contest.row("g1", "Q01")
    g["status"] = "pending"
    g["run"] = "20261203_110000_live_abc"

    app.arm(14, "g1")
    assert g["armed"] is True
    assert app.state()["games"][0]["playing"] is False

    app.disarm(14, "g1")
    assert g["armed"] is False


def test_observer_detects_restarted_game_after_finished(tmp_path, monkeypatch):
    """If BTC restarts a finished game under the same game_id (Mock loops or contest reset),
    the observer must stay alive, clear stale finished state, and auto-join the new round."""
    app = contest.Contest(tmp_path)
    app.client = SimpleNamespace(team_id=58)
    app.matches = [{"id": 14, "is_practice": False}]
    phase = {"status": "finished", "startsAt": 1000.0}
    saw_finished = threading.Event()
    joined_restarted = threading.Event()

    class Client:
        team_id = 58

        def get_questions(self, _):
            return [{"id": "q1", "name": "Q01", "order": 1}]

        def game_state(self, _gid):
            if phase["status"] == "finished":
                return 200, {"status": "finished", "day": 7}
            return 200, {"status": "selecting_agents", "day": -1, "selection_deadline_in": 45.0}

        def game_config(self, _gid):
            return 200, {
                "startsAt": phase["startsAt"],
                "map": {"width": 3, "height": 1, "cells": [[0, 1, 0]]},
                "daySteps": [2],
                "agents": [0],
            }

        def game_result(self, _gid):
            saw_finished.set()
            return 200, {"ranking": ["58"], "detail": {"58": {"distinct_types": 0}}}

    def fake_play(_c, g, _mode):
        joined_restarted.set()
        phase["status"] = "finished"
        g.update(result={"ranking": ["58"], "detail": {"58": {"distinct_types": 16}}}, status="finished")

    monkeypatch.setattr(app, "_client_copy", Client)
    monkeypatch.setattr(app, "_play", fake_play)
    orig_wait = threading.Event.wait
    monkeypatch.setattr(threading.Event, "wait", lambda self, timeout=None: orig_wait(self, min(timeout or 0.02, 0.02)))
    try:
        app.select(14)
        app.arm(14)
        assert saw_finished.wait(3)
        # Wait briefly for finished state to publish
        time.sleep(0.05)
        assert app.state()["games"][0]["status"] == "finished"

        # Now BTC restarts the same game_id into selecting_agents!
        phase["startsAt"] = 2000.0
        phase["status"] = "selecting_agents"
        assert joined_restarted.wait(3)
    finally:
        app.generation.set()


def test_rejoin_preserves_confirmed_plan(tmp_path, monkeypatch):
    data = json.loads(
        next((Path(__file__).parents[1] / "data/mock").glob("Q18_*")).read_text()
    )["data"]
    board = BoardConfig.from_dict(data)
    board.day_seconds = [8] * len(board.day_steps)
    clock = [10000.0]
    server = FakeServer(
        board,
        TeamConfig(game_id="g", agents=data["teams"][0]["agents"]),
        clock=lambda: clock[0],
        selection_seconds=1,
    )
    server.team_id = 58
    clock[0] += 1
    actions = [[-board.day_steps[0]] for _ in data["teams"][0]["agents"]]
    assert server.game_submit("g", 0, actions)[0] == 200
    app = contest.Contest(tmp_path)
    g = contest.row("g", "Q18")
    g["day"] = 0
    folder = app._directory(g, "live", 58, server.game_config("g")[1])
    (folder / "events.jsonl").write_text(
        json.dumps(
            dict(
                kind="submit", day=0, ok=True, label="main", t=clock[0], actions=actions
            )
        )
        + "\n"
    )

    def sleep(sec):
        clock[0] += max(0.01, sec)

    real = contest.TrackedMatch
    monkeypatch.setattr(
        contest,
        "TrackedMatch",
        lambda *a, **kw: real(*a, **kw, clock=lambda: clock[0], sleep=sleep),
    )
    monkeypatch.setattr(contest, "make_solver", lambda *a, **kw: make_solver("wait"))
    app._play(server, g, "live")
    assert g["run"] == folder.name
    assert g["total_days"] == len(board.day_steps)
    assert g["result"]["ranking"] == ["58"]
    assert [day for _, day in server.submissions].count(0) == 1


def test_hydrate_from_disk_recovers_ack_in_observe_mode(tmp_path):
    app = contest.Contest(tmp_path)
    g = contest.row("g1", "Q01")
    g["day"] = 2
    folder = tmp_path / "runs" / "20261203_110000_live_test"
    folder.mkdir(parents=True)
    (folder / "config.json").write_text(
        json.dumps({"daySteps": [10, 10, 10, 10], "map": {"width": 20, "height": 18}, "agents": [1, 2, 3]})
    )
    (folder / "events.jsonl").write_text(
        "\n".join([
            json.dumps({"kind": "select_types", "status": 200, "body": {"ok": True}, "types": [0, 0, 1]}),
            json.dumps({"kind": "submit", "day": 2, "ok": True, "label": "main", "t": 12345.0}),
        ]) + "\n"
    )
    app._hydrate_from_disk(g, folder)
    assert g["total_days"] == 4
    assert g["map_size"] == "20×18"
    assert g["agent_count"] == 3
    assert g["types_selected"] is True
    assert g["types"] == [0, 0, 1]
    assert g["ack"] == "main"
    assert g["ack_at"] == 12345.0


def test_flaky_demo_recovers_and_finishes(tmp_path, monkeypatch):
    repo_root = Path(__file__).parents[1]
    app = contest.Contest(tmp_path)
    app.demo_catalog, app._demo_aliases = contest._scan_demo_catalog(repo_root)
    monkeypatch.setattr(app, "check", lambda: {"load_ms": 1.0})
    monkeypatch.setattr(contest, "make_solver", lambda *a, **kw: make_solver("wait"))

    # Use fast FakeServer clock via monkeypatch on TrackedMatch & FakeServer.
    data = json.loads(next((repo_root / "data/mock").glob("Q18_*")).read_text())["data"]
    board = BoardConfig.from_dict(data)
    board.day_seconds = [2.0] * len(board.day_steps)
    clock = [5000.0]

    def sleep(sec):
        clock[0] += max(0.01, sec)

    server = FakeServer(
        board,
        TeamConfig(game_id="fake-1", agents=data["teams"][0]["agents"]),
        clock=lambda: clock[0],
        selection_seconds=1.0,
    )
    flaky = contest.FlakyDemoProxy(server)
    g = contest.row("fake-1", "Q18 · Flaky")
    real = contest.TrackedMatch
    monkeypatch.setattr(
        contest,
        "TrackedMatch",
        lambda *a, **kw: real(*a, **kw, clock=lambda: clock[0], sleep=sleep),
    )
    app._play(flaky, g, "fake")
    assert g["status"] == "finished"
    assert g["types_selected"] is True
    assert g["result"]["ranking"] == ["58"]


def test_manager_endpoints_auto_resignin_on_401():
    client = ProconClient(
        base_url="https://example.invalid",
        account="u",
        password="p",
        token="expired",
        team_id=58,
    )
    resp_401 = MagicMock(status_code=401)
    resp_200 = MagicMock(status_code=200)
    resp_200.json.return_value = {"data": [{"id": 14, "name": "Mock"}]}
    client.session.get = MagicMock(side_effect=[resp_401, resp_200])
    client.signin = MagicMock(side_effect=lambda: setattr(client, "token", "fresh"))

    matches = client.get_matches()
    assert matches == [{"id": 14, "name": "Mock"}]
    assert client.signin.call_count == 1


def test_local_http_is_read_only_until_armed_and_supports_settings(tmp_path):
    app = contest.Contest(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.controller = app
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        st = requests.get(url + "/api/state").json()
        assert st["connected"] is False
        assert "password" not in json.dumps(st["env"]).replace("has_password", "")
        assert "token" not in json.dumps(st["env"]).replace("has_token", "")
        assert requests.get(url + "/.env").status_code == 404
        assert (
            requests.post(
                url + "/api/check", json={}, headers={"Origin": "https://example.org"}
            ).status_code
            == 403
        )
        assert requests.post(url + "/api/auto", json={"match_id": 1}).status_code == 400
        assert (
            requests.post(url + "/api/settings", json={"margin": 4.5, "max_threads": 2}).status_code
            == 200
        )
        assert app.margin == 4.5
        assert app.max_threads == 2
        assert requests.post(url + "/api/settings", json={"margin": 99}).status_code == 400
        app.match_id = 1
        app.matches = [{"id": 1, "is_practice": True}]
        with pytest.raises(ValueError):
            app.arm(1)
        assert not app.auto and not app.running
    finally:
        server.shutdown()
        server.server_close()


def test_web_ui_contract_dom_ids_and_offline_readiness():
    """Every DOM ID referenced in app.js must exist in index.html, and zero external URLs/CDNs may be loaded."""
    import re

    web_dir = Path(__file__).parents[1] / "web" / "contest"
    html = (web_dir / "index.html").read_text(encoding="utf-8")
    css = (web_dir / "styles.css").read_text(encoding="utf-8")
    js = (web_dir / "app.js").read_text(encoding="utf-8")

    html_ids = set(re.findall(r'\bid="([^"]+)"', html))
    js_ids = set(re.findall(r'\$\("([^"]+)"\)', js))
    assert not (js_ids - html_ids), f"Missing DOM IDs in index.html: {sorted(js_ids - html_ids)}"

    for name, text in (("index.html", html), ("styles.css", css), ("app.js", js)):
        urls = [u for u in re.findall(r"https?://[^\s\"'<>)]+", text) if "192.168" not in u and "https://..." not in u]
        assert not urls, f"External URLs found in {name}: {urls}"



def test_static_assets_and_real_saved_runs_http():
    """Verify static assets, DOM IDs/routes consistency, and reading real full-day & late-join runs."""
    import re

    repo_root = Path(__file__).parents[1]
    html = (repo_root / "web/contest/index.html").read_text(encoding="utf-8")
    js = (repo_root / "web/contest/app.js").read_text(encoding="utf-8")
    srv = (repo_root / "scripts/contest_server.py").read_text(encoding="utf-8")

    ids_in_html = set(re.findall(r'\bid="([^"]+)"', html))
    ids_in_js = set(re.findall(r'\$\("([^"]+)"\)', js))
    assert not (ids_in_js - ids_in_html)

    api_calls = set(re.findall(r'\b(?:api|mutate)\("([a-z0-9-]+)', js))
    srv_routes = set(re.findall(r'"/api/([a-z0-9-]+)"', srv))
    assert not (api_calls - srv_routes)

    app = contest.Contest(repo_root)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.controller = app
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        for asset in ("/", "/styles.css", "/app.js"):
            r = requests.get(url + asset)
            assert r.status_code == 200 and len(r.content) > 500
        st = requests.get(url + "/api/state").json()
        assert len(st["demo_catalog"]) >= 8

        # Check real saved full-day live run if present in repo
        full_run = repo_root / "runs/20261201_214324_2dd1ab59"
        if full_run.is_dir():
            detail = requests.get(url + "/api/run", params={"id": full_run.name}).json()
            assert detail["team_id"] == 58
            assert detail["config"]["map"]["width"] > 0
            rep = requests.get(url + "/api/replay", params={"id": full_run.name, "day": 0}).json()
            assert len(rep["positions"]) > 1
            assert len(rep["fuels"]) == len(rep["positions"])
            assert len(rep["steps"]) == len(rep["positions"])
            assert rep["plan_label"] in ("main", "safe", "wait")

        # Check real saved late-join live run if present in repo
        late_run = repo_root / "runs/20261201_214302_f06e9b26"
        if late_run.is_dir():
            detail = requests.get(url + "/api/run", params={"id": late_run.name}).json()
            assert any(e["kind"] == "selection_missed" for e in detail["events"])
            assert any(e["kind"] == "finished" for e in detail["events"])
    finally:
        server.shutdown()
        server.server_close()


def test_state_reports_champion_label_commit_and_dirty_flag(tmp_path):
    from scripts.run_lab import CHAMPION, CHAMPION_LABEL

    root = Path(__file__).resolve().parents[1]
    app = contest.Contest(root)
    champ = app.state()["champion"]
    assert CHAMPION_LABEL in champ["label"] and champ["is_champion"] is True
    assert champ["solver"] == CHAMPION[0] and champ["params"] == CHAMPION[1]
    assert champ["commit"]  # the repo is a git checkout
    assert champ["dirty"] in (True, False)
    # Outside a git checkout the dashboard still serves state, without commit information.
    outside = contest.champion_info(tmp_path)
    assert CHAMPION_LABEL in outside["label"] and outside["commit"] is None


def test_connect_rejects_sign_in_without_team_id(tmp_path, monkeypatch):
    app = contest.Contest(tmp_path)

    def signin(self, account=None, password=None):
        self.token, self.team_id = "jwt", None
        return {"token": "jwt"}

    monkeypatch.delenv("PROCON_TEAM_ID", raising=False)
    monkeypatch.setattr(ProconClient, "signin", signin)
    monkeypatch.setattr(ProconClient, "get_matches", lambda self: [])
    with pytest.raises(ValueError, match="mã đội"):
        app.connect({"base_url": "https://btc.example.vn", "account": "team", "password": "pw"})
    assert app.client is None


def test_signin_keeps_env_team_id_when_response_has_none(monkeypatch):
    monkeypatch.setenv("PROCON_TEAM_ID", "77")
    client = ProconClient(base_url="https://btc.example.vn", account="team", password="pw")
    response = MagicMock(status_code=200)
    response.json.return_value = {"token": "jwt"}
    monkeypatch.setattr(client.session, "post", lambda *a, **k: response)
    client.signin()
    assert client.token == "jwt" and client.team_id == 77


def test_dashboard_solver_choice_drives_the_main_solver_and_is_recorded(tmp_path, monkeypatch):
    """The dashboard offers champion / v5.2.1 / v5.1 / v5.0; a choice reaches the main solver, v5.0 loads the frozen
    engine through lib_path, an unknown key is refused, and the state shows which one is selected."""
    from scripts.run_lab import CHAMPION, SOLVER_CHOICES

    assert list(SOLVER_CHOICES) == ["champion", "v521", "v51", "v53a", "v50"]
    assert SOLVER_CHOICES["champion"][1:] == CHAMPION
    app = contest.Contest(tmp_path)
    st = app.state()
    assert st["solver_key"] == "champion" and st["champion"]["is_champion"] is True
    assert [c["key"] for c in st["solver_choices"]] == list(SOLVER_CHOICES)

    made = []
    monkeypatch.setattr(contest, "make_solver", lambda name, **kw: made.append((name, kw)) or make_solver("wait"))
    monkeypatch.setattr("scripts.final_arena.ensure_local_rival_lib", lambda: "/tmp/libhex_engine_v50.dylib")
    monkeypatch.setattr(contest, "frozen_engine_lib", lambda name, commit: f"/tmp/libhex_engine_{name}.dylib")
    app.configure({"solver": "v51"})
    st = app.state()
    assert st["solver_key"] == "v51" and st["champion"]["is_champion"] is False and st["engine"] == "unchecked"
    contest.make_main("v50")
    contest.make_main("v521")
    assert made[0] == ("cpp_planner", {"lib_path": "/tmp/libhex_engine_v50.dylib"})
    assert made[1] == ("cpp_planner", SOLVER_CHOICES["v521"][2])
    contest.make_main("v53a")
    v53a = {k: v for k, v in SOLVER_CHOICES["v53a"][2].items() if k != "engine"}
    assert made[2] == ("cpp_planner", {**v53a, "lib_path": "/tmp/libhex_engine_v53a.dylib"})
    with pytest.raises(ValueError):
        app.configure({"solver": "v9"})
    assert app.solver_key == "v51"
