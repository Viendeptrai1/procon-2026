"""Named benchmark instance sets: practice (cached server questions), dev and holdout (generated)."""

from __future__ import annotations
import hashlib
import json
from pathlib import Path

from ..core.models import BoardConfig, ExtTraffic, TeamConfig
from ..infra.storage import QuestionStorage

ROOT = Path(__file__).resolve().parents[2]
SETS = {
    "practice": ROOT / "data" / "questions",
    "practice_m28": ROOT / "data" / "practice_m28",  # Practice Match #28 (2026-11-20, 5 maps: 32 brands = 32 spots, short days, low fuel)
    "dev": ROOT / "data" / "instances" / "dev",
    "holdout": ROOT / "data" / "instances" / "holdout",
    "final": ROOT / "data" / "instances" / "final",  # sealed: run once, just before the contest
    "tune": ROOT / "data" / "instances" / "tune",  # pilot probes only, never a promotion decision
    "lowtune": ROOT / "data" / "instances" / "lowtune",  # tier B, fuel 60-149: probes only (E019)
    "lowho": ROOT / "data" / "instances" / "lowho",  # tier B, fuel 60-149: decides, logged like holdout
    "tight_dev": ROOT / "data" / "instances" / "tight_dev",  # tier C (Match #28 regime: 32 spots=32 brands, S=64..112, fuel=90..115): dev probes
    "tight_ho": ROOT / "data" / "instances" / "tight_ho",    # tier C unseen holdout (seed 8501): confirms anti-overfit on Match #28 regime
    "mock": ROOT / "data" / "mock",          # Mock Contest #14 questions (official, read-only)
    # dev tier A/B maps under fixed outside road load, 4 scenarios each (E020, src/lab/traffic.py)
    "dev_tr": ROOT / "data" / "instances" / "dev_tr",
    # technical pilot of the case -> map generator (E022 step 2); not a benchmark set, never used to rank solvers
    "case_pilot": ROOT / "data" / "instances" / "case_pilot",
    # OOD structured benchmark sets (chokepoint, clustered, extreme, arena): dev open, sealed blind-test only
    "ood_dev": ROOT / "data" / "instances" / "ood_dev",
    "ood_sealed": ROOT / "data" / "instances" / "ood_sealed",
}

Instance = tuple[str, BoardConfig, TeamConfig]


def load_set(name: str, only: str | None = None) -> tuple[list[Instance], str, list[str]]:
    """Load a set; returns (instances, fingerprint, skipped duplicate names).

    Instances whose question data is identical to an earlier one (e.g. Q02 == Q01) are skipped so
    they are not double-weighted. The fingerprint hashes the data of the instances actually loaded.
    """
    storage = QuestionStorage(SETS[name])
    seen: dict[str, str] = {}
    out: list[Instance] = []
    skipped: list[str] = []
    digest = hashlib.sha256()
    for meta in sorted(storage.list_saved_questions(), key=lambda m: m["name"]):
        if only and only not in (meta["name"], meta["id"]):
            continue
        data = json.loads(Path(meta["file_path"]).read_text(encoding="utf-8"))["data"]
        h = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
        if h in seen:
            skipped.append(f"{meta['name']} (= {seen[h]})")
            continue
        seen[h] = meta["name"]
        digest.update(h.encode())
        board, team = storage.load_question(Path(meta["file_path"]).name)
        out.append((meta["name"], board, team))
    return out, digest.hexdigest()[:16], skipped


def load_meta(name: str) -> dict[str, dict]:
    """Instance name -> stored metadata (profile, seed, pins for generated sets; match info for practice)."""
    out = {}
    for f in sorted(SETS[name].glob("*.json")):
        payload = json.loads(f.read_text(encoding="utf-8"))
        out[payload["name"]] = payload.get("metadata", {})
    return out


def load_traffic(name: str) -> dict[str, ExtTraffic]:
    """Instance name -> fixed outside road load, for the instances of the set that carry a `traffic` block.

    The block lives inside the question's `data`, so `load_set` already fingerprints it and keeps the
    scenarios of one map apart. It is handed to the simulator only (LabRunner.run_offline): BoardConfig
    does not read it, so no solver sees it."""
    out = {}
    for f in sorted(SETS[name].glob("*.json")):
        payload = json.loads(f.read_text(encoding="utf-8"))
        block = payload.get("data", {}).get("traffic")
        if block is not None:
            out[payload["name"]] = ExtTraffic.from_dict(block)
    return out


# ---- manifest-driven batches (E022 step 2). A batch keeps its files in sub-folders, so the one-level glob of
# SETS cannot see them; the manifest is the list of what belongs to the batch and nothing else is read.
BATCHES = {
    "case_batch_draft1_seed0": ROOT / "experiments" / "E022_cases" / "results" / "batch_draft1_seed0_manifest.json",
    "case_batch_v3_seed0": ROOT / "experiments" / "E022_cases" / "results" / "batch_v3_seed0_manifest.json",
    # Protected holdout (src/lab/holdout.py): registered, NOT generated; opened only through `holdout-lock` and `bench --round`.
    "case_batch_v3_holdout_seed1": ROOT / "experiments" / "E022_cases" / "results" / "batch_v3_holdout_seed1_manifest.json",
}
# instances a batch must have; a runner refuses a batch that loads any other number
BATCH_EXPECTED = {"case_batch_draft1_seed0": 400, "case_batch_v3_seed0": 400, "case_batch_v3_holdout_seed1": 352}


class BatchError(RuntimeError):
    """A batch file is missing, altered or not what the manifest says. Never skipped silently."""


def _batch_rows(name: str, expected: int | None = None) -> list[dict]:
    """Verified rows of a batch. Every manifest row must be `success`, its file present, its bytes equal to
    `payload_sha256`, and what the manifest says about the instance must be what the file says: instance name and id,
    case id, layer, origin, map seed, scenario, and a `traffic` block of that scenario (every instance of a batch
    has one, a quiet one included). Names and benchmark keys are unique. Raises BatchError otherwise; nothing is
    skipped or defaulted. Each verified row carries `_key` (benchmark_instance_key) and `_payload` (the parsed file),
    so every loader uses one identity."""
    from src.lab.holdout import HoldoutError, require_read           # the one read gate of every protected batch (R-054)
    try:
        require_read(name)
    except HoldoutError as e:
        raise BatchError(str(e)) from e
    manifest = json.loads(BATCHES[name].read_text(encoding="utf-8"))
    rows = manifest["attempts"]
    if expected is not None and len(rows) != expected:
        raise BatchError(f"{name}: manifest has {len(rows)} rows, expected {expected}")
    batch_id = manifest["batch"]["batch_id"]
    names, keys = set(), set()
    for r in rows:
        where = f"{name}: {r.get('case_id')}/{r.get('scenario')}"
        if r["status"] != "success":
            raise BatchError(f"{where} is {r['status']}: {r.get('reason')}")
        f = ROOT / r["file"]
        if not f.is_file():
            raise BatchError(f"{name}: missing file {r['file']}")
        raw = f.read_bytes()
        if hashlib.sha256(raw).hexdigest() != r["payload_sha256"]:
            raise BatchError(f"{name}: {r['file']} differs from the manifest hash")
        payload = json.loads(raw.decode("utf-8"))
        md = payload.get("metadata", {})
        traffic = payload.get("data", {}).get("traffic")
        key = f"{batch_id}/{r['case_id']}/{'null' if r['map_seed'] is None else r['map_seed']}/{r['scenario']}"
        checks = {"instance_name": (r["instance_name"], payload.get("name")), "instance_id": (r["instance_id"], payload.get("id")),
                  "case_id": (r["case_id"], md.get("case_id")), "layer": (r["layer"], md.get("layer")),
                  "origin_kind": (r["origin_kind"], md.get("origin_kind")), "map_seed": (r["map_seed"], md.get("map_seed")),
                  "scenario": (r["scenario"], md.get("scenario")),
                  "traffic.scenario": (r["scenario"], (traffic or {}).get("scenario")),
                  "name = CASE_<case>_<scenario>": (f"CASE_{r['case_id']}_{r['scenario']}", payload.get("name"))}
        if "benchmark_instance_key" in r:
            checks["benchmark_instance_key"] = (key, r["benchmark_instance_key"])
        if traffic is None:
            raise BatchError(f"{where}: {r['file']} has no traffic block")
        for what, (want, got) in checks.items():
            if want != got:
                raise BatchError(f"{where}: manifest says {what} = {want!r}, the file says {got!r} ({r['file']})")
        if r["instance_name"] in names or key in keys:
            raise BatchError(f"{where}: duplicate instance name or key for {r['file']}")
        names.add(r["instance_name"])
        keys.add(key)
        r["_key"], r["_payload"] = key, payload
    return rows


def _board_team(q_data: dict) -> tuple[BoardConfig, TeamConfig]:
    """Same construction as QuestionStorage.load_question, from an already read `data` block."""
    board = BoardConfig.from_dict(q_data)
    if q_data.get("teams"):
        agents = [int(a) for a in q_data["teams"][0].get("agents", [])]
    elif "agents" in q_data:
        agents = [int(a) for a in q_data.get("agents", [])]
    else:
        agents = [0] * board.players
    return board, TeamConfig(game_id=board.game_id, agents=agents)


def load_batch(name: str, only: str | None = None, expected: int | None = None) -> tuple[list[Instance], str, list[str]]:
    """Load a manifest batch like `load_set`, but nothing is deduplicated or skipped: every manifest row is an
    instance (quiet scenarios included). Names are the batch's instance names, unique by check. The fingerprint
    hashes the data of the instances loaded, in name order."""
    out: list[Instance] = []
    digest = hashlib.sha256()
    for r in sorted(_batch_rows(name, expected), key=lambda r: r["instance_name"]):
        if only and only not in (r["instance_name"], r["case_id"], r["_key"]):
            continue
        data = r["_payload"]["data"]
        digest.update(hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest().encode())
        board, team = _board_team(data)
        out.append((r["instance_name"], board, team))
    return out, digest.hexdigest()[:16], []


def load_batch_meta(name: str) -> dict[str, dict]:
    """Instance name -> stored metadata, plus `benchmark_instance_key` and the manifest's `source_instance_id`."""
    out = {}
    for r in _batch_rows(name):
        payload = r["_payload"]
        out[payload["name"]] = {**payload.get("metadata", {}), "benchmark_instance_key": r["_key"], "source_instance_id": payload["id"]}
    return out


def load_batch_traffic(name: str) -> dict[str, ExtTraffic]:
    """Instance name -> outside road load. Every instance of a batch has a traffic block (a missing one is a
    BatchError in `_batch_rows`), so no instance is given a silent `None`."""
    return {r["_payload"]["name"]: ExtTraffic.from_dict(r["_payload"]["data"]["traffic"]) for r in _batch_rows(name)}


def load_batch_full(name: str) -> dict[str, dict]:
    """Instance name -> {board, team, traffic, meta}, one verified pass over the manifest (used by the web viewer)."""
    out = {}
    for r in _batch_rows(name):
        payload = r["_payload"]
        board, team = _board_team(payload["data"])
        out[payload["name"]] = {"board": board, "team": team, "traffic": ExtTraffic.from_dict(payload["data"]["traffic"]),
                                "meta": {**payload.get("metadata", {}), "benchmark_instance_key": r["_key"]}}
    return out


def load_batch_all(name: str, expected: int | None = None) -> dict:
    """The three views of a batch from ONE verification pass, checked against each other: {instances, fingerprint,
    meta, traffic}. The instance names of board, metadata and traffic must be the same set (and `expected` long);
    BatchError otherwise. This is the entry point for a runner."""
    rows = _batch_rows(name, expected)
    by_name = {r["_payload"]["name"]: r for r in rows}
    out_inst: list[Instance] = []
    digest = hashlib.sha256()
    meta, traffic = {}, {}
    for n in sorted(by_name):
        r = by_name[n]
        payload = r["_payload"]
        digest.update(hashlib.sha256(json.dumps(payload["data"], sort_keys=True).encode()).hexdigest().encode())
        board, team = _board_team(payload["data"])
        out_inst.append((n, board, team))
        meta[n] = {**payload.get("metadata", {}), "benchmark_instance_key": r["_key"], "source_instance_id": payload["id"]}
        traffic[n] = ExtTraffic.from_dict(payload["data"]["traffic"])
    names = {n for n, _, _ in out_inst}
    if not (names == set(meta) == set(traffic)) or (expected is not None and len(names) != expected):
        raise BatchError(f"{name}: board, metadata and traffic do not cover the same {expected or len(rows)} instances")
    return {"instances": out_inst, "fingerprint": digest.hexdigest()[:16], "meta": meta, "traffic": traffic}


def batch_reference(name: str) -> dict:
    """What a COMPLETE result of batch `name` must cover, from the manifest itself (not from the result): {names, fingerprint,
    unit_of (instance name -> case id), layer_of (case id -> layer)}. One verified pass; a protected holdout is readable only
    after its first opening (holdout.require_read)."""
    full = load_batch_all(name, BATCH_EXPECTED.get(name))
    return {"names": set(full["meta"]), "fingerprint": full["fingerprint"],
            "unit_of": {n: m["case_id"] for n, m in full["meta"].items()},
            "layer_of": {m["case_id"]: m["layer"] for m in full["meta"].values()}}


def load_for_runner(name: str, only: str | None = None) -> dict:
    """What a runner needs for set `name` (a SETS name or a BATCHES name), as {instances, fingerprint, skipped, meta,
    traffic, keys}. `keys` maps instance name -> benchmark_instance_key (batches; empty for plain sets).

    A batch goes through `load_batch_all` with its expected size, and `only` (instance name, case id or benchmark key)
    is applied AFTER verification to board, metadata and traffic alike, so the three always cover the same names.
    The fingerprint of a filtered batch is that of the selected instances. Plain sets behave exactly as before."""
    if name not in BATCHES:
        inst, fp, skipped = load_set(name, only)
        return {"instances": inst, "fingerprint": fp, "skipped": skipped, "meta": {}, "traffic": load_traffic(name), "keys": {}}
    full = load_batch_all(name, BATCH_EXPECTED.get(name))
    meta = full["meta"]
    if only:
        names = {n for n, m in meta.items() if only in (n, m["case_id"], m["benchmark_instance_key"])}
        if not names:
            raise BatchError(f"{name}: no instance matches {only!r}")
    else:
        names = set(meta)
    inst = [i for i in full["instances"] if i[0] in names]
    fp = full["fingerprint"]
    if only:                                   # fingerprint of what is actually run, same rule as load_batch
        digest = hashlib.sha256()
        for r in sorted(_batch_rows(name, BATCH_EXPECTED.get(name)), key=lambda r: r["_payload"]["name"]):
            if r["_payload"]["name"] in names:
                digest.update(hashlib.sha256(json.dumps(r["_payload"]["data"], sort_keys=True).encode()).hexdigest().encode())
        fp = digest.hexdigest()[:16]
    return {"instances": inst, "fingerprint": fp, "skipped": [], "meta": {n: meta[n] for n in names},
            "traffic": {n: t for n, t in full["traffic"].items() if n in names}, "keys": {n: meta[n]["benchmark_instance_key"] for n in names}}
