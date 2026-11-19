"""E032: three-station refuel schedules for the moving refuel agent (RoutePlannerSolver(multi_stop=3))."""

import json
from pathlib import Path

import pytest

from src.core.models import ExtTraffic
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers.route_planner import RoutePlannerSolver

CASES = Path(__file__).resolve().parents[1] / "data" / "instances" / "case_batch" / "v3_seed0"
BASE = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, starts="0:0,0:0m",
            rollout=10, mobile_gate=1.3, time_limit=1e9)


def _load(rel):
    path = CASES / rel
    if not path.exists():
        pytest.skip(f"{path} not checked out")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    board, team = _board_team(data)
    return board, team, (ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None)


def _score(res):
    return res.score.distinct_types, res.score.cumulative_daily_types, res.score.total_servings


def test_off_is_unchanged():
    board, team, tr = _load("map_seed_0/K085__mid.json")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team, traffic=tr)
    b = LabRunner.run_offline(RoutePlannerSolver(**BASE, multi_stop=0), board, team, traffic=tr)
    assert _score(a) == _score(b)


def test_three_stations_tried_and_valid():
    """K085 has days longer than 1.3 tanks: three-station schedules are built, with distinct stations
    in a sweep, and the match stays valid."""
    board, team, tr = _load("map_seed_0/K085__mid.json")
    s = RoutePlannerSolver(**BASE, multi_stop=3)
    res = LabRunner.run_offline(s, board, team, traffic=tr)
    assert res.valid, res.error_message
    assert s.multi_log, "no three-station schedule was tried"
    for e in s.multi_log:
        assert len(set(e["stations"])) == 3
