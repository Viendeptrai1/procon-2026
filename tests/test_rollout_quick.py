"""E035: the rollout's quick planner can get the rendezvous plan and beam starts."""

import json
from pathlib import Path

import pytest

from src.core.models import ExtTraffic
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers.route_planner import RoutePlannerSolver

CASES = Path(__file__).resolve().parents[1] / "data" / "instances" / "case_batch" / "v3_seed0"
BASE = dict(iterations=30, depot=True, rescue=True, guard=True, depot_lam=True, starts="0:0,0:1", rollout=10,
            meet=True, time_limit=1e9)


def _load(rel):
    path = CASES / rel
    if not path.exists():
        pytest.skip(f"{path} not checked out")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    board, team = _board_team(data)
    return board, team, (ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None)


def _score(r):
    return r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings


def test_quick_kwargs():
    assert "meet" not in RoutePlannerSolver(rollout=40).quick_kwargs()
    kw = RoutePlannerSolver(rollout=100, rollout_meet=True, rollout_beam=50).quick_kwargs()
    assert kw["iterations"] == 100 and kw["meet"] and kw["starts"] == "0:0" and kw["beam"] == 50
    q = RoutePlannerSolver(**kw)
    assert q.meet_start == 1


def test_off_is_unchanged():
    board, team, tr = _load("map_seed_0/K085__mid.json")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team, traffic=tr)
    b = LabRunner.run_offline(RoutePlannerSolver(**BASE, rollout_meet=False, rollout_beam=0), board, team, traffic=tr)
    assert _score(a) == _score(b)


@pytest.mark.parametrize("extra", [{"rollout_meet": True}, {"rollout_meet": True, "rollout_beam": 20}])
def test_match_valid(extra):
    board, team, tr = _load("map_seed_0/K085__mid.json")
    res = LabRunner.run_offline(RoutePlannerSolver(**BASE, **extra), board, team, traffic=tr)
    assert res.valid, res.error_message
