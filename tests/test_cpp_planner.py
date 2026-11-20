"""Tests for the multi-threaded C++17 solver (`cpp_planner`)."""

from __future__ import annotations

import pytest

from src.lab.instances import load_set
from src.lab.runner import LabRunner
from src.solvers import make_solver


@pytest.mark.parametrize("set_name,qname", [
    ("dev", "DEV_A01"),
    ("dev", "DEV_B01"),
    ("dev", "DEV_S02"),
    ("practice_m28", "Q1"),
    ("practice_m28", "Q5"),
])
def test_cpp_planner_valid_no_fallback(set_name, qname):
    _, board, team = next(x for x in load_set(set_name)[0] if x[0] == qname)
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=1,
                         pick_mode="central", seed=0)
    res = LabRunner.run_offline(solver, board, team)
    assert res.valid, f"{qname}: {res.error_message}"
    assert solver.fallback_days == 0
    assert len(solver.day_telemetry) == len(board.day_steps)


def test_cpp_planner_rollout_pick_mode():
    _, board, team = next(x for x in load_set("practice_m28")[0] if x[0] == "Q2")
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=1,
                         pick_mode="rollout", kind_time=2.0, seed=0)
    res = LabRunner.run_offline(solver, board, team)
    assert res.valid, res.error_message
    assert solver.fallback_days == 0
    assert res.score.distinct_types == 32
    assert res.score.cumulative_daily_types >= 315
