"""FakeServer: an offline stand-in for the live game server's clock and endpoints, backed by the simulator.

It mirrors what Mock Contest #14 showed (docs/evidence/2026-10-31_live_match_flow.md): an agent-kind
window, then each day open for daySeconds[d] and closing whether or not a plan arrived; a team that
misses the window gets all patrols, and a day without a valid plan is played as "everyone waits".
Used by tests and by `run_lab.py play --fake` to rehearse the live loop without touching the server.
"""

from __future__ import annotations
import time
from typing import Any, Callable, Optional

from ..core.models import AgentKind, BoardConfig, DayState, ExtTraffic, TeamConfig
from ..core.simulator import HexudonSimulator
from .live import score_plan, wait_plan


class FakeServer:
    def __init__(self, board: BoardConfig, team: TeamConfig, team_id: Any = 58, selection_seconds: float = 5.0,
                 clock: Callable[[], float] = time.time, *, traffic: ExtTraffic | None = None):
        self.board = board
        self.team = team
        self.team_key = str(team_id)
        self.clock = clock
        self.traffic = traffic
        self.t0 = clock()
        self.selection_end = self.t0 + selection_seconds
        self.day_end = []
        t = self.selection_end
        for secs in board.day_seconds:
            t += secs
            self.day_end.append(t)
        self.types: Optional[list[int]] = None
        self.sim: Optional[HexudonSimulator] = None
        self.plans: dict[int, list[list[int]]] = {}
        self.submissions: list[tuple[float, int]] = []  # (time since day opened, day)

    # ---- clock ----------------------------------------------------------------------------------

    def _current_day(self, now: float) -> int:
        """-1 during the agent-kind window, len(days) once finished."""
        if now < self.selection_end:
            return -1
        return next((d for d, end in enumerate(self.day_end) if now < end), len(self.day_end))

    def _sync(self) -> None:
        """Resolve every day whose deadline has passed, like the server's lazy `_sync_game`."""
        now = self.clock()
        if self.sim is None and now >= self.selection_end:
            self.sim = HexudonSimulator(self.board, self.team, traffic=self.traffic)
            self.sim.initialize_match(self.types or [0] * len(self.team.agents))
        while self.sim is not None and self.sim.current_day < len(self.day_end) and now >= self.day_end[self.sim.current_day]:
            d = self.sim.current_day
            self.sim.simulate_day(self.plans.get(d) or wait_plan(self.board, self.sim.get_day_state()))

    def _day_state(self) -> DayState:
        assert self.sim is not None
        return self.sim.get_day_state()

    def _seen(self) -> list[int]:
        brands: set[int] = set()
        for r in (self.sim.day_results if self.sim else []):
            brands |= r.brands_collected_today
        return sorted(brands)

    # ---- endpoints (same shapes as ProconClient.game_*) -----------------------------------------

    def game_state(self, game_id: str) -> tuple[int, Any]:
        self._sync()
        now = self.clock()
        d = self._current_day(now)
        status = "selecting_agents" if d < 0 else ("finished" if d >= len(self.day_end) else "in_progress")
        return 200, {
            "status": status,
            "day": d,
            "steps_today": self.board.day_steps[d] if status == "in_progress" else None,
            "day_deadline_in": self.day_end[d] - now if status == "in_progress" else None,
            "selection_deadline_in": self.selection_end - now if d < 0 else None,
            "teams": {self.team_key: {"types_selected": self.types is not None, "distinct_types": self._seen()}},
        }

    def game_config(self, game_id: str) -> tuple[int, Any]:
        b = self.board
        return 200, {
            "startsAt": self.t0, "daySeconds": b.day_seconds, "daySteps": b.day_steps,
            "map": {"width": b.width, "height": b.height, "cells": b.cells},
            "spots": [{"pos": s.pos, "brand": s.brand, "stocks": s.max_stocks} for s in b.spots],
            "agents": list(self.team.agents), "fuelLimits": b.fuel_limits,
            "players": self.traffic.teams if self.traffic else b.players,
            "busyThreshold": b.busy_threshold, "jammedThreshold": b.jammed_threshold,
            "agent_selection_time_limit": self.selection_end - self.t0,
        }

    def game_day(self, game_id: str) -> tuple[int, Any]:
        self._sync()
        d = self._current_day(self.clock())
        if d < 0:
            return 409, {"detail": "no day is open yet (the match starts with the agent-kind window)"}
        ds = self._day_state()
        return 200, {
            "day": ds.day,
            "endsAt": self.day_end[d] if d < len(self.day_end) else None,
            "agents": [{"kind": int(a.kind), "pos": a.pos, "fuel": a.fuel} for a in ds.agents],
            "others": [],
            "traffics": [{"pos": p, "status": int(s)} for p, s in ds.traffics.items()],
        }

    def game_select_types(self, game_id: str, types: list[int]) -> tuple[int, Any]:
        if self._current_day(self.clock()) >= 0:
            return 409, {"detail": "agent-kind window closed"}
        if len(types) != len(self.team.agents) or any(t not in (AgentKind.PATROL, AgentKind.REFUEL) for t in types):
            return 422, {"detail": "bad types"}
        self.types = list(types)
        return 200, {"ok": True}

    def game_submit(self, game_id: str, day: int, actions: list[list[int]]) -> tuple[int, Any]:
        self._sync()
        now = self.clock()
        d = self._current_day(now)
        if day != d or self.sim is None:
            return 409, {"detail": f"day {day} is not open (current {d})"}
        score, err = score_plan(self.board, self._day_state(), actions, set(self._seen()))
        if score is None:
            return 400, {"valid": False, "detail": err}
        self.plans[day] = actions
        self.submissions.append((now - (self.day_end[d] - self.board.day_seconds[d]), day))
        return 200, {"valid": True}

    def game_result(self, game_id: str) -> tuple[int, Any]:
        self._sync()
        assert self.sim is not None
        s = self.sim.get_match_result().score
        return 200, {"ranking": [self.team_key], "detail": {self.team_key: {
            "distinct_types": s.distinct_types, "cumulative_daily_types": s.cumulative_daily_types,
            "total_servings": s.total_servings}}}
