"""Named benchmark instance sets: practice (cached server questions), dev and holdout (generated)."""

from __future__ import annotations
import hashlib
import json
from pathlib import Path

from ..core.models import BoardConfig, TeamConfig
from ..infra.storage import QuestionStorage

ROOT = Path(__file__).resolve().parents[2]
SETS = {
    "practice": ROOT / "data" / "questions",
    "dev": ROOT / "data" / "instances" / "dev",
    "holdout": ROOT / "data" / "instances" / "holdout",
    "final": ROOT / "data" / "instances" / "final",  # sealed: run once, just before the contest
    "tune": ROOT / "data" / "instances" / "tune",  # pilot probes only, never a promotion decision
    "lowtune": ROOT / "data" / "instances" / "lowtune",  # tier B, fuel 60-149: probes only (E019)
    "lowho": ROOT / "data" / "instances" / "lowho",  # tier B, fuel 60-149: decides, logged like holdout
    "mock": ROOT / "data" / "mock",          # Mock Contest #14 questions (official, read-only)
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
