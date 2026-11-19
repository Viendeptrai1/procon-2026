"""Runner integration of a manifest batch: one verified load, filters applied to board, metadata and traffic alike,
benchmark_instance_key in every record, plain sets untouched."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.lab import instances
from src.lab.benchmark import run_benchmark
from src.lab.instances import BATCH_EXPECTED, BatchError, load_for_runner, load_set

ROOT = Path(__file__).resolve().parents[1]
NAME = "case_batch_draft1_seed0"
pytestmark = pytest.mark.skipif(not instances.BATCHES[NAME].exists(), reason="draft batch not generated")


def test_full_batch_is_400_and_consistent():
    a = load_for_runner(NAME)
    names = {n for n, _, _ in a["instances"]}
    assert len(names) == BATCH_EXPECTED[NAME] == 400
    assert names == set(a["meta"]) == set(a["traffic"]) == set(a["keys"])
    assert len(set(a["keys"].values())) == 400 and a["fingerprint"] == "4c38dec49a27dd44" and a["skipped"] == []


def test_filter_selects_the_same_names_everywhere():
    a = load_for_runner(NAME, "K001")
    names = {n for n, _, _ in a["instances"]}
    assert names == set(a["meta"]) == set(a["traffic"]) == set(a["keys"]) == {f"CASE_K001_{s}" for s in ("heavy", "light", "mid", "quiet")}
    assert a["fingerprint"] != load_for_runner(NAME)["fingerprint"]
    assert load_for_runner(NAME, "K001")["fingerprint"] == a["fingerprint"]
    one = load_for_runner(NAME, "CASE_K049_mid")
    assert [n for n, _, _ in one["instances"]] == ["CASE_K049_mid"] and list(one["keys"].values()) == ["draft1_seed0/K049/0/mid"]
    assert [n for n, _, _ in load_for_runner(NAME, "draft1_seed0/K049/0/mid")["instances"]] == ["CASE_K049_mid"]


def test_unknown_filter_is_an_error_not_an_empty_run():
    with pytest.raises(BatchError, match="no instance matches"):
        load_for_runner(NAME, "K999")


def test_a_batch_of_the_wrong_size_is_refused(monkeypatch):
    monkeypatch.setitem(instances.BATCH_EXPECTED, NAME, 399)
    with pytest.raises(BatchError, match="expected 399"):
        load_for_runner(NAME)


def test_plain_set_is_unchanged():
    a = load_for_runner("dev")
    inst, fp, skipped = load_set("dev")
    assert a["fingerprint"] == fp == "2d82b50941c62751" and [n for n, _, _ in a["instances"]] == [n for n, _, _ in inst] and a["keys"] == {}


def test_every_record_carries_the_key_and_traffic_is_used():
    a = load_for_runner(NAME, "K049")
    res = run_benchmark("wait", a["instances"], NAME, a["fingerprint"], traffic=a["traffic"], keys=a["keys"])
    keys = {r["instance"]: r["benchmark_instance_key"] for r in res["records"]}
    assert keys == a["keys"] and res["set_fingerprint"] == a["fingerprint"]
    plain = run_benchmark("wait", a["instances"], NAME, a["fingerprint"])
    assert all("benchmark_instance_key" not in r for r in plain["records"])      # no keys given, none invented


def test_cli_bench_and_compare_by_layer(tmp_path):
    cmd = [sys.executable, "scripts/run_lab.py"]
    for sol in ("wait", "greedy"):
        out = subprocess.run(cmd + ["bench", "--set", NAME, "-q", "K049", "-s", sol, "--out", str(tmp_path)], cwd=ROOT, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr[-800:]
    res = json.loads((tmp_path / f"{NAME}__greedy.json").read_text(encoding="utf-8"))
    assert res["batch"] == {"name": NAME, "n_instances": 4, "fingerprint": res["set_fingerprint"], "partial": True}
    assert all(r["benchmark_instance_key"].startswith("draft1_seed0/K049/0/") for r in res["records"])
    cmp_ = subprocess.run(cmd + ["compare", str(tmp_path / f"{NAME}__wait.json"), str(tmp_path / f"{NAME}__greedy.json"), "--by", "layer", "--by", "scenario", "--partial-ok"],
                          cwd=ROOT, capture_output=True, text=True)
    assert cmp_.returncode == 0 and "L2" in cmp_.stdout, cmp_.stderr[-800:]
    bad = subprocess.run(cmd + ["bench", "--set", NAME, "-q", "K999", "-s", "wait"], cwd=ROOT, capture_output=True, text=True)
    assert bad.returncode == 1 and "no instance matches" in bad.stdout
