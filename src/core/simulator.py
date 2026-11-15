"""Local offline game simulator and action validator for Hexudon."""

from __future__ import annotations
import copy
from typing import Any, Optional
from .models import (
    BoardConfig,
    TeamConfig,
    ExtTraffic,
    DayState,
    AgentState,
    AgentKind,
    TerrainType,
    TrafficStatus,
    Spot,
    SimulationDayResult,
    SimulationMatchResult,
    GameScore,
)
from .hex_grid import HexGrid
from .scorer import HexudonScorer


class HexudonSimulator:
    """Simulates matches and validates plans offline, matching the official game engine rules."""

    def __init__(self, board: BoardConfig, team_config: Optional[TeamConfig] = None,
                 traffic: Optional[ExtTraffic] = None):
        self.board = copy.deepcopy(board)
        self.grid = HexGrid(self.board.width, self.board.height, self.board.cells)
        self.team_config = team_config
        # Benchmark road noise (ExtTraffic): our own stays are divided by traffic.teams and the fixed
        # outside load is added. None keeps the practice-server rule (one team, no outside load).
        # board.players is deliberately not used: practice boards report 19 players and divide by 1.
        if traffic is not None:
            traffic.validate(self.board)
        self.traffic = traffic

        # Match state
        self.current_day: int = 0
        self.agent_types: list[AgentKind] = []
        self.agents: list[AgentState] = []
        self.spots: dict[int, Spot] = {s.pos: copy.deepcopy(s) for s in self.board.spots}
        self.traffics: dict[int, TrafficStatus] = {}

        # Road stay step history: cell_pos -> list of stay steps per day
        self.road_stays: dict[int, list[int]] = {}

        # History results
        self.day_results: list[SimulationDayResult] = []
        self.total_response_time: float = 0.0

    def get_action_step_duration(self, action: int, curr_pos: int, traffics: dict[int, TrafficStatus]) -> int:
        """Calculate the duration in steps of an action starting from curr_pos."""
        if action < 0:
            # Negative integer: wait for |action| steps
            return abs(action)

        r, c = self.grid.pos_to_coord(curr_pos)
        terrain = TerrainType(self.board.cells[r][c])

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
        elif terrain == TerrainType.POND:
            raise ValueError(f"Agent is in a Pond cell {curr_pos}, which is illegal.")
        return 2

    def get_action_fuel_cost(self, action: int, curr_pos: int, kind: AgentKind) -> int:
        """Calculate fuel consumption for an action starting from curr_pos."""
        if action < 0 or kind == AgentKind.REFUEL:
            return 0

        r, c = self.grid.pos_to_coord(curr_pos)
        terrain = TerrainType(self.board.cells[r][c])

        if terrain == TerrainType.PLAIN:
            return 1
        elif terrain == TerrainType.ROAD:
            return 2
        elif terrain == TerrainType.MOUNTAIN:
            return 2
        return 0

    @classmethod
    def from_day_state(cls, board: BoardConfig, day_state: DayState) -> "HexudonSimulator":
        """A simulator positioned at the start of day_state.day (agents, fuel, traffic as given), for
        checking and scoring one day's plan against a live server state. Road history is unknown, so
        the traffic it computes for the following day is not meaningful."""
        sim = cls(board)
        sim.agents = copy.deepcopy(day_state.agents)
        sim.agent_types = [a.kind for a in sim.agents]
        sim.traffics = dict(day_state.traffics)
        sim.current_day = day_state.day
        return sim

    def initialize_match(self, agent_types: list[int], start_positions: Optional[list[int]] = None) -> None:
        """Initialize the match at Day 0 with selected agent types."""
        positions = start_positions or (self.team_config.agents if self.team_config else [])
        if len(agent_types) != len(positions):
            raise ValueError(
                f"agent_types length ({len(agent_types)}) must match agent count ({len(positions)})."
            )

        self.agent_types = [AgentKind(t) for t in agent_types]
        self.agents = []
        for i, (kind, pos) in enumerate(zip(self.agent_types, positions)):
            fuel = self.board.fuel_limits if kind == AgentKind.PATROL else 0
            self.agents.append(AgentState(id=i, kind=kind, pos=pos, fuel=fuel))

        self.current_day = 0
        self.day_results = []
        self.traffics = {}
        self.road_stays = {}
        self._replenish_spots()

    def _replenish_spots(self) -> None:
        """Replenish all spots to maximum stocks (happens every morning)."""
        for s in self.spots.values():
            s.stocks = s.max_stocks

    def get_day_state(self) -> DayState:
        """Get the current DayState visible to solvers."""
        return DayState(
            day=self.current_day,
            ends_at=0.0,
            agents=copy.deepcopy(self.agents),
            traffics=copy.deepcopy(self.traffics),
            others=[],
        )

    def validate_plan(self, actions: list[list[int]], day_index: int) -> tuple[bool, Optional[str]]:
        """Validate if the plan is syntactically correct and matches day step limits."""
        if len(actions) != len(self.agents):
            return False, f"Expected actions for {len(self.agents)} agents, got {len(actions)}."

        expected_steps = self.board.day_steps[day_index]

        for i, agent_actions in enumerate(actions):
            curr_pos = self.agents[i].pos
            agent_kind = self.agents[i].kind
            fuel = self.agents[i].fuel
            total_steps = 0

            for act in agent_actions:
                if act < 0:
                    steps = abs(act)
                    total_steps += steps
                else:
                    if not (0 <= act <= 5):
                        return False, f"Agent {i} has invalid direction {act}."
                    next_pos = self.grid.get_neighbor_pos(curr_pos, act)
                    if next_pos is None:
                        return False, f"Agent {i} moving out of bounds from {curr_pos} with dir {act}."
                    r, c = self.grid.pos_to_coord(next_pos)
                    if self.board.cells[r][c] == TerrainType.POND:
                        return False, f"Agent {i} attempted to enter Pond cell {next_pos}."

                    steps = self.get_action_step_duration(act, curr_pos, self.traffics)
                    fuel_cost = self.get_action_fuel_cost(act, curr_pos, agent_kind)
                    if agent_kind == AgentKind.PATROL and fuel < fuel_cost:
                        # Note: Could be refueled later in timeline, but immediate check warns if static fuel runs out
                        pass

                    total_steps += steps
                    curr_pos = next_pos

            if total_steps != expected_steps:
                return False, (
                    f"Agent {i} total steps is {total_steps}, but Day {day_index} requires exactly {expected_steps}."
                )

        return True, None

    def simulate_day(
        self,
        actions: list[list[int]],
        response_time_sec: float = 0.0,
    ) -> SimulationDayResult:
        """Simulate one day's actions simultaneously step-by-step."""
        day_index = self.current_day
        expected_steps = self.board.day_steps[day_index]
        self.total_response_time += response_time_sec

        # 1. Validation check
        valid, err = self.validate_plan(actions, day_index)
        if not valid:
            res = SimulationDayResult(
                day=day_index,
                actions=actions,
                valid=False,
                error_message=err,
                day_duration_sec=response_time_sec,
            )
            self.day_results.append(res)
            return res

        # 2. Prepare timeline per agent
        # timeline[i][t] = position of agent i at step t (0 <= t <= expected_steps)
        timeline: list[list[int]] = [[] for _ in range(len(self.agents))]
        # Track move starts: (agent_idx, start_step_t) -> fuel_cost
        move_starts: list[dict[int, int]] = [{} for _ in range(len(self.agents))]
        # Track departures: (agent_idx, arrival_step_t) -> (next_pos, fuel_cost)
        departures: list[dict[int, tuple[int, int]]] = [{} for _ in range(len(self.agents))]

        for i, agent_actions in enumerate(actions):
            curr_pos = self.agents[i].pos
            curr_step = 0
            agent_kind = self.agents[i].kind

            for act in agent_actions:
                if act < 0:
                    wait_steps = abs(act)
                    for _ in range(wait_steps):
                        timeline[i].append(curr_pos)
                        curr_step += 1
                else:
                    duration = self.get_action_step_duration(act, curr_pos, self.traffics)
                    fuel_cost = self.get_action_fuel_cost(act, curr_pos, agent_kind)
                    next_pos = self.grid.get_neighbor_pos(curr_pos, act)
                    assert next_pos is not None

                    move_starts[i][curr_step] = fuel_cost

                    # Agent remains at curr_pos for duration steps
                    for _ in range(duration):
                        timeline[i].append(curr_pos)
                        curr_step += 1

                    departures[i][curr_step] = (next_pos, fuel_cost)
                    curr_pos = next_pos

            # Final position at step expected_steps
            timeline[i].append(curr_pos)

        # 3. Simulate step-by-step
        visited_spots_today: set[int] = set()
        brands_collected_today: set[int] = set()
        servings_collected_today = 0
        refuel_events = 0
        timeline_trace: list[dict[str, Any]] = []

        # Each patrol can collect at each spot at most once per day
        collected_by_agent: dict[int, set[int]] = {i: set() for i in range(len(self.agents))}

        # Active positions and fuels at t=0 (initial state before step 1 executes)
        curr_positions = [timeline[i][0] for i in range(len(self.agents))]
        curr_fuels = [self.agents[i].fuel for i in range(len(self.agents))]

        timeline_trace.append({
            "step": 0,
            "agents": [{"pos": curr_positions[i], "fuel": curr_fuels[i]} for i in range(len(self.agents))],
            "collected": [],
            "servings": 0,
            "types": 0,
            "refuel_events": 0,
        })

        # Step by step simulation from t=1 to expected_steps
        for t in range(1, expected_steps + 1):
            # 3a. Verify that any move initiated at step (t - 1) had sufficient fuel at initiation time
            for i, agent in enumerate(self.agents):
                if (t - 1) in move_starts[i] and agent.kind == AgentKind.PATROL:
                    needed_fuel = move_starts[i][t - 1]
                    if curr_fuels[i] < needed_fuel:
                        res = SimulationDayResult(
                            day=day_index,
                            actions=actions,
                            valid=False,
                            error_message=(
                                f"Agent {i} initiated move at step {t - 1} without enough fuel "
                                f"(needed {needed_fuel}, had {curr_fuels[i]})."
                            ),
                            day_duration_sec=response_time_sec,
                        )
                        self.day_results.append(res)
                        return res

            # 3b. Process departures that complete at time t
            for i, agent in enumerate(self.agents):
                if t in departures[i]:
                    next_pos, fuel_cost = departures[i][t]
                    if agent.kind == AgentKind.PATROL:
                        if curr_fuels[i] < fuel_cost:
                            res = SimulationDayResult(
                                day=day_index,
                                actions=actions,
                                valid=False,
                                error_message=f"Agent {i} ran out of fuel at step {t} (needed {fuel_cost}, had {curr_fuels[i]}).",
                                day_duration_sec=response_time_sec,
                            )
                            self.day_results.append(res)
                            return res
                        curr_fuels[i] -= fuel_cost
                    curr_positions[i] = next_pos

            # 3c. Spot collection check at time t (t >= 1)
            collected_this_step: list[int] = []
            for i, agent in enumerate(self.agents):
                pos = curr_positions[i]
                if agent.kind == AgentKind.PATROL and pos in self.spots:
                    spot = self.spots[pos]
                    if spot.stocks > 0 and pos not in collected_by_agent[i]:
                        spot.stocks -= 1
                        collected_by_agent[i].add(pos)
                        visited_spots_today.add(pos)
                        brands_collected_today.add(spot.brand)
                        servings_collected_today += 1
                        collected_this_step.append(pos)

            # 3d. Refueling check at time t (t >= 1)
            refuel_positions = {
                curr_positions[i] for i, a in enumerate(self.agents) if a.kind == AgentKind.REFUEL
            }
            for i, agent in enumerate(self.agents):
                if agent.kind == AgentKind.PATROL and curr_positions[i] in refuel_positions:
                    if curr_fuels[i] < self.board.fuel_limits:
                        curr_fuels[i] = self.board.fuel_limits
                        refuel_events += 1

            timeline_trace.append({
                "step": t,
                "agents": [{"pos": curr_positions[i], "fuel": curr_fuels[i]} for i in range(len(self.agents))],
                "collected": collected_this_step,
                "servings": servings_collected_today,
                "types": len(brands_collected_today),
                "refuel_events": refuel_events,
            })

        # 4. Update agent states at end of day
        for i in range(len(self.agents)):
            self.agents[i].pos = curr_positions[i]
            self.agents[i].fuel = curr_fuels[i]

        # 5. Record road stay steps for traffic calculation (across steps t = 1..expected_steps).
        # Each agent (refuel agents included) adds one per step it is on a road cell, so two agents
        # sharing a cell for one step add 2 (verified on the practice server, docs/evidence/2026-10-30_q10_rules_probe.md).
        for t in range(1, expected_steps + 1):
            for i in range(len(self.agents)):
                pos = timeline[i][t]
                r, c = self.grid.pos_to_coord(pos)
                if self.board.cells[r][c] == TerrainType.ROAD:
                    if pos not in self.road_stays:
                        self.road_stays[pos] = [0] * len(self.board.day_steps)
                    self.road_stays[pos][day_index] += 1

        # 6. Update traffic for tomorrow: our own stays of the last two days divided by the team count,
        # plus the instance's fixed outside load of the same two days (none unless the instance has a
        # `traffic` block). Day 2 uses day 1 only. Cells that carry only outside load count too.
        next_day = day_index + 1
        teams = self.traffic.teams if self.traffic else 1
        cells = list(self.road_stays)
        if self.traffic:
            known = set(cells)
            for d in (next_day - 1, next_day - 2):
                if 0 <= d < len(self.traffic.ext):
                    for pos in sorted(self.traffic.ext[d]):
                        if pos not in known:
                            known.add(pos)
                            cells.append(pos)
        new_traffics: dict[int, TrafficStatus] = {}
        for pos in cells:
            stays = self.road_stays.get(pos)
            if stays is None:
                load = 0
            elif next_day == 1:
                load = stays[0]
            else:
                load = stays[next_day - 1] + stays[next_day - 2]

            load_per_team = load / teams
            if self.traffic:
                load_per_team += self.traffic.load(next_day - 1, pos) + self.traffic.load(next_day - 2, pos)
            if load_per_team < self.board.busy_threshold:
                new_traffics[pos] = TrafficStatus.SMOOTH
            elif load_per_team < self.board.jammed_threshold:
                new_traffics[pos] = TrafficStatus.CONGESTED
            else:
                new_traffics[pos] = TrafficStatus.JAMMED
        self.traffics = new_traffics

        # 7. Replenish spots for tomorrow & advance day
        self._replenish_spots()
        self.current_day += 1

        res = SimulationDayResult(
            day=day_index,
            actions=actions,
            valid=True,
            visited_spots_today=visited_spots_today,
            brands_collected_today=brands_collected_today,
            servings_collected_today=servings_collected_today,
            refuel_events=refuel_events,
            day_duration_sec=response_time_sec,
            timeline_trace=timeline_trace,
            congested_next=sum(1 for s in new_traffics.values() if s == TrafficStatus.CONGESTED),
            jammed_next=sum(1 for s in new_traffics.values() if s == TrafficStatus.JAMMED),
        )
        self.day_results.append(res)
        return res

    def get_match_result(self) -> SimulationMatchResult:
        """Calculate complete match score and summary."""
        all_valid = all(r.valid for r in self.day_results) and len(self.day_results) > 0
        first_err = next((r.error_message for r in self.day_results if not r.valid), None)

        score = HexudonScorer.calculate_match_score(self.day_results, self.total_response_time)
        all_brands: set[int] = set()
        for r in self.day_results:
            all_brands.update(r.brands_collected_today)

        return SimulationMatchResult(
            valid=all_valid,
            total_days=len(self.day_results),
            score=score,
            error_message=first_err,
            day_results=self.day_results,
            brands_collected_all_days=all_brands,
        )
