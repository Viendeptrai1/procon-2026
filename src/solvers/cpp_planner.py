"""Multi-threaded C++17 RoutePlanner solver (`cpp_planner`) using Apple M2 / native multi-core search.

Compiles `src/solvers/cpp_core/hex_engine.cpp` on demand into a native shared library loaded via ctypes,
runs parallel multi-start MeetRoutes v2 + DepotRoutes + MobileRoutes + Route-Pool Set Packing +
Segmented Proactive Multi-Patrol Refuel Tours + Multi-Day C++ Rollout across all CPU cores, and verifies
every returned day plan with `HexudonSimulator` before submission.
"""

from __future__ import annotations

import ctypes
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
        self.road_stays: dict[int, list[int]] = {}
        self._detected_multi: bool = False
        self.fallback_days = 0
        self.capped_days = 0
        self.start_picks: list[int] = []
        self.day_telemetry: list[dict] = []
        self._lib = build_and_load_lib(lib_path=lib_path)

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
        parts.append(
            f"{self.iterations} {self.beam_width} {self.rollout_iters} {self.rollout_beam} "
            f"{self.rollout_days} {self.threads} {time_budget:.4f} {self.seed} "
            f"{1 if self.pass_through else 0} {1 if self.use_pool_pack else 0} {self.anneal:.4f} "
            f"{1 if is_multi else 0}"
        )
        return ("\n".join(parts) + "\n").encode("ascii")

    def _resolve_multi_team(self, day: int, day_state: DayState, board: BoardConfig) -> bool:
        if self.traffic_mode == "multi":
            return True
        if self.traffic_mode == "self":
            return False
        # Self-calibrating 'auto': observable `others` on ANY day immediately flags a live multi-team match
        # (including after a mid-match restart / late join when road_stays is empty); otherwise compare
        # exact 1-team predicted traffic vs observed `day_state.traffics`.
        if day == 0:
            self._detected_multi = bool(day_state.others)
        elif not self._detected_multi:
            if day_state.others:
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
            win_lim = float(getattr(board, "agent_selection_time_limit", 60.0) or 60.0)
            if win_lim < 2.5:
                return central_types
            eff_kind_time = min(float(self.kind_time), max(1.0, 0.35 * win_lim))
            is_multi_sel = (self.traffic_mode == "multi") or (
                self.traffic_mode == "auto" and not board.is_practice and board.players > 1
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
        time_budget = self.time_limit if self.time_limit is not None else self.budget * day_sec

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
        )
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
