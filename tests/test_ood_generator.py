"""Tests for OOD structured benchmark sets (`ood_dev`, `ood_sealed`) and live-like multi-team arena."""

from __future__ import annotations

from collections import deque

import pytest

from src.core.hex_grid import HexGrid
from src.core.models import BoardConfig
from src.lab.instances import load_set
from src.lab.multi import run_match
from src.lab.ood_generator import FAMILIES, generate_ood
from src.solvers import make_solver


def _passable_connected(board: BoardConfig) -> bool:
    w = board.width
    grid = HexGrid(w, board.height, board.cells)
    passable = [p for p in range(w * board.height) if board.cells[p // w][p % w] != 3]
    if not passable:
        return False
    seen, q = {passable[0]}, deque([passable[0]])
    while q:
        u = q.popleft()
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            if v not in seen:
                seen.add(v)
                q.append(v)
    return len(seen) == len(passable)


def _assert_statement_valid(board: BoardConfig, agents: list[int]) -> None:
    w = board.width
    terrain = lambda p: board.cells[p // w][p % w]
    assert 8 <= board.width <= 32 and 8 <= board.height <= 32
    assert 4 <= len(board.day_steps) <= 10
    assert len(board.day_seconds) == len(board.day_steps)
    assert all(s >= 40 for s in board.day_steps)
    assert 3 <= len(agents) <= 8
    assert board.fuel_limits >= 60
    assert 1 <= board.busy_threshold < board.jammed_threshold
    assert _passable_connected(board)

    spot_cells = {s.pos for s in board.spots}
    assert len(spot_cells) == len(board.spots)
    assert all(terrain(s.pos) == 0 for s in board.spots)
    assert all(1 <= s.max_stocks <= len(agents) for s in board.spots)
    brands = {s.brand for s in board.spots}
    assert brands == set(range(len(brands)))
    assert len(set(agents)) == len(agents)
    assert all(terrain(a) == 0 and a not in spot_cells for a in agents)

    grid = HexGrid(w, board.height, board.cells)
    assert all(any(terrain(v) == 1 for _, v in grid.get_all_neighbors(s.pos)) for s in board.spots)


@pytest.mark.parametrize("family", FAMILIES)
def test_ood_generator_is_deterministic(family: str):
    a = generate_ood(family, 4242, variant=1)
    b = generate_ood(family, 4242, variant=1)
    c = generate_ood(family, 4243, variant=1)
    assert a == b
    assert a != c


@pytest.mark.parametrize("set_name", ["ood_dev", "ood_sealed"])
def test_saved_ood_sets_are_complete_and_rule_valid(set_name: str):
    instances, fp, skipped = load_set(set_name)
    assert len(instances) == 40
    assert not skipped
    assert len(fp) == 16
    for name, board, team in instances:
        _assert_statement_valid(board, team.agents)


def test_ood_dev_and_sealed_are_disjoint():
    dev_inst, dev_fp, _ = load_set("ood_dev")
    sealed_inst, sealed_fp, _ = load_set("ood_sealed")
    assert dev_fp != sealed_fp
    dev_ids = {b.game_id for _, b, _ in dev_inst}
    sealed_ids = {b.game_id for _, b, _ in sealed_inst}
    assert dev_ids.isdisjoint(sealed_ids)


def test_ood_dev_covers_diverse_structural_regimes():
    instances, _, _ = load_set("ood_dev")
    by_name = {name: (board, team) for name, board, team in instances}
    # Clustered family has sawtooth long/short daySteps
    cl_boards = [b for n, (b, _) in by_name.items() if n.startswith("OD_CL")]
    assert all(max(b.day_steps) >= 150 and min(b.day_steps) <= 95 for b in cl_boards)
    # Extreme family hits high agents (7-8), scarce stocks (1), compact board (<=22), wild days (<=68 & >=195)
    ex = [(b, t) for n, (b, t) in by_name.items() if n.startswith("OD_EX")]
    assert any(len(t.agents) >= 7 and b.fuel_limits <= 120 for b, t in ex)
    assert any(min(s.max_stocks for s in b.spots) == 1 for b, _ in ex)
    assert any(b.width <= 22 and b.height <= 22 for b, _ in ex)
    assert any(min(b.day_steps) <= 68 and max(b.day_steps) >= 195 for b, _ in ex)


def test_multi_run_match_live_board_and_pass_others():
    instances, _, _ = load_set("ood_dev")
    _, board, team = instances[0]

    seen_others = []
    seen_players = []
    seen_practice = []

    class ProbeSolver:
        name = "Probe"

        def select_agent_types(self, b, init_agents):
            seen_players.append(b.players)
            seen_practice.append(b.is_practice)
            return [0] * len(init_agents)

        def solve_day(self, day, day_state, b, tc):
            seen_others.append(len(day_state.others))
            return [[-b.day_steps[day]] for _ in day_state.agents]

    res = run_match(
        board,
        team,
        [ProbeSolver(), make_solver("greedy")],
        n_teams=4,
        pass_others=True,
        live_board=True,
    )
    assert len(res) == 2 and all(r.valid for r in res)
    assert seen_players == [4]
    assert seen_practice == [False]
    assert len(seen_others) == len(board.day_steps)
    assert all(c == 1 for c in seen_others)
    assert all(d.day_duration_sec >= 0.0 for d in res[1].day_results)
