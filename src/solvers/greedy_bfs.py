"""Greedy BFS Heuristic Solver for Hexudon."""

from __future__ import annotations
import heapq
from .base import BaseSolver
from ..core.models import (
    BoardConfig,
    DayState,
    TeamConfig,
    AgentKind,
    TerrainType,
    TrafficStatus,
)
from ..core.hex_grid import HexGrid


class GreedyBfsSolver(BaseSolver):
    """Heuristic solver that prioritizes distinct Udon brands via Hexagonal BFS pathfinding."""

    REFUEL_POLICIES = ("threshold", "need")
    PATH_METRICS = ("hops", "steps", "steps_fuel")

    def __init__(self, name: str = "GreedyBFS", refuel_policy: str = "threshold", path_metric: str = "hops"):
        """refuel_policy: "threshold" = one refuel agent iff >= 4 agents and fuelLimits < 250 (original rule);
        "need" = one refuel agent iff a patrol moving all match would need more fuel than fuelLimits (E001).
        path_metric: "hops" = BFS by number of cells (original); "steps" = Dijkstra by step duration under
        today's traffic (E003a); "steps_fuel" = Dijkstra by steps + lambda * fuel for patrols, with
        lambda = daySteps[day] * patrols / fuelLimits (each resource relative to its daily budget, E003c)."""
        super().__init__(name=name)
        if refuel_policy not in self.REFUEL_POLICIES:
            raise ValueError(f"refuel_policy must be one of {self.REFUEL_POLICIES}")
        if path_metric not in self.PATH_METRICS:
            raise ValueError(f"path_metric must be one of {self.PATH_METRICS}")
        self.refuel_policy = refuel_policy
        self.path_metric = path_metric
        self.collected_brands_all_match: set[int] = set()

    @staticmethod
    def match_fuel_need(board: BoardConfig) -> float:
        """Fuel a patrol would burn moving every step of the match, at the map's average fuel per step
        (moves weighted by how many cells of each passable terrain there are, roads assumed smooth)."""
        counts = {t: sum(row.count(t) for row in board.cells) for t in (TerrainType.PLAIN, TerrainType.ROAD, TerrainType.MOUNTAIN)}
        fuel = counts[TerrainType.PLAIN] * 1 + counts[TerrainType.ROAD] * 2 + counts[TerrainType.MOUNTAIN] * 2
        steps = counts[TerrainType.PLAIN] * 2 + counts[TerrainType.ROAD] * 1 + counts[TerrainType.MOUNTAIN] * 3
        return sum(board.day_steps) * fuel / steps

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        self.collected_brands_all_match.clear()
        n = len(initial_agents)
        if self.refuel_policy == "need":
            use_refuel = self.match_fuel_need(board) > board.fuel_limits
        else:
            # If we have at least 4 agents and fuel limit is tight, allocate 1 Refuel agent
            use_refuel = n >= 4 and board.fuel_limits < 250
        return [0] * (n - 1) + [1] if use_refuel else [0] * n

    def _get_step_duration(
        self,
        grid: HexGrid,
        board: BoardConfig,
        curr_pos: int,
        traffics: dict[int, TrafficStatus],
    ) -> int:
        r, c = grid.pos_to_coord(curr_pos)
        terrain = TerrainType(board.cells[r][c])
        if terrain == TerrainType.PLAIN:
            return 2
        elif terrain == TerrainType.ROAD:
            traffic = traffics.get(curr_pos, TrafficStatus.SMOOTH)
            if traffic == TrafficStatus.SMOOTH:
                return 1
            elif traffic == TrafficStatus.CONGESTED:
                return 2
            elif traffic == TrafficStatus.JAMMED:
                return 4
            return 1
        elif terrain == TerrainType.MOUNTAIN:
            return 3
        return 2

    def _path_to_any(self, grid: HexGrid, board: BoardConfig, start: int, targets: set[int],
                     traffics: dict[int, TrafficStatus], fuel_weight: float = 0.0):
        """(target, directions) to the nearest target under path_metric, or None if none is reachable.

        fuel_weight adds lambda * fuel to each move's step cost ("steps_fuel" only)."""
        if self.path_metric == "hops":
            return grid.find_path_to_any(start, targets, avoid_ponds=True)
        dist = {start: 0}
        prev: dict[int, tuple[int, int]] = {}
        pq = [(0, start)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist[u]:
                continue
            if u in targets:
                path = []
                v = u
                while v != start:
                    direction, v = prev[v]
                    path.append(direction)
                return u, path[::-1]
            cost = self._get_step_duration(grid, board, u, traffics) + fuel_weight * self._get_fuel_cost(grid, board, u)
            for direction, v in grid.get_all_neighbors(u, check_passable=True):
                if d + cost < dist.get(v, 1 << 30):
                    dist[v] = d + cost
                    prev[v] = (direction, u)
                    heapq.heappush(pq, (d + cost, v))
        return None

    def _get_fuel_cost(self, grid: HexGrid, board: BoardConfig, curr_pos: int) -> int:
        r, c = grid.pos_to_coord(curr_pos)
        terrain = TerrainType(board.cells[r][c])
        if terrain == TerrainType.PLAIN:
            return 1
        elif terrain in (TerrainType.ROAD, TerrainType.MOUNTAIN):
            return 2
        return 0

    def solve_day(
        self,
        day: int,
        day_state: DayState,
        board: BoardConfig,
        team_config: TeamConfig,
    ) -> list[list[int]]:
        if day == 0:
            self.collected_brands_all_match.clear()

        grid = HexGrid(board.width, board.height, board.cells)
        day_steps_required = board.day_steps[day]
        plans: list[list[int]] = []

        # Track remaining spot stocks and brands collected today across all patrol agents
        remaining_stocks: dict[int, int] = {s.pos: s.max_stocks for s in board.spots}
        brands_collected_today: set[int] = set()
        collected_today_by_agent: dict[int, set[int]] = {
            a.id: set() for a in day_state.agents
        }
        patrol_end_pos: dict[int, int] = {}
        patrol_end_fuel: dict[int, int] = {}

        patrols = sum(1 for a in day_state.agents if a.kind == AgentKind.PATROL)
        fuel_weight = day_steps_required * patrols / board.fuel_limits if self.path_metric == "steps_fuel" else 0.0

        # Find refuel agent if any
        refuel_agent_idx = next(
            (i for i, a in enumerate(day_state.agents) if a.kind == AgentKind.REFUEL),
            None,
        )

        for i, agent in enumerate(day_state.agents):
            if agent.kind == AgentKind.REFUEL:
                # Handled after patrol plans are generated
                plans.append([])
                continue

            agent_plan: list[int] = []
            curr_pos = agent.pos
            curr_fuel = agent.fuel
            steps_used = 0

            # If agent starts the day on a spot, it remains there at step 1 (since Spot is Plain, duration 2, or waiting)
            if curr_pos in board.spots_by_pos and remaining_stocks.get(curr_pos, 0) > 0:
                spot_obj = board.spots_by_pos[curr_pos]
                remaining_stocks[curr_pos] -= 1
                collected_today_by_agent[agent.id].add(curr_pos)
                brands_collected_today.add(spot_obj.brand)
                self.collected_brands_all_match.add(spot_obj.brand)

            while steps_used < day_steps_required:
                remaining_steps = day_steps_required - steps_used
                if remaining_steps <= 1:
                    break

                # Categorize available spots:
                # Priority 1: Brand never seen across the entire match
                # Priority 2: Brand not yet visited today
                # Priority 3: Any spot with remaining stock not yet visited by this agent today
                cand_p1: set[int] = set()
                cand_p2: set[int] = set()
                cand_p3: set[int] = set()

                for spot in board.spots:
                    if (
                        spot.pos == curr_pos
                        or remaining_stocks.get(spot.pos, 0) <= 0
                        or spot.pos in collected_today_by_agent[agent.id]
                    ):
                        continue
                    if spot.brand not in self.collected_brands_all_match:
                        cand_p1.add(spot.pos)
                    elif spot.brand not in brands_collected_today:
                        cand_p2.add(spot.pos)
                    else:
                        cand_p3.add(spot.pos)

                target_pos = None
                path: list[int] = []

                for candidate_set in [cand_p1, cand_p2, cand_p3]:
                    if candidate_set:
                        res = self._path_to_any(grid, board, curr_pos, candidate_set, day_state.traffics, fuel_weight)
                        if res is not None:
                            target_pos, path = res
                            break

                if not path or target_pos is None:
                    # No reachable spots
                    break

                # Attempt to traverse path
                moved = False
                for direction in path:
                    duration = self._get_step_duration(grid, board, curr_pos, day_state.traffics)
                    fuel_cost = self._get_fuel_cost(grid, board, curr_pos)

                    if steps_used + duration > day_steps_required:
                        break
                    if curr_fuel < fuel_cost:
                        break

                    next_pos = grid.get_neighbor_pos(curr_pos, direction)
                    if next_pos is None or not grid.is_passable(next_pos):
                        break

                    agent_plan.append(direction)
                    steps_used += duration
                    curr_fuel -= fuel_cost
                    curr_pos = next_pos
                    moved = True

                    if (
                        curr_pos in board.spots_by_pos
                        and remaining_stocks.get(curr_pos, 0) > 0
                        and curr_pos not in collected_today_by_agent[agent.id]
                    ):
                        spot_obj = board.spots_by_pos[curr_pos]
                        remaining_stocks[curr_pos] -= 1
                        collected_today_by_agent[agent.id].add(curr_pos)
                        brands_collected_today.add(spot_obj.brand)
                        self.collected_brands_all_match.add(spot_obj.brand)

                    if curr_pos == target_pos:
                        break

                if not moved:
                    break

            # Pad remaining steps with a wait action
            if steps_used < day_steps_required:
                remainder = day_steps_required - steps_used
                agent_plan.append(-remainder)

            patrol_end_pos[i] = curr_pos
            patrol_end_fuel[i] = curr_fuel
            plans.append(agent_plan)

        # Plan for Refuel Agent if present
        if refuel_agent_idx is not None:
            plans[refuel_agent_idx] = self._plan_refuel(grid, board, day_state, day_steps_required,
                                                        refuel_agent_idx, patrol_end_pos, patrol_end_fuel)

        return plans

    def _plan_refuel(
        self,
        grid: HexGrid,
        board: BoardConfig,
        day_state: DayState,
        day_steps_required: int,
        refuel_agent_idx: int,
        patrol_end_pos: dict[int, int],
        patrol_end_fuel: dict[int, int],
    ) -> list[int]:
        """Refuel agent heads for the end cell of the patrol that ends the day with the least fuel."""
        refuel_plan: list[int] = []
        curr_pos = day_state.agents[refuel_agent_idx].pos
        steps_used = 0
        if patrol_end_pos:
            target_patrol_idx = min(patrol_end_pos.keys(), key=lambda idx: patrol_end_fuel[idx])
            target_dest = patrol_end_pos[target_patrol_idx]
            res = self._path_to_any(grid, board, curr_pos, {target_dest}, day_state.traffics)
            path = res[1] if res else []
            for direction in path:
                duration = self._get_step_duration(grid, board, curr_pos, day_state.traffics)
                if steps_used + duration > day_steps_required:
                    break
                next_pos = grid.get_neighbor_pos(curr_pos, direction)
                if next_pos is None or not grid.is_passable(next_pos):
                    break
                refuel_plan.append(direction)
                steps_used += duration
                curr_pos = next_pos
        if steps_used < day_steps_required:
            refuel_plan.append(-(day_steps_required - steps_used))
        return refuel_plan
