"""Tests for proactive segmented refuel tours, MeetRoutes v2, pass-through spot awareness,
hard-brand-first fill, central refuel selection, and adaptive kappa."""

from __future__ import annotations

from src.core.hex_grid import HexGrid
from src.core.simulator import HexudonSimulator
from src.lab.instances import load_set
from src.lab.runner import LabRunner
from src.solvers import make_solver
from src.solvers.route_planner import DayRoutes, RoutePlannerSolver

BASE = dict(iterations=30, depot=True, rescue=True, guard=True, depot_lam=True, beam=20,
            starts="0:0,0.5:0", rollout=10, admit=1.25, complete=2, time_limit=1e9, seed=0)


def _score(r):
    return r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings


def test_new_flags_off_exact_parity():
    _, board, team = next(x for x in load_set("dev")[0] if x[0] == "DEV_B01")
    a = LabRunner.run_offline(RoutePlannerSolver(**BASE), board, team)
    b = LabRunner.run_offline(
        RoutePlannerSolver(**BASE, proactive_refuel=False, meet_v2=False, pick_central=False,
                           hard_brand=False, polish=False, adaptive_kappa=False,
                           complete_first=False, pass_through=False),
        board, team,
    )
    assert a.valid and b.valid
    assert _score(a) == _score(b)


def test_proactive_refuel_valid_and_raises_end_fuel():
    _, board, team = next(x for x in load_set("practice_m28")[0] if x[0] == "Q5")
    sim0 = HexudonSimulator(board, team)
    s0 = RoutePlannerSolver(iterations=40, depot=True, rescue=True, guard=True, depot_lam=True, seed=0)
    sim0.initialize_match(s0.select_agent_types(board, team.agents))
    ds = sim0.get_day_state()

    s_pro = RoutePlannerSolver(iterations=40, depot=True, rescue=True, guard=True, depot_lam=True,
                               proactive_refuel=True, seed=0)
    p0 = s0._plan(0, ds, board, depot=False, meet=False)
    p1 = s_pro._plan(0, ds, board, depot=False, meet=False)
    r0 = HexudonSimulator.from_day_state(board, ds).simulate_day(p0)
    r1 = HexudonSimulator.from_day_state(board, ds).simulate_day(p1)
    assert r0.valid and r1.valid
    assert len(r1.brands_collected_today) == len(r0.brands_collected_today)
    assert r1.servings_collected_today == r0.servings_collected_today
    f0 = sum(a["fuel"] for a in r0.timeline_trace[-1]["agents"])
    f1 = sum(a["fuel"] for a in r1.timeline_trace[-1]["agents"])
    assert f1 >= f0


def test_pass_through_counts_intermediate_spots():
    # Line 0 -> 1 -> 2, where 1 and 2 are spots of different brands; shortest path 0->2 goes through 1.
    legs = {
        0: ({0: 0, 1: 2, 2: 4}, {0: 0, 1: 1, 2: 2}, {1: (2, 0), 2: (2, 1)}),
        1: ({0: 2, 1: 0, 2: 2}, {0: 1, 1: 0, 2: 1}, {0: (5, 1), 2: (2, 1)}),
        2: ({0: 4, 1: 2, 2: 0}, {0: 2, 1: 1, 2: 0}, {1: (5, 2), 0: (5, 1)}),
    }
    spots = [1, 2]
    r_off = DayRoutes([0], {0: 0}, {0: 10}, 10, 0.0, spots, {1: 10, 2: 20}, {1: 1, 2: 1}, set(), legs, pass_through=False)
    r_off.route[0] = [2]
    r_off.recompute(0)
    assert r_off.today() == {20}

    r_on = DayRoutes([0], {0: 0}, {0: 10}, 10, 0.0, spots, {1: 10, 2: 20}, {1: 1, 2: 1}, set(), legs, pass_through=True)
    r_on.route[0] = [2]
    r_on.recompute(0)
    assert r_on.today() == {10, 20}
    _, visits = r_on.visit_sets()
    assert visits[1] == 1 and visits[2] == 1


def test_pick_central_selects_min_hex_distance_agent():
    _, board, team = next(x for x in load_set("practice_m28")[0] if x[0] == "Q2")
    s = RoutePlannerSolver(pick_central=True)
    types = s.select_agent_types(board, team.agents)
    g = HexGrid(board.width, board.height, board.cells)
    spots = [sp.pos for sp in board.spots]
    expected = min(range(len(team.agents)), key=lambda k: (sum(g.hex_distance(team.agents[k], sp) for sp in spots), -k))
    assert types.count(1) == 1
    assert types.index(1) == expected


def test_hard_brand_covers_isolated_spot():
    # Two patrols: p0 at x=0 (S=10), p1 at x=-4 (S=10). Spots: 1 at x=-1, 2 at x=-2, 3 at x=-3, 4 at x=+4.
    # Spot 4 is ONLY reachable by p0 (dist 8 from p0, dist 16 from p1).
    # Normal cheapest fills p0 with spot 1 (cost 2) first, leaving p0 unable to reach spot 4 (2+10=12>10) -> 3 brands.
    # hard_first sees spot 4 has only 1 feasible patrol (p0) and locks it in first -> p0 gets 4, p1 gets 1,2,3 -> 4 brands!
    pos = {0: 0, 10: -4, 1: -1, 2: -2, 3: -3, 4: 4}
    legs = {}
    for a, xa in pos.items():
        st = {b: 2 * abs(xa - xb) for b, xb in pos.items()}
        fu = {b: abs(xa - xb) for b, xb in pos.items()}
        legs[a] = (st, fu, {})
    spots = [1, 2, 3, 4]
    r_norm = DayRoutes([0, 1], {0: 0, 1: 10}, {0: 20, 1: 20}, 10, 0.0, spots, {v: v for v in spots},
                       {v: 1 for v in spots}, set(), legs)
    r_norm.fill(hard_first=False)
    r_hard = DayRoutes([0, 1], {0: 0, 1: 10}, {0: 20, 1: 20}, 10, 0.0, spots, {v: v for v in spots},
                       {v: 1 for v in spots}, set(), legs)
    r_hard.fill(hard_first=True)
    assert r_hard.today() == {1, 2, 3, 4}
    assert len(r_hard.today()) > len(r_norm.today())


def test_full_stack_valid_on_stress_and_m28():
    params = dict(BASE, proactive_refuel=True, meet=True, meet_v2=True, pass_through=True,
                  rollout_meet=True, adaptive_kappa=True, complete_first=True, hard_brand=True, pick_central=True)
    for set_name, name in (("dev", "DEV_S02"), ("practice_m28", "Q1")):
        _, board, team = next(x for x in load_set(set_name)[0] if x[0] == name)
        s = make_solver("planner", **params)
        res = LabRunner.run_offline(s, board, team)
        assert res.valid, f"{name}: {res.error_message}"
        assert s.fallback_days == 0
