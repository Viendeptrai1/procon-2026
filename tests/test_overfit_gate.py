"""Task 3 anti-overfit gate: every bypass found in review (R-054, R-055, R-056) in one place. Nothing here touches the real log or server."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.lab import holdout as h
from src.lab import instances as ins
from src.lab.compare import IncompleteResult, PairMismatch, check_same_pair
from src.lab.holdout import HoldoutError

ROOT = Path(__file__).resolve().parents[1]
HOLD = "case_batch_v3_holdout_seed1"
DEV = "case_batch_v3_seed0"
GIT = {"sha": "abc1234", "dirty": False}
CAND = [{"solver": "greedy", "label": "champ", "params": {}, "seeds": [None]},
        {"solver": "planner", "label": "cand", "params": {"time_limit": 5}, "seeds": [0, 1, 2]}]
BASE_RES = ROOT / "experiments/E023_solver_protocol/results"


@pytest.fixture
def log(tmp_path, monkeypatch):
    p = tmp_path / "HOLDOUT_LOG.md"
    monkeypatch.setattr(h, "LOG", p)
    return p


# ---- R-054: one candidate set per round, one read gate -------------------------------------------------------

def test_a_new_label_cannot_be_locked_or_opened_after_the_seal_or_the_opening(log):
    h.lock(HOLD, "E024", "promote", GIT, CAND, log=log)
    late = [{**CAND[0], "label": "tuned-after-peeking"}]
    with pytest.raises(HoldoutError):
        h.lock(HOLD, "E024", "late", GIT, late, log=log)
    with pytest.raises(HoldoutError):
        h.authorize_open(HOLD, "E024", "late", GIT, late, partial=False, log=log)
    h.authorize_open(HOLD, "E024", "promote", GIT, CAND, partial=False, log=log)
    with pytest.raises(HoldoutError):
        h.lock(HOLD, "E024", "late", GIT, late, log=log)
    with pytest.raises(HoldoutError):
        h.authorize_open(HOLD, "E024", "late", GIT, late, partial=False, log=log)


@pytest.mark.parametrize("loader", ["_batch_rows", "load_batch", "load_batch_meta", "load_batch_traffic", "load_batch_full", "load_batch_all",
                                    "batch_reference", "load_for_runner"])
def test_every_read_path_of_a_protected_batch_is_closed_before_the_opening(loader, log):
    with pytest.raises((ins.BatchError, HoldoutError)):
        getattr(ins, loader)(HOLD)
    h.lock(HOLD, "E024", "promote", GIT, CAND, log=log)               # a seal is not an opening
    with pytest.raises((ins.BatchError, HoldoutError)):
        getattr(ins, loader)(HOLD)


def test_dev_batch_is_never_gated(log):
    ins.batch_reference(DEV)


# ---- R-055: results must cover exactly the manifest, on both sides ------------------------------------------

def _full(solver="greedy", wins_cases=None, params=None, seeds=(None,), keep=None):
    ref = ins.batch_reference(DEV)
    names = sorted(ref["names"]) if keep is None else [n for n in sorted(ref["names"]) if ref["unit_of"][n] in keep]
    recs = [{"instance": n, "seed": sd, "valid": True, "distinct": 5, "cumulative": 0, "servings": 0, "runtime_max_day": .1,
             "day_seconds_min": 10, "benchmark_instance_key": n} for n in names for sd in seeds]
    return {"set": DEV, "set_fingerprint": ref["fingerprint"], "solver": solver, "params": params or {}, "seeds": list(seeds),
            "git": {"sha": "abc1234", "dirty": False}, "records": recs}


def _cli(tmp_path, *args):
    return subprocess.run([sys.executable, "scripts/run_lab.py", *args], cwd=ROOT, capture_output=True, text=True)


def _write(tmp_path, name, res):
    p = tmp_path / name
    p.write_text(json.dumps(res), encoding="utf-8")
    return str(p)


def test_both_sides_missing_the_same_cases_is_refused_not_accepted(tmp_path):
    ref = ins.batch_reference(DEV)
    cases = sorted(set(ref["unit_of"].values()))
    keep = set(cases[:29])                                             # both runs silently lack the other 119 cases
    a, b = _full("greedy", keep=keep), _full("wait", keep=keep)
    for r in b["records"]:
        r["distinct"] = 6
    r = _cli(tmp_path, "compare", _write(tmp_path, "a.json", a), _write(tmp_path, "b.json", b), "--unit", "case")
    assert r.returncode == 1 and "covers" in r.stdout, r.stdout[-300:]


def test_a_complete_pair_is_accepted(tmp_path):
    a, b = _full("greedy"), _full("wait")
    r = _cli(tmp_path, "compare", _write(tmp_path, "a.json", a), _write(tmp_path, "b.json", b), "--unit", "case")
    assert r.returncode == 0, r.stdout[-300:] + r.stderr[-300:]


def test_a_wrong_fingerprint_is_refused(tmp_path):
    a, b = _full("greedy"), _full("wait")
    b["set_fingerprint"] = "0" * 16
    r = _cli(tmp_path, "compare", _write(tmp_path, "a.json", a), _write(tmp_path, "b.json", b))
    assert r.returncode == 1 and "fingerprint" in r.stdout


def test_partial_results_are_refused_unless_partial_ok_and_then_labelled(tmp_path):
    a, b = _full("greedy"), _full("wait")
    a["partial"] = True
    pa, pb = _write(tmp_path, "a.json", a), _write(tmp_path, "b.json", b)
    r = _cli(tmp_path, "compare", pa, pb)
    assert r.returncode == 1 and "partial" in r.stdout
    ok = _cli(tmp_path, "compare", pa, pb, "--partial-ok")
    assert ok.returncode == 0 and "PARTIAL" in ok.stdout


def test_gap_never_accepts_partial_or_incomplete(tmp_path):
    a, b = _full("greedy"), _full("wait")
    bad = copy.deepcopy(a); bad["partial"] = True
    r = _cli(tmp_path, "gap", "--tier", "dev", _write(tmp_path, "bad.json", bad), _write(tmp_path, "b.json", b))
    assert r.returncode == 1 and "partial" in r.stdout
    keep = set(sorted(set(ins.batch_reference(DEV)["unit_of"].values()))[:5])
    r = _cli(tmp_path, "gap", "--tier", "dev", _write(tmp_path, "a2.json", _full("greedy", keep=keep)), _write(tmp_path, "b2.json", _full("wait", keep=keep)))
    assert r.returncode == 1 and "covers" in r.stdout


# ---- R-056: the same pair in every tier ----------------------------------------------------------------------

def _res(solver, params=None, seeds=(None,)):
    return {"solver": solver, "params": params or {}, "seeds": list(seeds)}


def test_same_pair_is_required_across_tiers():
    ok = {"dev": (_res("greedy"), _res("planner", {"t": 5}, (0, 1, 2))), "holdout": (_res("greedy"), _res("planner", {"t": 5}, (0, 1, 2)))}
    check_same_pair(ok)
    for tampered in ({"holdout": (_res("wait"), _res("planner", {"t": 5}, (0, 1, 2)))},          # other champion
                     {"holdout": (_res("greedy"), _res("planner", {"t": 9}, (0, 1, 2)))},          # other parameters
                     {"holdout": (_res("greedy"), _res("planner", {"t": 5}, (0, 1)))}):            # other seeds
        with pytest.raises(PairMismatch):
            check_same_pair({**ok, **tampered})


def test_gap_cli_refuses_different_candidate_in_another_tier(tmp_path):
    a, b = _full("greedy"), _full("wait")
    c = _full("wait", params={"x": 1})
    r = _cli(tmp_path, "gap", "--tier", "dev", _write(tmp_path, "a.json", a), _write(tmp_path, "b.json", b),
             "--tier", "practice", _write(tmp_path, "a.json", a), _write(tmp_path, "c.json", c))
    assert r.returncode == 1 and "differs between tiers" in r.stdout
