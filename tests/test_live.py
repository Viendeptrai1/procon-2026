"""Live match loop against the FakeServer: same score as offline, and a broken main solver never costs a day."""

import pytest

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


def _play(board, team, solver, safe, clock=None):
    clock = clock or FakeClock()
    server = FakeServer(board, team, clock=clock)
    match = LiveMatch(server, "g", 58, solver, safe, clock=clock, sleep=clock.sleep, out=lambda s: None)
    summary = match.play()
    return server, summary


def _score(summary):
    d = summary["result"]["detail"]["58"]
    return d["distinct_types"], d["cumulative_daily_types"], d["total_servings"]


def test_live_equals_offline_when_safe_plan_is_waiting():
    board, team = _instance()
    server, summary = _play(board, team, make_solver("planner", iterations=20), make_solver("wait"))
    offline = LabRunner.run_offline(make_solver("planner", iterations=20), board, team).score
    assert server.types == make_solver("planner").select_agent_types(board, team.agents)
    assert all(r["final"] == "main" for r in summary["days"].values())
    assert _score(summary) == (offline.distinct_types, offline.cumulative_daily_types, offline.total_servings)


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
