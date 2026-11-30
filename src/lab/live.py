"""LiveMatch: plays a real, clock-driven match (agent-kind window, then one day per deadline).

Unlike practice (`LabRunner.run_online`), a real match does not wait for us: each day closes at its
deadline whether or not we submitted, and /api/game/board is withheld during the agent-kind window
(the full board comes from /api/game/config). Flow observed on Mock Contest #14,
docs/evidence/2026-10-31_live_match_flow.md.

Each day is played "safe first, then improve":
1. As soon as the day opens, a fast safe solver's plan is checked in the simulator and submitted.
2. The main solver runs in the time left (minus a margin); its plan is checked and submitted over the
   safe one only if it is valid, improves today's score, and there is still time.
A crashing, slow or invalid main solver therefore costs that day's improvement, never the day.
"""

from __future__ import annotations
import json
import time
import traceback
from math import isfinite
from pathlib import Path
from typing import Any, Callable, Optional

from ..core.models import AgentKind, BoardConfig, DayState, TeamConfig
from ..core.simulator import HexudonSimulator
from ..solvers.base import BaseSolver


LIVE_RESULT_PREFIX = "@@HEXUDON_RESULT "
LIVE_PROGRESS_PREFIX = "@@HEXUDON_PROGRESS "


def board_score_ceilings(payload):
    """Derive optional ceilings from a board response without affecting official scores."""
    if not isinstance(payload, dict) or not isinstance(payload.get("spots"), list):
        return None
    if not isinstance(payload.get("daySteps"), list) or not payload["daySteps"]:
        return None
    try:
        return BoardConfig.from_dict(payload).score_ceilings()
    except (KeyError, ValueError, TypeError, AttributeError, IndexError):
        return None


def official_team_score(result, team_id):
    if not isinstance(result, dict):
        return None
    team_key = str(team_id)
    details = result.get("detail")
    detail = details.get(team_key) if isinstance(details, dict) else None
    if not isinstance(detail, dict):
        return None
    ranked_teams = result.get("ranking")
    ranking = list(map(str, ranked_teams)) if isinstance(ranked_teams, list) else []
    return {
        "rank": ranking.index(team_key) + 1 if team_key in ranking else None,
        "teams": len(ranking),
        **{key: detail.get(key) for key in (
            "distinct_types", "cumulative_daily_types", "total_servings", "cumulative_response_time", "missed_selection",
        )},
    }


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


def _server_seconds(value: Any) -> float | None:
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    return seconds if isfinite(seconds) else None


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
        progress: Optional[Callable[[dict[str, Any]], None]] = None,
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
        self.progress = progress
        self.log_dir = Path(log_dir) if log_dir else None
        if self.log_dir:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        self.days: dict[int, dict[str, Any]] = {}

    # ---- plumbing -------------------------------------------------------------------------------

    def _log(self, kind: str, **data: Any) -> None:
        if self.log_dir:
            with open(self.log_dir / "events.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": round(self.clock(), 3), "kind": kind, **data}) + "\n")

    def _call(self, fn: Callable[..., tuple[int, Any]], *args: Any, tries: int = 3,
              deadline: float | None = None) -> tuple[Optional[int], Any]:
        """A server call that never raises: network errors and transient 429/5xx are retried."""
        last_status: Optional[int] = None
        last_body: Any = None
        for attempt in range(tries):
            if deadline is not None and self.clock() >= deadline:
                break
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
                delay = 0.35 * (attempt + 1)
                if deadline is not None and self.clock() + delay >= deadline:
                    break
                self.sleep(delay)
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
            polled_at = self.clock()
            state = self._state()
            if state.get("status") == "finished":
                break
            if state.get("status") != "in_progress":
                self.sleep(self.poll)
                continue
            status, body = self._call(self.client.game_day, self.game_id)
            if status != 200 or not isinstance(body, dict):
                self.sleep(self.poll)
                continue
            day = body.get("day")
            # /state can be from the previous day if the clock ticks between GETs. In that case its
            # brand history and relative deadline belong to the previous day too.
            if type(day) is not int or day != state.get("day") or day in self.days or not 0 <= day < n_days:
                self.sleep(self.poll)
                continue
            deadline = self._deadline(state, body, polled_at)
            if deadline is None or not isinstance(body.get("traffics"), list):
                self._log("day_not_ready", day=day, has_deadline=deadline is not None, has_traffic="traffics" in body)
                self.sleep(self.poll)
                continue
            try:
                day_state = DayState.from_dict({**body, "endsAt": deadline})
            except (KeyError, ValueError, TypeError) as exc:
                self._log("invalid_day_state", day=day, error=str(exc))
                self.sleep(self.poll)
                continue
            if len(day_state.agents) != len(team.agents) or self.clock() >= deadline:
                self.sleep(self.poll)
                continue
            seen = set(state.get("teams", {}).get(self.team_key, {}).get("distinct_types") or [])
            timing = {"day": day + 1, "total_days": n_days, "deadline": deadline}
            if self.progress is not None:
                self.progress({**timing, "phase": "solving"})
            record = self._play_day(board, team, day_state, deadline, seen)
            self.days[day] = record
            if self.progress is not None:
                self.progress({**timing, "phase": "waiting", "final": record["final"],
                               "solver_seconds": record["main"]["secs"] if record["main"]["error"] != "deadline" else None})
            # Nothing to do until this day closes; the next one opens right after.
            self.sleep(max(0.0, deadline - self.clock()))
        status, result = self._call(self.client.game_result, self.game_id)
        summary = {"game_id": self.game_id, "days": self.days, "result": result if status == 200 else None,
                   "ceilings": board.score_ceilings()}
        self._log("finished", result=summary["result"])
        if self.progress is not None:
            self.progress({"phase": "finished"})
        return summary

    def _wait_for_config(self) -> tuple[BoardConfig, TeamConfig]:
        while True:
            status, body = self._call(self.client.game_config, self.game_id)
            if status in (400, 401, 403, 404, 422):
                raise ValueError(f"/api/game/config returned HTTP {status}. Check the competition game ID and team credentials.")
            if status == 200 and isinstance(body, dict) and body.get("map"):
                if body.get("is_practice") is True:
                    raise ValueError("This is a practice game. Use the practice runner instead of play.")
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
        def get_types(solver: BaseSolver) -> list[int] | None:
            try:
                types = list(solver.select_agent_types(board, team.agents))
            except Exception as exc:
                self._log("type_solver_failed", solver=solver.name, error=str(exc))
                return None
            if len(types) == len(team.agents) and all(kind in (AgentKind.PATROL, AgentKind.REFUEL) for kind in types):
                return types
            self._log("invalid_types", solver=solver.name)
            return None

        types = None
        while True:
            polled_at = self.clock()
            state = self._state()
            if state.get("teams", {}).get(self.team_key, {}).get("types_selected"):
                self._log("types_already_selected")
                return
            if state.get("status") not in (None, "selecting_agents", "pending"):
                self.out(f"[live] agent-kind window closed (status {state.get('status')}); keeping server's types")
                self._log("selection_missed", state_status=state.get("status"))
                return
            if state.get("status") == "selecting_agents":
                remaining = _server_seconds(state.get("selection_deadline_in"))
                if remaining is not None and polled_at + remaining > self.clock():
                    deadline = polled_at + remaining
                    if types is None:
                        safe_types = get_types(self.safe) or [0] * len(team.agents)
                        budget = deadline - self.clock() - self.margin
                        orig_lim = board.agent_selection_time_limit
                        try:
                            if budget > 0:
                                board.agent_selection_time_limit = min(orig_lim, budget)
                                types = get_types(self.solver)
                        finally:
                            board.agent_selection_time_limit = orig_lim
                        types = types or safe_types
                    status, body = self._call(self.client.game_select_types, self.game_id, types, deadline=deadline)
                    self._log("select_types", types=types, status=status, body=body)
                    if accepted(status, body):
                        self.out(f"[live] agent types {types} accepted")
                        return
                    self.out(f"[live] agent types rejected: {status} {body}")
            self.sleep(self.poll)

    def _deadline(self, state: dict[str, Any], day_body: dict[str, Any], polled_at: float) -> float | None:
        """Anchor relative time to the state request so /day latency cannot extend the deadline."""
        absolute = _server_seconds(day_body.get("endsAt"))
        relative = _server_seconds(state.get("day_deadline_in"))
        candidates = [absolute] if absolute is not None and absolute > 0 else []
        if relative is not None:
            candidates.append(polled_at + relative)
        return min(candidates) if candidates else None

    def _solve(self, solver: BaseSolver, board: BoardConfig, team: TeamConfig, day_state: DayState,
               seen: set[int]) -> tuple[Optional[list[list[int]]], Optional[str]]:
        # Brand memory comes from the server, not from what the solver believes it submitted.
        if hasattr(solver, "collected_brands_all_match"):
            solver.collected_brands_all_match = set(seen)
        try:
            return solver.solve_day(day_state.day, day_state, board, team), None
        except Exception:
            return None, traceback.format_exc(limit=3)

    def _submit(self, day: int, actions: list[list[int]], label: str, deadline: float) -> bool:
        status, body = self._call(self.client.game_submit, self.game_id, day, actions, deadline=deadline)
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
        if self._submit(d, safe, "safe", deadline):
            best, best_score, best_label = safe, safe_score, "safe"
        else:
            waiting = wait_plan(board, day_state)
            if waiting != safe and self._submit(d, waiting, "wait", deadline):
                best, best_score, best_label = waiting, score_plan(board, day_state, waiting, seen)[0], "wait"
        record["safe"] = {"score": safe_score, "at": round(self.clock() - opened, 2)}

        # 2. Main plan within the time left.
        if hasattr(self.solver, "time_limit"):
            self.solver.time_limit = max(0.0, deadline - self.clock() - self.margin - 1.0)
        t0 = self.clock()
        main, err = self._solve(self.solver, board, team, day_state, seen) if t0 < deadline - 0.5 else (None, "deadline")
        main_score, check_err = score_plan(board, day_state, main, seen) if main else (None, err)
        record["main"] = {"score": main_score, "secs": round(self.clock() - t0, 2), "error": check_err}
        in_time = self.clock() < deadline - 0.5
        if main_score is not None and in_time and main != best and (best_score is None or main_score > best_score):
            if self._submit(d, main, "main", deadline):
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
