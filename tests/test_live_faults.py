"""Fault-tolerance & concurrency tests for live contest execution (LiveMatch, ProconClient, cpp_planner)."""
from __future__ import annotations

import copy
import threading
from unittest.mock import MagicMock

from src.infra.client import ProconClient
from src.lab.fake_server import FakeServer
from src.lab.instances import load_set
from src.lab.live import LiveMatch
from src.solvers import make_solver


class FakeClock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t

    def sleep(self, secs):
        self.t += max(secs, 0.01)


class FlakyClient:
    """Injects transient HTTP 429/503 responses and network exceptions before forwarding to FakeServer."""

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
            return 429, {"detail": "rate limited"}
        return self.server.game_select_types(game_id, types)

    def game_day(self, game_id):
        n = self._bump("day")
        if n == 1:
            raise ConnectionError("transient reset")
        if n == 2:
            return 503, {"detail": "server busy"}
        return self.server.game_day(game_id)

    def game_submit(self, game_id, day, actions):
        key = f"submit_{day}"
        n = self._bump(key)
        if day == 0 and n == 1:
            return 429, {"detail": "rate limited"}
        if day == 1 and n == 1:
            raise TimeoutError("submit timeout")
        if day == 2 and n == 1:
            return 502, {"detail": "bad gateway"}
        return self.server.game_submit(game_id, day, actions)


def test_live_match_recovers_from_429_5xx_and_network_errors():
    _, board, team = next(x for x in load_set("mock")[0] if x[0] == "Q18")
    b = copy.deepcopy(board)
    b.day_seconds = [4.0] * len(b.day_steps)
    clock = FakeClock()
    server = FakeServer(b, team, selection_seconds=2.0, clock=clock)
    flaky = FlakyClient(server)
    solver = make_solver("cpp_planner", threads=2, iterations=120, beam_width=40,
                         rollout_iters=30, rollout_beam=15, rollout_days=1, seed=0)
    safe = make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")
    lm = LiveMatch(flaky, "g", 58, solver, safe, margin=0.3, poll=0.1,
                   clock=clock, sleep=clock.sleep, out=lambda _: None)
    summary = lm.play()
    detail = summary["result"]["detail"]["58"]
    assert server.types is not None
    assert detail["distinct_types"] == 16
    assert detail["cumulative_daily_types"] == 112
    assert all(d["final"] == "main" for d in summary["days"].values())


def test_concurrent_live_matches_cpp_planner_thread_safe():
    """Simulate 3 overlapping games in autopilot threads running cpp_planner concurrently."""
    _, board, team = next(x for x in load_set("mock")[0] if x[0] == "Q18")
    results: list[tuple[int, int, int]] = []
    errors: list[Exception] = []
    lock = threading.Lock()

    def worker(seed: int):
        try:
            b = copy.deepcopy(board)
            b.day_seconds = [3.0] * len(b.day_steps)
            clock = FakeClock()
            server = FakeServer(b, team, selection_seconds=1.0, clock=clock)
            solver = make_solver("cpp_planner", threads=2, iterations=120, beam_width=40,
                                 rollout_iters=30, rollout_beam=15, rollout_days=1, seed=seed)
            safe = make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")
            lm = LiveMatch(server, f"g{seed}", 58, solver, safe, margin=0.2, poll=0.1,
                           clock=clock, sleep=clock.sleep, out=lambda _: None)
            summary = lm.play()
            d = summary["result"]["detail"]["58"]
            with lock:
                results.append((d["distinct_types"], d["cumulative_daily_types"], d["total_servings"]))
        except Exception as exc:
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Concurrent LiveMatch errors: {errors}"
    assert len(results) == 3
    for c1, c2, c3 in results:
        assert c1 == 16 and c2 == 112 and c3 > 0


def test_procon_client_auto_resignin_on_401():
    client = ProconClient(base_url="https://example.invalid", account="u", password="p", token="old", team_id=58)
    resp_401 = MagicMock(status_code=401)
    resp_401.json.return_value = {"detail": "expired"}
    resp_200 = MagicMock(status_code=200)
    resp_200.json.return_value = {"status": "in_progress"}
    client.session.request = MagicMock(side_effect=[resp_401, resp_200])
    client.signin = MagicMock(side_effect=lambda: setattr(client, "token", "fresh"))

    status, body = client.game_state("gid")
    assert status == 200
    assert body == {"status": "in_progress"}
    assert client.signin.call_count == 1
    assert client.token == "fresh"
