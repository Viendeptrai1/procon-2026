"""R-033 analysis script: reproduces the design's gate statistics and stays away from the holdout seed."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
E022 = ROOT / "experiments" / "E022_cases"
RES = E022 / "results" / "r033_probe_analysis.json"
pytestmark = pytest.mark.skipif(not RES.exists(), reason="analysis not run")


def _mod():
    spec = importlib.util.spec_from_file_location("e022_r033", E022 / "r033_analysis.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_matches_coverage_summary_and_gate_unchanged():
    res = json.loads(RES.read_text(encoding="utf-8"))
    cov = json.loads((E022 / "results" / "coverage_summary.json").read_text(encoding="utf-8"))["validation_probe_distance"]["design"]
    assert res["distance"]["p95"] == cov["p95"] and res["distance"]["max"] == cov["max"]
    assert res["gate"] == {"p95": 0.944, "max": 1.122, "unchanged": True}
    assert res["probe_seed"] == 20261115 and res["n_over_max_gate_1.122"] == 2


def test_never_uses_the_holdout_seed():
    src = (E022 / "r033_analysis.py").read_text(encoding="utf-8")
    assert "HOLDOUT_PROBE_SEED" not in src and "default_rng(20261116" not in src and "default_rng(design.HOLDOUT" not in src
    assert all(r["seed"] != 20261116 for r in json.loads(RES.read_text(encoding="utf-8"))["max_stability_other_probe_sets"]["runs"])


def test_probe_draw_is_the_designs_validation_draw():
    m = _mod()
    pr = m.probes()
    assert len(pr) == m.design.N_PROBE == 2000 and all(m.design.valid(c) for c in pr)
    cases = json.loads((E022 / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"]
    D = np.array([m.design.norm(m.design.vec(c)) for c in cases])
    d, _ = m.nearest(np.array([m.design.norm(m.design.vec(c)) for c in pr]), D)
    assert round(float(d.max()), 3) == 1.178


def test_control_is_rebuilt_exactly_and_per_probe_set():
    res = json.loads(RES.read_text(encoding="utf-8"))
    c = res["per_probe_set_control"]
    assert c["baseline_rebuilt_matches_design_L3_selection"] is True and c["n_controls"] == 200
    assert [r["probe_seed"] for r in c["rows"]] == [20261115, 9001, 9002, 9003, 9004, 9005]
    first = c["rows"][0]
    assert abs(first["control_p10_p95"] - 0.943671) < 1e-5 and abs(first["control_p10_max"] - 1.121975) < 1e-5     # the design's own gate
    assert first["pass_p95"] is True and first["pass_max"] is False and first["pass_both"] is False
    for r in c["rows"]:       # each set is judged against its own control, with unrounded numbers
        assert r["pass_both"] == (r["design_p95"] <= r["control_p10_p95"] and r["design_max"] <= r["control_p10_max"])
        assert abs(r["ratio_max"] - r["design_max"] / r["control_p10_max"]) < 1e-3
    assert c["analysis_sets"] == {"n": 5, "pass_p95": 1, "pass_max": 2, "pass_both": 0}


def test_stability_block_does_not_claim_a_pass_count():
    res = json.loads(RES.read_text(encoding="utf-8"))
    assert "n_runs_max_within_gate_1.122" not in res["max_stability_other_probe_sets"]


def test_same_rows_compares_whole_vectors_not_columns():
    from experiments.E022_cases.r033_analysis import same_rows
    assert not same_rows([(0, 0), (1, 1)], [(0, 1), (1, 0)])        # same columns after sorting, different rows
    assert same_rows([(0, 0), (1, 1)], [(1, 1), (0, 0)])
    assert not same_rows([(0, 0), (0, 0)], [(0, 0), (1, 1)])
    assert not same_rows([(0, 0)], [(0, 0), (0, 0)])
