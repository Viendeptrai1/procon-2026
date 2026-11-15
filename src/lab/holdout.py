"""Gate for protected case-batch holdouts (R-054). Built for accidents (looking twice, trying candidates one after another),
not for adversaries: the log is a text file the user can edit and a JSON file can be opened by hand; both are published limits.

A protected batch is a manifest batch whose name contains `holdout` (e.g. case_batch_v3_holdout_seed1). One round per holdout.

State machine, written to HOLDOUT_LOG.md (append-only rows):
  LOCK  one per candidate label, written by `lock` ... then exactly one SEAL for the round, in the SAME call.
  SEAL  closes the round's candidate set: no LOCK can follow it, and only sealed labels can be opened.
  OPEN  one per (set, round, label), written BEFORE the run. The first OPEN of a holdout burns it: no LOCK or SEAL can follow.

Reading: every loader reaches a batch through `instances._batch_rows`, which calls `require_read`. A protected batch is
readable only once an OPEN row exists for it (the run itself, and the comparison that follows, need the maps' metadata).
Old sets (`holdout`, `final`, `lowho`) keep their own rule in run_lab.py."""
from __future__ import annotations
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Sequence

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "experiments" / "HOLDOUT_LOG.md"
HEADER = "| Thời điểm | git | nhãn | tham số | ghi chú |\n|---|---|---|---|---|\n"
_ROW = re.compile(r"\[BATCH-HOLDOUT-(LOCK|SEAL|OPEN) ([^\]]*)\]")


class HoldoutError(RuntimeError):
    pass


def is_protected_batch(name: str) -> bool:
    return name.startswith("case_batch_") and "holdout" in name


def candidate_hash(solver: str, label: str, params: dict[str, Any], seeds: Sequence[Optional[int]], sha: str) -> str:
    """Identity of a locked candidate: what would run, on which commit."""
    blob = json.dumps({"solver": solver, "label": label, "params": params, "seeds": list(seeds), "sha": sha}, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def read_log(log: Optional[Path] = None) -> list[dict[str, str]]:
    log = LOG if log is None else log
    if not log.exists():
        return []
    rows = []
    for line in log.read_text(encoding="utf-8").splitlines():
        m = _ROW.search(line)
        if m:
            rows.append({"kind": m.group(1), **dict(kv.split("=", 1) for kv in m.group(2).split() if "=" in kv)})
    return rows


def _append(entries: list[dict[str, Any]], log: Path) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    new = not log.exists() or log.stat().st_size == 0
    with log.open("a", encoding="utf-8", newline="\n") as f:
        if new:
            f.write(HEADER)
        for e in entries:
            fields = " ".join(f"{k}={e[k]}" for k in ("set", "round", "label", "cand") if k in e)
            f.write(f"| {e['created']} | {e['sha']} | {e.get('label', '-')} | {json.dumps(e.get('params', {}))} | "
                    f"[BATCH-HOLDOUT-{e['kind']} {fields}] {e['reason']} |\n")


def _common(set_name, round_id, reason, git):
    if not is_protected_batch(set_name):
        raise HoldoutError(f"{set_name} is not a protected holdout batch")
    if not round_id or not reason:
        raise HoldoutError("--round and --reason are required for a protected holdout")
    if not git.get("sha"):
        raise HoldoutError("no git commit found: the candidate cannot be locked")
    if git.get("dirty"):
        raise HoldoutError("the working tree has uncommitted changes in src/ or scripts/: commit first so the candidate is fixed")


def _entry(kind, set_name, round_id, label, solver, params, seeds, git, reason):
    return {"kind": kind, "set": set_name, "round": round_id, "label": label, "params": params, "sha": git["sha"], "reason": reason,
            "cand": candidate_hash(solver, label, params, seeds, git["sha"]),
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _burned(rows, set_name) -> bool:
    return any(r["kind"] == "OPEN" and r["set"] == set_name for r in rows)


def lock(set_name, round_id, reason, git, candidates: list[dict[str, Any]], log: Optional[Path] = None) -> list[dict[str, Any]]:
    """Lock EVERY candidate of the round in one call and seal the round. Refused when the holdout already has a SEAL or an OPEN
    (a second round, or a late candidate under a new label)."""
    log = LOG if log is None else log
    _common(set_name, round_id, reason, git)
    if not candidates:
        raise HoldoutError("no candidates to lock")
    labels = [c["label"] for c in candidates]
    if len(set(labels)) != len(labels):
        raise HoldoutError(f"duplicate labels {labels}")
    rows = read_log(log)
    if any(r["set"] == set_name and r["kind"] == "SEAL" for r in rows):
        raise HoldoutError(f"{set_name} is already sealed: its candidate set is closed (generate the next holdout map seed for a new round)")
    if _burned(rows, set_name):
        raise HoldoutError(f"{set_name} has been opened: it cannot be locked again")
    entries = [_entry("LOCK", set_name, round_id, c["label"], c["solver"], c["params"], c["seeds"], git, reason) for c in candidates]
    seal = {"kind": "SEAL", "set": set_name, "round": round_id, "label": ",".join(sorted(labels)), "params": {}, "sha": git["sha"],
            "reason": reason, "cand": hashlib.sha256("|".join(sorted(e["cand"] for e in entries)).encode()).hexdigest()[:16],
            "created": entries[0]["created"]}
    _append(entries + [seal], log)
    return entries


def authorize_open(set_name, round_id, reason, git, candidates: list[dict[str, Any]], partial: bool,
                   log: Optional[Path] = None) -> list[dict[str, Any]]:
    """Check everything, then write OPEN rows. Nothing is written when any check fails."""
    log = LOG if log is None else log
    _common(set_name, round_id, reason, git)
    if partial:
        raise HoldoutError("a protected holdout is run whole: -q/--question is not allowed")
    rows = read_log(log)
    seals = [r for r in rows if r["kind"] == "SEAL" and r["set"] == set_name]
    if not seals:
        raise HoldoutError(f"{set_name} is not sealed: run holdout-lock first")
    if seals[-1]["round"] != round_id:
        raise HoldoutError(f"{set_name} belongs to round {seals[-1]['round']}, not {round_id}: generate the next holdout map seed")
    sealed = set(seals[-1]["label"].split(","))
    entries = []
    for c in candidates:
        if c["label"] not in sealed:
            raise HoldoutError(f"{c['label']} is not in the sealed set {sorted(sealed)}: no candidate can be added after the seal")
        if any(r["kind"] == "OPEN" and r["set"] == set_name and r["label"] == c["label"] for r in rows):
            raise HoldoutError(f"{c['label']} was already opened on {set_name}: no second look")
        e = _entry("OPEN", set_name, round_id, c["label"], c["solver"], c["params"], c["seeds"], git, reason)
        lock_row = [r for r in rows if r["kind"] == "LOCK" and r["set"] == set_name and r["round"] == round_id and r["label"] == c["label"]]
        if not lock_row or lock_row[-1]["cand"] != e["cand"]:
            raise HoldoutError(f"{c['label']} differs from the locked candidate (code commit, parameters or seeds changed)")
        entries.append(e)
    if len({e["label"] for e in entries}) != len(entries):
        raise HoldoutError("duplicate labels in one opening")
    _append(entries, log)                      # logged before the run
    return entries


def require_read(name: str, log: Optional[Path] = None) -> None:
    """The one read gate (instances._batch_rows calls it). A protected batch is readable only after its first OPEN."""
    if is_protected_batch(name) and not _burned(read_log(log), name):
        raise HoldoutError(f"{name} is a protected holdout and has not been opened: reading it is refused (holdout-lock, then bench --round)")
