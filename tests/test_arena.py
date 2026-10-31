"""Test luật của đấu trường (src/arena) trên bản đồ nhỏ tự dựng."""

import random

import pytest

from src.core.models import BoardConfig, Spot
from src.core.simulator import HexudonSimulator
from src.core.models import TeamConfig
from src.arena.board import build_board, load_question, list_questions
from src.arena.engine import run_match, TeamEntry
from src.arena.rules import RuleConfig, PLAIN, ROAD, MOUNTAIN, POND
from src.arena.sim import simulate_day
from src.arena.teams import make_team

P, R, M, W = PLAIN, ROAD, MOUNTAIN, POND


def make_board(cells, spots=(), starts=(0,), fuel=10, steps=(10, 10, 10), busy=2, jammed=4, players=1):
    h, w = len(cells), len(cells[0])
    cfg = BoardConfig(
        game_id="t", width=w, height=h, cells=cells, players=players,
        day_steps=list(steps), day_seconds=[1.0] * len(steps), fuel_limits=fuel,
        spots=[Spot(pos=p, brand=b, stocks=s, max_stocks=s) for p, b, s in spots],
        busy_threshold=busy, jammed_threshold=jammed,
    )
    return build_board(cfg, list(starts))


GRID = [[P] * 8 for _ in range(8)]


def test_cost_uses_start_cell():
    # Ô 0 đồng bằng (2 step), ô 1 núi (3 step): đi 0->1 rồi 1->2 tốn 2 + 3 = 5 step.
    cells = [row[:] for row in GRID]
    cells[0][1] = M
    b = make_board(cells, steps=(5,))
    out = simulate_day(b, [0], [0], [10], [[2, 2]], {}, 5)
    assert out.valid and out.end_pos == [2] and out.end_fuel == [10 - 1 - 2]


def test_wrong_total_steps_invalid():
    b = make_board(GRID, steps=(10,))
    assert not simulate_day(b, [0], [0], [10], [[2, -7]], {}, 10).valid
    assert simulate_day(b, [0], [0], [10], [[2, -8]], {}, 10).valid


def test_pond_and_border_invalid():
    cells = [row[:] for row in GRID]
    cells[0][1] = W
    b = make_board(cells, steps=(4,))
    assert not simulate_day(b, [0], [0], [10], [[2, -2]], {}, 4).valid      # vào ao
    assert not simulate_day(b, [0], [0], [10], [[5, -2]], {}, 4).valid      # ra ngoài bản đồ


def test_fuel_checked_at_move_start():
    b = make_board(GRID, fuel=1, steps=(4,))
    assert simulate_day(b, [0], [0], [1], [[2, -2]], {}, 4).valid
    assert not simulate_day(b, [0], [0], [1], [[2, 2]], {}, 4).valid


def test_refuel_when_sharing_cell():
    # Xe tuần tra (0 xăng) đứng chờ; xe tiếp nhiên liệu tới cùng ô ở step 2 -> đi tiếp được.
    b = make_board(GRID, fuel=5, starts=(1, 0), steps=(6,))
    plan = [[-2, 2, -2], [2, -4]]
    out = simulate_day(b, [0, 1], [1, 0], [0, 0], plan, {}, 6)
    assert out.valid and out.end_fuel[0] == 4


def test_refuel_while_moving_in_parallel():
    # Hai xe đi song song cùng nhịp vẫn luôn cùng ô -> được tiếp xăng.
    b = make_board(GRID, fuel=3, starts=(0, 0), steps=(8,))
    plan = [[2, 2, 2, 2], [2, 2, 2, 2]]
    out = simulate_day(b, [0, 1], [0, 0], [1, 0], plan, {}, 8)
    assert out.valid


def test_collect_at_step1_when_starting_on_spot():
    b = make_board(GRID, spots=[(0, 7, 1)], steps=(4,))
    out = simulate_day(b, [0], [0], [10], [[-4]], {}, 4)
    assert out.servings == 1 and out.brands == {7}
    out2 = simulate_day(b, [0], [0], [10], [[-4]], {}, 4, RuleConfig(collect_on_start_cell=False))
    assert out2.servings == 0


def test_one_serving_per_agent_per_spot_and_stock_limit():
    b = make_board(GRID, spots=[(1, 0, 2)], starts=(0, 0, 0), steps=(8,))
    plan = [[2, 5, 2, -2], [2, -6], [2, -6]]           # xe 0 quay lại điểm lần 2
    out = simulate_day(b, [0, 0, 0], [0, 0, 0], [10] * 3, plan, {}, 8)
    assert out.servings == 2                            # kho 2: xe 0 và xe 1 lấy, xe 2 hết
    assert [c[1] for c in out.collections] == [0, 1]    # cùng step: xe số nhỏ hơn được trước


def test_traffic_counts_per_agent():
    cells = [row[:] for row in GRID]
    cells[0][0] = R
    b = make_board(cells, starts=(0, 0), steps=(5,))
    out = simulate_day(b, [0, 1], [0, 0], [10, 0], [[-5], [-5]], {}, 5)
    assert out.stays == {0: 10}                         # 2 xe x 5 step
    out2 = simulate_day(b, [0, 1], [0, 0], [10, 0], [[-5], [-5]], {}, 5, RuleConfig(traffic_count="per_cell"))
    assert out2.stays == {0: 5}


def test_traffic_two_day_window_and_divisor():
    # Đường ở ô 0; đội đứng yên ở đó. busy=4, jammed=8, players=2.
    cells = [row[:] for row in GRID]
    cells[0][0] = R
    b = make_board(cells, starts=(0,), steps=(5, 5, 5, 5), busy=4, jammed=8, players=2)
    entries = [TeamEntry("w", make_team("wait")[0])]
    res = run_match(b, entries)
    tr = res.traffic_by_day
    # Ngày 1: thông thoáng. Ngày 2: 5/2 = 2.5 < 4. Ngày 3: (5+5)/2 = 5 -> đông. Ngày 4: vẫn 5 -> đông.
    assert [d["congested"] for d in tr] == [0, 0, 1, 1]
    res2 = run_match(b, entries, rules=RuleConfig(traffic_divisor="teams"))
    # chia cho 1 đội: ngày 2: 5 -> đông; ngày 3: 10 -> tắc
    assert [d["congested"] for d in res2.traffic_by_day][1] == 1
    assert [d["jammed"] for d in res2.traffic_by_day][2] == 1


def test_invalid_plan_means_wait_all_day():
    class Bad:
        time_budget = None
        def select_agent_types(self, board, starts): return [0]
        def solve_day(self, *a): return [[2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2]]
    b = make_board(GRID, spots=[(0, 0, 1)], steps=(10, 10))
    res = run_match(b, [TeamEntry("bad", Bad())])
    t = res.teams[0]
    assert t.invalid_days == 2 and t.total_servings == 2   # đứng yên trên điểm vẫn lấy udon


def test_matches_old_simulator_on_random_plans():
    """Một đội, đếm theo ô: phải khớp simulator cũ của repo."""
    rng = random.Random(3)
    rules = RuleConfig(traffic_count="per_cell")
    for q in list_questions()[:3]:
        b = load_question(q)
        for _ in range(10):
            n = len(b.start_positions)
            kinds = [rng.choice([0, 0, 1]) for _ in range(n)]
            old = HexudonSimulator(b.config, TeamConfig(game_id="x", agents=b.start_positions))
            old.initialize_match(kinds, b.start_positions)
            pos = list(b.start_positions)
            fuel = [b.fuel_limit if k == 0 else 0 for k in kinds]
            S = b.day_steps[0]
            plan = []
            for i in range(n):
                cur, t, pl = pos[i], 0, []
                while True:
                    if rng.random() < 0.4:
                        if t + 2 > S: break
                        pl.append(-2); t += 2; continue
                    d, nx = rng.choice(b.neighbors[cur])
                    c = b.step_cost(cur, {})
                    if t + c > S: break
                    pl.append(d); t += c; cur = nx
                pl.append(-(S - t)) if t < S else None
                plan.append(pl)
            new = simulate_day(b, kinds, pos, fuel, plan, {}, S, rules)
            o = old.simulate_day(plan)
            assert new.valid == o.valid
            if new.valid:
                assert new.end_pos == [a.pos for a in old.agents]
                assert new.end_fuel == [a.fuel for a in old.agents]
                assert new.servings == o.servings_collected_today
                assert new.brands == o.brands_collected_today


@pytest.mark.parametrize("spec", ["greedy_bfs:k=1", "dijkstra:k=1", "anneal:k=auto,budget=0.2", "lookahead:k=auto,budget=0.2"])
def test_teams_never_submit_invalid_plans(spec):
    b = load_question(list_questions()[0])
    sol, strat = make_team(spec)
    res = run_match(b, [TeamEntry(spec, sol, strat)], time_cap=0.2)
    assert res.teams[0].invalid_days == 0, res.teams[0].errors


def test_replay_frames_match_simulator():
    """Dựng lại từng step cho giao diện web phải khớp kết quả mô phỏng."""
    from src.arena.replay import build_replay
    b = load_question(list_questions()[0])
    entries = [TeamEntry(s, *make_team(s)) for s in ("dijkstra:k=1", "greedy_bfs:k=1")]
    m = run_match(b, entries, time_cap=0.1, save_plans=True).to_dict()
    for t in m["teams"]:
        r = build_replay(m, t["name"])
        assert all(d["replay_matches_sim"] for d in r["days"])
        assert sum(d["servings_collected_today"] for d in r["days"]) == t["total_servings"]


def test_lookahead_tries_every_refueler_choice():
    """lookahead chạy thử mọi cách chọn xe tiếp nhiên liệu (k = 0, 1, 2) và chọn phương án tốt nhất."""
    from math import comb
    from src.arena.teams.lookahead import LookaheadTeam
    b = load_question(list_questions()[0])
    t = LookaheadTeam("x")
    kinds = t.choose_types(b, b.start_positions)
    n = len(b.start_positions)
    tried = t.type_choice["tried"]
    assert len(tried) == sum(comb(n, k) for k in range(0, min(2, n - 1) + 1))
    best = max(r["score"] for r in tried)
    chosen = [i for i, k in enumerate(kinds) if k != 0]
    assert any(r["refuelers"] == chosen and r["score"] == best for r in tried)


def test_refuel_key_default_unchanged():
    """execute_routes không truyền refuel_key phải cho kết quả y như trước (anneal, dijkstra không đổi)."""
    from src.arena.pathfind import DayGraph
    from src.arena.teams.routing import DayContext, execute_routes, make_greedy_chooser
    b = load_question(list_questions()[0])
    kinds = [0] * (len(b.start_positions) - 1) + [1]
    fuels = [b.fuel_limit if k == 0 else 0 for k in kinds]
    ctx = DayContext(b, DayGraph(b, {}), kinds, list(b.start_positions), fuels, b.day_steps[0], set())
    ch = make_greedy_chooser()
    a = execute_routes(ctx, [[] for _ in kinds], ch)
    c = execute_routes(ctx, [[] for _ in kinds], ch, refuel_key=lambda p: p.fuel)
    assert a == c
