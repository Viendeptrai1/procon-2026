"""Hexagonal grid math, neighbor calculations, coordinates conversion, and pathfinding."""

from __future__ import annotations
from collections import deque
from typing import Optional
from .models import Direction, TerrainType


class HexGrid:
    """Hexagonal Grid Engine (Row-offset coordinates).

    Rows are horizontal lines (row in [0, height-1]), columns are vertical (col in [0, width-1]).
    Row parity determines the offset for diagonal directions:
      - Even row (row % 2 == 0):
          0 (UL): [-1,  0]
          1 (UR): [-1,  1]
          2 (R) : [ 0,  1]
          3 (LR): [ 1,  1]
          4 (LL): [ 1,  0]
          5 (L) : [ 0, -1]
      - Odd row (row % 2 == 1):
          0 (UL): [-1, -1]
          1 (UR): [-1,  0]
          2 (R) : [ 0,  1]
          3 (LR): [ 1,  0]
          4 (LL): [ 1, -1]
          5 (L) : [ 0, -1]
    """

    # Delta table: [row_parity][direction] -> (d_row, d_col)
    DELTA = [
        # Even rows (row % 2 == 0)
        [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (0, -1)],
        # Odd rows (row % 2 == 1)
        [(-1, -1), (-1, 0), (0, 1), (1, 0), (1, -1), (0, -1)],
    ]

    OPPOSITE_DIR = {
        Direction.UL: Direction.LR,  # 0 <-> 3
        Direction.UR: Direction.LL,  # 1 <-> 4
        Direction.R: Direction.L,    # 2 <-> 5
        Direction.LR: Direction.UL,  # 3 <-> 0
        Direction.LL: Direction.UR,  # 4 <-> 1
        Direction.L: Direction.R,    # 5 <-> 2
    }

    def __init__(self, width: int, height: int, cells: Optional[list[list[int]]] = None):
        self.width = width
        self.height = height
        self.cells = cells or [[0 for _ in range(width)] for _ in range(height)]

    def pos_to_coord(self, pos: int) -> tuple[int, int]:
        """Convert flat index pos to (row, col)."""
        return pos // self.width, pos % self.width

    def coord_to_pos(self, row: int, col: int) -> int:
        """Convert (row, col) to flat index pos."""
        return row * self.width + col

    def is_valid_coord(self, row: int, col: int) -> bool:
        """Check if (row, col) is within grid boundaries."""
        return 0 <= row < self.height and 0 <= col < self.width

    def is_valid_pos(self, pos: int) -> bool:
        """Check if flat pos is within grid boundaries."""
        return 0 <= pos < (self.width * self.height)

    def is_passable(self, pos: int) -> bool:
        """Check if cell is passable (not a Pond)."""
        if not self.is_valid_pos(pos):
            return False
        r, c = self.pos_to_coord(pos)
        return self.cells[r][c] != TerrainType.POND

    def get_neighbor_coord(self, row: int, col: int, direction: int) -> Optional[tuple[int, int]]:
        """Calculate neighbor coordinates in a given direction [0..5]."""
        if not (0 <= direction <= 5):
            return None
        d_row, d_col = self.DELTA[row % 2][direction]
        nr, nc = row + d_row, col + d_col
        if self.is_valid_coord(nr, nc):
            return nr, nc
        return None

    def get_neighbor_pos(self, pos: int, direction: int) -> Optional[int]:
        """Calculate neighbor flat pos in a given direction [0..5]."""
        if not self.is_valid_pos(pos):
            return None
        r, c = self.pos_to_coord(pos)
        n_coord = self.get_neighbor_coord(r, c, direction)
        if n_coord is not None:
            return self.coord_to_pos(*n_coord)
        return None

    def get_all_neighbors(self, pos: int, check_passable: bool = False) -> list[tuple[int, int]]:
        """Return list of (direction, neighbor_pos) for all 6 directions."""
        neighbors: list[tuple[int, int]] = []
        r, c = self.pos_to_coord(pos)
        parity = r % 2
        for direction, (dr, dc) in enumerate(self.DELTA[parity]):
            nr, nc = r + dr, c + dc
            if self.is_valid_coord(nr, nc):
                n_pos = self.coord_to_pos(nr, nc)
                if not check_passable or self.cells[nr][nc] != TerrainType.POND:
                    neighbors.append((direction, n_pos))
        return neighbors

    def pos_to_cube(self, pos: int) -> tuple[int, int, int]:
        """Convert flat pos (offset row-even) to Cube coordinates (x, y, z).

        In even-r row offset:
          x = col - (row + (row & 1)) // 2
          z = row
          y = -x - z
        """
        r, c = self.pos_to_coord(pos)
        x = c - (r + (r & 1)) // 2
        z = r
        y = -x - z
        return x, y, z

    def hex_distance(self, pos_a: int, pos_b: int) -> int:
        """Compute the Manhattan/Axial hex distance between two cells."""
        x1, y1, z1 = self.pos_to_cube(pos_a)
        x2, y2, z2 = self.pos_to_cube(pos_b)
        return (abs(x1 - x2) + abs(y1 - y2) + abs(z1 - z2)) // 2

    def find_shortest_path(
        self,
        start_pos: int,
        target_pos: int,
        avoid_ponds: bool = True,
    ) -> Optional[list[int]]:
        """Breadth-First Search (BFS) to find the shortest list of directions from start to target.

        Returns:
            list[int]: Sequence of directions [0..5] to reach target_pos, or None if unreachable.
            If start_pos == target_pos, returns [].
        """
        if start_pos == target_pos:
            return []
        if avoid_ponds and not self.is_passable(target_pos):
            return None

        queue = deque([start_pos])
        visited: dict[int, Optional[tuple[int, int]]] = {start_pos: None}  # pos -> (prev_pos, dir)

        while queue:
            curr = queue.popleft()
            if curr == target_pos:
                break

            for direction, n_pos in self.get_all_neighbors(curr, check_passable=avoid_ponds):
                if n_pos not in visited:
                    visited[n_pos] = (curr, direction)
                    queue.append(n_pos)

        if target_pos not in visited:
            return None

        # Reconstruct path
        path: list[int] = []
        curr = target_pos
        while visited[curr] is not None:
            prev_pos, direction = visited[curr]
            path.append(direction)
            curr = prev_pos

        path.reverse()
        return path

    def find_path_to_any(
        self,
        start_pos: int,
        targets: set[int],
        avoid_ponds: bool = True,
    ) -> Optional[tuple[int, list[int]]]:
        """Find the shortest path from start_pos to ANY target in targets.

        Returns:
            (target_reached, list_of_directions) or None if none are reachable.
        """
        if start_pos in targets:
            return start_pos, []

        queue = deque([start_pos])
        visited: dict[int, Optional[tuple[int, int]]] = {start_pos: None}

        reached_target: Optional[int] = None
        while queue:
            curr = queue.popleft()
            if curr in targets:
                reached_target = curr
                break

            for direction, n_pos in self.get_all_neighbors(curr, check_passable=avoid_ponds):
                if n_pos not in visited:
                    visited[n_pos] = (curr, direction)
                    queue.append(n_pos)

        if reached_target is None:
            return None

        path: list[int] = []
        curr = reached_target
        while visited[curr] is not None:
            prev_pos, direction = visited[curr]
            path.append(direction)
            curr = prev_pos

        path.reverse()
        return reached_target, path
