"""The Japan-workflow rebuilds (src/solvers/jp_*.py): the event compiler must agree with the simulator, and
both solvers must play a whole match with valid plans."""

import copy
import json
import random
from pathlib import Path

import pytest

from src.core.models import ExtTraffic
from src.core.simulator import HexudonSimulator
from src.lab.instances import _board_team
from src.lab.runner import LabRunner
from src.solvers import make_solver
from src.solvers.jp_core import MODES_AKASHI, Day, DayGrid, refuel_candidates

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "instances" / "case_batch" / "v3_seed0"
FILES = ["map_seed_0/K049__quiet.json", "map_seed_0/K069__heavy.json", "map_seed_null/K012__heavy.json"]


def _load(rel):
    path = CASES / rel
    if not path.exists():
        pytest.skip(f"{path} not checked out")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    board, team = _board_team(data)
    return board, team, ExtTraffic.from_dict(data["traffic"]) if data.get("traffic") else None


@pytest.mark.parametrize("rel", FILES)
def test_compiler_matches_simulator(rel):
    """Random event plans (with refuel stops and rendezvous): always valid, same servings, brands and end
    cells as the simulator; modelled fuel never above the real one (incidental refuels only add fuel)."""
    board, team, traffic = _load(rel)
    sim = HexudonSimulator(board, team, traffic=traffic)
    n = len(team.agents)
    sim.initialize_match([0] * (n - 1) + [1])
    rng = random.Random(7)
    for d in range(min(3, len(board.day_steps))):
        ds = sim.get_day_state()
        g = DayGrid(board, ds.traffics, MODES_AKASHI)
        day = Day(board, g, board.day_steps[d], [int(a.kind) for a in ds.agents], [a.pos for a in ds.agents],
                  [a.fuel for a in ds.agents], set())
        cands = refuel_candidates(board, g, day.pos)
        res = None
        for _ in range(20):
            pl = day.empty_plan()
            for r in day.refuels:
                for _k in range(rng.randint(0, 3)):
                    pl.stops[r].append([pl.next_sid, rng.choice(cands), rng.randint(0, day.S), rng.randrange(6)])
                    pl.next_sid += 1
            for i in day.patrols:
                for _k in range(rng.randint(0, 8)):
                    if rng.random() < 0.25:
                        st = rng.choice(pl.stops[day.refuels[0]])
                        pl.routes[i].append(("r", day.refuels[0], st[0], rng.randrange(6)))
                    else:
                        pl.routes[i].append(("s", rng.choice(day.spot_list), 0, rng.randrange(6)))
            res = day.compile(pl)
            s2 = copy.deepcopy(sim)
            out = s2.simulate_day(res.actions)
            assert out.valid, out.error_message
            assert out.servings_collected_today == res.servings
            assert set(out.brands_collected_today) == res.brands
            assert [a.pos for a in s2.agents] == res.end_pos
            assert all(real >= model for real, model in zip([a.fuel for a in s2.agents], res.end_fuel))
        sim.simulate_day(res.actions)


@pytest.mark.parametrize("key", ["akashi", "sendai"])
def test_solver_plays_valid_match(key):
    board, team, traffic = _load(FILES[0])
    res = LabRunner.run_offline(make_solver(key, seed=1, time_limit=0.5, kind_time=2.0), board, team, traffic=traffic)
    assert res.valid, res.error_message
    assert res.total_days == len(board.day_steps)
    assert res.score.distinct_types > 0
