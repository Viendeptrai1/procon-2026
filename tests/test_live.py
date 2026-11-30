"""Live match loop against the FakeServer: same score as offline, and a broken main solver never costs a day."""

import pytest

from src.core.models import BoardConfig, ExtTraffic, TeamConfig, TrafficStatus
from src.lab.fake_server import FakeServer
from src.lab.instances import load_set
from src.lab.live import LiveMatch
from src.lab.runner import LabRunner
from src.solvers import make_solver
from src.solvers.base import BaseSolver


class FakeClock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t

    def sleep(self, secs):
        self.t += max(secs, 0.01)


def _instance(name="DEV_B01"):
    return next(x for x in load_set("dev")[0] if x[0] == name)[1:]


def _safe():
    return make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")


def _play(board, team, solver, safe, clock=None, progress=None):
    clock = clock or FakeClock()
    server = FakeServer(board, team, clock=clock)
    match = LiveMatch(server, "g", 58, solver, safe, clock=clock, sleep=clock.sleep, out=lambda s: None,
                      progress=progress)
    summary = match.play()
    return server, summary


def _score(summary):
    d = summary["result"]["detail"]["58"]
    return d["distinct_types"], d["cumulative_daily_types"], d["total_servings"]


def test_live_equals_offline_when_safe_plan_is_waiting():
    board, team = _instance()
    progress = []
    server, summary = _play(board, team, make_solver("planner", iterations=20), make_solver("wait"),
                            progress=progress.append)
    offline = LabRunner.run_offline(make_solver("planner", iterations=20), board, team).score
    assert server.types == make_solver("planner").select_agent_types(board, team.agents)
    assert all(r["final"] == "main" for r in summary["days"].values())
    assert _score(summary) == (offline.distinct_types, offline.cumulative_daily_types, offline.total_servings)
    assert [(event["day"], event["phase"]) for event in progress[:-1]] == [
        (day, phase) for day in range(1, len(board.day_steps) + 1) for phase in ("solving", "waiting")
    ]
    assert progress[1]["deadline"] == progress[0]["deadline"]
    assert progress[1]["final"] == "main"
    assert progress[-1] == {"phase": "finished"}


def test_each_day_keeps_the_better_of_safe_and_main():
    board, team = _instance()
    _, summary = _play(board, team, make_solver("planner", iterations=20), _safe())
    for r in summary["days"].values():
        assert r["score"] == max(r["safe"]["score"], r["main"]["score"])


class Crashing(BaseSolver):
    def __init__(self):
        super().__init__("Crashing")

    def select_agent_types(self, board, initial_agents):
        return _safe().select_agent_types(board, initial_agents)

    def solve_day(self, day, day_state, board, team_config):
        raise RuntimeError("boom")


class Invalid(Crashing):
    def solve_day(self, day, day_state, board, team_config):
        return [[0] for _ in day_state.agents]  # wrong step total


class Slow(Crashing):
    def __init__(self, clock, board):
        super().__init__()
        self.clock, self.board = clock, board

    def solve_day(self, day, day_state, board, team_config):
        self.clock.t += self.board.day_seconds[day] + 1  # finishes after the deadline
        return _safe().solve_day(day, day_state, board, team_config)


@pytest.mark.parametrize("kind", ["crash", "invalid", "slow"])
def test_broken_main_solver_keeps_safe_plan(kind):
    board, team = _instance()
    clock = FakeClock()
    main = {"crash": Crashing(), "invalid": Invalid(), "slow": Slow(clock, board)}[kind]
    server, summary = _play(board, team, main, _safe(), clock)
    offline = LabRunner.run_offline(_safe(), board, team).score
    assert len(summary["days"]) == len(board.day_steps)
    assert all(r["final"] == "safe" for r in summary["days"].values())
    assert _score(summary) == (offline.distinct_types, offline.cumulative_daily_types, offline.total_servings)


def test_safe_plan_is_submitted_first_and_in_time():
    board, team = _instance()
    server, _ = _play(board, team, make_solver("planner", iterations=5), _safe())
    firsts = {}
    for t, day in server.submissions:
        firsts.setdefault(day, t)
    assert sorted(firsts) == list(range(len(board.day_steps)))
    assert all(t < 1.0 for t in firsts.values())
    assert len(server.submissions) <= 2 * len(board.day_steps)


@pytest.mark.parametrize("first_bad_snapshot", ["different_day", "missing_traffic"])
def test_live_uses_two_day_server_traffic_after_a_stale_snapshot(first_bad_snapshot):
    board = BoardConfig.from_dict({
        "map": {"cells": [[0, 1], [0, 0]]}, "daySteps": [4] * 4, "daySeconds": [5] * 4,
        "busyThreshold": 3, "jammedThreshold": 5,
    })
    team = TeamConfig(game_id="g", agents=[0])
    clock = FakeClock()

    class Server(FakeServer):
        invalid_once = True

        def game_day(self, game_id):
            status, day = super().game_day(game_id)
            if status == 200 and self.invalid_once:
                self.invalid_once = False
                if first_bad_snapshot == "different_day":
                    day["day"] += 1
                else:
                    day.pop("traffics")
            return status, day

    class Observe(BaseSolver):
        traffic = []

        def select_agent_types(self, board, agents):
            return [0]

        def solve_day(self, day, state, board, team):
            self.traffic.append(state.traffics.get(1, TrafficStatus.SMOOTH))
            return [[-board.day_steps[day]]]

    server = Server(board, team, clock=clock, traffic=ExtTraffic(teams=46, ext=({1: 4}, {1: 1}, {}, {})))
    main = Observe("Observe")
    match = LiveMatch(server, "g", 58, main, make_solver("wait"), clock=clock, sleep=clock.sleep, out=lambda _: None)
    summary = match.play()
    assert list(summary["days"]) == [0, 1, 2, 3]
    assert main.traffic == [TrafficStatus.SMOOTH, TrafficStatus.CONGESTED, TrafficStatus.JAMMED, TrafficStatus.SMOOTH]
    assert len(server.submissions) == 4


def test_live_uses_safe_types_when_main_selection_crashes():
    class BrokenSelection(Crashing):
        def select_agent_types(self, board, initial_agents):
            raise RuntimeError("selection failed")

    board, team = _instance()
    safe = _safe()
    server, _ = _play(board, team, BrokenSelection(), safe)
    assert server.types == safe.select_agent_types(board, team.agents)
    assert len(server.plans) == len(board.day_steps)


def test_live_does_not_retry_a_write_after_the_deadline():
    clock = FakeClock()
    match = LiveMatch(None, "g", 58, make_solver("wait"), make_solver("wait"), clock=clock, sleep=clock.sleep)
    attempts = []

    def busy():
        attempts.append(clock())
        return 503, {"detail": "busy"}

    status, _ = match._call(busy, deadline=clock() + 0.3)
    assert status == 503 and len(attempts) == 1


class Crash(BaseException):
    """Kills the process mid-match (not an Exception, so LiveMatch's network retry does not catch it)."""


class CrashingClient:
    """Forwards to the server, but dies at the first submission for `day` (before or after forwarding it)."""

    def __init__(self, server, day, after):
        self.server, self.day, self.after = server, day, after

    def __getattr__(self, name):
        return getattr(self.server, name)

    def game_submit(self, game_id, day, actions):
        if day == self.day and not self.after:
            raise Crash
        res = self.server.game_submit(game_id, day, actions)
        if day == self.day:
            raise Crash
        return res


@pytest.mark.parametrize("after", [False, True])
def test_restart_mid_match_resumes_with_the_same_score(after):
    """Re-running `play` after a crash rejoins the open day and ends with the same score as an uninterrupted run."""
    board, team = _instance()
    _, whole = _play(board, team, make_solver("planner", iterations=20), _safe())
    clock = FakeClock()
    server = FakeServer(board, team, clock=clock)
    first = LiveMatch(CrashingClient(server, 3, after), "g", 58, make_solver("planner", iterations=20), _safe(),
                      clock=clock, sleep=clock.sleep, out=lambda s: None)
    with pytest.raises(Crash):
        first.play()
    clock.t += 2.0  # time to notice and restart
    second = LiveMatch(server, "g", 58, make_solver("planner", iterations=20), _safe(),
                       clock=clock, sleep=clock.sleep, out=lambda s: None)
    summary = second.play()
    assert server.types == make_solver("planner").select_agent_types(board, team.agents)
    assert sorted(server.plans) == list(range(len(board.day_steps)))
    assert _score(summary) == _score(whole)


def test_late_start_after_the_selection_window_still_plays_every_day():
    """Joining after the agent-kind window: the server keeps all patrols, and every day still gets a valid plan."""
    board, team = _instance()
    clock = FakeClock()
    server = FakeServer(board, team, clock=clock)
    clock.t = server.selection_end + 1.0
    match = LiveMatch(server, "g", 58, make_solver("planner", iterations=20), _safe(),
                      clock=clock, sleep=clock.sleep, out=lambda s: None)
    summary = match.play()
    assert server.types is None
    assert sorted(server.plans) == list(range(len(board.day_steps)))
    assert _score(summary)[2] > 0


def test_client_signs_in_again_when_the_token_expires_mid_match():
    from src.infra.client import ProconClient

    class Resp:
        def __init__(self, code):
            self.status_code = code

        def json(self):
            return {"code": self.status_code}

    client = ProconClient(base_url="http://x", account="a", password="p", token="old", team_id=58)
    seen = []
    client.session.request = lambda method, url, headers=None, **kw: seen.append(headers["Authorization"]) or \
        Resp(401 if headers["Authorization"] == "Bearer old" else 200)

    def signin():
        client.token = "new"
    client.signin = signin
    assert client.game_state("g") == (200, {"code": 200})
    assert seen == ["Bearer old", "Bearer new"]
