import importlib.util
import io
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from progress_log import format_eta, format_progress, goal_bounds
from view_progress import read_complete_lines
import pytest


@pytest.mark.parametrize('seconds,expected',[(0,'0h00m00s'),(59,'0h00m59s'),(59.6,'0h01m00s'),
 (3600,'1h00m00s'),(15469,'4h17m49s'),(-2,'0h00m00s'),(None,'?'),(float('inf'),'?')])
def test_eta(seconds,expected):
    assert format_eta(seconds)==expected


def test_progress_does_not_change_record():
    rec=dict(instance='CASE_K015_heavy',valid=True,distinct=12,cumulative=120,servings=504)
    before=dict(rec)
    line=format_progress('joint_day',57,400,rec,(12,120,800),15469)
    assert line=='joint_day 57/400 CASE_K015_heavy: valid=True | score=12/120/504 | goal_bound=12/120/800 | remaining=0/0/296 | ETA=4h17m49s'
    assert rec==before


def test_theoretical_goal_caps_each_spot_by_patrol_count(monkeypatch):
    calls=[]
    def make(name,**kw):
        calls.append((name,kw))
        return SimpleNamespace(select_agent_types=lambda board,agents:[0,0,1])
    monkeypatch.setitem(sys.modules,'src.solvers',SimpleNamespace(make_solver=make))
    board=SimpleNamespace(day_steps=[10]*4,spots=[SimpleNamespace(brand=0,max_stocks=5),SimpleNamespace(brand=1,max_stocks=1)])
    rows=[('test',board,SimpleNamespace(agents=[1,2,3]))]
    assert goal_bounds('joint_day',{},rows)=={'test':(2,8,12)}
    assert calls==[('joint_day',{'seed':0})]


def test_reader_preserves_incomplete_line_until_writer_finishes():
    stream=io.StringIO('{"a":1}\n{"b":')
    assert read_complete_lines(stream)==[{'a':1}]
    assert stream.tell()==8
    assert read_complete_lines(stream)==[]
