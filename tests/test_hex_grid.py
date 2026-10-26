"""Unit tests for HexGrid coordinate math and pathfinding."""

import pytest
from src.core.hex_grid import HexGrid
from src.core.models import Direction, TerrainType


def test_pos_coord_roundtrip():
    grid = HexGrid(width=10, height=8)
    for pos in [0, 5, 9, 10, 15, 79]:
        r, c = grid.pos_to_coord(pos)
        assert grid.coord_to_pos(r, c) == pos


def test_even_odd_row_neighbor_directions():
    grid = HexGrid(width=6, height=6)

    # Even row: (2, 2)
    even_r, even_c = 2, 2
    even_pos = grid.coord_to_pos(even_r, even_c)

    # Direction 0 (UL): [-1, 0] -> (1, 2)
    ul_pos = grid.get_neighbor_pos(even_pos, Direction.UL)
    assert grid.pos_to_coord(ul_pos) == (1, 2)

    # Direction 1 (UR): [-1, 1] -> (1, 3)
    ur_pos = grid.get_neighbor_pos(even_pos, Direction.UR)
    assert grid.pos_to_coord(ur_pos) == (1, 3)

    # Direction 2 (R): [0, 1] -> (2, 3)
    r_pos = grid.get_neighbor_pos(even_pos, Direction.R)
    assert grid.pos_to_coord(r_pos) == (2, 3)

    # Direction 3 (LR): [1, 1] -> (3, 3)
    lr_pos = grid.get_neighbor_pos(even_pos, Direction.LR)
    assert grid.pos_to_coord(lr_pos) == (3, 3)

    # Direction 4 (LL): [1, 0] -> (3, 2)
    ll_pos = grid.get_neighbor_pos(even_pos, Direction.LL)
    assert grid.pos_to_coord(ll_pos) == (3, 2)

    # Direction 5 (L): [0, -1] -> (2, 1)
    l_pos = grid.get_neighbor_pos(even_pos, Direction.L)
    assert grid.pos_to_coord(l_pos) == (2, 1)

    # Odd row: (3, 3)
    odd_r, odd_c = 3, 3
    odd_pos = grid.coord_to_pos(odd_r, odd_c)

    # From (3, 3), UL (dir 0: [-1, -1]) should lead back to (2, 2)
    back_to_even = grid.get_neighbor_pos(odd_pos, Direction.UL)
    assert back_to_even == even_pos


def test_hex_distance():
    grid = HexGrid(width=10, height=10)
    pos_a = grid.coord_to_pos(0, 0)
    pos_b = grid.coord_to_pos(0, 3)
    assert grid.hex_distance(pos_a, pos_b) == 3

    # Distance to immediate neighbor is 1
    for direction, n_pos in grid.get_all_neighbors(pos_a):
        assert grid.hex_distance(pos_a, n_pos) == 1


def test_bfs_shortest_path_with_ponds():
    # 5x5 grid with a pond blocking direct path
    cells = [[0 for _ in range(5)] for _ in range(5)]
    # Put a pond at (0, 1)
    cells[0][1] = TerrainType.POND

    grid = HexGrid(width=5, height=5, cells=cells)
    start = grid.coord_to_pos(0, 0)
    target = grid.coord_to_pos(0, 2)

    path = grid.find_shortest_path(start, target, avoid_ponds=True)
    assert path is not None
    assert len(path) > 0

    # Ensure path doesn't step on (0, 1)
    curr = start
    for d in path:
        curr = grid.get_neighbor_pos(curr, d)
        r, c = grid.pos_to_coord(curr)
        assert cells[r][c] != TerrainType.POND
    assert curr == target
