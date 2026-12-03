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


def test_cpp_planner_multi_team_and_dijkstra_central():
    from src.lab.instances import load_traffic
    _, board, team = next(x for x in load_set("dev_tr")[0] if x[0] == "DEVTR_B01_heavy")
    tr = load_traffic("dev_tr")["DEVTR_B01_heavy"]
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=2,
                         pick_mode="dijkstra_central", traffic_mode="auto", seed=0)
    res = LabRunner.run_offline(solver, board, team, traffic=tr)
    assert res.valid, res.error_message
    assert solver.fallback_days == 0
    assert solver._detected_multi is True
    assert res.score.distinct_types == 16
    assert res.score.cumulative_daily_types == 112


def test_cpp_planner_live_match_fake_server():
    import copy
    from src.lab.fake_server import FakeServer
    from src.lab.live import LiveMatch

    _, board, team = next(x for x in load_set("mock")[0] if x[0] == "Q18")
    b = copy.deepcopy(board)
    b.day_seconds = [2.5] * len(b.day_steps)
    t_now = [0.0]

    def clock() -> float:
        return t_now[0]

    def sleep(dt: float) -> None:
        t_now[0] += max(0.0, dt)

    server = FakeServer(b, team, selection_seconds=0.5, clock=clock)
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=1,
                         pick_mode="central", traffic_mode="auto", seed=0)
    safe = make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")
    lm = LiveMatch(server, b.game_id, 58, solver, safe, margin=0.2, poll=0.1,
                   clock=clock, sleep=sleep, out=lambda _: None)
    summary = lm.play()
    detail = summary["result"]["detail"]["58"]
    assert server.types is not None
    assert detail["distinct_types"] == 16
    assert detail["cumulative_daily_types"] == 112
    assert detail["total_servings"] > 0
    assert all(d["final"] == "main" for d in summary["days"].values())


def test_cpp_planner_detects_multi_team_on_rejoin_and_selection():
    from src.core.models import AgentKind, AgentState, DayState

    _, board, team = next(x for x in load_set("mock")[0] if x[0] == "Q18")
    solver = make_solver("cpp_planner", threads=2, pick_mode="rollout", traffic_mode="auto", seed=0)

    # 1. Rejoining mid-match (day > 0) with empty road_stays and smooth roads must still detect others!
    ds = DayState(
        day=3,
        ends_at=0.0,
        agents=[AgentState(id=i, kind=AgentKind.PATROL, pos=p, fuel=board.fuel_limits)
                for i, p in enumerate(team.agents)],
        traffics={},
        others=[{"team_id": 99, "agents": []}],
    )
    assert solver._resolve_multi_team(3, ds, board) is True

    # 2. select_agent_types on a non-practice multi-player board passes is_multi=1 in auto mode
    captured = {}
    orig_ser = solver._serialize_request

    def spy_ser(*args, **kwargs):
        captured["is_multi"] = kwargs.get("is_multi")
        return orig_ser(*args, **kwargs)

    solver._serialize_request = spy_ser
    solver.kind_time = 0.2
    board.is_practice = False
    board.players = 46
    types = solver.select_agent_types(board, team.agents)
    assert len(types) == len(team.agents)
    assert captured.get("is_multi") is True
