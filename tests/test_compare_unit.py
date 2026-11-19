"""compare --unit case: traffic levels of one map are one paired unit."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.lab.compare import collapse_by, compare
from src.lab.instances import BATCHES

ROOT = Path(__file__).resolve().parents[1]


def _res(rows):
    recs = [{"instance": n, "valid": v, "distinct": d, "cumulative": c, "servings": s, "runtime_max_day": 0.1} for n, v, d, c, s in rows]
    return {"set": "x", "set_fingerprint": "f", "solver": "s", "records": recs}


def test_levels_of_a_case_become_one_unit():
    unit = {"A_q": "A", "A_h": "A", "B_q": "B", "B_h": "B"}
    base = _res([("A_q", True, 5, 10, 10), ("A_h", True, 5, 10, 10), ("B_q", True, 5, 10, 10), ("B_h", True, 5, 10, 10)])
    cand = _res([("A_q", True, 6, 10, 10), ("A_h", True, 6, 10, 10), ("B_q", True, 4, 10, 10), ("B_h", True, 4, 10, 10)])
    by_inst = compare(base, cand)
    by_case = compare(collapse_by(base, unit), collapse_by(cand, unit))
    assert (by_inst["wins"], by_inst["losses"]) == (2, 2) and (by_case["wins"], by_case["losses"]) == (1, 1)
    assert len(by_case["rows"]) == 2


def test_one_invalid_level_makes_the_whole_case_invalid():
    unit = {"A_q": "A", "A_h": "A"}
    base = _res([("A_q", True, 5, 10, 10), ("A_h", True, 5, 10, 10)])
    cand = _res([("A_q", True, 9, 10, 10), ("A_h", False, 9, 10, 10)])
    c = compare(collapse_by(base, unit), collapse_by(cand, unit))
    assert c["losses"] == 1 and c["cand_invalid"] == 1


def test_unknown_instance_is_an_error():
    with pytest.raises(ValueError, match="no unit"):
        collapse_by(_res([("Z", True, 1, 1, 1)]), {"A_q": "A"})


@pytest.mark.skipif(not BATCHES["case_batch_v3_seed0"].exists(), reason="v3 batch not generated")
def test_cli_unit_case_counts_148_cases(tmp_path):
    cmd = [sys.executable, "scripts/run_lab.py"]
    for sol in ("wait", "greedy"):
        r = subprocess.run(cmd + ["bench", "--set", "case_batch_v3_seed0", "-q", "K049", "-s", sol, "--out", str(tmp_path)], cwd=ROOT, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-400:]
    f = lambda s: str(tmp_path / f"case_batch_v3_seed0__{s}.json")
    c = subprocess.run(cmd + ["compare", f("wait"), f("greedy"), "--unit", "case", "--by", "layer", "--partial-ok"], cwd=ROOT, capture_output=True, text=True)
    assert c.returncode == 0 and "1 W / 0 L / 0 T" in c.stdout and "L2" in c.stdout, c.stdout[-500:] + c.stderr[-300:]
    p = subprocess.run(cmd + ["compare", str(ROOT / "experiments/E023_solver_protocol/results/case_batch_v3_seed0__wait.json"), str(ROOT / "experiments/E023_solver_protocol/results/case_batch_v3_seed0__greedy.json"), "--unit", "case"],
                       cwd=ROOT, capture_output=True, text=True)
    assert "148 W / 0 L / 0 T" in p.stdout


@pytest.mark.skipif(not BATCHES["case_batch_v3_seed0"].exists(), reason="v3 batch not generated")
def test_unit_case_by_scenario_is_refused_not_silently_grouped_by_layer():
    """R-057: after the levels of a map are merged there is no scenario left to group by."""
    d = ROOT / "experiments/E023_solver_protocol/results"
    a, b = str(d / "case_batch_v3_seed0__wait.json"), str(d / "case_batch_v3_seed0__greedy.json")
    r = subprocess.run([sys.executable, "scripts/run_lab.py", "compare", a, b, "--unit", "case", "--by", "scenario"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and "only supports --by layer" in r.stdout
    ok = subprocess.run([sys.executable, "scripts/run_lab.py", "compare", a, b, "--unit", "case", "--by", "layer"], cwd=ROOT, capture_output=True, text=True)
    assert ok.returncode == 0 and "L3" in ok.stdout
