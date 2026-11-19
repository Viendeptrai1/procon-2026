"""Batch v3_seed0: v3 L3 cases materialized from the locked selection, built once, verified; R-049 and R-050 regressions."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.lab.instances import BATCHES, BatchError, load_for_runner

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "experiments" / "E022_cases"
RES = E / "results"
NAME = "case_batch_v3_seed0"
pytestmark = pytest.mark.skipif(not BATCHES[NAME].exists(), reason="v3 batch not generated")


def canon(cases):
    return hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def test_cases_v3_are_v2_fixed_cases_plus_the_locked_l3():
    v2 = json.loads((RES / "cases_draft.json").read_text(encoding="utf-8"))["cases"]
    doc = json.loads((RES / "cases_v3.json").read_text(encoding="utf-8"))
    v3 = doc["cases"]
    lock = json.loads((RES / "cases_v3_draft.json").read_text())
    assert len(v3) == 148 and v3[:100] == v2[:100] and [c["layer"] for c in v3[100:]] == ["L3"] * 48
    assert [c["id"] for c in v3] == [f"K{k:03d}" for k in range(1, 149)]
    assert [c["selection"]["pool_index"] for c in v3[100:]] == lock["l3_pool_indices"]
    assert doc["cases_sha256_canonical"] == canon(v3) and doc["meta"]["l3_selection"]["lock_hash"] == lock["hash"]
    assert v3[100:] != v2[100:]                                                        # the L3 really changed


def test_batch_is_complete_and_clean():
    man = json.loads((RES / "batch_v3_seed0_manifest.json").read_text(encoding="utf-8"))
    summ = json.loads((RES / "batch_v3_seed0_summary.json").read_text(encoding="utf-8"))
    assert man["batch"]["batch_id"] == "v3_seed0" and man["batch"]["cases_file"].endswith("cases_v3.json")
    assert man["batch"]["cases_sha256_canonical"] == json.loads((RES / "cases_v3.json").read_text(encoding="utf-8"))["cases_sha256_canonical"]
    assert summ["built"] == summ["expected_instances"] == 400 and summ["failed"] == 0
    assert summ["cases_with_postcondition_violations"] == [] and summ["duplicate_instance_names"] == [] and summ["duplicate_payload_hashes"] == []
    assert summ["old_set_fingerprints"]["unchanged"] is True
    prov = json.loads((RES / "batch_v3_seed0_provenance.json").read_text(encoding="utf-8"))
    assert prov["cases_sha256_canonical"] == man["batch"]["cases_sha256_canonical"]


def test_runner_loads_the_v3_batch_and_it_differs_from_v2():
    a = load_for_runner(NAME)
    assert len(a["instances"]) == 400 and len({k.split("/")[0] for k in a["keys"].values()}) == 1 and all(k.startswith("v3_seed0/") for k in a["keys"].values())
    assert a["fingerprint"] != load_for_runner("case_batch_draft1_seed0")["fingerprint"]
    assert len(load_for_runner(NAME, "K101")["instances"]) == 1                          # L3 is mid only


def test_realized_coverage_diagnostic_is_recorded():
    d = json.loads((RES / "v3_realized_check.json").read_text())
    assert d["sets_passing_realized"] == sum(r["realized_pass_both"] for r in d["rows"]) and len(d["rows"]) == 6
    assert d["max_abs_realized_minus_requested_normalized"] < 0.05


def test_lock_with_wrong_hash_or_indices_is_refused():
    sys.path.insert(0, str(E))
    import design_v3
    lock = json.loads((RES / "cases_v3_draft.json").read_text())
    cand, cvec = design_v3.pool()
    design_v3.verify_lock(lock, cand, cvec)                                                # the real one passes
    for bad in ({**lock, "hash": "0" * 64}, {**lock, "l3_pool_indices": lock["l3_pool_indices"][::-1]},
                {**lock, "l3_vectors": lock["l3_vectors"][:-1] + [[0.5] * 10]}):
        with pytest.raises(SystemExit):
            design_v3.verify_lock(bad, cand, cvec)


def test_compare_output_survives_a_legacy_windows_code_page(tmp_path):
    """R-049: the comparison table was printed with a non-ASCII arrow and crashed under cp1258."""
    env = {**os.environ, "PYTHONIOENCODING": "cp1258", "PYTHONUTF8": "0"}
    for sol in ("wait", "greedy"):
        r = subprocess.run([sys.executable, "scripts/run_lab.py", "bench", "--set", NAME, "-q", "K101", "-s", sol, "--out", str(tmp_path)],
                           cwd=ROOT, capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stderr[-600:]
    c = subprocess.run([sys.executable, "scripts/run_lab.py", "compare", str(tmp_path / f"{NAME}__wait.json"), str(tmp_path / f"{NAME}__greedy.json"), "--partial-ok"],
                       cwd=ROOT, capture_output=True, text=True, env=env, encoding="cp1258", errors="replace")
    assert c.returncode == 0 and "UnicodeEncodeError" not in c.stderr, c.stderr[-600:]
