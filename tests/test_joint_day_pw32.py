"""E025 diagnostic truth and unchanged-kernel equivalence."""
import hashlib
import json
import tarfile
from pathlib import Path

import pytest
from src.core.models import BoardConfig,TeamConfig,Spot
from src.core.simulator import HexudonSimulator
from src.solvers import make_solver
from src.lab.benchmark import _run_one


def fixture():
 b=BoardConfig('pw32',4,4,[[0]*4 for _ in range(4)],1,[8,8],[30.,30.],5,
               [Spot(5,0,2,2),Spot(6,1,2,2),Spot(10,2,1,1)],2,5)
 return b,TeamConfig('pw32',[0,1,4])


def test_same_width_is_identical_to_original_without_time_cap():
 b,team=fixture()
 a=make_solver('joint_day',width=8,partial_width=16,rollout_every=4,rollout_candidates=2)
 c=make_solver('joint_day_pw32',width=8,partial_width=16,rollout_every=4,rollout_candidates=2)
 x=HexudonSimulator(b,team);y=HexudonSimulator(b,team)
 x.initialize_match(a.select_agent_types(b,team.agents));y.initialize_match(c.select_agent_types(b,team.agents))
 for d in range(2):
  acts_a=a.solve_day(d,x.get_day_state(),b,team);acts_c=c.solve_day(d,y.get_day_state(),b,team)
  assert acts_a==acts_c
  rx=x.simulate_day(acts_a);ry=y.simulate_day(acts_c)
  assert rx.valid and ry.valid and rx.timeline_trace==ry.timeline_trace
  diag=c.daily_diagnostics[-1]
  assert diag['actions']==acts_c
  assert tuple(diag['score'])==(len(ry.brands_collected_today-set(diag['seen_before'])),len(ry.brands_collected_today),ry.servings_collected_today)
  assert diag['origin'] in ('all_wait','initial_greedy','beam_completion')
  assert diag['search']['expanded']==a.last_diagnostics['expanded']
  assert not diag['search']['capped']


def test_defaults_change_only_partial_width_algorithm_parameter():
 a=make_solver('joint_day');b=make_solver('joint_day_pw32')
 assert (a.partial_width,b.partial_width)==(16,32)
 for attr in ('width','rollout_every','rollout_candidates','refuel_count','time_fraction','time_limit','seed'):
  assert getattr(a,attr)==getattr(b,attr)


def test_time_cap_source_is_all_wait_and_diagnostics_are_serializable():
 b,team=fixture();s=make_solver('joint_day_pw32',time_limit=0.000001)
 sim=HexudonSimulator(b,team);sim.initialize_match(s.select_agent_types(b,team.agents))
 actions=s.solve_day(0,sim.get_day_state(),b,team)
 assert sim.simulate_day(actions).valid
 assert s.daily_diagnostics[0]['origin']=='all_wait'
 assert s.daily_diagnostics[0]['search']['capped']
 json.dumps(s.daily_diagnostics)


def test_benchmark_records_new_diagnostics_only_for_new_solver():
 b,team=fixture();bound=dict(cumulative_bound=6,servings_bound=10)
 new=_run_one('joint_day_pw32','unit',b,team,dict(width=2,partial_width=4),0,bound,False)
 assert new['valid'] and len(new['daily_diagnostics'])==2
 assert sum(d['score'][1] for d in new['daily_diagnostics'])==new['cumulative']
 assert sum(d['score'][2] for d in new['daily_diagnostics'])==new['servings']
 old=_run_one('joint_day','unit',b,team,dict(width=2,partial_width=4),0,bound,False)
 assert old['valid'] and 'daily_diagnostics' not in old


def test_frozen_bundle_preserves_original_implementations():
    root = Path(__file__).resolve().parents[1]
    snapshot = json.loads((root / 'experiments/E025_joint_day_pw32/FROZEN_LEGACY_HASHES.json').read_text())
    bundle = root / 'tools/remote_benchmark/e025/hexudon_joint_day_pw32_seed0.tar.gz'
    with tarfile.open(bundle, 'r:gz') as archive:
        for path, expected_digest in snapshot.items():
            source = archive.extractfile(f'hexudon_joint_day_pw32/repo/{path}')
            assert source is not None, path
            with source:
                assert hashlib.sha256(source.read()).hexdigest() == expected_digest, path
