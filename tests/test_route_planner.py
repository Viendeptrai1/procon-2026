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


def test_beam_plans_valid_and_off_by_default():
    """E013: beam starts give valid plans every day, and beam=0 leaves the champion's routes untouched."""
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_A05")
    params = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True)
    beamed = make_solver("planner", beam=50, **params)
    res = LabRunner.run_offline(beamed, board, team)
    assert res.valid, res.error_message
    assert beamed.fallback_days == 0 and beamed.depot_fallback_days == 0
    a = LabRunner.run_offline(make_solver("planner", **params), board, team)
    b = LabRunner.run_offline(make_solver("planner", beam=0, **params), board, team)
    key = lambda r: (r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings)
    assert key(a) == key(b)


def test_beam_build_respects_steps_fuel_and_stock():
    """Beam routes fit the day and the tank, and never visit a spot more often than its stock."""
    from src.solvers.route_planner import DayRoutes
    d = {(a, b): abs(a - b) for a in range(6) for b in range(6)}
    legs = {a: ({b: 2 * d[a, b] for b in range(6)}, {b: d[a, b] for b in range(6)}, {}) for a in range(6)}
    spots = [1, 2, 3, 4, 5]
    r = DayRoutes([0, 1], {0: 0, 1: 0}, {0: 3, 1: 10}, 8, 0.0, spots, {v: v for v in spots},
                  {1: 1, 2: 2, 3: 2, 4: 2, 5: 2}, set(), legs)
    r.beam_build(10)
    for p in r.patrols:
        assert r.feasible(p)
    visits = [v for p in r.patrols for v in r.route[p]]
    assert visits.count(1) <= 1
    assert r.route[0] == [1, 2, 3]   # 3 fuel: three unit steps; patrol 1 then cannot take spot 1 again
    assert 1 not in r.route[1]


def test_single_start_is_the_champion_plan():
    """E015: starts with only the first plan gives exactly the plan of the solver without starts."""
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_A05")
    params = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, beam=20)
    key = lambda r: (r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings)
    a = LabRunner.run_offline(make_solver("planner", **params), board, team)
    b = LabRunner.run_offline(make_solver("planner", starts="0:0", **params), board, team)
    assert key(a) == key(b)


@pytest.mark.parametrize("rollout", [0, 10])
def test_multi_start_valid_and_never_below_first_plan_today(rollout):
    """E015: every day's plan is valid and, today, ranks at least as well as the first start's plan on
    new brands and brands (and also on servings when judged on today only)."""
    from src.core.simulator import HexudonSimulator
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_B01")
    params = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, beam=20)
    multi = make_solver("planner", starts="0:0,0.5:0,0:1", rollout=rollout, **params)
    sim = HexudonSimulator(board, team)
    sim.initialize_match(multi.select_agent_types(board, team.agents))
    for day in range(len(board.day_steps)):
        state = sim.get_day_state()
        seen = set(multi.collected_brands_all_match)
        first = make_solver("planner", **params)
        first.collected_brands_all_match = set(seen)
        ref = HexudonSimulator.from_day_state(board, state).simulate_day(first.solve_day(day, state, board, team))
        res = sim.simulate_day(multi.solve_day(day, state, board, team))
        assert res.valid, res.error_message
        rank = lambda r: (len(r.brands_collected_today - seen), len(r.brands_collected_today), r.servings_collected_today)
        assert rank(res)[:2] >= rank(ref)[:2]
        if not rollout:
            assert rank(res) >= rank(ref)
    assert multi.fallback_days == 0 and len(multi.start_picks) == len(board.day_steps)


def test_admit_skips_starts_that_do_not_fit():
    """E015c: when the time left is under admit x the first plan's time (here always), admit stops after the
    first plan (a skipped start, not a capped search) and the day's plan is the first start's plan."""
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_A05")
    params = dict(iterations=20, depot=True, rescue=True, guard=True, depot_lam=True, beam=20)
    key = lambda r: (r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings)
    tight = make_solver("planner", starts="0:0,0.5:0,0:1", rollout=10, admit=1e9, **params)
    a = LabRunner.run_offline(tight, board, team)
    b = LabRunner.run_offline(make_solver("planner", **params), board, team)
    assert key(a) == key(b)
    assert tight.skipped_starts == len(board.day_steps) and tight.capped_days == 0


def _complete_params():
    return dict(iterations=10, depot=True, rescue=True, guard=True, depot_lam=True, beam=10,
                starts="0:0,0.5:0,0:1", rollout=5, admit=1.25)


def test_complete_is_idle_when_every_brand_is_collected():
    """E018: extra plans run only while today's kept plan misses a brand; otherwise the match is unchanged."""
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_A05")
    key = lambda r: (r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings)
    base = LabRunner.run_offline(make_solver("planner", **_complete_params()), board, team)
    n_brands = len({s.brand for s in board.spots})
    assert base.score.cumulative_daily_types == n_brands * len(board.day_steps)
    solver = make_solver("planner", complete=4, **_complete_params())
    res = LabRunner.run_offline(solver, board, team)
    assert key(res) == key(base) and solver.extra_plans == 0


def test_complete_tries_extra_plans_when_a_brand_is_unreachable():
    """E018: a brand whose only spot is a pond cell can never be collected, so every day makes all extra plans
    (time allowing), and the plans stay valid."""
    import copy
    from src.core.models import TerrainType
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_A05")
    board = copy.deepcopy(board)
    pond = next(r * board.width + c for r in range(board.height) for c in range(board.width)
                if board.cells[r][c] == TerrainType.POND)
    extra = copy.deepcopy(board.spots[0])
    extra.pos, extra.brand = pond, max(s.brand for s in board.spots) + 1
    board.spots.append(extra)
    solver = make_solver("planner", complete=2, **_complete_params())
    res = LabRunner.run_offline(solver, board, team)
    assert res.valid, res.error_message
    assert solver.extra_plans == 2 * len(board.day_steps)
