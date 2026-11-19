"""Core domain logic, models, hex grid geometry, scoring, and simulation."""

from .models import (
    TerrainType,
    TrafficStatus,
    AgentKind,
    Direction,
    Spot,
    BoardConfig,
    TeamConfig,
    ExtTraffic,
    AgentState,
    DayState,
    GameScore,
    SimulationMatchResult,
)
from .hex_grid import HexGrid
from .scorer import HexudonScorer
from .simulator import HexudonSimulator

__all__ = [
    "TerrainType",
    "TrafficStatus",
    "AgentKind",
    "Direction",
    "Spot",
    "BoardConfig",
    "TeamConfig",
    "AgentState",
    "DayState",
    "GameScore",
    "SimulationMatchResult",
    "HexGrid",
    "HexudonScorer",
    "HexudonSimulator",
]
