"""Several teams on one board (E007): one team matches the offline run; teams share traffic."""

from src.lab.instances import load_set
from src.lab.multi import run_match
from src.lab.runner import LabRunner
from src.solvers import make_solver


def _instance(name="DEV_B01"):
    return next(x for x in load_set("dev")[0] if x[0] == name)[1:]


def _key(res):
    return res.score.distinct_types, res.score.cumulative_daily_types, res.score.total_servings


def test_one_team_equals_offline_run():
    board, team = _instance()
    solo = run_match(board, team, [make_solver("planner", iterations=20)])[0]
    assert _key(solo) == _key(LabRunner.run_offline(make_solver("planner", iterations=20), board, team))


def test_identical_teams_score_alike_and_traffic_is_divided():
    """Two copies of the same deterministic solver add the same stays, so the per-team load and every plan
    equal the single-team run."""
    board, team = _instance()
    a, b = run_match(board, team, [make_solver("greedy"), make_solver("greedy")])
    solo = run_match(board, team, [make_solver("greedy")])[0]
    assert _key(a) == _key(b) == _key(solo)


def test_shared_traffic_divides_the_summed_load_by_team_count():
    """Loads add over teams, then are divided by the team count before the thresholds (busy 2, jammed 3 here)."""
    from types import SimpleNamespace
    from src.core.models import TrafficStatus
    from src.lab.multi import shared_traffic
    board = SimpleNamespace(busy_threshold=2, jammed_threshold=3)
    ours = SimpleNamespace(road_stays={10: [4, 0], 11: [2, 0]})
    idle = SimpleNamespace(road_stays={})
    alone = shared_traffic(board, [ours], 1)
    assert alone[10] == TrafficStatus.JAMMED and alone[11] == TrafficStatus.CONGESTED
    two = shared_traffic(board, [ours, idle], 1)
    assert two[10] == TrafficStatus.CONGESTED and two[11] == TrafficStatus.SMOOTH


def test_idle_teams_only_enlarge_the_divisor():
    """n_teams counts teams that never move: same loads, larger divisor (a real match of 46 teams where few play)."""
    from types import SimpleNamespace
    from src.core.models import TrafficStatus
    from src.lab.multi import shared_traffic
    board = SimpleNamespace(busy_threshold=2, jammed_threshold=3)
    ours = SimpleNamespace(road_stays={10: [4, 0], 11: [2, 0]})
    idle = SimpleNamespace(road_stays={})
    assert shared_traffic(board, [ours], 1, n_teams=2) == shared_traffic(board, [ours, idle], 1)
