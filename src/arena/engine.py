"""Bộ máy một trận nhiều đội, theo tiến trình trận của đề VN.

1. Trước trận: mỗi đội chọn loại xe (select_agent_types). Gửi sai -> mọi xe là xe tuần tra.
2. Mỗi ngày: mọi đội nhận trạng thái đầu ngày giống GET /api/game/day (xe của mình,
   xe các đội khác, trạng thái đường), lập kế hoạch (bị đo thời gian), rồi được mô phỏng.
   Kế hoạch sai -> cả đội đứng yên cả ngày (vẫn tính vào lưu lượng).
3. Cuối ngày: gộp số step dừng trên đường của mọi xe mọi đội -> trạng thái đường ngày mai
   = (hôm qua + hôm kia) / số đội, so với 2 ngưỡng. Kho mọi điểm nạp đầy lại.
4. Xếp hạng: số loại -> tổng loại theo ngày -> số phần -> tổng thời gian lập kế hoạch.
"""

from __future__ import annotations
import time
import traceback
from dataclasses import dataclass, field

from ..core.models import AgentKind, AgentState, DayState, TeamConfig, TrafficStatus
from .board import ArenaBoard
from .rules import PATROL, RuleConfig, DEFAULT_RULES, traffic_status, SMOOTH, CONGESTED, JAMMED
from .sim import simulate_day, wait_plan
from .pathfind import DayGraph
from .diagnostics import analyze_day


@dataclass
class TeamEntry:
    name: str
    solver: object                       # BaseSolver
    strategy: dict = field(default_factory=dict)   # các yếu tố của chiến lược (để báo cáo)


@dataclass
class TeamResult:
    name: str
    strategy: dict
    kinds: list[int] = field(default_factory=list)
    distinct_types: int = 0
    cumulative_daily_types: int = 0
    total_servings: int = 0
    response_time: float = 0.0
    max_day_time: float = 0.0
    invalid_days: int = 0
    errors: list[str] = field(default_factory=list)
    daily: list[dict] = field(default_factory=list)
    rank: int = 0

    def key(self):
        return (-self.distinct_types, -self.cumulative_daily_types, -self.total_servings, self.response_time)

    def to_dict(self) -> dict:
        return {
            "name": self.name, "strategy": self.strategy, "kinds": self.kinds, "rank": self.rank,
            "distinct_types": self.distinct_types,
            "cumulative_daily_types": self.cumulative_daily_types,
            "total_servings": self.total_servings,
            "response_time": round(self.response_time, 4),
            "max_day_time": round(self.max_day_time, 4),
            "invalid_days": self.invalid_days, "errors": self.errors, "daily": self.daily,
        }


@dataclass
class MatchResult:
    question: str
    rules: str
    num_teams: int
    divisor: int
    teams: list[TeamResult]
    traffic_by_day: list[dict]           # số ô đường mỗi trạng thái theo ngày
    plans: dict | None = None            # tên đội -> [kế hoạch từng ngày] (nếu bật lưu)

    def to_dict(self) -> dict:
        return {
            "question": self.question, "rules": self.rules, "num_teams": self.num_teams,
            "divisor": self.divisor, "traffic_by_day": self.traffic_by_day,
            "teams": [t.to_dict() for t in self.teams],
            **({"plans": self.plans} if self.plans is not None else {}),
        }


def _rank(results: list[TeamResult]) -> None:
    ordered = sorted(results, key=lambda r: r.key())
    for i, r in enumerate(ordered):
        if i > 0 and r.key() == ordered[i - 1].key():
            r.rank = ordered[i - 1].rank
        else:
            r.rank = i + 1


def run_match(
    board: ArenaBoard,
    entries: list[TeamEntry],
    rules: RuleConfig = DEFAULT_RULES,
    time_cap: float | None = None,
    save_plans: bool = False,
    log=None,
    diagnose: bool = True,
) -> MatchResult:
    n_agents = len(board.start_positions)
    starts = list(board.start_positions)
    team_cfg = TeamConfig(game_id=board.name, agents=starts)
    divisor = board.players if rules.traffic_divisor == "players" else len(entries)
    divisor = max(1, divisor)

    results = [TeamResult(e.name, e.strategy) for e in entries]
    kinds_all, pos_all, fuel_all = [], [], []
    plans_log = {e.name: [] for e in entries} if save_plans else None

    # --- 1. chọn loại xe
    for e, r in zip(entries, results):
        try:
            kinds = list(e.solver.select_agent_types(board.config, list(starts)))
            if len(kinds) != n_agents or any(k not in (0, 1) for k in kinds):
                raise ValueError(f"loại xe không hợp lệ: {kinds}")
        except Exception as exc:          # noqa: BLE001
            r.errors.append(f"chọn loại xe: {exc}")
            kinds = [PATROL] * n_agents
        r.kinds = kinds
        kinds_all.append(kinds)
        pos_all.append(list(starts))
        fuel_all.append([board.fuel_limit if k == PATROL else 0 for k in kinds])

    brands_all = [set() for _ in entries]
    traffics: dict[int, int] = {}
    stays_hist: list[dict[int, int]] = []
    traffic_log = []

    for day, S in enumerate(board.day_steps):
        cnt = {SMOOTH: 0, CONGESTED: 0, JAMMED: 0}
        for p in board.road_cells:
            cnt[traffics.get(p, SMOOTH)] += 1
        traffic_log.append({"day": day, "smooth": cnt[SMOOTH], "congested": cnt[CONGESTED], "jammed": cnt[JAMMED],
                            "cells": {str(p): s for p, s in traffics.items()}})

        budget = board.day_seconds[day] if day < len(board.day_seconds) else 30.0
        if time_cap is not None:
            budget = min(budget, time_cap)
        traffic_status_map = {p: TrafficStatus(traffics.get(p, SMOOTH)) for p in board.road_cells}
        day_stays: dict[int, int] = {}
        day_graph = DayGraph(board, traffics) if diagnose else None

        for ti, (e, r) in enumerate(zip(entries, results)):
            kinds = kinds_all[ti]
            others = [
                {"id": tj, "agents": [{"kind": kinds_all[tj][k], "pos": pos_all[tj][k]} for k in range(n_agents)]}
                for tj in range(len(entries)) if tj != ti
            ]
            state = DayState(
                day=day, ends_at=0.0,
                agents=[AgentState(i, AgentKind(kinds[i]), pos_all[ti][i], fuel_all[ti][i]) for i in range(n_agents)],
                traffics=dict(traffic_status_map), others=others,
            )
            if hasattr(e.solver, "time_budget"):
                e.solver.time_budget = budget
            n_stats = len(getattr(e.solver, "stats", []) or [])
            t0 = time.perf_counter()
            try:
                plan = e.solver.solve_day(day, state, board.config, team_cfg)
            except Exception as exc:      # noqa: BLE001
                plan = None
                r.errors.append(f"ngày {day}: lỗi solver {exc!r}")
                if log:
                    log(traceback.format_exc())
            dt = time.perf_counter() - t0
            r.response_time += dt
            r.max_day_time = max(r.max_day_time, dt)

            out = simulate_day(board, kinds, pos_all[ti], fuel_all[ti], plan, traffics, S, rules,
                               want_segments=diagnose) if plan is not None else None
            day_valid = out is not None and out.valid
            if not day_valid:
                r.invalid_days += 1
                if out is not None:
                    r.errors.append(f"ngày {day}: {out.error}")
                plan = wait_plan(n_agents, S)
                out = simulate_day(board, kinds, pos_all[ti], fuel_all[ti], plan, traffics, S, rules,
                                   want_segments=diagnose)
            if plans_log is not None:
                plans_log[e.name].append(plan)

            entry = {"day": day, "valid": day_valid, "time": round(dt, 3),
                     "types": len(out.brands), "servings": out.servings, "refuels": out.refuels}
            if diagnose:
                team_row, agent_rows = analyze_day(board, day_graph, kinds, pos_all[ti], fuel_all[ti],
                                                   out, traffics, S, brands_all[ti])
                entry.update(team_row)
                entry["agents"] = agent_rows
            stats = getattr(e.solver, "stats", None)
            if stats and len(stats) > n_stats:
                entry["anneal"] = stats[-1]
            if not day_valid:
                entry["error"] = r.errors[-1] if r.errors else "lỗi solver"
            pos_all[ti], fuel_all[ti] = out.end_pos, out.end_fuel
            brands_all[ti] |= out.brands
            r.cumulative_daily_types += len(out.brands)
            r.total_servings += out.servings
            entry["types_so_far"] = len(brands_all[ti])
            r.daily.append(entry)
            for p, v in out.stays.items():
                day_stays[p] = day_stays.get(p, 0) + v

        stays_hist.append(day_stays)
        # --- trạng thái đường ngày mai
        prev2 = stays_hist[-2] if len(stays_hist) >= 2 else {}
        new_tr = {}
        for p in board.road_cells:
            load = (day_stays.get(p, 0) + prev2.get(p, 0)) / divisor
            s = traffic_status(load, board.busy, board.jammed)
            if s != SMOOTH:
                new_tr[p] = s
        traffics = new_tr
        if log:
            best = max(results, key=lambda x: (len(brands_all[results.index(x)]), x.cumulative_daily_types, x.total_servings))
            log(f"  ngày {day + 1}/{board.num_days}: đường đông {cnt[CONGESTED]}, tắc {cnt[JAMMED]} | dẫn đầu {best.name}")

    for r, b in zip(results, brands_all):
        r.distinct_types = len(b)
    _rank(results)
    return MatchResult(
        question=board.name, rules=rules.describe(), num_teams=len(entries), divisor=divisor,
        teams=results, traffic_by_day=traffic_log, plans=plans_log,
    )
