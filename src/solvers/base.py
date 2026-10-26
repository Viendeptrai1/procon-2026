"""Base interface for all Hexudon solvers."""

from __future__ import annotations
from abc import ABC, abstractmethod
from ..core.models import BoardConfig, DayState, TeamConfig


class BaseSolver(ABC):
    """Abstract Base Class for Hexudon strategy solvers."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        """Select type for each agent: 0 for Patrol, 1 for Refuel.

        Args:
            board: BoardConfig with dimensions, spots, fuel limits, etc.
            initial_agents: List of starting cell indices for each agent.

        Returns:
            list[int]: Types for all agents (e.g. [0, 0, 0, 1]).
        """
        pass

    @abstractmethod
    def solve_day(
        self,
        day: int,
        day_state: DayState,
        board: BoardConfig,
        team_config: TeamConfig,
    ) -> list[list[int]]:
        """Compute action plans for all agents for the given day.

        Args:
            day: Day index (0-based or match day index).
            day_state: Current day status (agents positions & fuels, traffic).
            board: Board configuration.
            team_config: Team configuration.

        Returns:
            list[list[int]]: List of actions for each agent.
            Each action is either a direction [0..5] or negative wait [-steps].
            The sum of action step durations for each agent MUST equal board.day_steps[day].
        """
        pass
