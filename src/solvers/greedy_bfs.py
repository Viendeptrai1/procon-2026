"""Greedy BFS Heuristic Solver for Hexudon."""

from __future__ import annotations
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

    def __init__(self, name: str = "GreedyBFS"):
        super().__init__(name=name)
        self.collected_brands_all_match: set[int] = set()

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        self.collected_brands_all_match.clear()
        # If we have at least 4 agents and fuel limit is tight, allocate 1 Refuel agent
        if len(initial_agents) >= 4 and board.fuel_limits < 250:
            types = [0] * (len(initial_agents) - 1) + [1]
            return types
        return [0] * len(initial_agents)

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
                        res = grid.find_path_to_any(curr_pos, candidate_set, avoid_ponds=True)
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
            refuel_plan: list[int] = []
            rf_agent = day_state.agents[refuel_agent_idx]
            curr_pos = rf_agent.pos
            steps_used = 0

            # Target the patrol agent that ends with the lowest fuel at its ending/waiting position
            if patrol_end_pos:
                target_patrol_idx = min(patrol_end_pos.keys(), key=lambda idx: patrol_end_fuel[idx])
                target_dest = patrol_end_pos[target_patrol_idx]
                path = grid.find_shortest_path(curr_pos, target_dest, avoid_ponds=True) or []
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

            plans[refuel_agent_idx] = refuel_plan

        return plans
