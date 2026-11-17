import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pytest
import queue_bench


def test_complete_requires_all_counts():
    assert queue_bench.prerequisite_complete(dict(state='complete',completed_runs=400,total_runs=400))
    assert not queue_bench.prerequisite_complete(dict(state='running',completed_runs=100,total_runs=400))
    for status in [dict(state='complete',completed_runs=1,total_runs=400),dict(state='failed'),dict(state='interrupted'),{}]:
        with pytest.raises(RuntimeError):queue_bench.prerequisite_complete(status)


def test_wait_does_not_modify_old_status_and_only_returns_after_complete(tmp_path,monkeypatch):
    path=tmp_path/'STATUS.json';path.write_text(json.dumps(dict(state='running',completed_runs=1,total_runs=2)))
    slept=[]
    def complete(seconds):
        slept.append(seconds)
        path.write_text(json.dumps(dict(state='complete',completed_runs=2,total_runs=2)))
    monkeypatch.setattr(queue_bench.time,'sleep',complete)
    queue_bench.wait_for_completion(tmp_path,0.01)
    assert slept==[0.01]
    assert json.loads(path.read_text())==dict(state='complete',completed_runs=2,total_runs=2)
