"""Domain entities and value objects for Hexudon."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Optional


class TerrainType(IntEnum):
    PLAIN = 0
    ROAD = 1
    MOUNTAIN = 2
    POND = 3

    @property
    def label(self) -> str:
        return {
            TerrainType.PLAIN: "Plain",
            TerrainType.ROAD: "Road",
            TerrainType.MOUNTAIN: "Mountain",
            TerrainType.POND: "Pond",
        }[self]


class TrafficStatus(IntEnum):
    SMOOTH = 0
    CONGESTED = 1
    JAMMED = 2

    @property
    def label(self) -> str:
        return {
            TrafficStatus.SMOOTH: "Smooth",
            TrafficStatus.CONGESTED: "Congested",
            TrafficStatus.JAMMED: "Jammed",
        }[self]


class AgentKind(IntEnum):
    PATROL = 0
    REFUEL = 1

    @property
    def label(self) -> str:
        return "Patrol" if self == AgentKind.PATROL else "Refuel"


class Direction(IntEnum):
    UL = 0  # Upper-Left ↖
    UR = 1  # Upper-Right ↗
    R = 2   # Right →
    LR = 3  # Lower-Right ↘
    LL = 4  # Lower-Left ↙
    L = 5   # Left ←


@dataclass
class Spot:
    pos: int
    brand: int
    stocks: int
    max_stocks: int

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Spot:
        stocks = int(data.get("stocks", 1))
        return cls(
            pos=int(data["pos"]),
            brand=int(data["brand"]),
            stocks=stocks,
            max_stocks=stocks,
        )


@dataclass
class BoardConfig:
    game_id: str
    width: int
    height: int
    cells: list[list[int]]
    players: int
    day_steps: list[int]
    day_seconds: list[float]
    fuel_limits: int
    spots: list[Spot]
    busy_threshold: int
    jammed_threshold: int
    agent_selection_time_limit: float = 60.0
    starts_at: Optional[float] = None
    is_practice: bool = True
    spots_by_pos: dict[int, Spot] = field(default_factory=dict, init=False)

    def __post_init__(self):
        self.spots_by_pos = {spot.pos: spot for spot in self.spots}

    def score_ceilings(self) -> dict[str, int]:
        brands = len({spot.brand for spot in self.spots})
        days = len(self.day_steps)
        return {
            "distinct_types": brands,
            "cumulative_daily_types": brands * days,
            "total_servings": sum(spot.max_stocks for spot in self.spots) * days,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BoardConfig:
        map_data = data.get("map", {})
        width = int(map_data.get("width", len(map_data.get("cells", [[]])[0])))
        height = int(map_data.get("height", len(map_data.get("cells", []))))
        cells = map_data.get("cells", [])

        spots = [Spot.from_dict(s) for s in data.get("spots", [])]

        return cls(
            game_id=str(data.get("game_id", "")),
            width=width,
            height=height,
            cells=cells,
            players=int(data.get("players", 1)),
            day_steps=[int(x) for x in data.get("daySteps", [])],
            day_seconds=[float(x) for x in data.get("daySeconds", [])],
            fuel_limits=int(data.get("fuelLimits", 100)),
            spots=spots,
            busy_threshold=int(data.get("busyThreshold", 2)),
            jammed_threshold=int(data.get("jammedThreshold", 4)),
            agent_selection_time_limit=float(data.get("agent_selection_time_limit", 60.0)),
            starts_at=float(data["startsAt"]) if "startsAt" in data and data["startsAt"] is not None else None,
            is_practice=bool(data.get("is_practice", True)),
        )


@dataclass(frozen=True)
class ExtTraffic:
    """Fixed outside road load of a benchmark instance (the `traffic` block of a question file).

    The simulator compares `own stays of the last two days / teams + ext of the last two days` with the
    two thresholds. `ext[d]` maps a road cell to the outside load of day d (0-based), in the same unit as
    the load compared with the thresholds. Solvers never receive this object: they only see each day's
    road status in DayState, as the server reports it. Without it the simulator uses teams = 1 and no
    outside load, which is the practice-server behaviour."""
    teams: int = 1
    ext: tuple = ()
    scenario: str = ""
    base_map: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExtTraffic":
        cells = [int(c) for c in data.get("cells", [])]
        days = []
        for row in data.get("ext", []):
            if len(row) != len(cells):
                raise ValueError(f"traffic.ext row has {len(row)} values for {len(cells)} cells")
            days.append({c: float(v) for c, v in zip(cells, row) if v})
        return cls(teams=int(data.get("teams", 1)), ext=tuple(days),
                   scenario=str(data.get("scenario", "")), base_map=str(data.get("base_map", "")))

    def validate(self, board: "BoardConfig") -> None:
        """Raise ValueError unless teams >= 1 and every load is a finite value >= 0 on a road cell,
        with at most one row per day."""
        if self.teams < 1:
            raise ValueError(f"traffic.teams must be >= 1, got {self.teams}")
        if len(self.ext) > len(board.day_steps):
            raise ValueError(f"traffic.ext has {len(self.ext)} days, the match has {len(board.day_steps)}")
        n = board.width * board.height
        for d, row in enumerate(self.ext):
            for pos, v in row.items():
                if not (0 <= pos < n) or board.cells[pos // board.width][pos % board.width] != TerrainType.ROAD:
                    raise ValueError(f"traffic.ext day {d}: cell {pos} is not a road cell")
                if not (v >= 0.0) or v == float("inf"):
                    raise ValueError(f"traffic.ext day {d}, cell {pos}: load {v} is not a finite value >= 0")

    def load(self, day: int, pos: int) -> float:
        """Outside load of a 0-based day on a cell; 0 for days before the match or without a row."""
        return self.ext[day].get(pos, 0.0) if 0 <= day < len(self.ext) else 0.0


@dataclass
class TeamConfig:
    game_id: str
    agents: list[int]  # Starting position of each agent of this team
    board_withheld: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TeamConfig:
        return cls(
            game_id=str(data.get("game_id", "")),
            agents=[int(p) for p in data.get("agents", [])],
            board_withheld=bool(data.get("board_withheld", False)),
        )


@dataclass
class AgentState:
    id: int
    kind: AgentKind
    pos: int
    fuel: int

    @classmethod
    def from_dict(cls, index: int, data: dict[str, Any]) -> AgentState:
        return cls(
            id=index,
            kind=AgentKind(int(data.get("kind", 0))),
            pos=int(data["pos"]),
            fuel=int(data.get("fuel", 0)),
        )


@dataclass
class TrafficInfo:
    pos: int
    status: TrafficStatus

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrafficInfo:
        return cls(
            pos=int(data["pos"]),
            status=TrafficStatus(int(data.get("status", 0))),
        )


@dataclass
class DayState:
    day: int
    ends_at: float
    agents: list[AgentState]
    traffics: dict[int, TrafficStatus]
    others: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DayState:
        agents = [
            AgentState.from_dict(i, a)
            for i, a in enumerate(data.get("agents", []))
        ]
        traffics = {
            int(t["pos"]): TrafficStatus(int(t.get("status", 0)))
            for t in data.get("traffics", [])
        }
        return cls(
            day=int(data.get("day", 0)),
            ends_at=float(data.get("endsAt", 0.0)),
            agents=agents,
            traffics=traffics,
            others=data.get("others", []),
        )


@dataclass
class GameScore:
    distinct_types: int = 0
    cumulative_daily_types: int = 0
    total_servings: int = 0
    cumulative_response_time: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "distinct_types": self.distinct_types,
            "cumulative_daily_types": self.cumulative_daily_types,
            "total_servings": self.total_servings,
            "cumulative_response_time": round(self.cumulative_response_time, 4),
        }

    def __lt__(self, other: GameScore) -> bool:
        # Ranking comparison (higher is better for 1-3, lower is better for 4)
        if self.distinct_types != other.distinct_types:
            return self.distinct_types < other.distinct_types
        if self.cumulative_daily_types != other.cumulative_daily_types:
            return self.cumulative_daily_types < other.cumulative_daily_types
        if self.total_servings != other.total_servings:
            return self.total_servings < other.total_servings
        return self.cumulative_response_time > other.cumulative_response_time


@dataclass
class SimulationDayResult:
    day: int
    actions: list[list[int]]
    valid: bool
    error_message: Optional[str] = None
    visited_spots_today: set[int] = field(default_factory=set)
    brands_collected_today: set[int] = field(default_factory=set)
    servings_collected_today: int = 0
    refuel_events: int = 0
    day_duration_sec: float = 0.0
    timeline_trace: list[dict[str, Any]] = field(default_factory=list)
    # Road cells that will be congested / jammed on the following day (after this day's stays).
    congested_next: int = 0
    jammed_next: int = 0


@dataclass
class SimulationMatchResult:
    valid: bool
    total_days: int
    score: GameScore
    error_message: Optional[str] = None
    day_results: list[SimulationDayResult] = field(default_factory=list)
    brands_collected_all_days: set[int] = field(default_factory=set)
