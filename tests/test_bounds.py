"""E004 bounds: hand-checkable cases and validity against the simulator."""

import pytest

from src.core.models import BoardConfig, TeamConfig
from src.core.simulator import HexudonSimulator
from src.lab.bounds import bounds, max_visits


def test_max_visits():
    assert max_visits([2, 4], 3, first_cost=4) == 0
    assert max_visits([2, 4], 7, first_cost=4) == 2
    assert max_visits([2, 4], 8, first_cost=4) == 3
    assert max_visits([], 100) == 1


def _line_board(day_steps, fuel=100, stocks=1):
    # 8x1 all plain: moves cost 2 steps / 1 fuel; spots at cols 2,3,4; agent at col 0.
    board = BoardConfig(game_id="t", width=8, height=1, cells=[[0] * 8], players=1, day_steps=day_steps,
                        day_seconds=[30.0] * len(day_steps), fuel_limits=fuel,
                        spots=[], busy_threshold=2, jammed_threshold=4)
    from src.core.models import Spot
    board.spots = [Spot(pos=c, brand=c - 2, stocks=stocks, max_stocks=stocks) for c in (2, 3, 4)]
    board.__post_init__()
    return board, TeamConfig(game_id="t", agents=[0])


def test_line_bound_is_tight_and_reached():
    board, team = _line_board([7])
    b = bounds(board, team)
    # start -> col2 arrives at step 4, -> col3 at step 6, col4 would need step 8 > 7
    assert b["servings_bound"] == 2 and b["cumulative_bound"] == 2
    sim = HexudonSimulator(board, team)
    sim.initialize_match([0])
    res = sim.simulate_day([[2, 2, 2, -1]])
    assert res.valid and res.servings_collected_today == 2


def test_parked_patrol_gets_free_first_visit_next_day():
    board, team = _line_board([8, 1])
    b = bounds(board, team)
    # day 1: 3 spots (steps 4, 6, 8); day 2: only the parked spot (no time to move)
    assert b["servings_bound"] == 4


def test_fuel_limits_bound_without_refuel():
    board, team = _line_board([100, 100, 100], fuel=2)
    # 2 fuel: start -> col2 costs 2, nothing left; later days only the free parked visit
    assert bounds(board, team)["servings_bound_no_refuel"] == 3
