"""Route planner (E003b): plans are valid, never fall back, and inherit the champion's agent types."""

import pytest

from src.lab.instances import load_set
from src.lab.runner import LabRunner
from src.solvers import make_solver


@pytest.mark.parametrize("name", ["DEV_A01", "DEV_B01", "DEV_S02"])
def test_planner_valid_without_fallback(name):
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == name)
    solver = make_solver("planner")
    res = LabRunner.run_offline(solver, board, team)
    assert res.valid, res.error_message
    assert solver.fallback_days == 0


def test_planner_uses_champion_agent_types():
    _, board, team = load_set("dev")[0][0]
    champion = make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")
    assert make_solver("planner").select_agent_types(board, team.agents) == champion.select_agent_types(board, team.agents)
