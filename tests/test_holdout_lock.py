"""R-054: protected holdout batches open only through lock -> whole run -> one opening per candidate and round."""
import subprocess
import sys
from pathlib import Path

import pytest

from src.lab import holdout as h
from src.lab.instances import BATCH_EXPECTED, BATCHES

ROOT = Path(__file__).resolve().parents[1]
SET = "case_batch_v3_holdout_seed1"
GIT = {"sha": "abc1234", "dirty": False}
C = [{"solver": "greedy", "label": "champ", "params": {}, "seeds": [None]}, {"solver": "planner", "label": "cand", "params": {"time_limit": 5}, "seeds": [0, 1, 2]}]


@pytest.fixture
def log(tmp_path):
    return tmp_path / "HOLDOUT_LOG.md"


def test_names_that_are_protected():
    assert h.is_protected_batch(SET) and not h.is_protected_batch("case_batch_v3_seed0") and not h.is_protected_batch("dev")
    assert SET in BATCHES and BATCH_EXPECTED[SET] == 352


def test_open_needs_a_seal(log):
    with pytest.raises(h.HoldoutError, match="not sealed"):
        h.authorize_open(SET, "E024", "promote", GIT, C, partial=False, log=log)
    assert not log.exists()                                     # a refusal writes nothing


def test_lock_seals_then_open_once_and_log_first(log):
    h.lock(SET, "E024", "promote", GIT, C, log=log)
    assert [r["kind"] for r in h.read_log(log)] == ["LOCK", "LOCK", "SEAL"]
    e = h.authorize_open(SET, "E024", "promote", GIT, C, partial=False, log=log)
    rows = h.read_log(log)
    assert [r["kind"] for r in rows] == ["LOCK", "LOCK", "SEAL", "OPEN", "OPEN"] and e[0]["cand"] == rows[0]["cand"]
    with pytest.raises(h.HoldoutError, match="no second look"):
        h.authorize_open(SET, "E024", "again", GIT, C, partial=False, log=log)


def test_no_lock_after_seal_or_after_open(log):
    h.lock(SET, "E024", "promote", GIT, C, log=log)
    with pytest.raises(h.HoldoutError, match="already sealed"):
        h.lock(SET, "E024", "late", GIT, [{**C[0], "label": "late"}], log=log)
    h.authorize_open(SET, "E024", "promote", GIT, C, partial=False, log=log)
    with pytest.raises(h.HoldoutError, match="already sealed"):
        h.lock(SET, "E024", "late", GIT, [{**C[0], "label": "late"}], log=log)


def test_open_of_unsealed_label_is_refused(log):
    h.lock(SET, "E024", "promote", GIT, C, log=log)
    with pytest.raises(h.HoldoutError, match="not in the sealed set"):
        h.authorize_open(SET, "E024", "promote", GIT, [{**C[0], "label": "other"}], partial=False, log=log)
    assert [r["kind"] for r in h.read_log(log)] == ["LOCK", "LOCK", "SEAL"]


def test_changed_candidate_commit_or_seeds_is_refused(log):
    h.lock(SET, "E024", "promote", GIT, C, log=log)
    for git, cands in (({"sha": "def5678", "dirty": False}, C),
                       (GIT, [C[0], {**C[1], "params": {"time_limit": 9}}]),
                       (GIT, [C[0], {**C[1], "seeds": [0, 1]}])):
        with pytest.raises(h.HoldoutError, match="differs from the locked"):
            h.authorize_open(SET, "E024", "promote", git, cands, partial=False, log=log)
    assert [r["kind"] for r in h.read_log(log)] == ["LOCK", "LOCK", "SEAL"]        # nothing was opened


def test_dirty_tree_no_git_partial_and_missing_round_are_refused(log):
    for git, kw, msg in (({"sha": "abc", "dirty": True}, {}, "uncommitted"), ({"sha": "", "dirty": False}, {}, "no git"),
                         (GIT, {"partial": True}, "whole")):
        with pytest.raises(h.HoldoutError, match=msg):
            h.authorize_open(SET, "E1", "r", git, C[:1], **{"partial": False, **kw}, log=log)
    with pytest.raises(h.HoldoutError, match="required"):
        h.lock(SET, "", "r", GIT, C, log=log)
    with pytest.raises(h.HoldoutError, match="required"):
        h.lock(SET, "E1", "", GIT, C, log=log)


def test_one_round_per_holdout(log):
    h.lock(SET, "E024", "promote", GIT, C, log=log)
    with pytest.raises(h.HoldoutError, match="already sealed"):
        h.lock(SET, "E025", "promote", GIT, C, log=log)
    with pytest.raises(h.HoldoutError, match="not E025"):
        h.authorize_open(SET, "E025", "promote", GIT, C, partial=False, log=log)


def test_read_gate_closed_until_first_open(log, monkeypatch):
    monkeypatch.setattr(h, "LOG", log)
    with pytest.raises(h.HoldoutError, match="not been opened"):
        h.require_read(SET)
    h.lock(SET, "E024", "promote", GIT, C, log=log)
    with pytest.raises(h.HoldoutError, match="not been opened"):
        h.require_read(SET)                                      # sealed is not opened
    h.authorize_open(SET, "E024", "promote", GIT, C, partial=False, log=log)
    h.require_read(SET)                                          # no raise
    h.require_read("case_batch_v3_seed0")                        # unprotected names are never gated


def test_unprotected_names_are_not_handled_here(log):
    with pytest.raises(h.HoldoutError, match="not a protected"):
        h.lock("case_batch_v3_seed0", "E1", "r", GIT, C, log=log)


def test_cli_refuses_without_lock_and_leaves_the_real_log_alone():
    real = ROOT / "experiments" / "HOLDOUT_LOG.md"
    before = real.read_bytes() if real.exists() else None
    for args in (["-s", "wait"], ["-s", "wait", "--reason", "x"], ["-s", "wait", "--reason", "x", "--round", "E9"], ["-s", "wait", "--reason", "x", "--round", "E9", "-q", "K013"]):
        r = subprocess.run([sys.executable, "scripts/run_lab.py", "bench", "--set", SET, *args], cwd=ROOT, capture_output=True, text=True)
        assert r.returncode == 1 and "Error" in r.stdout, (args, r.stdout[-300:], r.stderr[-300:])
    assert (real.read_bytes() if real.exists() else None) == before


def test_viewer_and_web_never_load_a_protected_batch():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ws", ROOT / "scripts" / "web_server.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    mod.BATCH_NAME = SET
    assert mod._load_batch() == {}
    r = subprocess.run([sys.executable, "experiments/E022_cases/build_viewer.py", "--batch-id", "v3_holdout_seed1"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode != 0 and "protected" in (r.stdout + r.stderr)
