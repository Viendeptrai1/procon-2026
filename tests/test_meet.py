"""E033 step 1: rendezvous refuelling (RoutePlannerSolver(meet=True))."""

import json
from pathlib import Path

import pytest

from src.core.models import ExtTraffic
from src.core.simulator import HexudonSimulator
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers.route_planner import MeetRoutes, RoutePlannerSolver

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "instances" / "case_batch" / "v3_seed0"
BASE = dict(iterations=30, depot=True, rescue=True, guard=True, depot_lam=True, starts="0:0,0:1", rollout=10,
            time_limit=1e9)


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
    board, team, tr = _load("map_seed_0/K085__mid.json")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team, traffic=tr)
    b = LabRunner.run_offline(RoutePlannerSolver(**BASE, meet=False), board, team, traffic=tr)
    assert _score(a) == _score(b)


def test_meet_start_is_appended():
    s = RoutePlannerSolver(**BASE, meet=True)
    assert s.meet_start == 2 and len(s.starts) == 3 and s.starts[2] == s.starts[0]


def test_meet_plans_are_valid_and_fit_fuel():
    """Every rendezvous plan built is checked by the simulator; on a low-fuel map some are built and kept."""
    board, team, tr = _load("map_seed_0/K085__mid.json")
    s = RoutePlannerSolver(**BASE, meet=True)
    res = LabRunner.run_offline(s, board, team, traffic=tr)
    assert res.valid, res.error_message
    built = [e for e in s.meet_log if "valid" in e]
    assert built and all(e["valid"] for e in built)


def test_compile_respects_fuel_and_day():
    board, team, _ = _load("map_seed_0/K085__mid.json")
    sim = HexudonSimulator(board, team)
    n = len(team.agents)
    sim.initialize_match([0] * (n - 1) + [1])
    ds = sim.get_day_state()
    s = RoutePlannerSolver(depot_lam=True)
    s.collected_brands_all_match = set()
    s._meet_now = True
    plan = s._plan(0, ds, board, False, meet=True)
    if plan is None:
        pytest.skip("no rendezvous plan on day 0")
    out = HexudonSimulator.from_day_state(board, ds).simulate_day(plan)
    assert out.valid, out.error_message
    assert all(sum(-a if a < 0 else 0 for a in acts) >= 0 for acts in plan)
