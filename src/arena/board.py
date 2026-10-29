"""Bản đồ dạng mảng phẳng cho đấu trường + đọc đề từ data/questions."""

from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path

from ..core.models import BoardConfig
from .rules import DELTA, POND, PLAIN, ROAD, MOUNTAIN, STEP_COST, ROAD_STEP_COST, FUEL_COST


@dataclass
class ArenaBoard:
    name: str
    config: BoardConfig            # bản gốc (để đưa cho solver cũ)
    width: int
    height: int
    terrain: list[int]             # terrain[pos]
    neighbors: list[list[tuple[int, int]]]   # neighbors[pos] = [(dir, npos)] chỉ ô đi được
    spot_brand: dict[int, int]     # pos -> brand
    spot_stock: dict[int, int]     # pos -> kho tối đa
    day_steps: list[int]
    day_seconds: list[float]
    fuel_limit: int
    players: int
    busy: int
    jammed: int
    start_positions: list[int]
    num_brands: int = field(init=False)
    road_cells: list[int] = field(init=False)

    def __post_init__(self):
        self.num_brands = len(set(self.spot_brand.values()))
        self.road_cells = [p for p, t in enumerate(self.terrain) if t == ROAD]

    @property
    def num_days(self) -> int:
        return len(self.day_steps)

    def neighbor(self, pos: int, direction: int) -> int | None:
        """Ô kề theo hướng (kể cả ao); None nếu ra ngoài bản đồ."""
        r, c = divmod(pos, self.width)
        dr, dc = DELTA[r & 1][direction]
        nr, nc = r + dr, c + dc
        if 0 <= nr < self.height and 0 <= nc < self.width:
            return nr * self.width + nc
        return None

    def step_cost(self, pos: int, traffics: dict[int, int]) -> int:
        t = self.terrain[pos]
        if t == ROAD:
            return ROAD_STEP_COST[traffics.get(pos, 0)]
        return STEP_COST[t]

    def fuel_cost(self, pos: int) -> int:
        return FUEL_COST[self.terrain[pos]]


def build_board(config: BoardConfig, start_positions: list[int], name: str = "") -> ArenaBoard:
    w, h = config.width, config.height
    terrain = [config.cells[r][c] for r in range(h) for c in range(w)]
    tmp = ArenaBoard.__new__(ArenaBoard)
    tmp.width, tmp.height = w, h
    neighbors: list[list[tuple[int, int]]] = []
    for pos in range(w * h):
        lst = []
        if terrain[pos] != POND:
            for d in range(6):
                n = ArenaBoard.neighbor(tmp, pos, d)
                if n is not None and terrain[n] != POND:
                    lst.append((d, n))
        neighbors.append(lst)
    return ArenaBoard(
        name=name,
        config=config,
        width=w,
        height=h,
        terrain=terrain,
        neighbors=neighbors,
        spot_brand={s.pos: s.brand for s in config.spots},
        spot_stock={s.pos: s.max_stocks for s in config.spots},
        day_steps=list(config.day_steps),
        day_seconds=list(config.day_seconds),
        fuel_limit=config.fuel_limits,
        players=config.players,
        busy=config.busy_threshold,
        jammed=config.jammed_threshold,
        start_positions=list(start_positions),
    )


QUESTIONS_DIR = Path(__file__).resolve().parents[2] / "data" / "questions"


def list_questions(directory: Path = QUESTIONS_DIR, dedupe: bool = True) -> list[str]:
    """Tên các đề (Q01...). dedupe=True bỏ đề trùng hệt đề trước (Q02 = Q01)."""
    names, seen = [], set()
    for f in sorted(directory.glob("Q*.json")):
        raw = json.loads(f.read_text(encoding="utf-8"))
        d = raw["data"]
        key = json.dumps([d["map"], d["spots"], d["daySteps"]], sort_keys=True)
        if dedupe and key in seen:
            continue
        seen.add(key)
        names.append(raw.get("name", f.stem.split("_")[0]))
    return names


def load_question(name: str, directory: Path = QUESTIONS_DIR) -> ArenaBoard:
    matches = sorted(directory.glob(f"{name}_*.json")) or sorted(directory.glob(f"{name}.json"))
    if not matches:
        raise FileNotFoundError(f"Không tìm thấy đề {name} trong {directory}")
    raw = json.loads(matches[0].read_text(encoding="utf-8"))
    data = raw.get("data", raw)
    config = BoardConfig.from_dict(data)
    teams = data.get("teams") or []
    if teams:
        starts = [int(p) for p in teams[0]["agents"]]
    else:
        starts = [int(p) for p in data.get("agents", [])]
    return build_board(config, starts, name=raw.get("name", name))
