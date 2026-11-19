"""Case -> map generator (E022 step 2). The contract is experiments/E022_cases/CASE_TO_MAP.md."""
import hashlib
import json
from collections import deque
from pathlib import Path

import pytest

from src.core.hex_grid import HexGrid
from src.lab import generator as old_generator
from src.lab.case_generator import CASE_GENERATOR_VERSION, CaseNotRealizable, config_hash, generate_case, realized, validate_case, wrap_real
from src.lab.traffic import make_variant
from src.lab.instances import SETS

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "experiments" / "E022_cases" / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"]
GEN = [c for c in CASES if c["layer"] != "L1"]
# a fixed spread over layers and sizes keeps the suite fast; every case is built in test_every_case_builds
SAMPLE = [c for c in GEN if c["id"] in {"K013", "K049", "K089", "K104", "K116", "K135", "K140", "K148"}] or GEN[::17]


def test_old_generator_untouched():
    assert old_generator.GENERATOR_VERSION == 3


def test_every_case_builds():
    for c in GEN:
        generate_case(c, 0)


@pytest.mark.parametrize("case", SAMPLE, ids=lambda c: c["id"])
def test_instance_follows_case(case):
    p = generate_case(case, 0)
    d, r = p["data"], p["metadata"]["realized"]
    W, H = case["W"], case["H"]
    m = d["map"]
    assert (m["width"], m["height"]) == (W, H)
    flat = [c for row in m["cells"] for c in row]
    assert len(d["daySteps"]) == case["days"] == len(d["daySeconds"])
    assert all(isinstance(x, int) and x >= 1 for x in d["daySteps"])
    assert abs(r["s"] - case["s"]) <= 0.5 / (case["days"] * (W + H)) + 1e-4
    assert abs(r["phi"] - case["phi"]) <= 0.5 / d["daySteps"][0] + 1e-4
    assert sum(d["daySteps"]) == int(case["s"] * (W + H) * case["days"] + 0.5)
    assert d["busyThreshold"] == case["busy"] and d["jammedThreshold"] == case["jam"]
    assert len(d["spots"]) == case["spots"] and r["brands"] == case["brands"]
    assert len(d["teams"]) == 1 and len(d["teams"][0]["agents"]) == case["agents"]
    n = W * H
    for got, want in zip(r["terrain"][1:], case["terrain"][1:]):
        assert want - 1.0 / n - 1e-4 <= got <= want + 1e-4          # floor counts of road, mountain, pond
    assert all(s["stocks"] == case["agents"] for s in d["spots"])
    # every brand has a spot; spots are plain cells with a road neighbour; agents are plain non-spot cells
    assert {s["brand"] for s in d["spots"]} == set(range(case["brands"]))
    grid = HexGrid(W, H, m["cells"])
    spot_cells = {s["pos"] for s in d["spots"]}
    for q in spot_cells:
        assert flat[q] == 0 and any(flat[v] == 1 for _, v in grid.get_all_neighbors(q))
    starts = d["teams"][0]["agents"]
    assert all(flat[a] == 0 and a not in spot_cells for a in starts) and len(set(starts)) == len(starts)
    # all passable cells are connected
    passable = [q for q in range(n) if flat[q] != 3]
    seen, queue = {passable[0]}, deque([passable[0]])
    while queue:
        u = queue.popleft()
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            if v not in seen:
                seen.add(v); queue.append(v)
    assert len(seen) == len(passable)


def test_deterministic_and_seeded():
    c = SAMPLE[0]
    assert generate_case(c, 0) == generate_case(c, 0)
    assert generate_case(c, 0)["data"] != generate_case(c, 1)["data"]


def test_metadata_ids():
    p = generate_case(SAMPLE[0], 3)
    md = p["metadata"]
    assert md["case_id"] == SAMPLE[0]["id"] and md["map_seed"] == 3 and md["case_generator_version"] == CASE_GENERATOR_VERSION and len(md["case_hash"]) == 16
    assert p["name"] == f"CASE_{SAMPLE[0]['id']}"


def test_unrealizable_case_raises():
    c = dict(next(x for x in GEN))
    c["spots"] = 10_000
    with pytest.raises(CaseNotRealizable):
        generate_case(c, 0)


def test_real_case_wrapper_keeps_the_original():
    c = next(x for x in CASES if x["layer"] == "L1")
    src = ROOT / c["source_file"]
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    payload = json.loads(src.read_text(encoding="utf-8"))
    wrapped = wrap_real(c, payload)
    assert wrapped["data"]["map"] == payload["data"]["map"] and wrapped["data"]["daySteps"] == payload["data"]["daySteps"]
    assert wrapped["data"]["fuelLimits"] == payload["data"]["fuelLimits"]
    wrapped["data"]["map"]["cells"][0][0] = 99                       # a copy: the original dict is untouched
    assert payload["data"]["map"]["cells"][0][0] != 99
    assert hashlib.sha256(src.read_bytes()).hexdigest() == before
    bad = dict(c, map_spots_sha256="0" * 16)
    with pytest.raises(CaseNotRealizable):
        wrap_real(bad, payload)


def test_frozen_set_fingerprints_unchanged():
    from src.lab.instances import load_set
    assert load_set("dev")[1] == "2d82b50941c62751"
    assert load_set("dev_tr")[1] == "cfab6949823cbffe"


# --- review R-037: an impossible case is refused, never built with other numbers -------------------------------------

@pytest.mark.parametrize("change", [
    {"brands": 10_000}, {"brands": 0}, {"agents": 0}, {"days": 0}, {"days": 4.5}, {"W": True},
    {"s": float("nan")}, {"phi": 0}, {"t": 1.5}, {"terrain": [0.5, 0.5]}, {"terrain": [0.9, 0.3, 0.0, 0.0]},
    {"busy": 5, "jam": 5}, {"jam": 0},
])
def test_invalid_case_is_refused(change):
    c = dict(GEN[0], **change)
    with pytest.raises(CaseNotRealizable):
        generate_case(c, 0)


def test_more_brands_than_spots_is_refused_not_truncated():
    c = dict(GEN[0]); c["brands"] = c["spots"] + 1
    with pytest.raises(CaseNotRealizable, match="brands"):
        generate_case(c, 0)
    validate_case(GEN[0])                                          # a valid case passes


def test_every_valid_case_passes_validation():
    for c in CASES:
        validate_case(c)


# --- review R-038: one metadata schema for synthetic and real instances -----------------------------------------------

REQUIRED_META = {"case_id", "case_hash", "layer", "origin_kind", "map_seed", "case_generator_version", "realized"}


def _real_cases():
    return [c for c in CASES if c["layer"] == "L1"]


def test_synthetic_metadata_schema():
    md = generate_case(SAMPLE[0], 2)["metadata"]
    assert REQUIRED_META <= set(md) and md["origin_kind"] == "synthetic" and md["map_seed"] == 2


@pytest.mark.parametrize("case", _real_cases(), ids=lambda c: c["id"])
def test_real_metadata_schema_survives_traffic_variant(case):
    base = wrap_real(case, json.loads((ROOT / case["source_file"]).read_text(encoding="utf-8")))
    for level in ("quiet", "heavy"):
        md = make_variant(base, f"{base['name']}_{level}", level)["metadata"]
        assert REQUIRED_META <= set(md)
        assert md["origin_kind"] == "real" and md["map_seed"] is None and md["case_generator_version"] == CASE_GENERATOR_VERSION
        assert md["realized"] is not None and md["realized"]["spots"] == case["spots"] and md["realized"]["agents"] == case["agents"]
        assert md["config_sha256"] == case["config_sha256"]


# --- review R-039: the whole recorded match configuration of an L1 case is checked --------------------------------------

@pytest.mark.parametrize("field,change", [
    ("fuelLimits", lambda v: v + 100),
    ("daySteps", lambda v: [v[0] + 1] + v[1:]),
    ("daySeconds", lambda v: [v[0] + 5] + v[1:]),
    ("busyThreshold", lambda v: v + 1),
    ("jammedThreshold", lambda v: v + 1),
])
def test_real_wrapper_detects_changed_configuration(field, change):
    c = _real_cases()[0]
    payload = json.loads((ROOT / c["source_file"]).read_text(encoding="utf-8"))
    payload["data"][field] = change(payload["data"][field])
    with pytest.raises(CaseNotRealizable, match="configuration"):
        wrap_real(c, payload)


def test_real_wrapper_detects_changed_start_cells():
    c = _real_cases()[0]
    payload = json.loads((ROOT / c["source_file"]).read_text(encoding="utf-8"))
    payload["data"]["teams"][0]["agents"] = list(reversed(payload["data"]["teams"][0]["agents"])) if len(set(payload["data"]["teams"][0]["agents"])) > 1 else payload["data"]["teams"][0]["agents"]
    payload["data"]["teams"][0]["agents"][0] = (payload["data"]["teams"][0]["agents"][0] + 1) % 100
    with pytest.raises(CaseNotRealizable):
        wrap_real(c, payload)


def test_config_hash_ignores_names_players_and_traffic():
    c = _real_cases()[0]
    d = json.loads((ROOT / c["source_file"]).read_text(encoding="utf-8"))["data"]
    h = config_hash(d)
    d2 = json.loads(json.dumps(d)); d2["game_id"] = "other"; d2["players"] = 99; d2["traffic"] = {"x": 1}
    assert config_hash(d2) == h


# --- review R-041: the bounds of the Vietnam statement (side 8-32, 4-10 days, 3-8 agents) -------------------------------

@pytest.mark.parametrize("field,bad", [
    ("days", 3), ("days", 11), ("days", 1), ("agents", 2), ("agents", 9), ("W", 7), ("W", 33), ("H", 7), ("H", 33),
])
def test_values_outside_the_statement_are_refused(field, bad):
    c = dict(GEN[0], **{field: bad})
    with pytest.raises(CaseNotRealizable, match=field):
        validate_case(c)
    with pytest.raises(CaseNotRealizable, match=field):
        generate_case(c, 0)


@pytest.mark.parametrize("field,edge", [("days", 4), ("days", 10), ("agents", 3), ("agents", 8), ("W", 8), ("W", 32), ("H", 8), ("H", 32)])
def test_rule_limits_are_inclusive(field, edge):
    c = dict(GEN[0], **{field: edge})
    validate_case(c)                       # the validator accepts the edge; building it is a separate question


# --- review R-042: gameplay of known cases is locked (data only, no metadata, no traffic) ---------------------------------
# Hashes were taken from the v1 generator and confirmed equal to the stored pilot maps. A deliberate change of gameplay
# needs a new RNG_TAG or generator version and these hashes updated with a reason in REPORT.md.

GOLDEN = {                        # id: sha256(canonical json of data, seed 0)[:16]
    "K016": "c10c4222a2ba8c59",   # 25x25, 10 days, rounding on sigma and rho
    "K020": "534fba84c6a2a8e1",   # 30x30, 4 days
    "K040": "0d78808388a4f629",   # 30x30, 10 days
    "K049": "a5f7aac74f2dd973",   # 16x16, small, rounding
    "K085": "9494f3ee443a43fe",   # L4 corner, 16x16, 4 days
    "K100": "f6611872727cbac0",   # L4 corner, 32x32, 10 days
    "K101": "c1cd1a57838482f4",   # L3, 24x21
    "K113": "611decca2277c51f",   # L3, 16x20, 7 agents
}


@pytest.mark.parametrize("cid", sorted(GOLDEN))
def test_gameplay_is_locked(cid):
    case = next(c for c in CASES if c["id"] == cid)
    data = generate_case(case, 0)["data"]
    assert hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16] == GOLDEN[cid]


# --- E022 draft batch (experiments/E022_cases/batch.py): the stored manifest agrees with the files on disk ------------------

BATCH = ROOT / "experiments" / "E022_cases" / "results" / "batch_draft1_seed0_manifest.json"


@pytest.mark.skipif(not BATCH.exists(), reason="draft batch not generated")
def test_batch_manifest_matches_files():
    man = json.loads(BATCH.read_text(encoding="utf-8"))
    rows = man["attempts"]
    expected = sum(4 if c["traffic"] == "all4" else 1 for c in CASES)
    assert len(rows) == expected == 400
    assert all(r["status"] == "success" and not r["postcondition_violations"] for r in rows)
    assert len({r["instance_name"] for r in rows}) == len({r["file"] for r in rows}) == len({r["payload_sha256"] for r in rows}) == len(rows)
    assert {r["case_id"] for r in rows} == {c["id"] for c in CASES}
    for r in rows:
        f = ROOT / r["file"]
        assert hashlib.sha256(f.read_bytes()).hexdigest() == r["payload_sha256"]
        md = json.loads(f.read_text(encoding="utf-8"))["metadata"]
        assert md["case_id"] == r["case_id"] and md["map_seed"] == r["map_seed"] and md["origin_kind"] == r["origin_kind"]
        assert ("map_seed_null" if r["map_seed"] is None else f"map_seed_{r['map_seed']}") in r["file"]
    assert man["batch"]["status"].startswith("DRAFT") and man["batch"]["map_seeds"] == [0]
