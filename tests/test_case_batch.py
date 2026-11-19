"""Manifest-driven loading of the E022 draft batch (review R-043 to R-045) and its provenance addendum."""
import hashlib
import importlib.util
import json
import shutil
from collections import Counter
from pathlib import Path

import pytest

from src.lab import instances
from src.lab.instances import BatchError, load_batch, load_batch_meta, load_batch_traffic

ROOT = Path(__file__).resolve().parents[1]
E022 = ROOT / "experiments" / "E022_cases"
NAME = "case_batch_draft1_seed0"
MAN = E022 / "results" / "batch_draft1_seed0_manifest.json"
PROV = E022 / "results" / "batch_draft1_seed0_provenance.json"
pytestmark = pytest.mark.skipif(not (MAN.exists() and PROV.exists()), reason="draft batch not generated")


def _mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_loads_every_instance_once():
    ins, fp, skipped = load_batch(NAME, expected=400)
    assert len(ins) == 400 and skipped == []
    names = [n for n, _, _ in ins]
    assert len(set(names)) == 400 and all(n.startswith("CASE_K") for n in names)
    assert sum(n.endswith("_quiet") for n in names) == 84            # 12 real + 72 L2 maps; L3 and L4 are mid only
    assert fp == load_batch(NAME)[1] and len(fp) == 16


def test_meta_and_traffic_cover_the_same_400():
    ins, _, _ = load_batch(NAME)
    meta, traffic = load_batch_meta(NAME), load_batch_traffic(NAME)
    assert set(meta) == set(traffic) == {n for n, _, _ in ins} and len(meta) == 400
    assert Counter(m["layer"] for m in meta.values()) == {"L1": 48, "L2": 288, "L3": 48, "L4": 16}
    keys = {m["benchmark_instance_key"] for m in meta.values()}
    assert len(keys) == 400 and all(k.startswith("draft1_seed0/") for k in keys)
    assert len({m["source_instance_id"] for m in meta.values()}) == 388   # source ids repeat: never a join key


def test_board_matches_the_stored_data():
    ins, _, _ = load_batch(NAME)
    meta = load_batch_meta(NAME)
    name, board, team = next(i for i in ins if i[0] == "CASE_K148_mid")
    assert meta[name]["case_id"] == "K148" and meta[name]["map_seed"] == 0
    assert board.players == 46 and len(team.agents) >= 3


def test_only_filter():
    one, _, _ = load_batch(NAME, only="K001")
    assert sorted(n for n, _, _ in one) == [f"CASE_K001_{s}" for s in ("heavy", "light", "mid", "quiet")]
    key = next(m["benchmark_instance_key"] for n, m in load_batch_meta(NAME).items() if n == "CASE_K148_mid")
    assert [n for n, _, _ in load_batch(NAME, only=key)[0]] == ["CASE_K148_mid"]


def test_does_not_read_files_outside_the_manifest():
    # the pilot has CASE_*.json of the same names under another folder; they must not enter the batch
    assert len(load_batch(NAME)[0]) == 400
    rows = json.loads(MAN.read_text(encoding="utf-8"))["attempts"]
    assert all("case_batch/draft1_seed0/" in r["file"] for r in rows)


def _patched(tmp_path, monkeypatch, edit):
    man = json.loads(MAN.read_text(encoding="utf-8"))
    edit(man)
    f = tmp_path / "m.json"
    f.write_text(json.dumps(man), encoding="utf-8")
    monkeypatch.setitem(instances.BATCHES, "tmp_batch", f)
    return "tmp_batch"


def test_altered_hash_is_an_error(tmp_path, monkeypatch):
    n = _patched(tmp_path, monkeypatch, lambda m: m["attempts"][0].__setitem__("payload_sha256", "0" * 64))
    with pytest.raises(BatchError, match="differs"):
        load_batch(n)


def test_missing_file_is_an_error(tmp_path, monkeypatch):
    n = _patched(tmp_path, monkeypatch, lambda m: m["attempts"][3].__setitem__("file", "data/instances/case_batch/draft1_seed0/none.json"))
    with pytest.raises(BatchError, match="missing"):
        load_batch(n)


def test_failed_row_is_an_error_not_a_skip(tmp_path, monkeypatch):
    n = _patched(tmp_path, monkeypatch, lambda m: m["attempts"][5].update(status="unrealizable", reason="x"))
    with pytest.raises(BatchError, match="unrealizable"):
        load_batch(n)


def test_duplicate_name_is_an_error(tmp_path, monkeypatch):
    n = _patched(tmp_path, monkeypatch, lambda m: m["attempts"][1].__setitem__("instance_name", m["attempts"][0]["instance_name"]))
    with pytest.raises(BatchError, match="instance_name|duplicate"):      # now caught earlier: the name no longer matches the file
        load_batch(n)


def test_wrong_expected_count_is_an_error():
    with pytest.raises(BatchError, match="expected 399"):
        load_batch(NAME, expected=399)


# ---- provenance addendum (R-043, R-044, R-045)
def test_provenance_canonical_hash_is_computed_and_matches():
    prov = json.loads(PROV.read_text(encoding="utf-8"))
    cov = json.loads((E022 / "results" / "coverage_summary.json").read_text(encoding="utf-8"))
    cases = json.loads((E022 / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"]
    pm = _mod(E022 / "provenance.py", "e022_prov")
    assert prov["cases_sha256_canonical"] == cov["cases_sha256_canonical"] == pm.canonical_cases_sha256(cases)
    assert prov["cases_sha256_canonical"] == "07cbbfc2be151af3743c463aa77be2214c4f8dd018ffaa9d9b49207ab242b4fc"


def test_provenance_keys_are_unique_and_source_id_repeats_are_recorded():
    prov = json.loads(PROV.read_text(encoding="utf-8"))
    inst = prov["benchmark_instance_key"]["instances"]
    assert prov["benchmark_instance_key"]["n_unique"] == len(inst) == 400
    assert len({v["instance_name"] for v in inst.values()}) == 400
    d = prov["duplicate_source_instance_ids"]
    assert (d["groups"], d["files"], d["distinct_ids"]) == (8, 20, 388)
    assert sum(len(v) for v in d["detail"].values()) == 20 and all(k in inst for v in d["detail"].values() for k in v)


def test_provenance_hashes_are_newline_independent():
    prov = json.loads(PROV.read_text(encoding="utf-8"))["source_hashes"]
    assert prov["scheme"] == "utf8-lf-sha256"
    pm = _mod(E022 / "provenance.py", "e022_prov2")
    # the generator sources are frozen with the batch: a change here means a new generator version and a new batch
    for p in ("src/lab/case_generator.py", "src/lab/generator.py", "src/lab/traffic.py"):
        assert pm.sha_lf(ROOT / p) == prov["generation_sources"][p] == prov["manifest_raw_at_generation"][p], p


def test_sha_lf_folds_crlf(tmp_path):
    pm = _mod(E022 / "provenance.py", "e022_prov3")
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_bytes(b"x\ny\n")
    b.write_bytes(b"x\r\ny\r\n")
    assert pm.sha_lf(a) == pm.sha_lf(b) == hashlib.sha256(b"x\ny\n").hexdigest()


def test_batch_py_and_provenance_use_the_same_rules():
    bm, pm = _mod(E022 / "batch.py", "e022_batch"), _mod(E022 / "provenance.py", "e022_prov4")
    cases = json.loads((E022 / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"]
    assert bm.canonical_cases_sha256(cases) == pm.canonical_cases_sha256(cases)
    assert bm.benchmark_key("b", "K001", None, "mid") == pm.benchmark_key("b", "K001", None, "mid") == "b/K001/null/mid"
    assert bm.benchmark_key("b", "K013", 0, "quiet") == "b/K013/0/quiet"
    f = E022 / "provenance.py"
    assert bm.sha_lf(f) == pm.sha_lf(f)


# ---- R-046: what the manifest says about an instance must be what the file says (every loader, same identity)
from src.lab.instances import load_batch_all   # noqa: E402

LOADERS = [lambda n: load_batch(n, expected=400), load_batch_meta, load_batch_traffic, lambda n: load_batch_all(n, 400)]


def test_load_batch_all_is_one_consistent_view():
    a = load_batch_all(NAME, 400)
    names = {n for n, _, _ in a["instances"]}
    assert names == set(a["meta"]) == set(a["traffic"]) and len(names) == 400
    assert a["fingerprint"] == load_batch(NAME)[1]
    assert all(a["meta"][n]["benchmark_instance_key"].startswith("draft1_seed0/") for n in names)
    assert all(t.scenario == a["meta"][n]["scenario"] for n, t in a["traffic"].items())


@pytest.mark.parametrize("loader", LOADERS, ids=["load_batch", "meta", "traffic", "all"])
def test_wrong_but_unique_name_is_rejected_by_every_loader(tmp_path, monkeypatch, loader):
    n = _patched(tmp_path, monkeypatch, lambda m: m["attempts"][0].__setitem__("instance_name", "WRONG_BUT_UNIQUE"))
    with pytest.raises(BatchError, match="instance_name"):
        loader(n)


@pytest.mark.parametrize("field,value,needle", [
    ("instance_id", "not-the-id", "instance_id"),
    ("case_id", "K999", "case_id"),
    ("layer", "L9", "layer"),
    ("origin_kind", "synthetic", "origin_kind"),     # row 0 is a real map (K001)
    ("map_seed", 7, "map_seed"),
    ("scenario", "light", "scenario"),
    ("benchmark_instance_key", "draft1_seed0/K001/null/wrong", "benchmark_instance_key"),
])
def test_manifest_label_that_differs_from_the_file_is_rejected(tmp_path, monkeypatch, field, value, needle):
    n = _patched(tmp_path, monkeypatch, lambda m: m["attempts"][0].__setitem__(field, value))
    with pytest.raises(BatchError, match=needle):
        load_batch(n)


def _with_payload(tmp_path, monkeypatch, edit):
    man = json.loads(MAN.read_text(encoding="utf-8"))
    row = man["attempts"][0]
    payload = json.loads((ROOT / row["file"]).read_text(encoding="utf-8"))
    edit(payload)
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    f = tmp_path / "p.json"
    f.write_bytes(raw)
    row["file"], row["payload_sha256"] = str(f), hashlib.sha256(raw).hexdigest()       # hash is right: only the identity is wrong
    m = tmp_path / "m.json"
    m.write_text(json.dumps(man), encoding="utf-8")
    monkeypatch.setitem(instances.BATCHES, "tmp_batch", m)
    return "tmp_batch"


def test_payload_without_traffic_is_an_error_not_a_silent_none(tmp_path, monkeypatch):
    n = _with_payload(tmp_path, monkeypatch, lambda p: p["data"].pop("traffic"))
    for loader in LOADERS:
        with pytest.raises(BatchError, match="no traffic block"):
            loader(n)


def test_traffic_block_of_another_scenario_is_rejected(tmp_path, monkeypatch):
    n = _with_payload(tmp_path, monkeypatch, lambda p: p["data"]["traffic"].__setitem__("scenario", "heavy"))
    with pytest.raises(BatchError, match="traffic.scenario"):
        load_batch_traffic(n)


def test_payload_name_changed_with_matching_hash_is_rejected(tmp_path, monkeypatch):
    n = _with_payload(tmp_path, monkeypatch, lambda p: p.__setitem__("name", "CASE_K001_other"))
    with pytest.raises(BatchError, match="instance_name"):
        load_batch(n)


def test_metadata_scenario_changed_with_matching_hash_is_rejected(tmp_path, monkeypatch):
    n = _with_payload(tmp_path, monkeypatch, lambda p: p["metadata"].__setitem__("scenario", "heavy"))
    with pytest.raises(BatchError, match="scenario"):
        load_batch_meta(n)
