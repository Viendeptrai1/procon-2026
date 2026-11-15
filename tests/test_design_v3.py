"""Round v3 is pre-registered: protocol hash, locked outputs, sealed seed, quotas, no overwrite."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

E = Path(__file__).resolve().parents[1] / "experiments" / "E022_cases"
RES = E / "results"


def test_protocol_unchanged_since_registration():
    assert hashlib.sha256((E / "PROTOCOL_v3.md").read_bytes()).hexdigest() == (RES / "PROTOCOL_v3.sha256").read_text().split()[0]


def test_code_never_generates_the_sealed_seed():
    code = "\n".join(l for l in (E / "design_v3.py").read_text().splitlines() if not l.strip().startswith(('"""', "#")))
    assert "20261116" not in code.replace('"""', "")


def test_locked_v3_is_consistent_and_confirm_matches_the_rule():
    lock = json.loads((RES / "cases_v3_draft.json").read_text())
    conf = json.loads((RES / "v3_confirm.json").read_text())
    v = np.array(lock["l3_vectors"])
    assert v.shape == (48, 10) and len(set(map(tuple, v.round(9).tolist()))) == 48
    assert lock["hash"] == hashlib.sha256(json.dumps(lock["l3_vectors"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert conf["lock_hash"] == lock["hash"] and [r["v3"]["probe_seed"] for r in conf["rows"]] == [20261201, 20261202, 20261203, 20261204, 20261205]
    n = sum(r["v3"]["design_p95"] <= r["v3"]["ctrl_p10_p95"] and r["v3"]["design_max"] <= r["v3"]["ctrl_p10_max"] for r in conf["rows"])
    assert n == conf["v3_sets_passing"] and conf["accepted"] == (n >= 4)


def test_stage_outputs_are_never_overwritten(tmp_path):
    import sys
    sys.path.insert(0, str(E))
    import design_v3
    p = tmp_path / "x.json"; design_v3.write_once(p, {"a": 1})
    with pytest.raises(SystemExit):
        design_v3.write_once(p, {"a": 2})


def test_v3_l3_keeps_the_quotas():
    import sys
    sys.path.insert(0, str(E))
    import design_v3, design
    cand, cvec = design_v3.pool()
    lock = json.loads((RES / "cases_v3_draft.json").read_text())
    cs = [cand[i] for i in lock["l3_pool_indices"]]
    assert all(sum(c["days"] == d for c in cs) >= design.QUOTA_DAYS for d in range(4, 11))
    assert all(sum(c["agents"] == a for c in cs) >= design.QUOTA_AGENTS for a in range(4, 8))
    assert sum(design.central(c) for c in cs) >= design.QUOTA_CENTRAL
