"""Baseline solver that waits for the entire duration each day."""

from __future__ import annotations
from .base import BaseSolver
from ..core.models import BoardConfig, DayState, TeamConfig


class WaitSolver(BaseSolver):
    """Minimal baseline solver: all agents are Patrols and stand still.

    Useful for pipeline verification and baseline score comparison.
    """

    def __init__(self, name: str = "WaitBaseline"):
        super().__init__(name=name)

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        # All Patrol agents
        return [0] * len(initial_agents)

    def solve_day(
        self,
        day: int,
        day_state: DayState,
        board: BoardConfig,
        team_config: TeamConfig,
    ) -> list[list[int]]:
        steps_needed = board.day_steps[day]
        # Pad with negative integer [-steps_needed] for each agent
        return [[-steps_needed] for _ in range(len(day_state.agents))]
