"""E028: choosing agent kinds by playing the match (RoutePlannerSolver(kinds_rollout=True))."""

import json
import time
from pathlib import Path

import pytest

from src.core.models import AgentKind, ExtTraffic
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers.greedy_bfs import GreedyBfsSolver
from src.solvers.route_planner import RoutePlannerSolver

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "instances" / "case_batch" / "v3_seed0"
# a deterministic planner (fixed rounds, no time cut, no starts) so two runs can be compared bit for bit
DET = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, time_limit=1e9)


def _load(rel):
    path = CASES / rel
    if not path.exists():
        pytest.skip(f"{path} not checked out")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    board, team = _board_team(data)
    return board, team, (ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None)


def _play(solver, board, team, traffic):
    res = LabRunner.run_offline(solver, board, team, traffic=traffic)
    return res, [(d.servings_collected_today, sorted(d.brands_collected_today)) for d in res.day_results]


def test_no_finished_day_keeps_rule_and_matches_baseline():
    """(a)+(d): with a budget too small to finish a day, the rule's kinds G are kept and the whole match is
    the same as the solver without kinds_rollout."""
    board, team, traffic = _load("map_seed_0/K049__quiet.json")
    base, base_days = _play(RoutePlannerSolver(**DET), board, team, traffic)
    s = RoutePlannerSolver(**DET, kinds_rollout=True, kinds_budget=1e-6)
    res, days = _play(s, board, team, traffic)
    G = GreedyBfsSolver.select_agent_types(GreedyBfsSolver(refuel_policy="need"), board, team.agents)
    assert s.kinds_info["h"] == 0 and s.kinds_info["kinds"] == G
    assert res.valid and days == base_days
    assert (res.score.distinct_types, res.score.cumulative_daily_types, res.score.total_servings) == \
           (base.score.distinct_types, base.score.cumulative_daily_types, base.score.total_servings)


def test_chosen_rule_kinds_match_baseline_and_probes_do_not_leak():
    """(a)+(f): after a real selection the solver's own state is untouched; if it keeps G, the match equals
    the baseline bit for bit."""
    board, team, traffic = _load("map_seed_0/K049__quiet.json")
    s = RoutePlannerSolver(**DET, kinds_rollout=True, kinds_budget=4 / board.agent_selection_time_limit)
    kinds = s.select_agent_types(board, team.agents)
    assert s.collected_brands_all_match == set()
    assert not getattr(s, "road_stays", {})
    assert not getattr(s, "_legs_cache", {})
    if kinds == s.kinds_info["kinds_rule"]:
        base, base_days = _play(RoutePlannerSolver(**DET), board, team, traffic)
        res, days = _play(RoutePlannerSolver(**DET, kinds_rollout=True,
                                             kinds_budget=4 / board.agent_selection_time_limit), board, team, traffic)
        assert days == base_days


def test_finalists_share_planner_and_horizon():
    """(c): at most 3 finalists, G among them, all scored on the same number of finished days."""
    board, team, _ = _load("map_seed_0/K069__heavy.json")
    s = RoutePlannerSolver(**DET, kinds_rollout=True, kinds_budget=6 / board.agent_selection_time_limit)
    s.select_agent_types(board, team.agents)
    info = s.kinds_info
    fin = info["finalists"]
    assert 1 <= len(fin) <= 3
    assert info["kinds_rule"] in [f["kinds"] for f in fin]
    assert info["kinds"] in [f["kinds"] for f in fin]
    if info["h"]:
        assert all(f["score"] is not None and len(f["score"]) == 3 for f in fin)
        best = max(f["score"] for f in fin)
        assert next(f["score"] for f in fin if f["kinds"] == info["kinds"]) == best


def test_no_refuel_agent_plays_valid_match():
    """(b): with no refuel agent the depot / rescue / mobile branches stay off and every day is valid."""
    board, team, traffic = _load("map_seed_0/K069__heavy.json")
    s = RoutePlannerSolver(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, beam=50,
                           starts="0:0,0:0m", rollout=10, mobile_gate=1.3, time_limit=2.0)
    s.select_agent_types = lambda b, a: [int(AgentKind.PATROL)] * len(a)
    res = LabRunner.run_offline(s, board, team, traffic=traffic)
    assert res.valid, res.error_message
    assert res.total_days == len(board.day_steps)


def test_selection_time_within_budget():
    """(e): the whole selection stays within kinds_budget * agent_selection_time_limit (+5%)."""
    board, team, _ = _load("map_seed_null/K012__heavy.json")
    budget = 3.0
    s = RoutePlannerSolver(**DET, kinds_rollout=True, kinds_budget=budget / board.agent_selection_time_limit)
    t0 = time.perf_counter()
    s.select_agent_types(board, team.agents)
    took = time.perf_counter() - t0
    assert took <= budget * 1.05 + 0.25, took
