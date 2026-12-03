import json

import pytest

from src.lab.contest_history import ContestHistory


def append_event(directory, **event):
    with (directory / "events.jsonl").open("a") as stream:
        stream.write(json.dumps(event) + "\n")


def test_legacy_runs_and_pending_sessions(tmp_path):
    new = tmp_path / "session1"
    old = tmp_path / "20260701_120000_fake_abc"
    legacy_live = tmp_path / "20260701_120100_deadbeef"
    new.mkdir()
    old.mkdir()
    legacy_live.mkdir()
    (tmp_path / "benchmark").mkdir()
    (new / "contest.json").write_text(json.dumps({
        "mode": "live", "name": "Q04", "game_id": "abc123", "team_id": 15,
    }))
    append_event(old, kind="finished", result={"ranking": ["91"], "detail": {"91": {"total_servings": 5}}})
    append_event(legacy_live, kind="select_types", status=200, types=[0, 1], body={"ok": True, "team_id": "58"})
    append_event(legacy_live, kind="day_done", day=0, final="main", score=[2, 2, 5])
    append_event(
        legacy_live,
        kind="finished",
        result={
            "ranking": ["58"],
            "detail": {"58": {"distinct_types": 2, "cumulative_daily_types": 2, "total_servings": 5}},
        },
    )
    history = ContestHistory(tmp_path)
    assert history.list() == [
        {"id": new.name, "name": "Q04", "mode": "live"},
        {"id": legacy_live.name, "name": legacy_live.name, "mode": "live"},
        {"id": old.name, "name": old.name, "mode": "fake"},
    ]
    assert history.detail(new.name) == {
        "id": new.name, "name": "Q04", "mode": "live", "team_id": 15, "game_id": "abc123",
        "config": None, "events": [],
    }
    assert history.detail(old.name)["team_id"] is None
    assert history.detail(legacy_live.name)["team_id"] == 58

    summaries = {row["id"]: row for row in history.list_summaries()}
    assert summaries[legacy_live.name]["rank"] == 1
    assert summaries[legacy_live.name]["days_done"] == 1
    assert summaries[legacy_live.name]["main_days"] == 1
    assert summaries[legacy_live.name]["score"]["total_servings"] == 5


def test_partial_writes_and_public_events(tmp_path):
    directory = tmp_path / "r"
    directory.mkdir()
    log = directory / "events.jsonl"
    append_event(directory, kind="select_types", status=200, types=[0], body={"valid": False, "token": "secret"})
    with log.open("ab") as stream:
        stream.write(b'{"kind":"network_error","error":"secret"')
    history = ContestHistory(tmp_path)
    detail = history.detail("r")
    assert detail["events"] == [{"kind": "select_types", "types": [0], "status": 200, "ok": False}]
    with log.open("ab") as stream:
        stream.write(b"}\n")
    append_event(directory, kind="day_done", safe={"score": [1, 1, 2]}, main={"error": "secret", "secs": 2})
    append_event(directory, kind="submit", day=0, ok=True, body={"token": "secret"}, actions=[[3]])
    current = history.detail("r")
    assert len(current["events"]) == 4
    assert current["events"][2]["main"] == {"secs": 2, "has_error": True}
    assert current["events"][-1] == {"kind": "submit", "day": 0, "ok": True}
    assert "secret" not in json.dumps(current)


def test_replay_uses_latest_acknowledged_actions_and_real_day_snapshot(tmp_path):
    directory = tmp_path / "r"
    directory.mkdir()
    (directory / "config.json").write_text(json.dumps({
        "map": {"width": 3, "height": 1, "cells": [[0, 1, 0]]}, "spots": [],
        "daySteps": [2, 2], "agents": [0], "fuelLimits": 5,
    }))
    append_event(directory, kind="day_open", day=1, agents=[[0, 1, 2]], traffics={"1": 1}, seen=[])
    append_event(directory, kind="submit", day=1, label="safe", ok=True, actions=[[-2]])
    append_event(directory, kind="submit", day=1, label="main", ok=False, actions=[[2]])
    history = ContestHistory(tmp_path)
    r_safe = history.replay("r", 1)
    assert r_safe["positions"] == [[1], [1], [1]]
    assert r_safe["fuels"] == [[2], [2], [2]]
    assert r_safe["plan_label"] == "safe"
    assert len(r_safe["steps"]) == 3

    append_event(directory, kind="submit", day=1, label="main", ok=True, actions=[[2]])
    r_main = history.replay("r", 1)
    assert r_main["positions"] == [[1], [1], [2]]
    assert r_main["fuels"] == [[2], [2], [0]]
    assert r_main["plan_label"] == "main"
    assert r_main["score"] == [0, 0, 0]
    for day in (0, -1, 2):
        with pytest.raises(ValueError):
            history.replay("r", day)


def test_refuses_traversal_and_symlinked_artifacts(tmp_path):
    root = tmp_path / "archive"
    root.mkdir()
    secret = tmp_path / "private"
    secret.mkdir()
    (root / "link").symlink_to(secret, target_is_directory=True)
    run = root / "r"
    run.mkdir()
    (secret / "sensitive.jsonl").write_text('{"kind":"submit","ok":true}\n')
    (run / "events.jsonl").symlink_to(secret / "sensitive.jsonl")
    history = ContestHistory(root)
    assert history.list() == []
    assert history.list_summaries() == []
    for run_id in ("../private", ".", "..", str(secret), "link", "r", "r/../r", "bad\\path"):
        with pytest.raises(FileNotFoundError):
            history.detail(run_id)
