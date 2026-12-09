"""Multi-threaded C++17 RoutePlanner solver (`cpp_planner`) using Apple M2 / native multi-core search.

Compiles `src/solvers/cpp_core/hex_engine.cpp` on demand into a native shared library loaded via ctypes,
runs parallel multi-start MeetRoutes v2 + DepotRoutes + MobileRoutes + Route-Pool Set Packing +
Segmented Proactive Multi-Patrol Refuel Tours + Multi-Day C++ Rollout across all CPU cores, and verifies
every returned day plan with `HexudonSimulator` before submission.
"""

from __future__ import annotations

import ctypes
import heapq
import math
import os
import platform
import subprocess
import threading
from pathlib import Path
from typing import Optional

from .greedy_bfs import GreedyBfsSolver
from ..core.hex_grid import HexGrid
from ..core.models import BoardConfig, DayState, TeamConfig
from ..core.simulator import HexudonSimulator

_CPP_DIR = Path(__file__).resolve().parent / "cpp_core"
_SRC_PATH = _CPP_DIR / "hex_engine.cpp"
_LIB_EXT = ".dylib" if platform.system() == "Darwin" else ".so"
_LIB_PATH = _CPP_DIR / f"libhex_engine{_LIB_EXT}"
_LOADED_LIB: Optional[ctypes.CDLL] = None
_LIB_CACHE: dict[str, ctypes.CDLL] = {}
_BUILD_LOCK = threading.Lock()


def _configure_lib(lib: ctypes.CDLL) -> ctypes.CDLL:
    lib.solve_day_c.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
    lib.solve_day_c.restype = ctypes.c_int
    lib.select_types_c.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
    lib.select_types_c.restype = ctypes.c_int
    return lib


def build_and_load_lib(force: bool = False, lib_path: Optional[str] = None) -> ctypes.CDLL:
    global _LOADED_LIB
    if lib_path:
        key = str(Path(lib_path).resolve())
        if key in _LIB_CACHE and not force:
            return _LIB_CACHE[key]
        with _BUILD_LOCK:
            if key in _LIB_CACHE and not force:
                return _LIB_CACHE[key]
            lib = _configure_lib(ctypes.CDLL(key))
            _LIB_CACHE[key] = lib
            return lib
    if _LOADED_LIB is not None and not force:
        return _LOADED_LIB
    with _BUILD_LOCK:
        if _LOADED_LIB is not None and not force:
            return _LOADED_LIB
        # A library prebuilt elsewhere (the Modal image, src/lab/modal_bench.py) is loaded as is, never rebuilt.
        prebuilt = os.environ.get("HEX_ENGINE_LIB")
        target_path = Path(prebuilt) if prebuilt else _LIB_PATH
        need_build = not prebuilt and (
            force or (not _LIB_PATH.exists()) or (_SRC_PATH.stat().st_mtime > _LIB_PATH.stat().st_mtime))
        if need_build:
            compiler = os.environ.get("CXX", "clang++")
            tmp_path = _CPP_DIR / f".libhex_engine.{os.getpid()}{_LIB_EXT}"
            cmd = [
                compiler,
                "-O3",
                "-march=native",
                "-std=c++17",
                "-pthread",
                "-shared",
                "-fPIC",
                str(_SRC_PATH),
                "-o",
                str(tmp_path),
            ]
            subprocess.run(cmd, check=True)
            os.replace(tmp_path, _LIB_PATH)
        lib = _configure_lib(ctypes.CDLL(str(target_path)))
        _LOADED_LIB = lib
        return lib


class CppRoutePlannerSolver(GreedyBfsSolver):
    def __init__(
        self,
        name: str = "CppRoutePlanner",
        iterations: int = 4000,
        beam_width: int = 400,
        rollout_iters: int = 320,
        rollout_beam: int = 120,
        rollout_days: int = 3,
        threads: int = 0,
        budget: float = 0.35,
        time_limit: Optional[float] = None,
        seed: int = 0,
        pass_through: bool = True,
        use_pool_pack: bool = True,
        anneal: float = 1.5,
        pick_mode: str = "rollout",
        kind_time: float = 8.0,
        traffic_mode: str = "auto",
        lib_path: Optional[str] = None,
        sabotage_mode: str = "off",
        val_mode: int = 0,
        val_alpha: float = 0.0,
        val_root: float = 0.0,
        adaptive_depth: bool = False,
        last_day_turbo: bool = False,
        adaptive_depth_min_cells: int = 0,
        short_boost: float = 0.0,
        penult_iters: int = 0,
        penult_beam: int = 300,
        jam_self: float = 0.0,
        full_horizon: bool = False,
        arch_k: int = 0,
        arch_cap: int = 0,
        arch_slack: int = 0,
    ):
        """High-throughput multi-threaded C++17 solver.

        threads: worker threads inside C++ (0 = os.cpu_count(), e.g. 8 on Apple M2).
        pick_mode: 'need' (last agent refuel if fuel needed), 'central' (most central agent),
                   'dijkstra_central' (min terrain-step sum), or
                   'rollout' (4-seed C++ full-match evaluation of 0 and 1 refuel placements with central hysteresis).
        traffic_mode: 'auto' (self-calibrating multi-team detection from day_state.others and traffic residuals),
                      'self' (1-team self-traffic model), or 'multi' (exogenous multi-team traffic persistence).
        """
        super().__init__(name=name, refuel_policy="need", path_metric="steps_fuel")
        self.iterations = iterations
        self.beam_width = beam_width
        self.rollout_iters = rollout_iters
        self.rollout_beam = rollout_beam
        self.rollout_days = rollout_days
        self.threads = threads if threads > 0 else (os.cpu_count() or 4)
        self.budget = budget
        self.time_limit = time_limit
        self.seed = seed
        self.pass_through = pass_through
        self.use_pool_pack = use_pool_pack
        self.anneal = anneal
        self.pick_mode = pick_mode
        self.kind_time = kind_time
        self.traffic_mode = traffic_mode
        self.sabotage_mode = sabotage_mode
        self.val_mode = int(val_mode)
        self.val_alpha = float(val_alpha)
        self.val_root = float(val_root)
        self.adaptive_depth = bool(adaptive_depth)
        # E061: deeper search pays off only on large maps; 1024 = 32x32. 0 keeps adaptive_depth on every map.
        self.adaptive_depth_min_cells = int(adaptive_depth_min_cells)
        self.short_boost = float(short_boost)
        self.penult_iters = int(penult_iters)
        self.penult_beam = int(penult_beam)
        self.jam_self = float(jam_self)
        # E070 diagnostic (value-function ceiling): Phase 2b rollout to the end of the match, equal day weights.
        self.full_horizon = bool(full_horizon)
        # v5.3-A end-state archive (Hoangha0710, branch e067-arch-on-v521): sent as an ARCH block, understood only by
        # that branch's engine (dashboard choice "v53a"). 0 = off: the request is unchanged.
        self.arch_k = int(arch_k)
        self.arch_cap = int(arch_cap)
        self.arch_slack = int(arch_slack)
        self.last_day_turbo = bool(last_day_turbo)
        self.road_stays: dict[int, list[int]] = {}
        self._detected_multi: bool = False
        self.fallback_days = 0
        self.capped_days = 0
        self.start_picks: list[int] = []
        self.day_telemetry: list[dict] = []
        # E065/E066: (teams, {road cell: rivals' stays counted by tomorrow's traffic}) for the next solve_day only;
        # set by an arena oracle or an opponent model, cleared after use. None keeps the v5.2.1 traffic model.
        self.exo_next: Optional[tuple[int, dict[int, int]]] = None
        self._lib = build_and_load_lib(lib_path=lib_path)

    def _deep(self, board: BoardConfig) -> bool:
        """adaptive_depth on this board: on every map, or only when width x height >= adaptive_depth_min_cells."""
        return self.adaptive_depth and board.width * board.height >= self.adaptive_depth_min_cells

    def _traffic_mode(self, board: BoardConfig) -> str:
        """E068: with jam_self > 0, play the v5.0 single-team traffic model ('self') on boards where roads jam at the
        first visitor (busy <= 1, jammed <= 2) and days are short (median steps <= jam_self x (width + height));
        E062 showed the v5.1 multi-team machinery losing C2 there. Every other board keeps self.traffic_mode."""
        if self.jam_self > 0.0 and board.busy_threshold <= 1 and board.jammed_threshold <= 2:
            steps = sorted(board.day_steps)
            if steps and steps[len(steps) // 2] <= self.jam_self * (board.width + board.height):
                return "self"
        return self.traffic_mode

    def _short_day(self, board: BoardConfig, day: int) -> bool:
        """E063: short_boost > 0 searches deeper (the adaptive_depth day budget) on a short day and on the day
        before one, a day being short when its steps <= short_boost x (width + height) (official minimum: 1x)."""
        if self.short_boost <= 0.0:
            return False
        lim = self.short_boost * (board.width + board.height)
        steps = board.day_steps
        return steps[day] <= lim or (day + 1 < len(steps) and steps[day + 1] <= lim)

    def _serialize_request(
        self,
        board: BoardConfig,
        day: int,
        kinds: list[int],
        pos: list[int],
        fuels: list[int],
        traffics: dict[int, int],
        prev_stays: list[tuple[int, int]],
        seen_brands: set[int],
        time_budget: float,
        is_multi: bool = False,
        eff_iters: Optional[int] = None,
        eff_beam: Optional[int] = None,
        eff_r_iters: Optional[int] = None,
        eff_r_beam: Optional[int] = None,
    ) -> bytes:
        brand_vals = sorted({s.brand for s in board.spots})
        b2idx = {b: i for i, b in enumerate(brand_vals)}
        parts: list[str] = []
        parts.append(
            f"{board.width} {board.height} {len(board.day_steps)} {board.fuel_limits} "
            f"{board.busy_threshold} {board.jammed_threshold} {len(kinds)} {len(board.spots)} {len(brand_vals)}"
        )
        parts.append(" ".join(str(int(c)) for row in board.cells for c in row))
        parts.append(" ".join(str(int(s)) for s in board.day_steps))
        parts.append(" ".join(f"{float(s):.4f}" for s in (board.day_seconds or [30.0] * len(board.day_steps))))
        parts.append(" ".join(f"{s.pos} {b2idx[s.brand]} {s.max_stocks}" for s in board.spots))
        parts.append(str(day))
        parts.append(" ".join(f"{int(k)} {int(p)} {int(f)}" for k, p, f in zip(kinds, pos, fuels)))
        tr_items = [(int(p), int(st)) for p, st in traffics.items() if int(st) > 0]
        parts.append(f"{len(tr_items)} " + " ".join(f"{p} {st}" for p, st in tr_items))
        parts.append(f"{len(prev_stays)} " + " ".join(f"{p} {st}" for p, st in prev_stays))
        seen_idx = [b2idx[b] for b in seen_brands if b in b2idx]
        parts.append(f"{len(seen_idx)} " + " ".join(str(i) for i in seen_idx))
        it = self.iterations if eff_iters is None else eff_iters
        bw = self.beam_width if eff_beam is None else eff_beam
        rit = self.rollout_iters if eff_r_iters is None else eff_r_iters
        rbw = self.rollout_beam if eff_r_beam is None else eff_r_beam
        tail = " 1" if self.last_day_turbo else ""
        exo = self.exo_next if is_multi else None
        if exo is not None or self.full_horizon or self.arch_k > 0:
            tail = " 1" if self.last_day_turbo else " 0"   # positional: tagged lines need the turbo flag first
        parts.append(
            f"{it} {bw} {rit} {rbw} "
            f"{self.rollout_days} {self.threads} {time_budget:.4f} {self.seed} "
            f"{1 if self.pass_through else 0} {1 if self.use_pool_pack else 0} {self.anneal:.4f} "
            f"{1 if is_multi else 0} {self.val_mode} {self.val_alpha:.4f} {self.val_root:.4f}{tail}"
        )
        if self.full_horizon:
            parts.append("FH")
        if self.arch_k > 0:
            parts.append(f"ARCH {self.arch_k} {self.arch_cap} {self.arch_slack}")
        if exo is not None:
            n_teams, loads = exo
            items = [(int(p), int(v)) for p, v in loads.items() if int(v) > 0]
            parts.append(f"EXO {int(n_teams)} {len(items)} " + " ".join(f"{p} {v}" for p, v in items))
        return ("\n".join(parts) + "\n").encode("ascii")

    def _resolve_multi_team(self, day: int, day_state: DayState, board: BoardConfig) -> bool:
        mode = self._traffic_mode(board)
        if mode == "multi":
            return True
        if mode == "self":
            return False
        # Self-calibrating 'auto': observable `others` on ANY day immediately flags a live multi-team match
        # (including after a mid-match restart / late join when road_stays is empty); otherwise compare
        # exact 1-team predicted traffic vs observed `day_state.traffics`.
        if day == 0:
            self._detected_multi = bool(day_state.others) or (not board.is_practice and board.players > 1)
        elif not self._detected_multi:
            if day_state.others or (not board.is_practice and board.players > 1):
                self._detected_multi = True
            else:
                pred_self: dict[int, int] = {}
                for pos, arr in self.road_stays.items():
                    load = (arr[day - 1] if day - 1 < len(arr) else 0) + (
                        arr[day - 2] if day >= 2 and day - 2 < len(arr) else 0
                    )
                    if load >= board.jammed_threshold:
                        pred_self[pos] = 2
                    elif load >= board.busy_threshold:
                        pred_self[pos] = 1
                obs = {int(p): int(st) for p, st in day_state.traffics.items() if int(st) > 0}
                if obs != pred_self:
                    self._detected_multi = True
        return self._detected_multi

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        self.collected_brands_all_match.clear()
        self.road_stays = {}
        self.day_telemetry = []
        types = super().select_agent_types(board, initial_agents)
        n = len(initial_agents)
        if n <= 1:
            return [0] * n
        if self.pick_mode == "need":
            return types
        if self.pick_mode == "central":
            if 1 not in types or not board.spots:
                return types
            grid = HexGrid(board.width, board.height, board.cells)
            spots = [s.pos for s in board.spots]
            best_k = min(range(n), key=lambda k: (sum(grid.hex_distance(initial_agents[k], s) for s in spots), -k))
            return [int(i == best_k) for i in range(n)]
        if self.pick_mode == "dijkstra_central":
            if 1 not in types or not board.spots:
                return types
            import heapq
            grid = HexGrid(board.width, board.height, board.cells)
            flat = [c for row in board.cells for c in row]
            spots = [s.pos for s in board.spots]
            N = board.width * board.height
            def sum_steps(start: int) -> int:
                dist = [10**9] * N
                dist[start] = 0
                pq = [(0, start)]
                while pq:
                    d, u = heapq.heappop(pq)
                    if d > dist[u]:
                        continue
                    t = flat[u]
                    dur = 1 if t == 1 else (3 if t == 2 else 2)
                    for _, v in grid.get_all_neighbors(u, check_passable=True):
                        nd = d + dur
                        if nd < dist[v]:
                            dist[v] = nd
                            heapq.heappush(pq, (nd, v))
                return sum(dist[s] for s in spots)
            best_k = min(range(n), key=lambda k: (sum_steps(initial_agents[k]), -k))
            return [int(i == best_k) for i in range(n)]
        if self.pick_mode == "rollout":
            # Compute central prior as instant fallback for very short selection windows
            central_types = types
            if 1 in types and board.spots:
                grid = HexGrid(board.width, board.height, board.cells)
                spots = [s.pos for s in board.spots]
                best_k = min(range(n), key=lambda k: (sum(grid.hex_distance(initial_agents[k], s) for s in spots), -k))
                central_types = [int(i == best_k) for i in range(n)]
            raw_lim = getattr(board, "agent_selection_time_limit", None)
            win_lim = 60.0 if raw_lim is None else float(raw_lim)
            if win_lim < 2.5:
                return central_types
            if self._deep(board) and self.kind_time >= 5.0 and win_lim >= 25.0:
                eff_kind_time = min(24.0, max(float(self.kind_time), 0.30 * win_lim))
            else:
                eff_kind_time = min(float(self.kind_time), max(1.0, 0.35 * win_lim))
            mode = self._traffic_mode(board)
            is_multi_sel = (mode == "multi") or (
                mode == "auto" and not board.is_practice and board.players > 1
            )
            req = self._serialize_request(
                board=board,
                day=0,
                kinds=[0] * n,
                pos=list(initial_agents),
                fuels=[board.fuel_limits] * n,
                traffics={},
                prev_stays=[],
                seen_brands=set(),
                time_budget=eff_kind_time,
                is_multi=is_multi_sel,
            )
            out_buf = ctypes.create_string_buffer(4096)
            rc = self._lib.select_types_c(req, out_buf, len(out_buf))
            if rc > 0:
                parsed = [int(x) for x in out_buf.value.decode("ascii").split()]
                if len(parsed) == n and all(x in (0, 1) for x in parsed):
                    return parsed
            return central_types
        return types

    def solve_day(
        self,
        day: int,
        day_state: DayState,
        board: BoardConfig,
        team_config: TeamConfig,
    ) -> list[list[int]]:
        if day == 0:
            self.collected_brands_all_match.clear()
            self.road_stays = {}
            self._detected_multi = False
            self.fallback_days = 0
            self.capped_days = 0
            self.start_picks = []
            self.day_telemetry = []

        is_multi = self._resolve_multi_team(day, day_state, board)

        day_sec = float(board.day_seconds[day]) if board.day_seconds else 30.0
        deep = self._deep(board) or self._short_day(board, day)
        eff_budget = max(self.budget, 0.42) if deep else self.budget
        time_budget = self.time_limit if self.time_limit is not None else eff_budget * day_sec

        eff_iters = eff_beam = eff_r_iters = eff_r_beam = None
        if deep and self.iterations == 4000 and day_sec >= 20.0:
            # E052: keep Phase 1 at proven 4000/400 on 30s (zero winner's curse!) and gentle on 45s/60s,
            # investing extra budget into stronger 3-seed Phase 2 rollout judge!
            sc = min(2.0, max(1.0, day_sec / 30.0))
            eff_iters = int(round(4000 * (1.0 + 0.4 * (sc - 1.0))))       # 4000 @ 30s, 4800 @ 45s, 5600 @ 60s
            eff_beam = int(round(400 + 80 * (sc - 1.0)))                   # 400 @ 30s,  440 @ 45s,  480 @ 60s
            eff_r_iters = int(round(480 * (1.0 + 0.5 * (sc - 1.0))))       # 480 @ 30s,  600 @ 45s,  720 @ 60s
            eff_r_beam = int(round(150 + 50 * (sc - 1.0)))                 # 150 @ 30s,  175 @ 45s,  200 @ 60s

        if self.penult_iters > 0 and day == len(board.day_steps) - 2:
            # E064: on the second-to-last day the 1-day rollout of each candidate is a plan for the final day,
            # so the rest of the match is scored exactly; plan that day with a stronger search (Phase 2a).
            eff_r_iters = max(self.penult_iters, eff_r_iters or self.rollout_iters)
            eff_r_beam = max(self.penult_beam, eff_r_beam or self.rollout_beam)

        prev_stays: list[tuple[int, int]] = []
        if day > 0:
            for pos, arr in self.road_stays.items():
                if day - 1 < len(arr) and arr[day - 1] > 0:
                    prev_stays.append((int(pos), int(arr[day - 1])))

        req = self._serialize_request(
            board=board,
            day=day,
            kinds=[int(a.kind) for a in day_state.agents],
            pos=[int(a.pos) for a in day_state.agents],
            fuels=[int(a.fuel) for a in day_state.agents],
            traffics={int(p): int(st) for p, st in day_state.traffics.items()},
            prev_stays=prev_stays,
            seen_brands=set(self.collected_brands_all_match),
            time_budget=time_budget,
            is_multi=is_multi,
            eff_iters=eff_iters,
            eff_beam=eff_beam,
            eff_r_iters=eff_r_iters,
            eff_r_beam=eff_r_beam,
        )
        self.exo_next = None
        out_buf = ctypes.create_string_buffer(262144)
        rc = self._lib.solve_day_c(req, out_buf, len(out_buf))
        plan: Optional[list[list[int]]] = None
        if rc > 0:
            lines = out_buf.value.decode("ascii").strip().splitlines()
            if len(lines) >= 1 + len(day_state.agents):
                hdr = lines[0].split()
                ok_flag = int(hdr[0])
                if ok_flag == 1:
                    parsed: list[list[int]] = []
                    for i in range(len(day_state.agents)):
                        toks = [int(x) for x in lines[1 + i].split()]
                        parsed.append(toks[1 : 1 + toks[0]])
                    # Mandatory exact check with official Python simulator
                    sim = HexudonSimulator.from_day_state(board, day_state)
                    sim.road_stays = {p: list(v) for p, v in self.road_stays.items()}
                    res = sim.simulate_day(parsed)
                    if res.valid:
                        if self.sabotage_mode == "refuel_tail" and is_multi and day + 1 < len(board.day_steps):
                            sab = self._apply_refuel_tail_sabotage(day, day_state, board, parsed, sim, res)
                            if sab is not None:
                                parsed, sim, res = sab
                        plan = parsed
                        self.collected_brands_all_match |= res.brands_collected_today
                        self.road_stays = sim.road_stays
                        cpp_ms = float(hdr[5])
                        if cpp_ms >= 980.0 * time_budget:
                            self.capped_days += 1
                        self.start_picks.append(int(hdr[4]))
                        self.day_telemetry.append({
                            "day": day,
                            "start_id": int(hdr[4]),
                            "cpp_ms": cpp_ms,
                            "c2": len(res.brands_collected_today),
                            "c3": res.servings_collected_today,
                        })
        if plan is None:
            self.fallback_days += 1
            plan = super().solve_day(day, day_state, board, team_config)
            sim = HexudonSimulator.from_day_state(board, day_state)
            sim.road_stays = {p: list(v) for p, v in self.road_stays.items()}
            res = sim.simulate_day(plan)
            if res.valid:
                self.collected_brands_all_match |= res.brands_collected_today
                self.road_stays = sim.road_stays
        return plan

    def _apply_refuel_tail_sabotage(
        self,
        day: int,
        day_state: DayState,
        board: BoardConfig,
        parsed: list[list[int]],
        base_sim: HexudonSimulator,
        base_res,
    ):
        """E047: Zero-cost offensive road-jamming using idle refueler windows (mid-day round-trip + tail).

        Replaces patrol-free stationary wait intervals of the refuel agent with round-trip (or tail)
        sorties to high-value opponent-side road chokepoints / spot-adjacent junctions far from our
        own patrols' end-of-day positions, strictly verified via HexudonSimulator to keep today's
        (valid, C1, C2, C3) and every patrol's (end_pos, end_fuel) 100% identical.
        """
        ref_ids = [i for i, a in enumerate(day_state.agents) if int(a.kind) == 1]
        if len(ref_ids) != 1:
            return None
        ref_idx = ref_ids[0]
        patrol_ids = [i for i, a in enumerate(day_state.agents) if int(a.kind) == 0]
        if not patrol_ids:
            return None

        n_teams = int(board.players) if int(board.players) >= 2 else (1 + len(day_state.others))
        if n_teams < 2 or n_teams > 8:
            return None

        S = board.day_steps[day]
        ref_acts = parsed[ref_idx]
        if not ref_acts:
            return None

        grid = HexGrid(board.width, board.height, board.cells)
        w = board.width
        N = w * board.height
        flat = [c for row in board.cells for c in row]
        tr_map = {int(p): int(st) for p, st in day_state.traffics.items()}

        def step_dur(cell: int) -> int:
            t = flat[cell]
            if t == 1:
                st = tr_map.get(cell, 0)
                return 1 if st == 0 else (2 if st == 1 else 4)
            return 3 if t == 2 else 2

        # Trace exact step-by-step positions for all agents
        pos_t: list[list[int]] = []
        for idx, acts in enumerate(parsed):
            arr = [day_state.agents[idx].pos] * (S + 1)
            curr = day_state.agents[idx].pos
            t = 0
            for act in acts:
                if act < 0:
                    ww = -act
                    for _ in range(ww):
                        t += 1
                        if t <= S:
                            arr[t] = curr
                else:
                    d = step_dur(curr)
                    nxt = grid.get_neighbor_pos(curr, act)
                    if nxt is None:
                        return None
                    for _ in range(d - 1):
                        t += 1
                        if t <= S:
                            arr[t] = curr
                    t += 1
                    if t <= S:
                        arr[t] = nxt
                    curr = nxt
            pos_t.append(arr)

        need_busy = int(math.ceil(board.busy_threshold * n_teams))
        need_jam = int(math.ceil(board.jammed_threshold * n_teams))
        min_gap = max(8, need_busy + 4)

        # Decompose refueler actions into atomic tokens with exact [t_start, t_end, cell]
        # Merge consecutive waits into single wait segments first
        merged_ref: list[int] = []
        for act in ref_acts:
            if act < 0 and merged_ref and merged_ref[-1] < 0:
                merged_ref[-1] += act
            else:
                merged_ref.append(act)

        our_ends = [base_sim.agents[p].pos for p in patrol_ids]
        opp_patrols = [
            int(a["pos"])
            for tm in day_state.others
            for a in tm.get("agents", [])
            if int(a.get("kind", 0)) == 0 and "pos" in a
        ]

        brand_freq: dict[int, int] = {}
        for sp in board.spots:
            brand_freq[sp.brand] = brand_freq.get(sp.brand, 0) + 1
        spot_by_pos = {sp.pos: sp for sp in board.spots}
        nbrs: list[list[tuple[int, int]]] = [grid.get_all_neighbors(c, check_passable=True) for c in range(N)]

        def our_avg_d(cell: int) -> float:
            return sum(grid.hex_distance(cell, ep) for ep in our_ends) / len(our_ends)

        # Static offensive value per candidate ROAD cell (asymmetric: avoid our patrols' tomorrow starts)
        road_val: dict[int, float] = {}
        for c in range(N):
            if flat[c] != 1:
                continue
            if tr_map.get(c, 0) >= 2:
                continue
            min_our = min(grid.hex_distance(c, ep) for ep in our_ends)
            if min_our <= 3:
                continue

            val = 0.0
            road_deg = 0
            pass_deg = len(nbrs[c])
            for _, nb in nbrs[c]:
                if flat[nb] == 1:
                    road_deg += 1
                sp = spot_by_pos.get(nb)
                if sp is not None:
                    val += 5.0 if brand_freq.get(sp.brand, 2) == 1 else 2.5
            if pass_deg <= 3 and road_deg >= 1:
                val += 6.0
            elif road_deg >= 3:
                val += 2.0
            if tr_map.get(c, 0) == 1:
                val += 3.5
            if opp_patrols and day >= 1:
                for op in opp_patrols:
                    d_op = grid.hex_distance(c, op)
                    if d_op <= 6:
                        val += 6.5 / (1.0 + d_op)
            if min_our >= 5:
                val += 2.0
            if val > 0.0:
                road_val[c] = val

        if not road_val:
            return None

        def dijkstra_ref(src: int, max_d: int):
            dist = [10**9] * N
            parent = [-1] * N
            pdir = [-1] * N
            dist[src] = 0
            pq = [(0, src)]
            while pq:
                d, u = heapq.heappop(pq)
                if d > dist[u] or d >= max_d:
                    continue
                nd = d + step_dur(u)
                if nd > max_d:
                    continue
                for dr, v in nbrs[u]:
                    if nd < dist[v]:
                        dist[v] = nd
                        parent[v] = u
                        pdir[v] = dr
                        heapq.heappush(pq, (nd, v))
            return dist, parent, pdir

        def dijkstra_rev(dst: int, max_d: int):
            """Shortest step cost from every cell u -> dst (using departure-cell cost step_dur(u))."""
            dist = [10**9] * N
            nxt_u = [-1] * N
            nxt_dir = [-1] * N
            dist[dst] = 0
            pq = [(0, dst)]
            while pq:
                d, v = heapq.heappop(pq)
                if d > dist[v] or d >= max_d:
                    continue
                for dr_v, u in nbrs[v]:
                    nd = d + step_dur(u)
                    if nd < dist[u] and nd <= max_d:
                        # find exact direction from u to v
                        dir_uv = -1
                        for dr_u, vv in nbrs[u]:
                            if vv == v:
                                dir_uv = dr_u
                                break
                        if dir_uv >= 0:
                            dist[u] = nd
                            nxt_u[u] = v
                            nxt_dir[u] = dir_uv
                            heapq.heappush(pq, (nd, u))
            return dist, nxt_u, nxt_dir

        def path_fwd(src: int, dst: int, parent: list[int], pdir: list[int]) -> list[int]:
            out: list[int] = []
            cur = dst
            while cur != src:
                out.append(pdir[cur])
                cur = parent[cur]
            out.reverse()
            return out

        def path_rev(src: int, dst: int, nxt_u: list[int], nxt_dir: list[int]) -> list[int]:
            out: list[int] = []
            cur = src
            while cur != dst:
                out.append(nxt_dir[cur])
                cur = nxt_u[cur]
            return out

        # Rebuild refueler actions, replacing patrol-free sub-intervals inside wait blocks with sorties
        new_ref: list[int] = []
        jammed_cells: set[int] = set()
        did_sabotage = False
        cur_pos = day_state.agents[ref_idx].pos
        cur_t = 0
        total_targets = 0
        max_total_targets = 4

        for tok_i, act in enumerate(merged_ref):
            if act >= 0:
                new_ref.append(act)
                cur_t += step_dur(cur_pos)
                nxt = grid.get_neighbor_pos(cur_pos, act)
                if nxt is None:
                    return None
                cur_pos = nxt
                continue

            w_steps = -act
            t_a = cur_t
            t_b = cur_t + w_steps
            is_final_tok = (tok_i == len(merged_ref) - 1)

            if total_targets >= max_total_targets or w_steps < min_gap:
                new_ref.append(act)
                cur_t = t_b
                continue

            # Find every step inside (t_a .. t_b) where ANY patrol shares cell cur_pos
            meet_steps = [
                t for t in range(t_a + 1, t_b + 1)
                if any(pos_t[p][t] == cur_pos for p in patrol_ids)
            ]
            # Split [t_a, t_b] into sub-segments bounded by mandatory meet steps
            # Refueler must be AT cur_pos on every t in meet_steps.
            cuts = [t_a] + meet_steps + ([t_b] if (not meet_steps or meet_steps[-1] < t_b) else [])
            # Deduplicate ordered cuts
            uniq_cuts: list[int] = []
            for x in cuts:
                if not uniq_cuts or x > uniq_cuts[-1]:
                    uniq_cuts.append(x)

            seg_pos = cur_pos
            for s_idx in range(len(uniq_cuts) - 1):
                sa = uniq_cuts[s_idx]
                sb = uniq_cuts[s_idx + 1]
                # Leave 1-step arrival buffer before a mandatory meet step at sb if sb is in meet_steps
                must_return = not (is_final_tok and sb == S and (sb not in meet_steps))
                gap = sb - sa
                if total_targets >= max_total_targets or gap < min_gap or (must_return and gap < need_busy + 6):
                    new_ref.append(-gap)
                    continue

                if must_return:
                    # Round-trip sortie from seg_pos -> c1 (camp) [-> c2 (camp)] -> seg_pos within `gap` steps
                    dist_back, nxt_u, nxt_dir = dijkstra_rev(seg_pos, gap - 2)
                    rem = gap
                    at = seg_pos
                    sub_acts: list[int] = []
                    sub_hit = False
                    while total_targets < max_total_targets and rem >= need_busy + 4:
                        dist_f, par_f, pdir_f = dijkstra_ref(at, rem - 2)
                        best_c = -1
                        best_sc = -1e18
                        best_camp = 0
                        for c, base_v in road_val.items():
                            if c in jammed_cells:
                                continue
                            df = dist_f[c]
                            db = dist_back[c]
                            if df >= 10**9 or db >= 10**9:
                                continue
                            left_after = rem - df - db
                            if left_after < 2:
                                continue
                            if tr_map.get(c, 0) == 1:
                                want = max(2, need_jam - need_busy + n_teams)
                            else:
                                want = need_jam if left_after >= need_jam else need_busy
                            if left_after < want:
                                continue
                            sc = base_v - 0.35 * (df + db) + (2.5 if want >= need_jam or tr_map.get(c, 0) == 1 else 0.0)
                            if sc > best_sc:
                                best_sc = sc
                                best_c = c
                                best_camp = want
                        if best_c < 0:
                            break
                        if best_c != at:
                            sub_acts.extend(path_fwd(at, best_c, par_f, pdir_f))
                            rem -= dist_f[best_c]
                            at = best_c
                        sub_acts.append(-best_camp)
                        rem -= best_camp
                        jammed_cells.add(at)
                        total_targets += 1
                        sub_hit = True
                    if sub_hit:
                        if at != seg_pos:
                            sub_acts.extend(path_rev(at, seg_pos, nxt_u, nxt_dir))
                            rem -= dist_back[at]
                        if rem > 0:
                            sub_acts.append(-rem)
                        new_ref.extend(sub_acts)
                        did_sabotage = True
                    else:
                        new_ref.append(-gap)
                else:
                    # Tail sortie (no patrol meets after sa, stay within reasonable distance of our patrols)
                    base_avg_d = our_avg_d(seg_pos)
                    max_avg_d = base_avg_d + 5.5
                    rem = gap
                    at = seg_pos
                    sub_acts = []
                    sub_hit = False
                    while total_targets < max_total_targets and rem >= need_busy + 2:
                        dist_f, par_f, pdir_f = dijkstra_ref(at, rem - 2)
                        best_c = -1
                        best_sc = -1e18
                        best_camp = 0
                        for c, base_v in road_val.items():
                            if c in jammed_cells or our_avg_d(c) > max_avg_d:
                                continue
                            df = dist_f[c]
                            if df >= 10**9 or df >= rem - 1:
                                continue
                            left_after = rem - df
                            if tr_map.get(c, 0) == 1:
                                want = max(2, need_jam - need_busy + n_teams)
                            else:
                                want = need_jam if left_after >= need_jam + 2 else need_busy
                            if left_after < want:
                                continue
                            sc = base_v - 0.35 * df - 0.3 * max(0.0, our_avg_d(c) - base_avg_d)
                            if sc > best_sc:
                                best_sc = sc
                                best_c = c
                                best_camp = want
                        if best_c < 0:
                            break
                        if best_c != at:
                            sub_acts.extend(path_fwd(at, best_c, par_f, pdir_f))
                            rem -= dist_f[best_c]
                            at = best_c
                        camp_s = min(rem, best_camp)
                        sub_acts.append(-camp_s)
                        rem -= camp_s
                        jammed_cells.add(at)
                        total_targets += 1
                        sub_hit = True
                    if sub_hit:
                        if rem > 0:
                            du = step_dur(at)
                            if rem >= du:
                                plain_nbs = [(our_avg_d(v), dr, v) for dr, v in nbrs[at] if flat[v] == 0]
                                if plain_nbs:
                                    plain_nbs.sort()
                                    _, dr, nv = plain_nbs[0]
                                    sub_acts.append(dr)
                                    rem -= du
                                    at = nv
                            if rem > 0:
                                sub_acts.append(-rem)
                        new_ref.extend(sub_acts)
                        seg_pos = at
                        did_sabotage = True
                    else:
                        new_ref.append(-gap)
            cur_pos = seg_pos
            cur_t = t_b

        if not did_sabotage:
            return None

        compact_ref: list[int] = []
        for act in new_ref:
            if act < 0 and compact_ref and compact_ref[-1] < 0:
                compact_ref[-1] += act
            else:
                compact_ref.append(act)

        cand_plan = [list(a) for a in parsed]
        cand_plan[ref_idx] = compact_ref

        sim_sab = HexudonSimulator.from_day_state(board, day_state)
        sim_sab.road_stays = {p: list(v) for p, v in self.road_stays.items()}
        res_sab = sim_sab.simulate_day(cand_plan)
        if not res_sab.valid:
            return None
        if (
            res_sab.brands_collected_today != base_res.brands_collected_today
            or res_sab.servings_collected_today != base_res.servings_collected_today
        ):
            return None
        for p in patrol_ids:
            if (
                sim_sab.agents[p].pos != base_sim.agents[p].pos
                or sim_sab.agents[p].fuel < base_sim.agents[p].fuel
            ):
                return None
        return cand_plan, sim_sab, res_sab
