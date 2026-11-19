"""E031: adaptive operator choice, record-to-record acceptance, regret-2 insertion, string removal."""

import json
import random
from pathlib import Path

import pytest

from src.core.models import ExtTraffic
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers import route_planner as rp
from src.solvers.route_planner import RoutePlannerSolver

CASES = Path(__file__).resolve().parents[1] / "data" / "instances" / "case_batch" / "v3_seed0"
BASE = dict(iterations=40, depot=True, rescue=True, guard=True, depot_lam=True, beam=50, starts="0:0",
            time_limit=1e9)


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
    board, team, tr = _load("map_seed_0/K049__quiet.json")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team, traffic=tr)
    b = LabRunner.run_offline(RoutePlannerSolver(**BASE, alns=False, regret=False), board, team, traffic=tr)
    assert _score(a) == _score(b)


def test_alns_valid_deterministic_and_logged():
    board, team, tr = _load("map_seed_0/K069__heavy.json")
    s1 = RoutePlannerSolver(**BASE, alns=True, regret=True)
    r1 = LabRunner.run_offline(s1, board, team, traffic=tr)
    r2 = LabRunner.run_offline(RoutePlannerSolver(**BASE, alns=True, regret=True), board, team, traffic=tr)
    assert r1.valid and _score(r1) == _score(r2)
    w = [e["weights"] for e in s1.alns_log if "weights" in e]
    assert w and all(len(x) == 4 and min(x) >= 0.05 for x in w)


def test_regret_is_used(monkeypatch):
    board, team, tr = _load("map_seed_0/K069__heavy.json")
    calls = {"n": 0}
    orig = rp.DayRoutes.fill

    def fill(self):
        calls["n"] += bool(getattr(self, "regret", False))
        return orig(self)
    monkeypatch.setattr(rp.DayRoutes, "fill", fill)
    LabRunner.run_offline(RoutePlannerSolver(**BASE, alns=True, regret=True), board, team, traffic=tr)
    assert calls["n"] > 0


def test_string_removal_drops_consecutive_visits():
    r = object.__new__(rp.DayRoutes)
    r.patrols = [0, 1]
    r.route = {0: [1, 2, 3, 4, 5, 6], 1: [7, 8, 9]}
    r.leg = lambda a, b: (0, 0, abs(a - b))
    r.recompute = lambda p: None
    r.force_op = 3
    r.ruin(random.Random(0))
    for p, orig in ((0, [1, 2, 3, 4, 5, 6]), (1, [7, 8, 9])):
        kept = r.route[p]
        gone = [v for v in orig if v not in kept]
        if gone:  # the removed visits form one run of the original route
            i = orig.index(gone[0])
            assert orig[i:i + len(gone)] == gone
    assert sum(map(len, r.route.values())) < 9
