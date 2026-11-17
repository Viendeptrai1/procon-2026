"""Independent simulator differential tests and tiny exhaustive oracle for E024."""
import itertools
import random
from collections import Counter
from functools import lru_cache

import pytest

from src.core.models import BoardConfig, TeamConfig, Spot
from src.core.simulator import HexudonSimulator
from src.solvers import make_solver
from src.solvers.joint_day_beam import DayContext, JointDayBeamSolver, Node, CONTINUE, WAIT


def fixture(steps=8, width=4, height=4, agents=(0, 1, 4), fuel=5):
    board = BoardConfig('joint-test', width, height, [[0]*width for _ in range(height)],
                        1, [steps, steps], [30., 30.], fuel,
                        [Spot(width+1, 0, 2, 2), Spot(width+2, 1, 1, 1)], 2, 5)
    team = TeamConfig('joint-test', list(agents))
    return board, team


def setup(board, team, roles, seen=()):
    sim = HexudonSimulator(board, team)
    sim.initialize_match(roles)
    return sim, DayContext(board, sim.get_day_state(), set(seen))


def assert_frames(ctx, root, node, sim, states):
    actions = JointDayBeamSolver._actions(node)
    result = sim.simulate_day(actions)
    assert result.valid, result.error_message
    assert result.servings_collected_today == node.state.servings
    assert len(result.brands_collected_today) == node.state.brands.bit_count()
    for state, frame in zip(states, result.timeline_trace):
        assert [(c.pos,c.fuel) for c in state.cars] == [(c['pos'],c['fuel']) for c in frame['agents']]
        assert state.servings == frame['servings']
        assert state.brands.bit_count() == frame['types']
    # simulate_day immediately replenishes simulator.spots for tomorrow.
    # Reconstruct today's remaining stock from the independent replay events.
    actual_picks = Counter(p for frame in result.timeline_trace for p in frame['collected'])
    assert node.state.stocks == tuple(s.max_stocks-actual_picks[s.pos] for s in ctx.board.spots)
    return result


@pytest.mark.parametrize('seed', range(20))
def test_every_frame_matches_simulator_with_mixed_duration_and_stock(seed):
    board, team = fixture(steps=12)
    board.cells[0][1] = 1
    board.cells[1][0] = 2
    board.cells[2][2] = 3
    sim, _ = setup(board,team,[0,0,1])
    sim.traffics = {1: seed % 3}
    ctx = DayContext(board,sim.get_day_state(),set())
    node = root = Node(ctx.initial)
    states = [node.state]
    rng = random.Random(seed)
    while node.state.t < ctx.S:
        action = tuple(rng.choice(ctx.legal(node.state,i)) for i in range(3))
        node = Node(ctx.advance(node.state,action),node,action)
        states.append(node.state)
    assert_frames(ctx,root,node,sim,states)


def test_pending_action_cannot_turn_and_refill_happens_before_move_finishes():
    board,team = fixture(steps=4,agents=(5,6),fuel=5)
    board.cells[1][1] = 2  # Patrol takes 3 ticks; supplier takes 2 ticks.
    sim, _ = setup(board,team,[0,1])
    sim.agents[0].fuel = 2
    ctx=DayContext(board,sim.get_day_state(),set())
    node=root=Node(ctx.initial);states=[node.state]
    for action in [(2,5),(CONTINUE,CONTINUE),(CONTINUE,WAIT),(WAIT,WAIT)]:
        node=Node(ctx.advance(node.state,action),node,action);states.append(node.state)
    assert states[1].cars[0].remaining == 2
    assert ctx.legal(states[1],0) == (CONTINUE,)
    assert states[2].cars[0].fuel == 5  # refilled at SOURCE while still moving
    assert states[2].cars[0].remaining == 1
    assert states[3].cars[0].fuel == 3  # cost deducted only upon arrival
    assert_frames(ctx,root,node,sim,states)


def test_shared_stock_is_not_double_counted():
    board,team=fixture(steps=2,agents=(5,5),fuel=5)
    board.spots=[Spot(5,0,1,1)]
    sim,ctx=setup(board,team,[0,0]);node=root=Node(ctx.initial);states=[node.state]
    for _ in range(2):
        action=(WAIT,WAIT);node=Node(ctx.advance(node.state,action),node,action);states.append(node.state)
    assert node.state.servings == 1
    assert node.state.picked == (1,0)
    assert_frames(ctx,root,node,sim,states)


def test_reverse_dijkstra_uses_source_cost():
    board,team=fixture(agents=(0,1))
    board.cells[0][0]=1
    sim,ctx=setup(board,team,[0,1])
    assert ctx.distances(1)[0] == 1  # leaving smooth road
    assert ctx.distances(0)[1] == 2  # leaving plain
    assert ctx.distances(1,True)[0] == 2
    assert ctx.distances(0,True)[1] == 1


def exhaustive(ctx):
    @lru_cache(None)
    def best(state):
        if state.t == ctx.S:
            answer=ctx.score(state)
        else:
            answer=max(best(ctx.advance(state,a)) for a in itertools.product(*(ctx.legal(state,i) for i in range(len(state.cars)))))
        assert ctx.evaluate(state)[0] >= answer  # validate bound at EVERY visited state, including pending
        return answer
    return best(ctx.initial)


@pytest.mark.parametrize('roles', [(0,0),(0,1)])
def test_upper_bound_and_wide_beam_against_exhaustive_small_horizon(roles):
    board,team=fixture(steps=3,width=3,height=3,agents=(0,1),fuel=2)
    board.cells[0][0]=1
    sim,ctx=setup(board,team,roles,seen={0})
    optimum=exhaustive(ctx)
    solver=JointDayBeamSolver(width=2048,partial_width=2048,rollout_every=1,
                              rollout_candidates=2,refuel_count=roles.count(1))
    solver.collected_brands_all_match={0}
    # day1 preserves specified prior-match brand memory.
    sim.current_day=1
    actions=solver.solve_day(1,sim.get_day_state(),board,team)
    result=sim.simulate_day(actions)
    assert result.valid
    actual=(len(result.brands_collected_today-{0}),len(result.brands_collected_today),result.servings_collected_today)
    assert actual==optimum


def test_small_time_cap_returns_valid_incumbent_and_no_hidden_planner():
    board,team=fixture(steps=20)
    solver=make_solver('joint_day',time_limit=0.000001)
    sim,ctx=setup(board,team,solver.select_agent_types(board,team.agents))
    result=sim.simulate_day(solver.solve_day(0,sim.get_day_state(),board,team))
    assert result.valid,result.error_message
    assert solver.capped_days==1
    assert solver.fallback_days==0


def test_daily_masks_and_memory_reset_correctly():
    board,team=fixture(steps=4,agents=(5,6,7))
    solver=make_solver('joint_day',width=3,partial_width=3,rollout_candidates=1)
    sim,_=setup(board,team,solver.select_agent_types(board,team.agents))
    for day in range(2):
        result=sim.simulate_day(solver.solve_day(day,sim.get_day_state(),board,team))
        assert result.valid
        assert solver.collected_brands_all_match==set().union(*(r.brands_collected_today for r in sim.day_results))
    assert sim.day_results[1].servings_collected_today>0


@pytest.mark.parametrize('params',[{'width':0},{'partial_width':0},{'rollout_candidates':0},
                                  {'rollout_every':0},{'refuel_count':-1},{'time_fraction':1.1},
                                  {'time_fraction':0},{'time_limit':0}])
def test_reject_invalid_configuration(params):
    with pytest.raises(ValueError):JointDayBeamSolver(**params)
