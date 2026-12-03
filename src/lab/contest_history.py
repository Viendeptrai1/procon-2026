"""Read local contest runs and reconstruct the confirmed plan for one day."""

from __future__ import annotations

import json
import stat
from functools import lru_cache
from pathlib import Path

from ..core.models import BoardConfig, DayState
from ..core.simulator import HexudonSimulator
from .live import accepted


def _pick(data, keys):
    return {key: data[key] for key in keys.split() if key in data}


def _stamp(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise FileNotFoundError("Invalid run file")
    return info.st_ino, info.st_size, info.st_mtime_ns


@lru_cache(maxsize=96)
def _read(path, stamp):
    """Cache by file revision. A snapshot never includes bytes appended after stat()."""
    if stamp is None:
        return [] if path.suffix == ".jsonl" else {}
    with path.open("rb") as stream:
        content = stream.read(stamp[1])
    if path.suffix == ".jsonl":
        rows = []
        for line in content.splitlines():
            try:
                row = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if isinstance(row, dict):
                rows.append(row)
        return rows
    try:
        data = json.loads(content)
    except (ValueError, UnicodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _public_config(config):
    if not config.get("map"):
        return None
    out = _pick(config, "startsAt daySeconds daySteps agents fuelLimits players busyThreshold "
                        "jammedThreshold agent_selection_time_limit")
    out["map"] = _pick(config["map"], "width height cells")
    out["spots"] = [_pick(s, "pos brand stocks") for s in config.get("spots", [])]
    return out


def _score_result(result):
    if not isinstance(result, dict):
        return None
    fields = "distinct_types cumulative_daily_types total_servings cumulative_response_time missed_selection days_submitted"
    return {
        "ranking": result.get("ranking", []),
        "detail": {team: _pick(score, fields) for team, score in (result.get("detail") or {}).items()
                   if isinstance(score, dict)},
    }


def _public_event(row):
    # Bodies and exception strings may contain server diagnostics or authentication details.
    event = _pick(row, "kind t day status attempt label ok types state_status deadline_in seen agents "
                       "traffics final score submitted_at secs")
    kind = event.get("kind")
    if kind == "select_types":
        event["ok"] = accepted(row.get("status"), row.get("body"))
    elif kind == "day_done":
        event["safe"] = _pick(row.get("safe") or {}, "at score")
        main = row.get("main") or {}
        main_out = _pick(main, "secs score")
        if main.get("error"):
            main_out["has_error"] = True
        event["main"] = main_out
    elif kind == "finished":
        event["result"] = _score_result(row.get("result"))
    return event


def _infer_team_id(rows):
    for row in rows:
        if row.get("kind") == "select_types":
            body = row.get("body")
            if isinstance(body, dict):
                tid = body.get("team_id")
                if isinstance(tid, int):
                    return tid
                if isinstance(tid, str) and tid.isdigit():
                    return int(tid)
    return None


@lru_cache(maxsize=128)
def _summarize(cfg_path, cfg_stamp, log_path, log_stamp, team_id):
    cfg = _read(cfg_path, cfg_stamp)
    rows = _read(log_path, log_stamp)
    total_days = len(cfg.get("daySteps", [])) if isinstance(cfg.get("daySteps"), list) else None
    done_days = set()
    main_days = 0
    finished_result = None
    inferred_team = team_id if team_id is not None else _infer_team_id(rows)
    for row in rows:
        kind = row.get("kind")
        if kind == "day_done" and row.get("day") is not None:
            done_days.add(row["day"])
            if row.get("final") == "main":
                main_days += 1
        elif kind == "finished":
            finished_result = _score_result(row.get("result"))
    rank = None
    score = None
    if finished_result and inferred_team is not None:
        key = str(inferred_team)
        ranking = finished_result.get("ranking") or []
        for idx, item in enumerate(ranking):
            if str(item) == key:
                rank = idx + 1
                break
        detail = (finished_result.get("detail") or {}).get(key)
        if isinstance(detail, dict):
            score = _pick(detail, "distinct_types cumulative_daily_types total_servings cumulative_response_time")
    return {
        "team_id": inferred_team,
        "days_done": len(done_days),
        "main_days": main_days,
        "total_days": total_days,
        "finished": finished_result is not None,
        "rank": rank,
        "score": score,
    }


@lru_cache(maxsize=32)
def _public_events(path, stamp):
    return [_public_event(row) for row in _read(path, stamp)]


class ContestHistory:
    """A read-only view of directories created by LiveMatch and the contest dashboard."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()

    def _directory(self, run_id):
        if (not isinstance(run_id, str) or not run_id or Path(run_id).name != run_id
                or run_id in {".", ".."} or "\\" in run_id or "\x00" in run_id):
            raise FileNotFoundError("Invalid run ID")
        directory = self.root / run_id
        if directory.is_symlink() or not directory.is_dir():
            raise FileNotFoundError("Unknown run")
        return directory

    def _info(self, directory):
        meta_path = directory / "contest.json"
        stamp = _stamp(meta_path)
        if stamp is None and _stamp(directory / "events.jsonl") is None:
            raise FileNotFoundError("Unknown run")
        meta = _read(meta_path, stamp)
        default_mode = "fake" if "_fake_" in directory.name else "live"
        return {"id": directory.name, "name": meta.get("name") or directory.name,
                "mode": meta.get("mode") or default_mode, "team_id": meta.get("team_id"),
                "game_id": meta.get("game_id")}

    def list(self):
        runs = []
        if self.root.is_dir():
            for directory in sorted(self.root.iterdir(), reverse=True):
                if directory.is_symlink() or not directory.is_dir():
                    continue
                try:
                    info = self._info(directory)
                except FileNotFoundError:
                    continue
                runs.append(_pick(info, "id name mode"))
        return runs

    def list_summaries(self):
        runs = []
        if self.root.is_dir():
            for directory in sorted(self.root.iterdir(), reverse=True):
                if directory.is_symlink() or not directory.is_dir():
                    continue
                try:
                    info = self._info(directory)
                except FileNotFoundError:
                    continue
                cfg = directory / "config.json"
                log = directory / "events.jsonl"
                try:
                    summary = _summarize(cfg, _stamp(cfg), log, _stamp(log), info["team_id"])
                except FileNotFoundError:
                    continue
                runs.append({**_pick(info, "id name mode"), **summary})
        return runs

    def detail(self, run_id):
        directory = self._directory(run_id)
        info = self._info(directory)
        cfg = directory / "config.json"
        log = directory / "events.jsonl"
        log_stamp = _stamp(log)
        if info["team_id"] is None and log_stamp is not None:
            info = {**info, "team_id": _infer_team_id(_read(log, log_stamp))}
        return {**info, "config": _public_config(_read(cfg, _stamp(cfg))),
                "events": _public_events(log, log_stamp)}

    def replay(self, run_id, day):
        directory = self._directory(run_id)
        self._info(directory)
        cfg = directory / "config.json"
        log = directory / "events.jsonl"
        return _replay(cfg, _stamp(cfg), log, _stamp(log), day)


@lru_cache(maxsize=24)
def _replay(cfg_path, cfg_stamp, log_path, log_stamp, day):
    cfg = _read(cfg_path, cfg_stamp)
    if type(day) is not int or not 0 <= day < len(cfg.get("daySteps", [])):
        raise ValueError("Day is unavailable")
    opened = actions = plan_label = None
    for event in _read(log_path, log_stamp):
        if event.get("day") != day:
            continue
        if event.get("kind") == "day_open":
            opened = event
        if event.get("kind") == "submit" and event.get("ok") is True:
            actions = event.get("actions")
            plan_label = event.get("label")
    if not opened or actions is None:
        raise ValueError("No confirmed plan for this day")
    try:
        state = DayState.from_dict({
            "day": day,
            "agents": [{"kind": kind, "pos": pos, "fuel": fuel} for kind, pos, fuel in opened["agents"]],
            "traffics": [{"pos": p, "status": s} for p, s in opened["traffics"].items()],
        })
        board = BoardConfig.from_dict(cfg)
        result = HexudonSimulator.from_day_state(board, state).simulate_day(actions)
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise ValueError("Incomplete replay data") from exc
    if not result.valid:
        raise ValueError("Confirmed plan could not be replayed")
    seen = set(opened.get("seen") or [])
    return {
        "positions": [[agent["pos"] for agent in frame["agents"]] for frame in result.timeline_trace],
        "fuels": [[agent["fuel"] for agent in frame["agents"]] for frame in result.timeline_trace],
        "steps": [
            {
                "servings": frame["servings"],
                "types": frame["types"],
                "refuel_events": frame["refuel_events"],
                "collected": frame["collected"],
            }
            for frame in result.timeline_trace
        ],
        "plan_label": plan_label,
        "score": [
            len(result.brands_collected_today - seen),
            len(result.brands_collected_today),
            result.servings_collected_today,
        ],
    }
