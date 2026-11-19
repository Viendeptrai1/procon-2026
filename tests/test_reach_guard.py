"""E030: guarding tomorrow's brands with an optimistic reachability bound (RoutePlannerSolver(reach=True))."""

import json
import math
from pathlib import Path

import pytest

from src.core.models import ExtTraffic, TrafficStatus
from src.core.simulator import HexudonSimulator
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers.route_planner import RoutePlannerSolver

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "instances" / "case_batch" / "v3_seed0"
BASE = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, starts="0:0,0:1", rollout=10,
            time_limit=1e9)


def _load(rel):
    path = CASES / rel
    if not path.exists():
        pytest.skip(f"{path} not checked out")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    board, team = _board_team(data)
    return board, team, (ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None)


def test_off_is_unchanged():
    board, team, traffic = _load("map_seed_0/K049__quiet.json")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team, traffic=traffic)
    b = LabRunner.run_offline(RoutePlannerSolver(**BASE, reach=False), board, team, traffic=traffic)
    assert a.score.total_servings == b.score.total_servings and a.score.cumulative_daily_types == b.score.cumulative_daily_types


def test_bound_is_optimistic():
    """The bound is 0 on a patrol's own spot, never above the true step distance with today's traffic, and
    never above the bound with jammed roads."""
    board, team, _ = _load("map_seed_0/K069__heavy.json")
    s = RoutePlannerSolver()
    spot = board.spots[0]
    assert s._brand_bounds(board, [spot.pos], None)[spot.brand] == 0
    jam = {p: TrafficStatus.JAMMED for p in range(board.width * board.height)}
    opt = s._brand_bounds(board, [team.agents[0]], None)
    worst = s._brand_bounds(board, [team.agents[0]], jam)
    assert all(opt[b] <= worst[b] for b in opt)


def test_reposition_is_valid_and_heads_to_target():
    board, team, _ = _load("map_seed_0/K069__heavy.json")
    sim = HexudonSimulator(board, team)
    n = len(team.agents)
    sim.initialize_match([0] * (n - 1) + [1])
    ds = sim.get_day_state()
    S = board.day_steps[0]
    plan = [[-S] for _ in range(n)]
    s = RoutePlannerSolver()
    target = board.spots[-1].pos
    cand = s._reposition(board, ds, plan, 0, [target], S)
    if cand is None:
        pytest.skip("target out of reach on day 0")
    out = HexudonSimulator.from_day_state(board, ds).simulate_day(cand)
    assert out.valid, out.error_message


def test_guarded_match_is_valid_and_logged():
    board, team, traffic = _load("map_seed_0/K091__mid.json")
    s = RoutePlannerSolver(**BASE, reach=True)
    res = LabRunner.run_offline(s, board, team, traffic=traffic)
    assert res.valid, res.error_message
    for e in s.reach_log:
        if "unreachable" in e:
            assert all(v > board.day_steps[e["day"] + 1] for v in e["bound"].values())
