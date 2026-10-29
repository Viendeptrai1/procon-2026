"""Lớp nền cho các đội trong đấu trường.

Dùng đúng giao diện BaseSolver của repo (select_agent_types + solve_day), nên đội nào
viết ở đây cũng cắm thẳng được vào client thi thật sau này.
Đấu trường gán `team.time_budget` (giây) trước mỗi lần gọi solve_day.
"""

from __future__ import annotations
import random

from ...solvers.base import BaseSolver
from ...core.models import BoardConfig, DayState, TeamConfig
from ..board import ArenaBoard, build_board
from ..pathfind import DayGraph
from ..rules import PATROL, REFUEL
from ..sim import simulate_day
from .routing import DayContext


def central_order(board: ArenaBoard, starts: list[int]) -> list[int]:
    """Thứ tự xe từ 'ở giữa nhất' tới 'ở rìa nhất' (tổng thời gian tới các xe khác)."""
    g = DayGraph(board, {})
    totals = []
    for i, p in enumerate(starts):
        times = g.tree(p)[0]
        totals.append((sum(max(times[q], 0) for q in starts), i))
    return [i for _, i in sorted(totals)]


class ArenaTeam(BaseSolver):
    def __init__(self, name: str, n_refuel: int | str = 0, seed: int = 0):
        super().__init__(name=name)
        self.n_refuel = n_refuel
        self.seed = seed
        self.rng = random.Random(seed)
        self.time_budget: float | None = None
        self.board: ArenaBoard | None = None
        self.match_brands: set[int] = set()

    # --- chọn loại xe
    def kinds_for(self, board: ArenaBoard, starts: list[int], k: int) -> list[int]:
        k = max(0, min(k, len(starts) - 1))
        kinds = [PATROL] * len(starts)
        for i in central_order(board, starts)[:k]:
            kinds[i] = REFUEL
        return kinds

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        self.board = build_board(board, initial_agents)
        self.match_brands = set()
        return self.choose_types(self.board, list(initial_agents))

    def choose_types(self, board: ArenaBoard, starts: list[int]) -> list[int]:
        return self.kinds_for(board, starts, int(self.n_refuel))

    # --- lập kế hoạch ngày
    def solve_day(self, day: int, day_state: DayState, board: BoardConfig, team_config: TeamConfig):
        if self.board is None:
            self.board = build_board(board, team_config.agents)
        if day == 0:
            self.match_brands = set()
        b = self.board
        traffics = {int(p): int(s) for p, s in day_state.traffics.items()}
        ctx = DayContext(
            board=b,
            graph=DayGraph(b, traffics),
            kinds=[int(a.kind) for a in day_state.agents],
            positions=[a.pos for a in day_state.agents],
            fuels=[a.fuel for a in day_state.agents],
            steps=b.day_steps[day],
            match_brands=set(self.match_brands),
        )
        plan = self.plan_day(ctx, day, traffics)
        out = simulate_day(b, ctx.kinds, ctx.positions, ctx.fuels, plan, traffics, ctx.steps)
        if out.valid:
            self.match_brands |= out.brands
        return plan

    def plan_day(self, ctx: DayContext, day: int, traffics: dict[int, int]) -> list[list[int]]:
        raise NotImplementedError


def day_score(ctx: DayContext, out, fuel_weight: float = 0.01) -> float:
    """Điểm một ngày theo thứ tự tiêu chí BTC, gộp thành một số cho luyện kim.

    1e7 x (số loại cả trận sau hôm nay) + 1e5 x (số loại hôm nay) + 100 x (số phần)
    + fuel_weight x (xăng còn lại của xe tuần tra, để ngày mai đi tiếp được).
    """
    if not out.valid:
        return -1e18
    new_total = len(ctx.match_brands | out.brands)
    fuel_left = sum(f for f, k in zip(out.end_fuel, ctx.kinds) if k == PATROL)
    return 1e7 * new_total + 1e5 * len(out.brands) + 100 * out.servings + fuel_weight * fuel_left
