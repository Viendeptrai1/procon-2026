"""Tests for the instance generator, instance sets, and the paired comparison."""

from collections import deque

import pytest

from src.core.hex_grid import HexGrid
from src.core.models import BoardConfig
from src.lab.compare import compare, lexi, sign_test_p
from src.lab.generator import generate
from src.lab.instances import load_set


def _passable_connected(board: BoardConfig) -> bool:
    w = board.width
    grid = HexGrid(w, board.height, board.cells)
    passable = [p for p in range(w * board.height) if board.cells[p // w][p % w] != 3]
    seen, q = {passable[0]}, deque([passable[0]])
    while q:
        u = q.popleft()
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            if v not in seen:
                seen.add(v)
                q.append(v)
    return len(seen) == len(passable)


@pytest.mark.parametrize("profile", ["A", "B", "stress"])
@pytest.mark.parametrize("seed", range(8))
def test_generated_instance_follows_statement(profile, seed):
    data = generate(profile, seed)
    board = BoardConfig.from_dict(data)
    agents = data["teams"][0]["agents"]
    w = board.width
    terrain = lambda p: board.cells[p // w][p % w]

    assert 8 <= board.width <= 32 and 8 <= board.height <= 32
    assert 4 <= len(board.day_steps) <= 10
    assert 3 <= len(agents) <= 8
    assert _passable_connected(board)
    spot_cells = {s.pos for s in board.spots}
    assert len(spot_cells) == len(board.spots)
    assert all(terrain(s.pos) == 0 for s in board.spots)
    assert all(1 <= s.max_stocks <= len(agents) for s in board.spots)
    brands = {s.brand for s in board.spots}
    assert brands == set(range(len(brands)))
    assert len(set(agents)) == len(agents)
    assert all(terrain(a) == 0 and a not in spot_cells for a in agents)
    # Placement constraints measured on the official maps (docs/evidence/2026-10-31_instance_realism.md)
    grid = HexGrid(w, board.height, board.cells)
    assert all(any(terrain(v) == 1 for _, v in grid.get_all_neighbors(s.pos)) for s in board.spots)


@pytest.mark.parametrize("seed", range(6))
def test_official_profile_matches_measured_generator(seed):
    data = generate("A", seed, fuel_bin=seed % 3, agents=4 + seed % 3, brands=15)
    board = BoardConfig.from_dict(data)
    agents = data["teams"][0]["agents"]
    n = board.width * board.height
    flat = [c for row in board.cells for c in row]
    assert [flat.count(t) for t in (1, 2, 3)] == [int(0.34 * n), int(0.20 * n), int(0.25 * n)]
    grid = HexGrid(board.width, board.height, board.cells)
    assert min(grid.hex_distance(a, b) for i, a in enumerate(agents) for b in agents[i + 1:]) >= 9
    assert len(agents) == 4 + seed % 3 and len({s.brand for s in board.spots}) == 15
    assert len(board.spots) == board.width and len(board.day_steps) == 10


@pytest.mark.parametrize("seed", range(4))
def test_tier_b_matches_mock_maps(seed):
    from src.lab.realism import tier_of
    board = BoardConfig.from_dict(generate("B", seed, fuel_bin=seed % 2))
    assert tier_of(board) == "B"
    assert board.width == 25 and 25 <= board.height <= 30
    assert len(board.spots) == 20 and len({s.brand for s in board.spots}) == 16 and len(board.day_steps) == 7


def test_generator_is_deterministic():
    assert generate("stress", 3) == generate("stress", 3)
    assert generate("stress", 3) != generate("stress", 4)
    assert generate("A", 3, fuel_bin=0) != generate("A", 3, fuel_bin=1)


def test_practice_set_skips_duplicate_maps():
    instances, _, skipped = load_set("practice")
    names = [n for n, _, _ in instances]
    if "Q01" in names:
        assert "Q02" not in names
        assert any(s.startswith("Q02") for s in skipped)


def _rec(inst, d, c, s, valid=True):
    return {"instance": inst, "valid": valid, "distinct": d, "cumulative": c, "servings": s, "runtime_max_day": 0.0}


def test_lexicographic_order_and_validity():
    a = {"valid": True, "distinct": 10, "cumulative": 50, "servings": 1}
    b = {"valid": True, "distinct": 10, "cumulative": 49, "servings": 999}
    assert lexi(a, b) == (1, "cumulative")
    assert lexi({**a, "valid": False}, b) == (-1, "valid")


def test_compare_counts_and_sign_test():
    base = {"solver": "b", "set": "x", "set_fingerprint": "f",
            "records": [_rec("I1", 5, 10, 10), _rec("I2", 5, 10, 10), _rec("I3", 5, 10, 10)]}
    cand = {"solver": "c", "set": "x", "set_fingerprint": "f",
            "records": [_rec("I1", 6, 0, 0), _rec("I2", 5, 10, 10), _rec("I3", 5, 10, 9)]}
    c = compare(base, cand)
    assert (c["wins"], c["losses"], c["ties"]) == (1, 1, 1)
    assert c["decided_by"] == {"distinct": 1, "servings": 1}
    assert sign_test_p(6, 0) == pytest.approx(2 / 64)
    with pytest.raises(ValueError):
        compare(base, {**cand, "set_fingerprint": "other"})


def _result(scores):
    return {"solver": "x", "set": "t", "set_fingerprint": "f", "records": [
        {"instance": n, "valid": True, "distinct": d, "cumulative": 0, "servings": 0, "runtime_max_day": 0}
        for n, d in scores.items()]}


@pytest.mark.parametrize("prefix,expected", [("", 3), ((), 3), (("A",), 2), (("A", "B"), 3), ("B", 1)])
def test_compare_prefix_filters(prefix, expected):
    c = compare(_result({"A1": 1, "A2": 1, "B1": 1}), _result({"A1": 2, "A2": 2, "B1": 2}), prefix=prefix)
    assert c["wins"] == expected
