"""Tests for the multi-threaded C++17 solver (`cpp_planner`)."""

from __future__ import annotations

import pytest

from src.lab.instances import load_set
from src.lab.runner import LabRunner
from src.solvers import make_solver


@pytest.mark.parametrize("set_name,qname", [
    ("dev", "DEV_A01"),
    ("dev", "DEV_B01"),
    ("dev", "DEV_S02"),
    ("practice_m28", "Q1"),
    ("practice_m28", "Q5"),
])
def test_cpp_planner_valid_no_fallback(set_name, qname):
    _, board, team = next(x for x in load_set(set_name)[0] if x[0] == qname)
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=1,
                         pick_mode="central", seed=0)
    res = LabRunner.run_offline(solver, board, team)
    assert res.valid, f"{qname}: {res.error_message}"
    assert solver.fallback_days == 0
    assert len(solver.day_telemetry) == len(board.day_steps)


def test_cpp_planner_rollout_pick_mode():
    _, board, team = next(x for x in load_set("practice_m28")[0] if x[0] == "Q2")
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=1,
                         pick_mode="rollout", kind_time=2.0, seed=0)
    res = LabRunner.run_offline(solver, board, team)
    assert res.valid, res.error_message
    assert solver.fallback_days == 0
    assert res.score.distinct_types == 32
    assert res.score.cumulative_daily_types >= 315


def test_cpp_planner_multi_team_and_dijkstra_central():
    from src.lab.instances import load_traffic
    _, board, team = next(x for x in load_set("dev_tr")[0] if x[0] == "DEVTR_B01_heavy")
    tr = load_traffic("dev_tr")["DEVTR_B01_heavy"]
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=2,
                         pick_mode="dijkstra_central", traffic_mode="auto", seed=0)
    res = LabRunner.run_offline(solver, board, team, traffic=tr)
    assert res.valid, res.error_message
    assert solver.fallback_days == 0
    assert solver._detected_multi is True
    assert res.score.distinct_types == 16
    assert res.score.cumulative_daily_types == 112


def test_cpp_planner_live_match_fake_server():
    import copy
    from src.lab.fake_server import FakeServer
    from src.lab.live import LiveMatch

    _, board, team = next(x for x in load_set("mock")[0] if x[0] == "Q18")
    b = copy.deepcopy(board)
    b.day_seconds = [2.5] * len(b.day_steps)
    t_now = [0.0]

    def clock() -> float:
        return t_now[0]

    def sleep(dt: float) -> None:
        t_now[0] += max(0.0, dt)

    server = FakeServer(b, team, selection_seconds=0.5, clock=clock)
    solver = make_solver("cpp_planner", threads=4, iterations=200, beam_width=60,
                         rollout_iters=40, rollout_beam=20, rollout_days=1,
                         pick_mode="central", traffic_mode="auto", seed=0)
    safe = make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")
    lm = LiveMatch(server, b.game_id, 58, solver, safe, margin=0.2, poll=0.1,
                   clock=clock, sleep=sleep, out=lambda _: None)
    summary = lm.play()
    detail = summary["result"]["detail"]["58"]
    assert server.types is not None
    assert detail["distinct_types"] == 16
    assert detail["cumulative_daily_types"] == 112
    assert detail["total_servings"] > 0
    assert all(d["final"] == "main" for d in summary["days"].values())


def test_cpp_planner_detects_multi_team_on_rejoin_and_selection():
    from src.core.models import AgentKind, AgentState, DayState

    _, board, team = next(x for x in load_set("mock")[0] if x[0] == "Q18")
    solver = make_solver("cpp_planner", threads=2, pick_mode="rollout", traffic_mode="auto", seed=0)

    # 1. Rejoining mid-match (day > 0) with empty road_stays and smooth roads must still detect others!
    ds = DayState(
        day=3,
        ends_at=0.0,
        agents=[AgentState(id=i, kind=AgentKind.PATROL, pos=p, fuel=board.fuel_limits)
                for i, p in enumerate(team.agents)],
        traffics={},
        others=[{"team_id": 99, "agents": []}],
    )
    assert solver._resolve_multi_team(3, ds, board) is True

    # 2. select_agent_types on a non-practice multi-player board passes is_multi=1 in auto mode
    captured = {}
    orig_ser = solver._serialize_request

    def spy_ser(*args, **kwargs):
        captured["is_multi"] = kwargs.get("is_multi")
        return orig_ser(*args, **kwargs)

    solver._serialize_request = spy_ser
    solver.kind_time = 0.2
    board.is_practice = False
    board.players = 46
    types = solver.select_agent_types(board, team.agents)
    assert len(types) == len(team.agents)
    assert captured.get("is_multi") is True


def test_refuel_tail_sabotage_zero_cost_and_valid():
    """E047: sabotage_mode='refuel_tail' preserves exact day-0 patrol score/fuel/pos and stays 100% valid."""
    from src.core.models import AgentKind, AgentState, DayState
    from src.core.simulator import HexudonSimulator

    _, board, team = next(x for x in load_set("ood_dev")[0] if x[0] == "OD_CH01")
    board.is_practice = False
    board.players = 2

    kinds = [1, 0, 0, 0, 0] if len(team.agents) == 5 else [1] + [0] * (len(team.agents) - 1)
    ds = DayState(
        day=0,
        ends_at=0.0,
        agents=[
            AgentState(id=i, kind=AgentKind(k), pos=p, fuel=board.fuel_limits if k == 0 else 0)
            for i, (k, p) in enumerate(zip(kinds, team.agents))
        ],
        traffics={},
        others=[{"team_id": 2, "agents": [{"kind": k, "pos": p, "fuel": board.fuel_limits if k == 0 else 0}
                                          for k, p in zip(kinds, team.agents)]}],
    )
    s_off = make_solver("cpp_planner", threads=2, iterations=400, beam_width=100, rollout_days=1,
                        rollout_iters=60, rollout_beam=40, seed=0, traffic_mode="multi", sabotage_mode="off")
    s_sab = make_solver("cpp_planner", threads=2, iterations=400, beam_width=100, rollout_days=1,
                        rollout_iters=60, rollout_beam=40, seed=0, traffic_mode="multi", sabotage_mode="refuel_tail")

    acts_off = s_off.solve_day(0, ds, board, team)
    acts_sab = s_sab.solve_day(0, ds, board, team)

    sim_off = HexudonSimulator.from_day_state(board, ds)
    res_off = sim_off.simulate_day(acts_off)
    sim_sab = HexudonSimulator.from_day_state(board, ds)
    res_sab = sim_sab.simulate_day(acts_sab)

    assert res_off.valid and res_sab.valid
    assert res_sab.brands_collected_today == res_off.brands_collected_today
    assert res_sab.servings_collected_today == res_off.servings_collected_today
    for i, k in enumerate(kinds):
        if k == 0:
            assert sim_sab.agents[i].pos == sim_off.agents[i].pos
            assert sim_sab.agents[i].fuel >= sim_off.agents[i].fuel
    tot_off = sum(v[0] for v in sim_off.road_stays.values())
    tot_sab = sum(v[0] for v in sim_sab.road_stays.values())
    assert tot_sab > tot_off


def test_last_day_turbo_monotonic_and_valid():
    """E057: last_day_turbo is strictly non-regressing on the final day and 100% valid."""
    from src.core.models import AgentKind, AgentState, DayState
    from src.core.simulator import HexudonSimulator

    _, board, team = next(x for x in load_set("practice_m28")[0] if x[0] == "Q1")
    last_d = len(board.day_steps) - 1
    kinds = [0, 1, 0, 0, 0]
    ds = DayState(
        day=last_d,
        ends_at=0.0,
        agents=[
            AgentState(id=i, kind=AgentKind(k), pos=p, fuel=board.fuel_limits if k == 0 else 0)
            for i, (k, p) in enumerate(zip(kinds, team.agents))
        ],
        traffics={},
        others=[],
    )
    s_base = make_solver("cpp_planner", threads=4, iterations=400, beam_width=100, rollout_days=1,
                         rollout_iters=60, rollout_beam=40, seed=0, last_day_turbo=False)
    s_turbo = make_solver("cpp_planner", threads=4, iterations=400, beam_width=100, rollout_days=1,
                          rollout_iters=60, rollout_beam=40, seed=0, last_day_turbo=True)
    a_base = s_base.solve_day(last_d, ds, board, team)
    a_turbo = s_turbo.solve_day(last_d, ds, board, team)
    r_base = HexudonSimulator.from_day_state(board, ds).simulate_day(a_base)
    r_turbo = HexudonSimulator.from_day_state(board, ds).simulate_day(a_turbo)
    assert r_base.valid and r_turbo.valid
    assert s_turbo.fallback_days == 0
    assert (len(r_turbo.brands_collected_today), r_turbo.servings_collected_today) >= (
        len(r_base.brands_collected_today), r_base.servings_collected_today
    )


def test_contest_2026_v3_hard_live_fake_server():
    """Official 2026 V3_hard stress E2E (32x32, 7 agents, cap=7, steps<=256, N10) via LiveMatch + FakeServer."""
    import copy
    from scripts.bench_contest_2026 import PROFILES, make_contest_board
    from src.lab.fake_server import FakeServer
    from src.lab.live import LiveMatch

    _, board, team, _ = make_contest_board(PROFILES[5], 1)  # V3_hard: 32x32, 8d, 7 agents, cap=7, steps<=256, N10
    b = copy.deepcopy(board)
    b.day_steps = b.day_steps[:3]  # 3-day stress (incl. short day 0 & long day) for fast unit test
    b.day_steps[-1] = 256          # force full 256-step final day with last_day_turbo!
    b.day_seconds = [60.0] * len(b.day_steps)

    t_now = [0.0]
    def clock() -> float: return t_now[0]
    def sleep(dt: float) -> None: t_now[0] += max(0.0, dt)

    server = FakeServer(b, team, selection_seconds=10.0, clock=clock)
    solver = make_solver("cpp_planner", threads=4, iterations=400, beam_width=100,
                         rollout_iters=60, rollout_beam=40, rollout_days=1,
                         val_mode=4, val_alpha=1.5, val_root=0.15, last_day_turbo=True,
                         kind_time=1.0, traffic_mode="auto", seed=0)
    safe = make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")
    lm = LiveMatch(server, b.game_id, 58, solver, safe, margin=1.0, poll=0.1,
                   clock=clock, sleep=sleep, out=lambda _: None)
    summary = lm.play()
    detail = summary["result"]["detail"]["58"]
    assert server.types is not None and len(server.types) == 7
    assert solver.fallback_days == 0
    assert detail["distinct_types"] == 26
    assert detail["cumulative_daily_types"] == 26 * 3
    assert detail["total_servings"] > 0
    assert all(d["final"] == "main" for d in summary["days"].values())




def test_adaptive_depth_min_cells_gate_matches_plain_or_deep():
    """E061: with adaptive_depth_min_cells=1024 the C++ requests equal plain v5.2.1 on a 24x24 map and
    adaptive_depth=true on a 32x32 map, for agent-type selection and for day planning."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from final_arena import make_board
    from src.core.simulator import HexudonSimulator

    champ = {"val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "last_day_turbo": True, "threads": 4, "seed": 0}

    def requests_for(board, team, **extra):
        solver = make_solver("cpp_planner", **champ, **extra)
        seen = []

        class Spy:
            def select_types_c(self, req, buf, n):
                seen.append(("select", bytes(req)))
                return 0

            def solve_day_c(self, req, buf, n):
                seen.append(("day", bytes(req)))
                return 0

        solver._lib = Spy()
        types = solver.select_agent_types(board, team.agents)
        sim = HexudonSimulator(board, team)
        sim.initialize_match(types)
        solver.solve_day(0, sim.get_day_state(), board, team)
        return seen

    for tag, expect_deep in (("V3_med", False), ("V3_hard", True)):
        _, board, team, _ = make_board(tag, 1)
        gated = requests_for(board, team, adaptive_depth=True, adaptive_depth_min_cells=1024)
        plain = requests_for(board, team)
        deep = requests_for(board, team, adaptive_depth=True)
        assert len(gated) == 2
        assert gated == (deep if expect_deep else plain)
        assert gated != (plain if expect_deep else deep)


def test_short_boost_deepens_only_short_days_and_the_day_before():
    """E063: short_boost=1.5 sends the adaptive_depth day request on a short day or the day before one, and the
    plain v5.2.1 request on other days; agent-type selection always stays plain."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from final_arena import make_board
    from src.core.simulator import HexudonSimulator

    champ = {"val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "last_day_turbo": True, "threads": 4, "seed": 0}

    def requests_for(board, team, **extra):
        solver = make_solver("cpp_planner", **champ, **extra)
        seen = []

        class Spy:
            def select_types_c(self, req, buf, n):
                seen.append(bytes(req))
                return 0

            def solve_day_c(self, req, buf, n):
                seen.append(bytes(req))
                return 0

        solver._lib = Spy()
        types = solver.select_agent_types(board, team.agents)
        sim = HexudonSimulator(board, team)
        sim.initialize_match(types)
        solver.solve_day(0, sim.get_day_state(), board, team)
        return seen

    _, board, team, _ = make_board("V1_med", 1)   # 20x20: w+h = 40, short when <= 60 steps
    long_day, short_day = 150, 55
    for d0, d1, expect_deep in ((long_day, long_day, False), (long_day, short_day, True), (short_day, long_day, True)):
        board.day_steps = [d0, d1] + [long_day] * (len(board.day_steps) - 2)
        boost = requests_for(board, team, short_boost=1.5)
        plain = requests_for(board, team)
        deep = requests_for(board, team, adaptive_depth=True)
        assert boost[0] == plain[0]                      # selection untouched
        assert boost[1] == (deep[1] if expect_deep else plain[1])
        assert deep[1] != plain[1]


def test_penult_iters_only_changes_the_second_to_last_day_rollout():
    """E064: penult_iters strengthens only the rollout fields of the second-to-last day's request."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from final_arena import make_board
    from src.core.simulator import HexudonSimulator

    champ = {"val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "last_day_turbo": True, "threads": 4, "seed": 0}
    _, board, team, _ = make_board("V1_med", 1)

    def day_request(day, **extra):
        solver = make_solver("cpp_planner", **champ, **extra)
        seen = []

        class Spy:
            def select_types_c(self, req, buf, n):
                return 0

            def solve_day_c(self, req, buf, n):
                seen.append(bytes(req))
                return 0

        solver._lib = Spy()
        types = solver.select_agent_types(board, team.agents)
        sim = HexudonSimulator(board, team)
        sim.initialize_match(types)
        solver.solve_day(day, sim.get_day_state(), board, team)
        return seen[0].decode().splitlines()

    last = len(board.day_steps) - 1
    for day in (0, last - 2, last):
        assert day_request(day, penult_iters=2000) == day_request(day)
    plain, cand = day_request(last - 1), day_request(last - 1, penult_iters=2000, penult_beam=300)
    assert plain[:-1] == cand[:-1]
    p, c = plain[-1].split(), cand[-1].split()
    assert p[:2] == c[:2] and p[4:] == c[4:]               # phase-1 budget and the rest unchanged
    assert (int(c[2]), int(c[3])) == (2000, 300) and (int(p[2]), int(p[3])) == (320, 120)


def test_exo_next_line_is_sent_once_and_accepted_by_the_engine():
    """E065: exo_next adds an EXO line (after an explicit turbo flag) to a multi-team request only, the engine
    still returns a valid plan, and exo_next is cleared after the day."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from final_arena import make_board
    from src.core.simulator import HexudonSimulator

    _, board, team, _ = make_board("V1_med", 1)
    board.is_practice, board.players = False, 4
    solver = make_solver("cpp_planner", val_mode=4, val_alpha=1.5, val_root=0.15, threads=4, seed=0,
                         iterations=300, beam_width=60, rollout_iters=40, rollout_beam=30)
    req = solver._serialize_request(board, 1, [0, 0, 0, 1], team.agents, [100] * 4, {}, [], set(), 2.0,
                                    is_multi=True)
    assert b"EXO" not in req
    solver.exo_next = (4, {p: 3 for p in range(0, 400, 7)})
    req = solver._serialize_request(board, 1, [0, 0, 0, 1], team.agents, [100] * 4, {}, [], set(), 2.0,
                                    is_multi=True)
    lines = req.decode().splitlines()
    assert lines[-1].startswith("EXO 4 ") and lines[-2].endswith(" 0")
    assert b"EXO" not in solver._serialize_request(board, 1, [0, 0, 0, 1], team.agents, [100] * 4, {}, [],
                                                   set(), 2.0, is_multi=False)

    types = solver.select_agent_types(board, team.agents)
    sim = HexudonSimulator(board, team)
    sim.initialize_match(types)
    state = sim.get_day_state()
    state.others = [{"team_id": 2, "agents": [{"kind": 0, "pos": p, "fuel": 100} for p in team.agents]}]
    solver.exo_next = (4, {p: 5 for p in range(board.width * board.height) if board.cells[p // board.width][p % board.width] == 1})
    plan = solver.solve_day(0, state, board, team)
    assert solver.exo_next is None and solver.fallback_days == 0
    assert sim.simulate_day(plan).valid


def test_run_match_oracle_gives_rivals_actual_stays():
    """E065: the oracle seat plans last and receives the other teams' stays of today (+ yesterday)."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from final_arena import make_board
    from src.lab.multi import run_match
    from src.solvers.base import BaseSolver

    _, board, team, _ = make_board("V1_med", 1)
    seen = []

    class Recorder(BaseSolver):
        def __init__(self):
            super().__init__(name="rec")
            self.exo_next = None

        def select_agent_types(self, board, initial_agents):
            return [0] * len(initial_agents)

        def solve_day(self, day, day_state, board, team_config):
            seen.append((day, self.exo_next))
            return [[-board.day_steps[day]] for _ in day_state.agents]

    rivals = [make_solver("greedy", refuel_policy="need", path_metric="steps_fuel") for _ in range(2)]
    results = run_match(board, team, [Recorder()] + rivals, n_teams=3, oracle_seats=(0,))
    assert len(results) == 3 and len(seen) == len(board.day_steps)
    oracle_seen = list(seen)
    # rebuild the rivals' stays from a plain replay of the same match without the oracle
    ref = run_match(board, team, [Recorder()] + [make_solver("greedy", refuel_policy="need",
                                                             path_metric="steps_fuel") for _ in range(2)], n_teams=3)
    assert [r.score.total_servings for r in ref[1:]] == [r.score.total_servings for r in results[1:]]
    for day, exo in oracle_seen:
        assert exo is not None and exo[0] == 3
    assert any(exo[1] for _, exo in oracle_seen)
    assert all(exo is None for _, exo in seen[len(oracle_seen):])


def test_jam_self_router_switches_only_jammed_short_boards():
    """E068: jam_self=1.5 plays traffic_mode='self' only when busy <= 1, jammed <= 2 and the median day is short;
    otherwise it keeps 'auto' (v5.2.1)."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from stress_arena import make_stress_board

    s = make_solver("cpp_planner", jam_self=1.5)
    _, lean, _, _ = make_stress_board("V1_med", "lean", 1, 4)
    _, jam, _, _ = make_stress_board("V1_med", "jam", 1, 4)
    _, short, _, _ = make_stress_board("V1_med", "steps_short", 1, 4)
    assert s._traffic_mode(lean) == "self"
    assert jam.busy_threshold == 1 and s._traffic_mode(jam) == ("self" if sorted(jam.day_steps)[len(jam.day_steps) // 2] <= 60 else "auto")
    short.busy_threshold, short.jammed_threshold = 2, 3
    assert s._traffic_mode(short) == "auto"
    assert make_solver("cpp_planner")._traffic_mode(lean) == "auto"


def test_full_horizon_adds_fh_tag_and_plays_valid_days():
    """E070: full_horizon sends an FH line (after an explicit turbo flag), composes with EXO, and the engine
    still returns valid plans; the default request is unchanged."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from final_arena import make_board
    from src.core.simulator import HexudonSimulator

    _, board, team, _ = make_board("V1_med", 1)
    kw = dict(val_mode=4, val_alpha=1.5, val_root=0.15, threads=4, seed=0,
              iterations=300, beam_width=60, rollout_iters=40, rollout_beam=30)
    base = make_solver("cpp_planner", **kw)
    full = make_solver("cpp_planner", full_horizon=True, **kw)
    args = (board, 1, [0, 0, 0, 1], team.agents, [100] * 4, {}, [], set(), 2.0)
    assert b"FH" not in base._serialize_request(*args) and b"ARCH" not in base._serialize_request(*args)
    lines = full._serialize_request(*args).decode().splitlines()
    assert lines[-1] == "FH" and lines[-2].endswith(" 0")
    full.exo_next = (4, {7: 3})
    lines = full._serialize_request(*args, is_multi=True).decode().splitlines()
    assert lines[-2] == "FH" and lines[-1].startswith("EXO 4 1 ")
    full.exo_next = None

    types = full.select_agent_types(board, team.agents)
    sim = HexudonSimulator(board, team)
    sim.initialize_match(types)
    for day in range(3):
        plan = full.solve_day(day, sim.get_day_state(), board, team)
        assert full.fallback_days == 0
        assert sim.simulate_day(plan).valid
