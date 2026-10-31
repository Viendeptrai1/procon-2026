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


@pytest.mark.parametrize("name", ["DEV_A05", "DEV_B01", "DEV_S02"])
def test_depot_plans_valid_without_fallback(name):
    """E005: depot plans pass the simulator check every day (no fallback to the plain planner)."""
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == name)
    solver = make_solver("planner", iterations=20, depot=True)
    res = LabRunner.run_offline(solver, board, team)
    assert res.valid, res.error_message
    assert solver.depot_fallback_days == 0 and solver.fallback_days == 0


def test_depot_route_refills_at_depot():
    """A route through the depot is fuel-feasible only thanks to the refill, and the reserve keeps the
    patrol able to get back to the depot at the end of the day."""
    from src.solvers.route_planner import DepotRoutes
    # Cells on a line: 0 -- 1 (depot) -- 2 -- 3, each leg 2 steps and 1 fuel.
    d = {(a, b): abs(a - b) for a in range(4) for b in range(4)}
    legs = {a: ({b: 2 * d[a, b] for b in range(4)}, {b: d[a, b] for b in range(4)}, {}) for a in range(4)}
    args = ([0], {0: 0}, {0: 1}, 40, 0.0, [2, 3], {2: 0, 3: 1}, {2: 1, 3: 1}, set(), legs)
    r = DepotRoutes(*args, depot=1, open_at=6, tank=10, reserve=True)
    assert r.best_insertion(0, 3) is None          # 3 fuel away with 1 in the tank
    r.route[0] = [1, 3]
    r.recompute(0)
    assert r.feasible(0)                           # refilled at the depot
    ready, raw = r.info[0][0], r.info[0][1]
    assert (raw[1], ready[1]) == (2, 6)            # waits for the refuel agent
    assert r.end_state()[1][0] == 10 - 2
    r.reserve, r.tank = True, 3
    r.recompute(0)
    assert not r.feasible(0)                       # 3 - 2 = 1 fuel left, 2 needed to get back


def test_guarded_depot_never_below_plain_plan_today():
    """E005c: with guard, each day's submitted plan scores at least as well as the plan without the depot."""
    from src.core.simulator import HexudonSimulator
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_B10")
    guarded = make_solver("planner", iterations=20, depot=True, rescue=True, guard=True)
    sim = HexudonSimulator(board, team)
    sim.initialize_match(guarded.select_agent_types(board, team.agents))
    for day in range(len(board.day_steps)):
        state = sim.get_day_state()
        seen = set(guarded.collected_brands_all_match)
        plain = make_solver("planner", iterations=20)
        plain.collected_brands_all_match = set(seen)
        ref = HexudonSimulator.from_day_state(board, state).simulate_day(plain._plan(day, state, board, False))
        res = sim.simulate_day(guarded.solve_day(day, state, board, team))
        assert res.valid, res.error_message
        rank = lambda r: (len(r.brands_collected_today - seen), len(r.brands_collected_today), r.servings_collected_today)
        assert rank(res) >= rank(ref)
    assert guarded.fallback_days == 0 and guarded.depot_fallback_days == 0
