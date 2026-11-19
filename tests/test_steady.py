"""E034 step 1: steadier choice between the day's plans (RoutePlannerSolver(steady=True))."""

import json
from pathlib import Path

import pytest

from src.core.models import ExtTraffic
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers.route_planner import RoutePlannerSolver

CASES = Path(__file__).resolve().parents[1] / "data" / "instances" / "case_batch" / "v3_seed0"
BASE = dict(iterations=30, depot=True, rescue=True, guard=True, depot_lam=True, starts="0:0,0.5:0,0:1",
            rollout=10, time_limit=1e9)


def _load(rel):
    path = CASES / rel
    if not path.exists():
        pytest.skip(f"{path} not checked out")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    board, team = _board_team(data)
    return board, team, (ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None)


def _score(r):
    return r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings


def test_off_is_unchanged():
    board, team, tr = _load("map_seed_0/K049__quiet.json")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team, traffic=tr)
    b = LabRunner.run_offline(RoutePlannerSolver(**BASE, steady=False), board, team, traffic=tr)
    assert _score(a) == _score(b)


def test_beats_rule():
    s = RoutePlannerSolver(steady=True, steady_margin=0.01)
    assert s._beats((1, 10, 0), (0, 99, 999))          # more new brands
    assert not s._beats((0, 10, 1000), (0, 11, 0))     # fewer brands
    assert s._beats((0, 10, 101), (0, 10, 100))         # +1% servings
    assert not s._beats((0, 10, 100.5), (0, 10, 100))  # below the margin


def test_steady_match_valid_and_logged():
    board, team, tr = _load("map_seed_0/K069__heavy.json")
    s = RoutePlannerSolver(**BASE, steady=True)
    res = LabRunner.run_offline(s, board, team, traffic=tr)
    assert res.valid, res.error_message
    picks = [e["pick"] for e in s.steady_log if "pick" in e]
    assert len(picks) == len(board.day_steps)
    assert all(e["carry"] in ("invalid", "worse_today", "lost", "kept") for e in s.steady_log if "carry" in e)


def test_refit_pads_to_day():
    board, team, _ = _load("map_seed_0/K069__heavy.json")
    from src.core.simulator import HexudonSimulator
    sim = HexudonSimulator(board, team)
    sim.initialize_match([0] * len(team.agents))
    ds = sim.get_day_state()
    S = board.day_steps[0]
    s = RoutePlannerSolver()
    out = s._refit([[-3] for _ in team.agents], ds, board, S)
    assert out == [[-S] for _ in team.agents]
