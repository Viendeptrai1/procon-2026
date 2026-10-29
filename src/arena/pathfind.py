"""Dijkstra theo thời gian thật của ngày (tính cả tắc đường), hoà thì ít xăng hơn."""

from __future__ import annotations
import heapq

from .board import ArenaBoard
from .rules import ROAD, ROAD_STEP_COST, STEP_COST, FUEL_COST, POND


class DayGraph:
    """Đồ thị của một ngày: chi phí rời ô phụ thuộc trạng thái đường hôm đó."""

    def __init__(self, board: ArenaBoard, traffics: dict[int, int]):
        self.board = board
        t = board.terrain
        self.dur = [
            (ROAD_STEP_COST[traffics.get(p, 0)] if t[p] == ROAD else STEP_COST.get(t[p], 0))
            for p in range(len(t))
        ]
        self.fuel = [FUEL_COST.get(t[p], 0) for p in range(len(t))]
        self._cache: dict[int, tuple[list[int], list[int], list[int], list[int]]] = {}

    def tree(self, src: int):
        """(time, fuel, parent, dir) từ src tới mọi ô. time = -1 nếu không tới được."""
        hit = self._cache.get(src)
        if hit is not None:
            return hit
        n = len(self.dur)
        INF = 1 << 60
        key = [INF] * n
        time = [-1] * n
        fuel = [0] * n
        parent = [-1] * n
        pdir = [-1] * n
        key[src] = 0
        time[src] = 0
        heap = [(0, src)]
        nbrs = self.board.neighbors
        dur, fu = self.dur, self.fuel
        while heap:
            k, u = heapq.heappop(heap)
            if k != key[u]:
                continue
            du, fuu = dur[u], fu[u]
            tu, fuel_u = time[u], fuel[u]
            for d, v in nbrs[u]:
                nk = k + du * 4096 + fuu
                if nk < key[v]:
                    key[v] = nk
                    time[v] = tu + du
                    fuel[v] = fuel_u + fuu
                    parent[v] = u
                    pdir[v] = d
                    heapq.heappush(heap, (nk, v))
        res = (time, fuel, parent, pdir)
        self._cache[src] = res
        return res

    def time(self, src: int, dst: int) -> int:
        return self.tree(src)[0][dst]

    def path(self, src: int, dst: int) -> list[tuple[int, int]]:
        """Danh sách (hướng, ô tới) từ src tới dst."""
        _, _, parent, pdir = self.tree(src)
        if src == dst:
            return []
        if parent[dst] == -1:
            return []
        out = []
        v = dst
        while v != src:
            out.append((pdir[v], v))
            v = parent[v]
        out.reverse()
        return out
