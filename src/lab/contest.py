"""Local contest controller. Browsers observe one shared runner per game."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from requests import HTTPError, RequestException

import subprocess

from scripts.run_lab import CHAMPION, CHAMPION_LABEL, FROZEN_ENGINES, SAFE, SOLVER_CHOICES
from src.core.models import BoardConfig, TeamConfig
from src.infra.client import ProconClient
from src.lab.contest_history import ContestHistory
from src.lab.fake_server import FakeServer
from src.lab.live import LiveMatch, accepted
from src.solvers import make_solver
from src.solvers.cpp_planner import build_and_load_lib


def failure(exc):
    if isinstance(exc, HTTPError) and exc.response is not None:
        return f"BTC trả HTTP {exc.response.status_code}."
    if isinstance(exc, RequestException):
        return "Mất kết nối tới máy chủ BTC."
    return f"Lỗi {type(exc).__name__}."


class FlakyDemoProxy:
    """Injects controlled transient faults during rehearsal to test recovery and UI alerts."""

    def __init__(self, server: FakeServer):
        self.server = server
        self.calls: dict[str, int] = {}

    def __getattr__(self, name):
        return getattr(self.server, name)

    def _bump(self, key: str) -> int:
        self.calls[key] = self.calls.get(key, 0) + 1
        return self.calls[key]

    def game_select_types(self, game_id, types):
        if self._bump("select") == 1:
            return 429, {"detail": "simulated rate limit"}
        return self.server.game_select_types(game_id, types)

    def game_day(self, game_id):
        if self._bump("day") == 1:
            raise ConnectionError("simulated transient network drop")
        return self.server.game_day(game_id)

    def game_submit(self, game_id, day, actions):
        if day == 0 and self._bump("submit_0") == 1:
            return 503, {"detail": "simulated server busy"}
        return self.server.game_submit(game_id, day, actions)


class TrackedMatch(LiveMatch):
    def __init__(self, *args, publish, worker_count, max_threads=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.publish = publish
        self.worker_count = worker_count
        self.cpu_count = getattr(self.solver, "threads", None)
        self.max_threads = max_threads

    def _adjust_threads(self):
        if self.cpu_count:
            cap = min(self.cpu_count, self.max_threads) if self.max_threads else self.cpu_count
            self.solver.threads = max(1, cap // self.worker_count())

    def _wait_for_config(self):
        board, team = super()._wait_for_config()
        self.publish(
            total_days=len(board.day_steps),
            map_size=f"{board.width}×{board.height}",
            agent_count=len(team.agents),
        )
        return board, team

    def _solve(self, solver, *args):
        if solver is self.solver:
            self._adjust_threads()
        return super()._solve(solver, *args)

    def _select_types(self, board, team):
        state = self._state()
        ours = state.get("teams", {}).get(self.team_key, {}) if isinstance(state, dict) else {}
        if state.get("status") == "selecting_agents" and ours.get("types_selected"):
            existing_types = [a["kind"] for a in ours.get("agents", []) if isinstance(a, dict) and "kind" in a] or None
            self._log("selection_kept", types=existing_types)
            self.publish(types_selected=True, types=existing_types, stage="waiting")
            return
        self._adjust_threads()
        self.publish(stage="selecting")
        super()._select_types(board, team)

    def _state(self):
        state = super()._state()
        if state:
            self.publish(**observation(state, self.team_key))
        else:
            self.publish(error="Chưa đọc được trạng thái BTC.")
        return state

    def _log(self, kind, **data):
        super()._log(kind, **data)
        if kind == "select_types":
            if accepted(data.get("status"), data.get("body")):
                self.publish(
                    types_selected=True,
                    types=data.get("types"),
                    stage="waiting",
                    error=None,
                )
            else:
                self.publish(
                    error=f"Chưa xác nhận chọn xe (HTTP {data.get('status')})."
                )
        elif kind == "selection_missed":
            self.publish(missed_selection=True, stage="waiting")
        elif kind == "day_open":
            self.publish(
                stage="solving_safe",
                day=data["day"],
                deadline=self.clock() + data["deadline_in"],
                ack=None,
                ack_at=None,
                last_note=None,
            )
        elif kind == "submit":
            if data["ok"]:
                self.publish(
                    ack=data["label"],
                    ack_at=self.clock(),
                    stage="submitted_main" if data["label"] == "main" else "solving_main",
                    error=None,
                )
            else:
                self.publish(
                    error=f"Chưa xác nhận bài {data['label']} (HTTP {data.get('status')})."
                )
        elif kind == "main_late":
            self.publish(last_note="Bài chính xong sau hạn — giữ bài dự phòng.")
        elif kind == "main_failed":
            self.publish(last_note="Bài chính không hợp lệ — giữ bài dự phòng.")
        elif kind == "safe_invalid":
            self.publish(last_note="Dự phòng đổi sang đứng chờ.")
        elif kind == "day_done":
            update = dict(stage="waiting", last_score=data.get("score"))
            if data.get("final"):
                update["ack"] = data["final"]
            self.publish(**update)
        elif kind in ("transient_http", "network_error"):
            self.publish(error="Kết nối gián đoạn, runner đang thử lại.")
        elif kind == "finished":
            self.publish(
                stage="finished",
                status="finished",
                result=data.get("result"),
                deadline=None,
                error=None,
            )


def observation(state, team_key=None):
    status = state.get("status", "unknown")
    if status == "pending":
        remaining = state.get("selection_opens_in")
    elif status == "selecting_agents":
        remaining = state.get("selection_deadline_in")
    elif status == "in_progress":
        remaining = state.get("day_deadline_in")
    else:
        remaining = None
    now = time.time()
    out = dict(
        status=status,
        day=state.get("day"),
        updated=now,
        error=None,
        deadline=now + remaining if isinstance(remaining, (float, int)) else None,
    )
    teams = state.get("teams")
    if isinstance(teams, dict) and teams:
        rows = []
        selected_teams = 0
        for tid, info in teams.items():
            if not isinstance(info, dict):
                continue
            distinct = info.get("distinct_types")
            distinct_count = len(distinct) if isinstance(distinct, list) else int(distinct or 0)
            servings = int(info.get("total_servings") or 0)
            days_sub = int(info.get("days_submitted") or 0)
            ts = bool(info.get("types_selected"))
            if ts:
                selected_teams += 1
            rows.append(
                dict(
                    team_id=str(tid),
                    distinct_types=distinct_count,
                    total_servings=servings,
                    days_submitted=days_sub,
                    types_selected=ts,
                    missed_selection=bool(info.get("missed_selection")),
                )
            )
        rows.sort(key=lambda r: (-r["distinct_types"], -r["total_servings"], -r["days_submitted"], r["team_id"]))
        out["team_count"] = len(rows)
        out["selected_teams"] = selected_teams
        top = rows[:20]
        if team_key is not None and not any(r["team_id"] == str(team_key) for r in top):
            mine_row = next((r for r in rows if r["team_id"] == str(team_key)), None)
            if mine_row:
                top.append(mine_row)
        out["standings"] = top
        if team_key is not None:
            ours = teams.get(str(team_key))
            if isinstance(ours, dict):
                distinct = ours.get("distinct_types")
                out["types_selected"] = bool(ours.get("types_selected"))
                out["missed_selection"] = bool(ours.get("missed_selection"))
                out["days_submitted"] = ours.get("days_submitted")
                out["live_distinct"] = len(distinct) if isinstance(distinct, list) else int(distinct or 0)
                out["live_servings"] = ours.get("total_servings")
                if ours.get("types_selected") and isinstance(ours.get("agents"), list):
                    kinds = [a["kind"] for a in ours["agents"] if isinstance(a, dict) and "kind" in a]
                    if kinds:
                        out["types"] = kinds
    return out


def solver_spec(key: str) -> tuple[str, str, dict]:
    """(label, solver, constructor params) of a dashboard choice; {"engine": "v50"} becomes the frozen v5.0
    library's lib_path (built once next to the champion library)."""
    if key not in SOLVER_CHOICES:
        raise ValueError(f"Solver không hợp lệ: {key}")
    label, name, params = SOLVER_CHOICES[key]
    params = dict(params)
    engine = params.pop("engine", None)
    if engine == "v50":
        from scripts.final_arena import ensure_local_rival_lib
        params["lib_path"] = ensure_local_rival_lib()
    elif engine is not None:
        params["lib_path"] = frozen_engine_lib(engine, FROZEN_ENGINES[engine])
    return label, name, params


def frozen_engine_lib(name: str, commit: str) -> str:
    """Build src/solvers/cpp_core/libhex_engine_<name> from hex_engine.cpp at `commit` once (gitignored)."""
    ext = ".dylib" if sys.platform == "darwin" else ".so"
    cpp_dir = Path(__file__).resolve().parents[2] / "src" / "solvers" / "cpp_core"
    lib = cpp_dir / f"libhex_engine_{name}{ext}"
    if not lib.exists():
        root = cpp_dir.parents[2]
        src = Path(tempfile.gettempdir()) / f"hex_engine_{name}_{commit[:8]}.cpp"
        src.write_bytes(subprocess.check_output(
            ["git", "-C", str(root), "show", f"{commit}:src/solvers/cpp_core/hex_engine.cpp"]))
        tmp = cpp_dir / f".libhex_engine.{name}.{os.getpid()}{ext}"
        subprocess.run([os.environ.get("CXX", "clang++"), "-O3", "-march=native", "-std=c++17", "-pthread",
                        "-shared", "-fPIC", str(src), "-o", str(tmp)], check=True)
        os.replace(tmp, lib)
    return str(lib)


def make_main(key: str):
    _, name, params = solver_spec(key)
    return make_solver(name, **params)


def champion_info(root: Path, key: str = "champion") -> dict:
    """What the runner will play with: solver, parameters, commit, and whether the code it builds from is
    uncommitted (match_day.md requires a clean tree so the C++ library is built from committed code)."""
    label, name, params = SOLVER_CHOICES[key]
    info = dict(label=label, solver=name, params=params, safe=SAFE[0], commit=None, dirty=None, key=key,
                is_champion=key == "champion")
    try:
        info["commit"] = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                                        capture_output=True, text=True, timeout=5).stdout.strip() or None
        status = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--", "src", "scripts"],
                                capture_output=True, text=True, timeout=5)
        info["dirty"] = bool(status.stdout.strip()) if status.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        pass
    return info


def row(gid, name):
    return dict(
        id=gid,
        name=name,
        status="unknown",
        stage="observing",
        day=None,
        total_days=None,
        deadline=None,
        updated=None,
        run=None,
        error=None,
        last_note=None,
        armed=False,
        ack=None,
        ack_at=None,
        types_selected=False,
        missed_selection=False,
        types=None,
        days_submitted=None,
        live_distinct=None,
        live_servings=None,
        last_score=None,
        map_size=None,
        agent_count=None,
        team_count=None,
        selected_teams=None,
        standings=None,
        is_demo=False,
        solver=None,
    )


def _scan_demo_catalog(root: Path):
    """Discover local mock and practice maps for offline rehearsal."""
    catalog = {}
    short_aliases = {}
    for folder_name, set_label in (("mock", "Mock"), ("questions", "Practice")):
        folder = root / "data" / folder_name
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            stem = path.stem.split("_")[0]
            key = f"{folder_name}:{stem}"
            meta = {"key": key, "name": stem, "set": set_label, "path": path}
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                data = raw.get("data") or {}
                m = data.get("map") or {}
                meta.update(
                    label=f"{stem} ({set_label})",
                    width=m.get("width"),
                    height=m.get("height"),
                    days=len(data.get("daySteps") or []),
                    spots=len(data.get("spots") or []),
                    agents=len((data.get("teams") or [{}])[0].get("agents") or []),
                    day_seconds=(data.get("daySeconds") or [30])[0],
                )
            except (OSError, ValueError, IndexError, TypeError):
                meta["label"] = f"{stem} ({set_label})"
            catalog[key] = meta
            if stem not in short_aliases:
                short_aliases[stem] = key
    return catalog, short_aliases


class Contest:
    def __init__(self, root):
        self.root = Path(root)
        self.history = ContestHistory(self.root / "runs")
        env = ProconClient()
        self.base_url = env.base_url
        self.client = None
        self.matches = []
        self.match_id = None
        self.games = {}
        self.demo_games = {}
        self.demo_catalog, self._demo_aliases = _scan_demo_catalog(self.root)
        self.demo_files = {
            meta["name"]: meta["path"]
            for meta in self.demo_catalog.values()
            if meta["set"] == "Mock"
        }
        self.cpu_count = os.cpu_count() or 4
        self.margin = 3.0
        self.max_threads = self.cpu_count
        self.observe_stagger = 0.4
        self.engine = "unchecked"
        self.engine_info = None
        self.error = None
        self.auto = False
        self.lock = threading.RLock()
        self.control = threading.Lock()
        self.generation = threading.Event()
        self.running = set()
        self._champion = None
        self.solver_key = "champion"

    def _env_preview(self):
        env = ProconClient()
        return dict(
            base_url=env.base_url,
            account=env.account or "",
            has_password=bool(env.password),
            has_token=bool(env.token),
            team_id=env.team_id,
            no_proxy=env.no_proxy,
            verify_ssl=env.verify_ssl,
        )

    def _serialize_game(self, g):
        item = dict(g)
        item["playing"] = g["id"] in self.running
        # Standings can be large; only send summary counts in overview and full standings in detail.
        item.pop("standings", None)
        return item

    def state(self):
        with self.lock:
            active_count = len(self.running)
            cap = min(self.cpu_count, self.max_threads)
            threads_per_game = max(1, cap // max(1, active_count))
            games_out = [self._serialize_game(g) for g in self.games.values()]
            for dg in self.demo_games.values():
                games_out.append(self._serialize_game(dg))
            data = dict(
                base_url=self.base_url,
                account=getattr(self.client, "account", None) if self.client else None,
                team_id=getattr(self.client, "team_id", None) if self.client else None,
                no_proxy=getattr(self.client, "no_proxy", None) if self.client else None,
                verify_ssl=getattr(self.client, "verify_ssl", None) if self.client else None,
                connected=self.client is not None,
                env=self._env_preview(),
                engine=self.engine,
                engine_info=self.engine_info,
                cpu_count=self.cpu_count,
                margin=self.margin,
                max_threads=self.max_threads,
                active_games=active_count,
                threads_per_game=threads_per_game,
                matches=self.matches,
                match_id=self.match_id,
                auto=self.auto,
                error=self.error,
                demos=list(self.demo_files),
                demo_catalog=[
                    {k: v for k, v in m.items() if k != "path"}
                    for m in self.demo_catalog.values()
                ],
                games=games_out,
            )
        data["history"] = self.history.list_summaries()
        now = time.time()
        if self._champion is None or now - self._champion[0] > 15.0 or self._champion[1].get("key") != self.solver_key:
            self._champion = (now, champion_info(self.root, self.solver_key))
        data["solver_key"] = self.solver_key
        data["solver_choices"] = [{"key": k, "label": v[0]} for k, v in SOLVER_CHOICES.items()]
        data["champion"] = self._champion[1]
        return data

    def check(self):
        t0 = time.perf_counter()
        try:
            lib = build_and_load_lib()
            # Smoke-verify C symbols are callable and solver can instantiate cleanly.
            _ = (lib.solve_day_c, lib.select_types_c)
            make_main(self.solver_key)
        except Exception:
            self.engine = "error"
            self.engine_info = None
            raise
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        self.engine = "ready"
        self.engine_info = dict(
            load_ms=elapsed_ms,
            cpu_count=self.cpu_count,
            max_threads=self.max_threads,
            solver=SOLVER_CHOICES[self.solver_key][0],
        )
        return self.engine_info

    def configure(self, payload):
        with self.control, self.lock:
            self._idle()
            if "margin" in payload and payload["margin"] is not None:
                margin = float(payload["margin"])
                if not 0.5 <= margin <= 15.0:
                    raise ValueError("Margin an toàn phải từ 0.5 đến 15 giây.")
                self.margin = round(margin, 2)
            if "max_threads" in payload and payload["max_threads"] is not None:
                mt = int(payload["max_threads"])
                limit = max(32, self.cpu_count * 2)
                if not 1 <= mt <= limit:
                    raise ValueError(f"Số luồng C++ phải từ 1 đến {limit}.")
                self.max_threads = mt
            if "solver" in payload and payload["solver"] is not None:
                key = str(payload["solver"])
                solver_spec(key)  # validates, and builds the v5.0 library if it is missing
                if key != self.solver_key:
                    self.solver_key = key
                    self.engine = "unchecked"
                    self.engine_info = None
                    self._champion = None
            if self.engine_info:
                self.engine_info["max_threads"] = self.max_threads

    def _idle(self):
        live_running = [gid for gid in self.running if gid in self.games]
        if live_running or self.auto or any(g["armed"] for g in self.games.values()):
            raise ValueError(
                "Đang điều hành trận. Dừng nhận câu mới và chờ các câu đang chơi kết thúc."
            )

    def connect(self, payload):
        with self.control:
            with self.lock:
                self._idle()
            env = ProconClient()
            url = str(payload.get("base_url") or env.base_url).rstrip("/")
            parts = urlsplit(url)
            if (
                parts.scheme not in ("http", "https")
                or not parts.hostname
                or parts.username
                or parts.password
                or parts.query
                or parts.fragment
            ):
                raise ValueError("Địa chỉ máy chủ HTTP/HTTPS không hợp lệ.")
            no_proxy = payload.get("no_proxy")
            verify_ssl = payload.get("verify_ssl")
            if no_proxy is not None:
                no_proxy = bool(no_proxy)
            if verify_ssl is not None:
                verify_ssl = bool(verify_ssl)
            user, pwd = payload.get("account"), payload.get("password")
            if url != env.base_url or user or pwd:
                if not (user and pwd):
                    raise ValueError(
                        "Nhập cả tài khoản và mật khẩu khi đổi server hoặc tài khoản."
                    )
                client = ProconClient(
                    base_url=url,
                    account=user,
                    password=pwd,
                    no_proxy=no_proxy,
                    verify_ssl=verify_ssl,
                )
                client.signin()
            else:
                client = ProconClient(
                    base_url=url,
                    no_proxy=no_proxy,
                    verify_ssl=verify_ssl,
                )
                client.ensure_authenticated()
            if client.team_id is None:
                # Without our team id the runner cannot read our collected brands from the BTC state
                # (state.teams[team_id]) and would plan as if no brand had been collected.
                raise ValueError(
                    "Đăng nhập được nhưng BTC không trả mã đội (id). Đặt PROCON_TEAM_ID trong .env rồi kết nối lại."
                )
            matches = [
                {k: m.get(k) for k in ("id", "name", "is_practice", "is_active")}
                for m in client.get_matches()
            ]
            with self.lock:
                self._idle()
                self.generation.set()
                self.generation = threading.Event()
                self.client, self.matches, self.base_url = client, matches, url
                self.match_id, self.games, self.error = None, {}, None

    def disconnect(self):
        with self.control, self.lock:
            self._idle()
            self.generation.set()
            self.generation = threading.Event()
            self.client = None
            self.matches = []
            self.match_id = None
            self.games = {}
            self.error = None

    def refresh_matches(self):
        with self.lock:
            if not self.client:
                raise ValueError("Chưa kết nối với máy chủ BTC.")
            client = self._client_copy()
        matches = [
            {k: m.get(k) for k in ("id", "name", "is_practice", "is_active")}
            for m in client.get_matches()
        ]
        with self.lock:
            self.matches = matches
            self.error = None

    def refresh_questions(self):
        with self.lock:
            if not self.client or self.match_id is None:
                raise ValueError("Chọn một trận để làm mới danh sách câu.")
            client = self._client_copy()
            match_id = self.match_id
            generation = self.generation
        self._sync_questions_once(client, match_id, generation)

    def _client_copy(self):
        c = self.client
        return ProconClient(
            base_url=c.base_url,
            account=c.account,
            password=c.password,
            token=c.token,
            team_id=c.team_id,
            no_proxy=getattr(c, "no_proxy", None),
            verify_ssl=getattr(c, "verify_ssl", None),
        )

    def select(self, match_id):
        with self.control, self.lock:
            if not self.client or not any(
                str(m["id"]) == str(match_id) for m in self.matches
            ):
                raise ValueError("Chọn một match của tài khoản đã kết nối.")
            if str(match_id) == str(self.match_id):
                return
            self._idle()
            self.generation.set()
            self.generation = threading.Event()
            self.match_id, self.games, self.error = match_id, {}, None
            threading.Thread(
                target=self._discover,
                args=(self._client_copy(), match_id, self.generation),
                daemon=True,
            ).start()

    def _sync_questions_once(self, client, match_id, generation):
        qs = sorted(
            client.get_questions(match_id), key=lambda q: q.get("order") or 0
        )
        with self.lock:
            if generation.is_set():
                return
            self.error = None
            added = 0
            for q in qs:
                gid = str(q["id"])
                if gid in self.games:
                    continue
                game = self.games[gid] = row(gid, q.get("name", gid))
                delay = added * self.observe_stagger
                added += 1
                threading.Thread(
                    target=self._observe,
                    args=(self._client_copy(), game, generation, delay),
                    daemon=True,
                ).start()

    def _discover(self, client, match_id, generation):
        while not generation.is_set():
            try:
                self._sync_questions_once(client, match_id, generation)
            except Exception as exc:
                with self.lock:
                    if not generation.is_set():
                        self.error = failure(exc)
            generation.wait(15)

    def arm(self, match_id, gid=None):
        with self.lock:
            if self.match_id is None or str(self.match_id) != str(match_id):
                raise ValueError("Match đã thay đổi. Chọn lại match.")
            m = next(m for m in self.matches if str(m["id"]) == str(match_id))
            if m.get("is_practice") not in (False, 0):
                raise ValueError("Tự động thi chỉ áp dụng cho match thi theo đồng hồ.")
            if gid is None:
                self.auto = True
            elif gid in self.games and self.games[gid]["status"] != "finished":
                if gid in self.running:
                    return
                self.games[gid]["armed"] = True
            else:
                raise ValueError("Câu chưa sẵn sàng hoặc đã kết thúc.")

    def disarm(self, match_id, gid):
        with self.lock:
            if self.match_id is None or str(self.match_id) != str(match_id):
                raise ValueError("Match đã thay đổi.")
            if gid not in self.games:
                raise ValueError("Không tìm thấy câu.")
            self.games[gid]["armed"] = False

    def stop(self):
        with self.lock:
            self.auto = False
            for g in self.games.values():
                g["armed"] = False

    def _hydrate_from_disk(self, g, folder: Path):
        """Restore config metadata and confirmed submissions from an existing run folder."""
        cfg_path = folder / "config.json"
        updates = {}
        if cfg_path.is_file():
            try:
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                if isinstance(cfg.get("daySteps"), list):
                    updates["total_days"] = len(cfg["daySteps"])
                m = cfg.get("map")
                if isinstance(m, dict) and m.get("width") and m.get("height"):
                    updates["map_size"] = f"{m['width']}×{m['height']}"
                if isinstance(cfg.get("agents"), list):
                    updates["agent_count"] = len(cfg["agents"])
            except (OSError, ValueError):
                pass
        log = folder / "events.jsonl"
        if log.is_file():
            try:
                for line in log.read_text(encoding="utf-8").splitlines():
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    kind = e.get("kind")
                    if kind == "select_types" and accepted(e.get("status"), e.get("body")):
                        updates["types_selected"] = True
                        if e.get("types"):
                            updates["types"] = e["types"]
                    elif kind == "submit" and e.get("ok") and e.get("day") == g.get("day"):
                        updates["ack"] = e.get("label")
                        updates["ack_at"] = e.get("t")
                    elif kind == "day_done" and e.get("day") == g.get("day"):
                        if e.get("final"):
                            updates["ack"] = e["final"]
                        if e.get("score"):
                            updates["last_score"] = e["score"]
            except OSError:
                pass
        if updates:
            with self.lock:
                g.update(updates)

    def _observe(self, c, g, generation, initial_delay=0.0):
        gid = g["id"]
        observed_day = None
        finished_recorded = False
        team_key = str(c.team_id) if getattr(c, "team_id", None) is not None else None
        if initial_delay > 0 and generation.wait(initial_delay):
            return
        while not generation.is_set():
            poll_wait = 4.0
            try:
                code, state = c.game_state(gid)
                if code == 429:
                    poll_wait = 6.0
                    with self.lock:
                        g.update(error="BTC giới hạn tần suất (HTTP 429), đang giãn nhịp hỏi.")
                    generation.wait(poll_wait)
                    continue
                if code != 200 or not isinstance(state, dict):
                    raise ValueError(f"HTTP {code}")
                with self.lock:
                    if generation.is_set():
                        return
                    prev_status = g["status"]
                    prev_day = g["day"]
                    obs = observation(state, team_key)
                    # BTC can restart/reset a finished game under the same game_id (e.g. Mock loops
                    # or a restarted contest round): reset per-round state so the new round is tracked
                    # and auto-joined cleanly from its selection window.
                    if prev_status == "finished" and obs.get("status") != "finished":
                        g.update(
                            run=None,
                            result=None,
                            stage="observing",
                            ack=None,
                            ack_at=None,
                            last_note=None,
                            last_score=None,
                            types_selected=False,
                            missed_selection=False,
                            types=None,
                        )
                        observed_day = None
                        finished_recorded = False
                    elif obs.get("day") != prev_day:
                        g.update(ack=None, ack_at=None, last_note=None)
                    g.update(obs)
                    start = (self.auto or g["armed"]) and g["status"] in (
                        "selecting_agents",
                        "in_progress",
                    )
                    if start:
                        self.running.add(gid)
                if start:
                    try:
                        self._play(c, g, "live")
                    finally:
                        with self.lock:
                            self.running.discard(gid)
                    if g.get("result") is not None:
                        finished_recorded = True
                        poll_wait = 8.0
                if not start and state.get("status") in (
                    "selecting_agents",
                    "in_progress",
                    "finished",
                ):
                    if not g["run"] and (state.get("status") != "finished" or not finished_recorded):
                        folder = self._observe_config(c, g)
                        with self.lock:
                            g["run"] = folder.name
                        self._hydrate_from_disk(g, folder)
                    if (
                        state["status"] == "in_progress"
                        and state.get("day") != observed_day
                    ):
                        code, day = c.game_day(gid)
                        if code == 200 and isinstance(day, dict):
                            observed_day = day["day"]
                            self._record(
                                g,
                                "day_open",
                                day=observed_day,
                                agents=[
                                    [a["kind"], a["pos"], a["fuel"]]
                                    for a in day["agents"]
                                ],
                                traffics={
                                    str(t["pos"]): t["status"]
                                    for t in day.get("traffics", [])
                                },
                                seen=state.get("teams", {})
                                .get(str(c.team_id), {})
                                .get("distinct_types", []),
                                deadline_in=max(
                                    0, (g["deadline"] or time.time()) - time.time()
                                ),
                            )
                st_now = state.get("status")
                if st_now == "finished":
                    poll_wait = 8.0
                    if not finished_recorded:
                        code, result = c.game_result(gid)
                        if code == 200 and isinstance(result, dict):
                            if g["run"]:
                                self._record(g, "finished", result=result)
                            with self.lock:
                                g.update(result=result, stage="finished", armed=False, deadline=None)
                            finished_recorded = True
                elif st_now == "pending":
                    rem = state.get("selection_opens_in")
                    poll_wait = min(10.0, max(2.0, float(rem) - 4.0)) if isinstance(rem, (int, float)) else 6.0
                elif st_now in ("selecting_agents", "in_progress"):
                    poll_wait = 4.0
            except Exception as exc:
                with self.lock:
                    g.update(error=failure(exc))
                poll_wait = 5.0
            generation.wait(poll_wait)

    def _record(self, game, kind, **data):
        path = self.root / "runs" / game["run"] / "events.jsonl"
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"kind": kind, "t": time.time(), **data}) + "\n")

    def _observe_config(self, client, game):
        code, config = client.game_config(game["id"])
        if code != 200 or not isinstance(config, dict) or not config.get("map"):
            raise ValueError("Cấu hình câu chưa sẵn sàng.")
        folder = self._directory(game, "live", client.team_id, config)
        path = folder / "config.json"
        if not path.exists():
            path.write_text(json.dumps(config))
        return folder

    def _directory(self, g, mode, team_id, config):
        runs = self.root / "runs"
        runs.mkdir(exist_ok=True)
        meta = dict(
            game_id=g["id"],
            name=g["name"],
            team_id=team_id,
            mode=mode,
            server=self.base_url if mode == "live" else None,
            startsAt=config.get("startsAt"),
        )
        if mode == "live" and meta["startsAt"] is not None:
            for f in sorted(runs.glob("*/contest.json"), reverse=True):
                try:
                    if json.loads(f.read_text()) == meta:
                        return f.parent
                except (OSError, ValueError):
                    continue
        folder = runs / (
            time.strftime("%Y%m%d_%H%M%S") + "_" + mode + "_" + uuid.uuid4().hex[:10]
        )
        folder.mkdir()
        (folder / "contest.json").write_text(json.dumps(meta))
        return folder

    def _play(self, client, g, mode):
        team_id = 58 if mode == "fake" else client.team_id
        code, config = client.game_config(g["id"])
        if code != 200 or not isinstance(config, dict) or not config.get("map"):
            raise ValueError("Cấu hình câu chưa sẵn sàng.")
        folder = self._directory(g, mode, team_id, config)
        self._hydrate_from_disk(g, folder)

        def publish(**data):
            with self.lock:
                if "day" in data and data["day"] != g["day"]:
                    g.update(ack=None, ack_at=None, last_note=None)
                g.update(data)

        publish(
            run=folder.name,
            stage="running",
            total_days=len(config.get("daySteps") or []),
            map_size=f"{config['map'].get('width')}×{config['map'].get('height')}"
            if isinstance(config.get("map"), dict)
            else None,
            agent_count=len(config.get("agents") or []),
        )
        solver_key = self.solver_key
        main = make_main(solver_key)
        with (folder / "solver.jsonl").open("a") as fh:  # which main solver played (dashboard choice), per start
            fh.write(json.dumps({"t": time.time(), "key": solver_key, "label": SOLVER_CHOICES[solver_key][0],
                                 "solver": SOLVER_CHOICES[solver_key][1], "params": SOLVER_CHOICES[solver_key][2]}) + "\n")
        publish(solver=SOLVER_CHOICES[solver_key][0])

        def worker_count():
            with self.lock:
                return max(1, len(self.running))

        with self.lock:
            margin = self.margin
            max_threads = self.max_threads

        runner = TrackedMatch(
            client,
            g["id"],
            team_id,
            main,
            make_solver(SAFE[0], **SAFE[1]),
            margin=margin,
            poll=0.75 if mode == "live" else 0.25,
            publish=publish,
            worker_count=worker_count,
            max_threads=max_threads,
            log_dir=folder,
            out=lambda _: None,
        )
        # Preserve acknowledged plans if the controller is rejoined mid-day.
        log = folder / "events.jsonl"
        if log.exists():
            for line in log.read_text().splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("kind") == "submit" and e.get("ok"):
                    runner.days[e["day"]] = {"final": e["label"]}
                    if e["day"] == g["day"]:
                        publish(ack=e["label"], ack_at=e["t"], stage="waiting")
        runner.play()
        publish(armed=False)

    def _find_live_game(self, run_id):
        with self.lock:
            for g in list(self.games.values()) + list(self.demo_games.values()):
                if g.get("run") == run_id:
                    return dict(g)
        return None

    def detail(self, run_id):
        info = self.history.detail(run_id)
        directory = self.history.root / info["id"]
        available = False
        if info["mode"] == "live" and any(
            e.get("kind") == "finished" for e in info["events"]
        ):
            cached = directory / "btc-replay.json"
            available = cached.is_file() and not cached.is_symlink()
            meta_path = directory / "contest.json"
            if not available and self.client and meta_path.is_file():
                try:
                    meta = json.loads(meta_path.read_text())
                    available = (
                        meta.get("server") == self.base_url
                        and str(meta.get("team_id")) == str(self.client.team_id)
                        and bool(meta.get("startsAt"))
                    )
                except (OSError, ValueError):
                    pass
        live = self._find_live_game(info["id"])
        return {
            **info,
            "can_download_official": available,
            "live_standings": live.get("standings") if live else None,
            "live_team_count": live.get("team_count") if live else None,
        }

    def official_replay(self, run_id):
        info = self.history.detail(run_id)
        if info["mode"] != "live" or not any(
            e.get("kind") == "finished" for e in info["events"]
        ):
            raise ValueError("Replay BTC dành cho câu thi đã kết thúc.")
        directory = self.history.root / info["id"]
        path = directory / "btc-replay.json"
        if path.is_file() and not path.is_symlink():
            return path
        meta_path = directory / "contest.json"
        if not meta_path.is_file():
            raise ValueError("Log cũ thiếu mã câu và thông tin máy chủ BTC.")
        meta = json.loads(meta_path.read_text())
        with self.lock:
            if (
                not self.client
                or self.base_url != meta.get("server")
                or str(self.client.team_id) != str(meta.get("team_id"))
            ):
                raise ValueError(
                    "Kết nối đúng máy chủ và đội của phiên thi để tải replay."
                )
            client = self._client_copy()
        code, cfg = client.game_config(meta["game_id"])
        if (
            code != 200
            or cfg.get("startsAt") != meta.get("startsAt")
            or not meta.get("startsAt")
        ):
            raise ValueError("BTC hiện không cung cấp đúng lượt thi này.")
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
            temporary = Path(tmp.name)
        try:
            client.download_replay(meta["game_id"], temporary)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
        return path

    def _resolve_demo_key(self, question: str) -> str:
        if question in self.demo_catalog:
            return question
        if question in self._demo_aliases:
            return self._demo_aliases[question]
        raise ValueError("Chọn câu diễn tập có trên máy.")

    def _start_one_demo(
        self,
        key: str,
        day_seconds: float,
        selection_seconds: float,
        flaky: bool,
        delay_start: float = 0.0,
    ):
        meta = self.demo_catalog[key]
        data = json.loads(meta["path"].read_text(encoding="utf-8"))["data"]
        board = BoardConfig.from_dict(data)
        if day_seconds > 0:
            board.day_seconds = [float(day_seconds)] * len(board.day_steps)
        gid = "fake-" + uuid.uuid4().hex[:12]
        team = TeamConfig(game_id=gid, agents=data["teams"][0]["agents"])
        suffix = " · Lỗi mạng" if flaky else ""
        label = f"{meta['name']} ({meta['set']}) · Diễn tập{suffix}"
        g = row(gid, label)
        g["is_demo"] = True
        g["total_days"] = len(board.day_steps)
        g["map_size"] = f"{board.width}×{board.height}"
        g["agent_count"] = len(team.agents)
        with self.lock:
            self.demo_games[gid] = g
            self.running.add(gid)

        def play():
            try:
                if delay_start > 0:
                    with self.lock:
                        g.update(status="pending", stage="observing", deadline=time.time() + delay_start)
                    time.sleep(delay_start)
                server = FakeServer(board, team, selection_seconds=selection_seconds)
                client = FlakyDemoProxy(server) if flaky else server
                self._play(client, g, "fake")
            except Exception as exc:
                with self.lock:
                    g.update(error=failure(exc), stage="error")
            finally:
                with self.lock:
                    self.running.discard(gid)

        threading.Thread(target=play, daemon=True).start()
        return g

    def demo(
        self,
        question=None,
        *,
        questions=None,
        day_seconds=10.0,
        selection_seconds=6.0,
        flaky=False,
        stagger_seconds=0.0,
    ):
        raw_list = list(questions) if questions else ([question] if question else [])
        if not raw_list or len(raw_list) > 4:
            raise ValueError("Chọn từ 1 đến 4 câu diễn tập.")
        keys = [self._resolve_demo_key(str(q)) for q in raw_list]
        day_sec = float(day_seconds)
        if day_sec != 0 and not 4.0 <= day_sec <= 120.0:
            raise ValueError("Thời gian mỗi ngày phải là 0 (theo đề) hoặc từ 4 đến 120 giây.")
        sel_sec = float(selection_seconds)
        if not 1.0 <= sel_sec <= 30.0:
            raise ValueError("Cửa sổ chọn xe phải từ 1 đến 30 giây.")
        stagger = max(0.0, min(10.0, float(stagger_seconds)))
        with self.lock:
            active_demos = [d for d in self.demo_games.values() if d["id"] in self.running]
            if len(active_demos) + len(keys) > 4:
                raise ValueError("Tối đa 4 câu diễn tập chạy đồng thời.")
        self.check()
        started = [
            self._start_one_demo(key, day_sec, sel_sec, bool(flaky), delay_start=idx * stagger)
            for idx, key in enumerate(keys)
        ]
        first = started[0]
        if stagger == 0:
            for _ in range(100):
                if first["run"] or first["error"]:
                    break
                time.sleep(0.01)
        return first["run"] if len(started) == 1 else [g["id"] for g in started]

    def clear_demos(self):
        with self.lock:
            self.demo_games = {
                gid: g for gid, g in self.demo_games.items() if gid in self.running
            }
