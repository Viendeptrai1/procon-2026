"""E029: judging the day's plans as a pool (RoutePlannerSolver(judge=True))."""

import json
from pathlib import Path

import pytest

from src.core.models import ExtTraffic
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers.route_planner import RoutePlannerSolver

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "instances" / "case_batch" / "v3_seed0"
BASE = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, starts="0:0,0.5:0,0:1",
            rollout=10, time_limit=1e9)


def _load(rel):
    path = CASES / rel
    if not path.exists():
        pytest.skip(f"{path} not checked out")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    board, team = _board_team(data)
    return board, team, (ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None)


def _key(res):
    return (res.score.distinct_types, res.score.cumulative_daily_types, res.score.total_servings)


def test_off_is_unchanged():
    board, team, traffic = _load("map_seed_0/K049__quiet.json")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team, traffic=traffic)
    b = LabRunner.run_offline(RoutePlannerSolver(**BASE, judge=False), board, team, traffic=traffic)
    assert _key(a) == _key(b)


def test_pool_is_judged_on_a_common_horizon():
    board, team, traffic = _load("map_seed_0/K049__quiet.json")
    s = RoutePlannerSolver(**BASE, judge=True, judge_days=2)
    res = LabRunner.run_offline(s, board, team, traffic=traffic)
    assert res.valid, res.error_message
    D = len(board.day_steps)
    assert len(s.judge_log) == D - 1                       # every day but the last
    for e in s.judge_log:
        assert e["depth"] == min(2, D - 1 - e["day"])      # ample time: all plans played the full horizon
        assert 1 <= e["pool"] <= 3 and e["scen"] == 2
        assert e["today_c2"] <= e["best_today_c2"]


def test_no_time_falls_back_to_today():
    board, team, traffic = _load("map_seed_0/K049__quiet.json")
    s = RoutePlannerSolver(**{**BASE, "time_limit": 0.005}, judge=True, judge_frac=0.0)
    res = LabRunner.run_offline(s, board, team, traffic=traffic)
    assert res.valid, res.error_message
    assert all(e["depth"] == 0 for e in s.judge_log)
