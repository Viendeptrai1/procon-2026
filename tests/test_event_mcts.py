"""Independent replay checks for event paths, fuel and MCTS incumbents."""
import itertools
import random
import pytest
from src.core.models import BoardConfig,TeamConfig,Spot
from src.core.simulator import HexudonSimulator
from src.solvers import make_solver
from src.solvers.event_mcts import EventContext, EventMCTSSolver
from src.solvers.joint_day_beam import DayContext, JointDayBeamSolver

def setup(steps=12,agents=(0,1,4),fuel=6,seed=0):
    board=BoardConfig('event-test',4,4,[[0]*4 for _ in range(4)],1,[steps,steps],[30.,30.],fuel,
                      [Spot(5,0,2,2),Spot(6,1,1,1),Spot(10,2,2,2)],2,5)
    board.cells[0][1]=1;board.cells[1][0]=2;board.cells[2][1]=3
    team=TeamConfig('event-test',list(agents))
    sim=HexudonSimulator(board,team);sim.initialize_match([0]*(len(agents)-1)+[1])
    sim.traffics={1:seed%3}
    return board,team,sim

@pytest.mark.parametrize('seed',range(15))
def test_random_event_paths_match_every_simulator_frame(seed):
    b,t,sim=setup(seed=seed)
    ctx=DayContext(b,sim.get_day_state(),set());ec=EventContext(ctx);e=ec.root
    rng=random.Random(seed)
    while e.frame.state.t<ctx.S:
        e=ec.apply(e,rng.choice(ec.choices(e)))
    result=sim.simulate_day(JointDayBeamSolver._actions(e.frame))
    assert result.valid,result.error_message
    states=[];node=e.frame
    while node is not None:
        states.append(node.state);node=node.parent
    states.reverse()
    assert len(states)==len(result.timeline_trace)
    for state,frame in zip(states,result.timeline_trace):
        assert [(c.pos,c.fuel) for c in state.cars]==[(a['pos'],a['fuel']) for a in frame['agents']]
        assert state.servings==frame['servings']
        assert state.brands.bit_count()==frame['types']

def test_assignments_do_not_advance_time_and_first_arrival_is_event():
    b,t,sim=setup(agents=(0,10,15))
    ctx=DayContext(b,sim.get_day_state(),set());ec=EventContext(ctx);e=ec.root
    station=next(a for a in ec.choices(e) if a.target==15)
    e=ec.apply(e,station);assert e.frame.state.t==0
    a=next(a for a in ec.choices(e) if a.target==6 and a.kind=='udon')
    e=ec.apply(e,a);assert e.frame.state.t==0
    a=next(a for a in ec.choices(e) if a.target==10 and a.kind=='udon')
    e=ec.apply(e,a)
    assert e.frame.state.t==1
    assert ec.actor(e)==1
    assert e.frame.state.cars[0].remaining or e.routes[0]

def test_fuel_saving_path_available_when_fastest_is_infeasible():
    b,t,sim=setup(steps=30,agents=(0,15),fuel=3)
    ctx=DayContext(b,sim.get_day_state(),set());ec=EventContext(ctx)
    # Exhaustively compare source costs on generated paths, including mixed terrain.
    for metric in (0,2,1000000):
        route,steps,fuel=ec.path(0,6,metric);p=0;ss=ff=0
        for d in route:
            ss+=ctx.steps[p];ff+=ctx.fuels[p]
            p=next(q for dd,q in ctx.neighbors[p] if dd==d)
        assert (p,ss,ff)==(6,steps,fuel)
    e=ec.apply(ec.root,next(a for a in ec.choices(ec.root) if a.target==15))
    for a in ec.choices(e):
        if a.kind=='udon':
            assert any(ec.path(0,a.target,m)[2]<=3 for m in (0,2,1000000))

def test_arrival_refills_and_current_spot_collects_at_tick_one():
    b,t,sim=setup(agents=(5,5),fuel=6)
    sim.agents[0].fuel=0
    ctx=DayContext(b,sim.get_day_state(),set());ec=EventContext(ctx)
    e=ec.apply(ec.root,next(a for a in ec.choices(ec.root) if a.target==5))
    e=ec.apply(e,next(a for a in ec.choices(e) if a.kind=='wait'))
    assert e.frame.state.t==1 and e.frame.state.servings==1
    assert e.frame.state.cars[0].fuel==6

@pytest.mark.parametrize('key',['mcts_greedy','mcts_beam_rollout','mcts_beam_polish'])
def test_solver_valid_full_match_and_never_worse_than_initial(key):
    b,t,sim=setup(steps=10)
    s=make_solver(key,iterations=12,time_limit=None,time_fraction=1,seed=3)
    for day in range(2):
        actions=s.solve_day(day,sim.get_day_state(),b,t)
        result=sim.simulate_day(actions)
        assert result.valid,result.error_message
        d=s.daily_diagnostics[-1]
        assert tuple(d['score'])>=tuple(d['best_initial_score'])
        assert d['iterations']>0
        assert d['actions']==actions
    assert len(s.daily_diagnostics)==2
    assert s.collected_brands_all_match==set().union(*(r.brands_collected_today for r in sim.day_results))
    if key!='mcts_greedy':
        assert sum(d['beam_calls'] for d in s.daily_diagnostics)>0

@pytest.mark.parametrize('key',['mcts_greedy','mcts_beam_rollout','mcts_beam_polish'])
def test_tiny_deadline_still_returns_valid_plan(key):
    b,t,sim=setup();s=make_solver(key,time_limit=1e-9)
    assert sim.simulate_day(s.solve_day(0,sim.get_day_state(),b,t)).valid
    assert s.capped_days==1

def test_uct_reward_preserves_terminal_lexicographic_order():
    b,t,sim=setup();ctx=DayContext(b,sim.get_day_state(),set());s=EventMCTSSolver()
    scores=sorted((a,c,p) for a in range(4) for c in range(a,4) for p in range(c,6))
    values=[s.reward(ctx,x) for x in scores]
    assert values==sorted(set(values))
    assert 0<=values[0]<=values[-1]<=1

@pytest.mark.parametrize('params',[{'iterations':0},{'beam_width':0},{'beam_depth':0},{'branching':0},{'time_limit':0},{'time_fraction':0},{'refuel_count':0},{'exploration':-1}])
def test_invalid_configuration(params):
    with pytest.raises(ValueError):EventMCTSSolver(**params)
