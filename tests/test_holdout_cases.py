"""R-056: the geometry holdout is 136 synthetic cases and 352 instances, not the 400 a plain batch run would build."""
import importlib.util
import json
from collections import Counter
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "experiments" / "E022_cases"
RES = E / "results"


def _batch():
    spec = importlib.util.spec_from_file_location("e022_batch", E / "batch.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def test_holdout_case_file_is_v3_without_l1():
    v3 = json.loads((RES / "cases_v3.json").read_text(encoding="utf-8"))
    ho = json.loads((RES / "cases_v3_holdout.json").read_text(encoding="utf-8"))
    assert ho["cases"] == [c for c in v3["cases"] if c["layer"] != "L1"] and len(ho["cases"]) == 136
    assert ho["meta"]["derived_from_sha256_canonical"] == v3["cases_sha256_canonical"] and ho["meta"]["excluded_layers"] == ["L1"]
    assert Counter(c["layer"] for c in ho["cases"]) == {"L2": 72, "L3": 48, "L4": 16}


def test_a_batch_built_from_it_has_352_instances_and_matches_the_registry():
    from src.lab.instances import BATCH_EXPECTED
    b = _batch()
    ho = json.loads((RES / "cases_v3_holdout.json").read_text(encoding="utf-8"))["cases"]
    n = sum(len(b.scenarios_of(c)) for c in ho)
    assert n == 352 == BATCH_EXPECTED["case_batch_v3_holdout_seed1"]
    assert sum(len(b.scenarios_of(c)) for c in json.loads((RES / "cases_v3.json").read_text(encoding="utf-8"))["cases"]) == 400   # what the wrong command would build


def test_no_holdout_maps_exist_yet():
    root = E.parents[1] / "data" / "instances" / "case_batch"
    assert not (root / "v3_holdout_seed1").exists() and not (RES / "batch_v3_holdout_seed1_manifest.json").exists()
