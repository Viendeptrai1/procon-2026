"""LiveMatch: plays a real, clock-driven match (agent-kind window, then one day per deadline).

Unlike practice (`LabRunner.run_online`), a real match does not wait for us: each day closes at its
deadline whether or not we submitted, and /api/game/board is withheld during the agent-kind window
(the full board comes from /api/game/config). Flow observed on Mock Contest #14,
docs/evidence/2026-10-31_live_match_flow.md.

Each day is played "safe first, then improve":
1. As soon as the day opens, a fast safe solver's plan is checked in the simulator and submitted.
2. The main solver runs in the time left (minus a margin); its plan is checked and submitted over the
   safe one if it is valid, in time, and does not regress today's (new_types, types_today) on non-final
   days (so strategic multi-day plans like spread_mode are never vetoed by a myopic 1-day safe solver),
   or scores at least as well on all three criteria on the final day.
A crashing, slow or invalid main solver therefore costs that day's improvement, never the day.
"""

from __future__ import annotations
import json
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Optional

from ..core.models import BoardConfig, DayState, TeamConfig
from ..core.simulator import HexudonSimulator
from ..solvers.base import BaseSolver


def score_plan(board: BoardConfig, day_state: DayState, actions: list[list[int]],
               seen: set[int]) -> tuple[Optional[tuple[int, int, int]], Optional[str]]:
    """(new-to-match types, types today, servings today) of a plan from the given day state, or
    (None, error) if the simulator rejects it."""
    try:
        res = HexudonSimulator.from_day_state(board, day_state).simulate_day(actions)
    except Exception as exc:  # malformed plan (e.g. a move into a pond) must not crash the match
        return None, f"{type(exc).__name__}: {exc}"
    if not res.valid:
        return None, res.error_message
    brands = res.brands_collected_today
    return (len(brands - seen), len(brands), res.servings_collected_today), None


def wait_plan(board: BoardConfig, day_state: DayState) -> list[list[int]]:
    """Everyone waits all day: always valid, and a patrol parked on a spot still collects at step 1."""
    return [[-board.day_steps[day_state.day]] for _ in day_state.agents]


def accepted(status: Optional[int], body: Any) -> bool:
    """Whether the server took a submission. The body's exact shape is not documented, so any
    explicit negative flag counts as a rejection."""
    if status != 200:
        return False
    if isinstance(body, dict):
        return not (body.get("valid") is False or body.get("ok") is False or body.get("success") is False)
    return True


class LiveMatch:
    """Plays one live match for our team. `client` needs game_state, game_config, game_day,
    game_select_types and game_submit returning (HTTP status, body), as ProconClient has."""

    def __init__(
        self,
        client: Any,
        game_id: str,
        team_id: Any,
        solver: BaseSolver,
        safe_solver: BaseSolver,
        margin: float = 3.0,
        poll: float = 0.25,
        log_dir: Optional[Path] = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        out: Callable[[str], None] = print,
    ):
        self.client = client
        self.game_id = game_id
        self.team_key = str(team_id)
        self.solver = solver
        self.safe = safe_solver
        self.margin = margin
        self.poll = poll
        self.clock = clock
        self.sleep = sleep
        self.out = out
        self.log_dir = Path(log_dir) if log_dir else None
        if self.log_dir:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        self.days: dict[int, dict[str, Any]] = {}

    # ---- plumbing -------------------------------------------------------------------------------

    def _log(self, kind: str, **data: Any) -> None:
        if self.log_dir:
            with open(self.log_dir / "events.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": round(self.clock(), 3), "kind": kind, **data}) + "\n")

    def _call(self, fn: Callable[..., tuple[int, Any]], *args: Any, tries: int = 3) -> tuple[Optional[int], Any]:
        """A server call that never raises: network errors and transient 429/5xx are retried."""
        last_status: Optional[int] = None
        last_body: Any = None
        for attempt in range(tries):
            try:
                status, body = fn(*args)
                last_status, last_body = status, body
                if status not in (429, 502, 503, 504):
                    return status, body
                self._log("transient_http", fn=getattr(fn, "__name__", "?"), status=status, attempt=attempt)
            except Exception as exc:
                last_status, last_body = None, f"{type(exc).__name__}: {exc}"
                self._log("network_error", fn=getattr(fn, "__name__", "?"), error=last_body, attempt=attempt)
            if attempt + 1 < tries:
                step = 0.6 if last_status == 429 else 0.35
                self.sleep(step * (attempt + 1))
        return last_status, last_body

    def _state(self) -> dict[str, Any]:
        status, body = self._call(self.client.game_state, self.game_id)
        return body if status == 200 and isinstance(body, dict) else {}

    # ---- match ----------------------------------------------------------------------------------

    def play(self) -> dict[str, Any]:
        board, team = self._wait_for_config()
        self._select_types(board, team)
        n_days = len(board.day_steps)
        while True:
            state = self._state()
            if state.get("status") == "finished":
                break
            if state.get("status") != "in_progress":
                rem = (
                    state.get("selection_deadline_in")
                    if state.get("status") == "selecting_agents"
                    else state.get("selection_opens_in")
                )
                wait = self.poll
                if isinstance(rem, (int, float)) and rem > self.poll + 0.5:
                    wait = min(5.0, max(self.poll, float(rem) - 0.5))
                self.sleep(wait)
                continue
            status, body = self._call(self.client.game_day, self.game_id)
            if status != 200 or not isinstance(body, dict):
                self.sleep(self.poll)
                continue
            day_state = DayState.from_dict(body)
            if day_state.day in self.days or not 0 <= day_state.day < n_days:
                self.sleep(self.poll)
                continue
            if state.get("day") != day_state.day:
                state = self._state()
            day_sec = float(board.day_seconds[day_state.day]) if day_state.day < len(board.day_seconds) else 30.0
            deadline = self._deadline(state, body, day_state.day, default_sec=day_sec)
            seen = set(((state.get("teams") or {}).get(self.team_key) or {}).get("distinct_types") or [])
            self.days[day_state.day] = self._play_day(board, team, day_state, deadline, seen)
            # Nothing to do until this day closes; the next one opens right after.
            self.sleep(max(0.0, deadline - self.clock()))
        status, result = self._call(self.client.game_result, self.game_id)
        summary = {"game_id": self.game_id, "days": self.days, "result": result if status == 200 else None}
        self._log("finished", result=summary["result"])
        return summary

    def _wait_for_config(self) -> tuple[BoardConfig, TeamConfig]:
        while True:
            status, body = self._call(self.client.game_config, self.game_id)
            if status == 200 and isinstance(body, dict) and body.get("map"):
                break
            self._log("config_not_ready", status=status, body=body)
            self.sleep(self.poll)
        if self.log_dir:
            (self.log_dir / "config.json").write_text(json.dumps(body))
        board = BoardConfig.from_dict({**body, "game_id": self.game_id, "is_practice": False})
        team = TeamConfig(game_id=self.game_id, agents=[int(p) for p in body["agents"]])
        self.out(f"[live] board {board.width}x{board.height}, {len(board.day_steps)} days, "
                 f"fuel {board.fuel_limits}, {len(team.agents)} agents, players {board.players}")
        return board, team

    def _select_types(self, board: BoardConfig, team: TeamConfig) -> None:
        state = self._state()
        if state.get("status") not in (None, "selecting_agents", "pending"):
            # Window already closed (late start or restart): the server keeps what it has.
            self.out(f"[live] agent-kind window closed (status {state.get('status')}); keeping server's types")
            self._log("selection_missed", state_status=state.get("status"))
            return
        if ((state.get("teams") or {}).get(self.team_key) or {}).get("types_selected"):
            self.out("[live] agent types already selected on server; keeping server's types")
            return
        orig_lim = getattr(board, "agent_selection_time_limit", 60.0)
        rem = state.get("selection_deadline_in")
        if rem is not None:
            try:
                board.agent_selection_time_limit = min(float(orig_lim), max(0.0, float(rem) - self.margin))
            except (TypeError, ValueError):
                pass
        try:
            types = self.solver.select_agent_types(board, team.agents)
        except Exception:
            self._log("select_types_fallback", error=traceback.format_exc(limit=3))
            types = self.safe.select_agent_types(board, team.agents)
        finally:
            board.agent_selection_time_limit = orig_lim
        self.safe.select_agent_types(board, team.agents)
        while True:
            if state.get("status") not in (None, "selecting_agents", "pending"):
                self.out(f"[live] agent-kind window closed (status {state.get('status')}); keeping server's types")
                self._log("selection_missed", state_status=state.get("status"))
                return
            if ((state.get("teams") or {}).get(self.team_key) or {}).get("types_selected"):
                self.out("[live] agent types confirmed on server")
                return
            if state.get("status") == "selecting_agents":
                status, body = self._call(self.client.game_select_types, self.game_id, types)
                self._log("select_types", types=types, status=status, body=body)
                if accepted(status, body):
                    self.out(f"[live] agent types {types} accepted")
                    return
                self.out(f"[live] agent types rejected: {status} {body}")
                self.sleep(self.poll)
            else:
                opens_in = state.get("selection_opens_in")
                wait = self.poll
                if isinstance(opens_in, (int, float)) and opens_in > self.poll + 0.5:
                    wait = min(3.0, max(self.poll, float(opens_in) - 0.5))
                self.sleep(wait)
            state = self._state()

    def _deadline(self, state: dict[str, Any], day_body: dict[str, Any], day: int, default_sec: float = 30.0) -> float:
        """Local-clock deadline of the open day: the earlier of endsAt and now + day_deadline_in (the
        latter does not depend on our clock agreeing with the server's)."""
        now = self.clock()
        candidates = []
        if day_body.get("endsAt"):
            candidates.append(float(day_body["endsAt"]))
        if state.get("day") == day and state.get("day_deadline_in") is not None:
            candidates.append(now + float(state["day_deadline_in"]))
        return min(candidates) if candidates else now + default_sec

    def _solve(self, solver: BaseSolver, board: BoardConfig, team: TeamConfig, day_state: DayState,
               seen: set[int]) -> tuple[Optional[list[list[int]]], Optional[str]]:
        # Brand memory comes from the server, not from what the solver believes it submitted.
        if hasattr(solver, "collected_brands_all_match"):
            solver.collected_brands_all_match = set(seen)
        try:
            return solver.solve_day(day_state.day, day_state, board, team), None
        except Exception:
            return None, traceback.format_exc(limit=3)

    def _submit(self, day: int, actions: list[list[int]], label: str) -> bool:
        status, body = self._call(self.client.game_submit, self.game_id, day, actions, tries=5)
        ok = accepted(status, body)
        self._log("submit", day=day, label=label, status=status, body=body, ok=ok, actions=actions)
        if not ok:
            self.out(f"[live] day {day + 1}: {label} plan REJECTED ({status}): {body}")
        return ok

    def _play_day(self, board: BoardConfig, team: TeamConfig, day_state: DayState, deadline: float,
                  seen: set[int]) -> dict[str, Any]:
        d = day_state.day
        opened = self.clock()
        self._log("day_open", day=d, deadline_in=round(deadline - opened, 3), seen=sorted(seen),
                  agents=[[a.kind, a.pos, a.fuel] for a in day_state.agents],
                  traffics={str(p): int(s) for p, s in day_state.traffics.items()})
        record: dict[str, Any] = {"deadline_in": round(deadline - opened, 2)}

        # 1. Safe plan, submitted at once.
        safe, err = self._solve(self.safe, board, team, day_state, seen)
        safe_score, check_err = score_plan(board, day_state, safe, seen) if safe else (None, err)
        if safe_score is None:
            self._log("safe_invalid", day=d, error=check_err)
            safe = wait_plan(board, day_state)
            safe_score, _ = score_plan(board, day_state, safe, seen)
        best, best_score, best_label = None, None, None
        if self._submit(d, safe, "safe"):
            best, best_score, best_label = safe, safe_score, "safe"
        else:
            waiting = wait_plan(board, day_state)
            if self._submit(d, waiting, "wait"):
                best, best_score, best_label = waiting, score_plan(board, day_state, waiting, seen)[0], "wait"
        record["safe"] = {"score": safe_score, "at": round(self.clock() - opened, 2)}

        # 2. Main plan within the time left (skip only if effectively no budget left and safe plan submitted).
        rem_budget = max(0.0, deadline - self.clock() - self.margin - 1.0)
        if best is not None and rem_budget < 0.05:
            record["main"] = {"score": None, "secs": 0.0, "error": "skipped_low_budget"}
            self._log("main_skipped_low_budget", day=d, rem_budget=round(rem_budget, 2))
            record.update(final=best_label, score=best_score, submitted_at=round(self.clock() - opened, 2))
            self.out(f"[live] day {d + 1}/{len(board.day_steps)}: final={best_label} score={best_score} "
                     f"(main skipped: {rem_budget:.1f}s left)")
            self._log("day_done", day=d, **record)
            return record
        if hasattr(self.solver, "time_limit"):
            day_sec = float(board.day_seconds[d]) if d < len(board.day_seconds) else 30.0
            eff_b = max(getattr(self.solver, "budget", 0.35), 0.42) if getattr(self.solver, "adaptive_depth", False) else getattr(self.solver, "budget", 0.35)
            self.solver.time_limit = min(rem_budget, max(2.0, eff_b * day_sec))
        t0 = self.clock()
        main, err = self._solve(self.solver, board, team, day_state, seen)
        main_score, check_err = score_plan(board, day_state, main, seen) if main else (None, err)
        record["main"] = {"score": main_score, "secs": round(self.clock() - t0, 2), "error": check_err}
        in_time = self.clock() < deadline - 0.5
        is_last_day = (d + 1 >= len(board.day_steps))
        main_acceptable = main_score is not None and (
            best_score is None
            or (main_score >= best_score if is_last_day else main_score[:2] >= best_score[:2])
        )
        if main_acceptable and in_time and main != best:
            if self._submit(d, main, "main"):
                best, best_score, best_label = main, main_score, "main"
        elif main_score is None:
            self._log("main_failed", day=d, error=check_err)
        elif not in_time:
            self._log("main_late", day=d, secs=record["main"]["secs"])

        record.update(final=best_label, score=best_score, submitted_at=round(self.clock() - opened, 2))
        self.out(f"[live] day {d + 1}/{len(board.day_steps)}: final={best_label} score={best_score} "
                 f"safe={safe_score} main={main_score} ({record['main']['secs']}s) "
                 f"left {deadline - self.clock():.1f}s")
        self._log("day_done", day=d, **record)
        return record
