"""Các đội đơn giản: đứng yên, greedy_bfs có sẵn của repo, Dijkstra tham lam."""

from __future__ import annotations

from ...solvers.greedy_bfs import GreedyBfsSolver
from ...core.models import BoardConfig, DayState, TeamConfig
from ..board import build_board
from .base import ArenaTeam
from .routing import DayContext, execute_routes, make_greedy_chooser


class WaitTeam(ArenaTeam):
    """Đứng yên cả trận. Mốc thấp nhất, dùng để kiểm tra bộ máy."""

    def plan_day(self, ctx: DayContext, day: int, traffics):
        return [[-ctx.steps] for _ in ctx.kinds]


class GreedyBfsTeam(GreedyBfsSolver):
    """Solver greedy_bfs có sẵn của repo, chỉ thêm: chọn được số xe tiếp nhiên liệu,
    và đổi kế hoạch rỗng (khi có hơn 1 xe tiếp nhiên liệu) thành đứng yên."""

    def __init__(self, name: str, n_refuel: int | str = "auto", seed: int = 0):
        super().__init__(name=name)
        self.n_refuel = n_refuel
        self.time_budget = None

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        if self.n_refuel == "auto":
            return super().select_agent_types(board, initial_agents)
        self.collected_brands_all_match.clear()
        n = len(initial_agents)
        k = max(0, min(int(self.n_refuel), n - 1))
        return [0] * (n - k) + [1] * k

    def solve_day(self, day: int, day_state: DayState, board: BoardConfig, team_config: TeamConfig):
        plans = super().solve_day(day, day_state, board, team_config)
        steps = board.day_steps[day]
        return [p if p else [-steps] for p in plans]


class DijkstraTeam(ArenaTeam):
    """Dijkstra tham lam: mỗi xe tuần tra đi tới điểm tốt nhất kế tiếp theo thời gian thật
    (tính cả tắc đường), ưu tiên loại chưa có -> loại chưa lấy hôm nay -> còn lại.
    Hết xăng thì gọi xe tiếp nhiên liệu tới."""

    def __init__(self, name: str, n_refuel: int | str = 0, seed: int = 0,
                 priority: str = "types", noise: float = 0.0):
        super().__init__(name=name, n_refuel=n_refuel, seed=seed)
        self.priority = priority
        self.noise = noise

    def plan_day(self, ctx: DayContext, day: int, traffics):
        chooser = make_greedy_chooser(self.priority, self.noise, self.rng)
        plans, _ = execute_routes(ctx, [[] for _ in ctx.kinds], chooser)
        return plans
