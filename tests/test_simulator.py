"""Unit tests for HexudonSimulator and validation rules."""

import pytest
from src.core.models import (
    BoardConfig,
    TeamConfig,
    Spot,
    TerrainType,
    TrafficStatus,
    AgentKind,
)
from src.core.simulator import HexudonSimulator
from src.solvers.baseline_wait import WaitSolver
from src.solvers.greedy_bfs import GreedyBfsSolver


def create_dummy_board() -> tuple[BoardConfig, TeamConfig]:
    # 6x6 grid, all Plain except one Mountain and one Pond
    cells = [[0 for _ in range(6)] for _ in range(6)]
    cells[1][1] = TerrainType.MOUNTAIN
    cells[2][2] = TerrainType.POND

    spots = [
        Spot(pos=3, brand=0, stocks=2, max_stocks=2),
        Spot(pos=15, brand=1, stocks=2, max_stocks=2),
    ]

    board = BoardConfig(
        game_id="test_game",
        width=6,
        height=6,
        cells=cells,
        players=2,
        day_steps=[10, 10],
        day_seconds=[30.0, 30.0],
        fuel_limits=50,
        spots=spots,
        busy_threshold=2,
        jammed_threshold=4,
    )
    team_config = TeamConfig(game_id="test_game", agents=[0, 1])
    return board, team_config


def test_simulator_wait_solver():
    board, team_config = create_dummy_board()
    sim = HexudonSimulator(board, team_config)
    solver = WaitSolver()

    agent_types = solver.select_agent_types(board, team_config.agents)
    sim.initialize_match(agent_types)

    # Day 0
    day_state = sim.get_day_state()
    actions = solver.solve_day(0, day_state, board, team_config)
    res_day0 = sim.simulate_day(actions)
    assert res_day0.valid is True
    assert res_day0.servings_collected_today == 0

    # Day 1
    day_state = sim.get_day_state()
    actions = solver.solve_day(1, day_state, board, team_config)
    res_day1 = sim.simulate_day(actions)
    assert res_day1.valid is True

    match_res = sim.get_match_result()
    assert match_res.valid is True
    assert match_res.score.total_servings == 0


def test_simulator_step_mismatch_error():
    board, team_config = create_dummy_board()
    sim = HexudonSimulator(board, team_config)
    sim.initialize_match([0, 0])

    # Day 0 requires 10 steps, provide 8 steps
    invalid_actions = [[-8], [-8]]
    res = sim.simulate_day(invalid_actions)
    assert res.valid is False
    assert "requires exactly 10" in res.error_message


def test_simulator_greedy_collects_udon():
    board, team_config = create_dummy_board()
    sim = HexudonSimulator(board, team_config)
    solver = GreedyBfsSolver()

    agent_types = solver.select_agent_types(board, team_config.agents)
    sim.initialize_match(agent_types)

    # Run Day 0
    day_state = sim.get_day_state()
    actions = solver.solve_day(0, day_state, board, team_config)
    res = sim.simulate_day(actions)
    assert res.valid is True
    # Should have reached Spot at pos=3 (distance from pos=0 to 3 is small)
    assert res.servings_collected_today > 0
    assert 0 in res.brands_collected_today


def test_simulator_refuel_event():
    # Board where agent 0 is Patrol, agent 1 is Refuel
    board, team_config = create_dummy_board()
    sim = HexudonSimulator(board, team_config)

    # Initialize: Agent 0 (Patrol), Agent 1 (Refuel) at (0, 0) and (0, 1)
    sim.initialize_match([AgentKind.PATROL, AgentKind.REFUEL], start_positions=[0, 1])

    # Manually drain Patrol agent's fuel to 5
    sim.agents[0].fuel = 5

    # Move Refuel agent from pos=1 to pos=0 (direction 5 is L)
    # Both will be at pos=0
    # From pos=1 (Plain): move L takes 2 steps. Then wait 8 steps.
    # Agent 0: wait 10 steps at pos=0.
    actions = [
        [-10],
        [5, -8],
    ]
    res = sim.simulate_day(actions)
    assert res.valid is True
    assert res.refuel_events == 1
    # Patrol agent should now have full fuel (50)
    assert sim.agents[0].fuel == board.fuel_limits


def test_step0_no_collection_collected_at_step1():
    board, team_config = create_dummy_board()
    sim = HexudonSimulator(board, team_config)
    # Start Agent 0 directly on Spot at pos=3
    sim.initialize_match([AgentKind.PATROL, AgentKind.PATROL], start_positions=[3, 0])

    res = sim.simulate_day([[2, -8], [-10]])
    assert res.valid is True
    # At step 0, no collection happens yet
    assert res.timeline_trace[0]["servings"] == 0
    assert res.timeline_trace[0]["collected"] == []
    # At step 1, Agent 0 is still at pos=3 (leaving Plain takes 2 steps) and collects Udon
    assert res.timeline_trace[1]["servings"] == 1
    assert res.timeline_trace[1]["collected"] == [3]


def test_move_initiation_requires_fuel_at_start_step():
    board, team_config = create_dummy_board()
    # Make cell (0, 1) a Road so Refuel agent can move from pos=1 to pos=0 in 1 step
    board.cells[0][1] = TerrainType.ROAD
    sim = HexudonSimulator(board, team_config)
    sim.initialize_match([AgentKind.PATROL, AgentKind.REFUEL], start_positions=[0, 1])

    # Patrol at pos=0 has 0 fuel at step 0
    sim.agents[0].fuel = 0

    # Invalid: Patrol tries to initiate move at step 0 (before Refuel arrives at step 1)
    res_invalid = sim.simulate_day([[2, -8], [5, -9]])
    assert res_invalid.valid is False
    assert "initiated move at step 0 without enough fuel" in res_invalid.error_message

    # Re-init and test valid wait-then-move: Patrol waits 1 step, gets refueled at step 1, then moves at step 1
    sim.initialize_match([AgentKind.PATROL, AgentKind.REFUEL], start_positions=[0, 1])
    sim.agents[0].fuel = 0
    res_valid = sim.simulate_day([[-1, 2, -7], [5, -9]])
    assert res_valid.valid is True
    assert sim.agents[0].fuel == board.fuel_limits - 1


def test_road_traffic_transitions():
    board, team_config = create_dummy_board()
    board.players = 20  # Verify single-team simulation is not divided by 20
    board.cells[0][0] = TerrainType.ROAD
    board.day_steps = [3, 3, 3]
    board.busy_threshold = 2
    board.jammed_threshold = 5

    sim = HexudonSimulator(board, team_config)
    sim.initialize_match([AgentKind.PATROL, AgentKind.PATROL], start_positions=[0, 1])

    # Day 0: Agent 0 stays on Road cell 0 for 3 steps -> load = 3 >= busy_threshold (2) -> CONGESTED on Day 1
    res0 = sim.simulate_day([[-3], [-3]])
    assert res0.valid is True
    assert sim.traffics[0] == TrafficStatus.CONGESTED

    # Day 1: Agent 0 stays on Road cell 0 for 3 more steps -> 2-day load = 3 + 3 = 6 >= jammed_threshold (5) -> JAMMED on Day 2
    res1 = sim.simulate_day([[-3], [-3]])
    assert res1.valid is True
    assert sim.traffics[0] == TrafficStatus.JAMMED


def test_road_traffic_counts_each_agent():
    board, team_config = create_dummy_board()
    board.cells[0][0] = TerrainType.ROAD
    board.day_steps = [2, 2]
    board.busy_threshold = 2
    board.jammed_threshold = 4

    sim = HexudonSimulator(board, team_config)
    sim.initialize_match([AgentKind.PATROL, AgentKind.REFUEL], start_positions=[1, 0])

    # Agent 0 moves 1 -> 0 (plain, 2 steps) and arrives at t=2; the refueler waits on road cell 0 for t=1..2.
    # Per-agent stays on cell 0: refuel 2 + patrol 1 = 3 -> CONGESTED. Counting the cell once per step would give 2.
    res = sim.simulate_day([[5], [-2]])
    assert res.valid is True
    assert sim.road_stays[0][0] == 3
    assert sim.traffics[0] == TrafficStatus.CONGESTED

