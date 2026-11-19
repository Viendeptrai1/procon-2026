"""Tests for the fixed outside road load of benchmark instances (E020): the simulator rule, the noise
generator, the dev_tr set, and the path from the question file to the simulator."""

import json
import math
from pathlib import Path

import pytest

from src.core.models import BoardConfig, ExtTraffic, Spot, TeamConfig, TerrainType, TrafficStatus
from src.core.simulator import HexudonSimulator
from src.lab import instances
from src.lab.benchmark import _run_one, run_benchmark
from src.lab.bounds import bounds
from src.lab.compare import compare
from src.lab.instances import SETS, load_set, load_traffic
from src.lab.runner import LabRunner
from src.lab.traffic import (PARAMS, SCENARIOS, TOLERANCE, busy_rate, make_traffic, make_variant, shape_field,
                             structure_field, upper_half, window)
from src.solvers import make_solver
from src.solvers.base import BaseSolver

ROOT = Path(__file__).resolve().parents[1]
ROAD_A, ROAD_B = 20, 21          # two road cells nobody drives on unless a test parks there
SMOOTH, CONGESTED, JAMMED = TrafficStatus.SMOOTH, TrafficStatus.CONGESTED, TrafficStatus.JAMMED


def small_board(days: int = 4, busy: int = 2, jammed: int = 4) -> BoardConfig:
    cells = [[0] * 6 for _ in range(6)]
    cells[ROAD_A // 6][ROAD_A % 6] = TerrainType.ROAD
    cells[ROAD_B // 6][ROAD_B % 6] = TerrainType.ROAD
    return BoardConfig(game_id="t", width=6, height=6, cells=cells, players=2, day_steps=[10] * days,
                       day_seconds=[30.0] * days, fuel_limits=50, spots=[Spot(pos=3, brand=0, stocks=1, max_stocks=1)],
                       busy_threshold=busy, jammed_threshold=jammed)


def wait_match(board: BoardConfig, start: int, traffic: ExtTraffic | None) -> list[dict[int, TrafficStatus]]:
    """One patrol waits every day on `start`; returns the road status at the start of days 1..D."""
    sim = HexudonSimulator(board, TeamConfig(game_id="t", agents=[start]), traffic=traffic)
    sim.initialize_match([0])
    out = []
    for steps in board.day_steps:
        assert sim.simulate_day([[-steps]]).valid
        out.append(dict(sim.traffics))
    return out


def ext(*days: dict[int, float], teams: int = 1) -> ExtTraffic:
    return ExtTraffic(teams=teams, ext=tuple(days))


# --- simulator rule ---------------------------------------------------------------------------------

def test_cell_with_outside_load_only_changes_status():
    """Our agent never touches the road; the outside load alone must jam it (R-013)."""
    after = wait_match(small_board(), 0, ext({ROAD_A: 2.5}, {ROAD_B: 9.0}))
    assert after[0] == {ROAD_A: CONGESTED}
    assert after[1] == {ROAD_A: CONGESTED, ROAD_B: JAMMED}


def test_without_traffic_block_nothing_changes():
    assert wait_match(small_board(), 0, None) == [{}, {}, {}, {}]
    assert wait_match(small_board(), 0, ExtTraffic()) == [{}, {}, {}, {}]


def test_window_is_two_days_and_day_two_uses_day_one_only():
    after = wait_match(small_board(), 0, ext({ROAD_A: 1.0}, {ROAD_A: 1.5}, {}, {}))
    assert after[0][ROAD_A] == SMOOTH        # day 1: day 0 only (1.0 < 2)
    assert after[1][ROAD_A] == CONGESTED     # day 2: 1.0 + 1.5, summed and not averaged
    assert after[2][ROAD_A] == SMOOTH        # day 3: 1.5 + 0, day 0 has left the window
    assert ROAD_A not in after[3]            # nothing in the window any more


@pytest.mark.parametrize("load, status", [(1.999, SMOOTH), (2.0, CONGESTED), (3.999, CONGESTED), (4.0, JAMMED)])
def test_threshold_boundaries(load, status):
    assert wait_match(small_board(days=1), 0, ext({ROAD_A: load}))[0][ROAD_A] == status


def test_team_count_divides_our_stays_only():
    board = small_board(days=1)
    # Parked on the road for the whole day: 10 stays.
    assert wait_match(board, ROAD_A, None)[0][ROAD_A] == JAMMED                       # 10 / 1
    assert wait_match(board, ROAD_A, ext(teams=5))[0][ROAD_A] == CONGESTED            # 10 / 5 = 2
    assert wait_match(board, ROAD_A, ext({ROAD_A: 2.0}, teams=5))[0][ROAD_A] == JAMMED   # 2 + 2, ext undivided
    assert wait_match(board, ROAD_A, ext(teams=46))[0][ROAD_A] == SMOOTH              # 10 / 46
    # No outside load is not "always smooth": two days parked reach the busy threshold of 1.
    quiet = wait_match(small_board(days=2, busy=1, jammed=9), ROAD_A, ext(teams=10))
    assert quiet[0][ROAD_A] == CONGESTED


def test_team_count_never_comes_from_board_players():
    board = small_board(days=1)
    board.players = 46
    assert wait_match(board, ROAD_A, None)[0][ROAD_A] == JAMMED


def test_new_match_forgets_history_and_table_is_not_mutated():
    board = small_board()
    table = ext({ROAD_A: 2.5}, {ROAD_A: 0.1})
    before = json.dumps([sorted(d.items()) for d in table.ext])
    sim = HexudonSimulator(board, TeamConfig(game_id="t", agents=[ROAD_B]), traffic=table)
    runs = []
    for _ in range(2):
        sim.initialize_match([0])
        day = []
        for steps in board.day_steps:
            sim.simulate_day([[-steps]])
            day.append(dict(sim.traffics))
        runs.append(day)
    assert runs[0] == runs[1]
    assert json.dumps([sorted(d.items()) for d in table.ext]) == before


def test_day_result_counts_next_day_road_status():
    board = small_board(days=1)
    sim = HexudonSimulator(board, TeamConfig(game_id="t", agents=[0]), traffic=ext({ROAD_A: 2.0, ROAD_B: 5.0}))
    sim.initialize_match([0])
    res = sim.simulate_day([[-10]])
    assert (res.congested_next, res.jammed_next) == (1, 1)


@pytest.mark.parametrize("bad", [
    ext({ROAD_A: -0.1}), ext({ROAD_A: math.nan}), ext({ROAD_A: math.inf}), ext({0: 1.0}), ext({999: 1.0}),
    ext(*([{}] * 5)), ext(teams=0),
])
def test_invalid_table_is_rejected(bad):
    with pytest.raises(ValueError):
        HexudonSimulator(small_board(), traffic=bad)


def test_from_dict_reads_dense_rows_and_rejects_ragged_ones():
    t = ExtTraffic.from_dict({"teams": 46, "scenario": "mid", "base_map": "X", "cells": [ROAD_A, ROAD_B],
                              "ext": [[1.5, 0], [0, 0.25]]})
    assert (t.teams, t.scenario, t.base_map) == (46, "mid", "X")
    assert t.ext == ({ROAD_A: 1.5}, {ROAD_B: 0.25})
    assert t.load(1, ROAD_B) == 0.25 and t.load(-1, ROAD_A) == 0.0 and t.load(7, ROAD_A) == 0.0
    with pytest.raises(ValueError):
        ExtTraffic.from_dict({"cells": [ROAD_A, ROAD_B], "ext": [[1.0]]})


# --- old sets keep their meaning --------------------------------------------------------------------

def test_old_sets_have_no_traffic_and_keep_their_fingerprint():
    ref = json.loads((ROOT / "experiments/E019_mobile_start/results/dev__planner_e019_mstart.json").read_text("utf-8"))
    _, fingerprint, _ = load_set("dev")
    assert fingerprint == ref["set_fingerprint"]
    for name in ("dev", "practice", "mock"):
        assert load_traffic(name) == {}


@pytest.mark.parametrize("name", ["DEV_A01", "DEV_A19", "DEV_B07", "DEV_S03"])
def test_greedy_scores_on_dev_match_the_stored_results(name):
    """Scores of a deterministic solver must equal the results saved before this change (R-012: validity
    and the three criteria, never the wall clock)."""
    ref = json.loads((ROOT / "experiments/E003c_fuel_aware_paths/results/dev__greedy_sf.json").read_text("utf-8"))
    want = next(r for r in ref["records"] if r["instance"] == name)
    (_, board, team), = load_set("dev", name)[0]
    got = _run_one("greedy", name, board, team, ref["params"], None, bounds(board, team), False)
    assert [got[k] for k in ("valid", "distinct", "cumulative", "servings")] == \
           [want[k] for k in ("valid", "distinct", "cumulative", "servings")]
    assert "scenario" not in got


# --- noise generator --------------------------------------------------------------------------------

def base_payload(name: str) -> dict:
    return json.loads((SETS["dev"] / f"{name}.json").read_text("utf-8"))


def test_fields_are_scaled_to_mean_one_before_mixing():
    """R-011: structure and noise share one scale, so r is the real share of the random part."""
    data = base_payload("DEV_A01")["data"]
    S = structure_field(data)
    assert sum(S.values()) / len(S) == pytest.approx(1.0)
    assert min(S.values()) == 0.0            # some road cells lie on no structural route
    shape, w, info = shape_field(data, "DEV_A01")
    assert PARAMS["r_range"][0] <= info["r"] <= PARAMS["r_range"][1]
    mean_w = sum(sum(day.values()) for day in w) / (len(w) * len(w[0]))
    assert mean_w == pytest.approx(1.0)      # (1 - r) * 1 + r * ((1 - h) * 1 + h * 1)


def test_hotspot_away_from_every_route_is_heavy():
    """A hotspot centred on a road cell no structural route uses still gets a weight far above the
    map average on its days: the random part is not a decoration on top of the structure."""
    data = base_payload("DEV_A01")["data"]
    S = structure_field(data)
    found = 0
    for i in range(200):
        _, w, info = shape_field(data, f"fixture{i}")
        for p in info["placements"]:
            if S[p["centre"]] == 0.0:
                found += 1
                for d in range(p["days"][0], p["days"][1] + 1):
                    assert w[d][p["centre"]] > 2.0
        if found >= 5:
            break
    assert found >= 5


def test_levels_share_one_shape():
    """R-015: light, mid and heavy of a map differ only by one factor."""
    data = base_payload("DEV_B03")["data"]
    blocks = {s: make_traffic(data, "DEV_B03", s) for s in ("light", "mid", "heavy")}
    assert blocks["light"][0]["cells"] == blocks["heavy"][0]["cells"]
    levels = {s: st["level"] for s, (_, st) in blocks.items()}
    assert levels["light"] < levels["mid"] < levels["heavy"]
    shape, _, _ = shape_field(data, "DEV_B03")
    cells = blocks["mid"][0]["cells"]
    for s, (block, _) in blocks.items():
        for d, row in enumerate(block["ext"]):
            for c, v in zip(cells, row):
                assert v == pytest.approx(levels[s] * shape[d][c], abs=1e-3)


def test_generation_is_reproducible_byte_for_byte():
    payload = base_payload("DEV_A05")
    a = json.dumps(make_variant(payload, "X", "heavy"), separators=(",", ":"))
    b = json.dumps(make_variant(payload, "X", "heavy"), separators=(",", ":"))
    assert a == b


def test_quiet_has_teams_but_no_outside_load():
    v = make_variant(base_payload("DEV_A05"), "X", "quiet")
    assert v["data"]["traffic"]["ext"] == [] and v["data"]["traffic"]["teams"] == PARAMS["teams"]
    assert v["data"]["players"] == PARAMS["teams"]
    assert v["metadata"]["target"] is None


def test_busy_rate_definition():
    table = [{1: 1.0, 2: 3.0}, {1: 1.0, 2: 0.0}, {1: 0.0, 2: 0.0}]
    assert window(table, 0, 1) == 0.0 and window(table, 1, 1) == 1.0 and window(table, 2, 1) == 2.0
    # days t = 1, 2 over cells 1, 2: loads 1, 3, 2, 3 -> three of four reach 2, two reach 3
    assert busy_rate(table, [1, 2], 2) == 0.75
    assert busy_rate(table, [1, 2], 3) == 0.5


# --- the dev_tr set ---------------------------------------------------------------------------------

def dev_tr_files() -> list[Path]:
    return sorted(SETS["dev_tr"].glob("*.json"))


def test_dev_tr_is_48_maps_times_4_scenarios_and_nothing_is_deduplicated():
    loaded, fingerprint, skipped = load_set("dev_tr")
    assert len(loaded) == 192 and skipped == []
    assert fingerprint != load_set("dev")[1]
    tables = load_traffic("dev_tr")
    assert set(tables) == {name for name, _, _ in loaded}
    by_scenario = {s: sum(1 for t in tables.values() if t.scenario == s) for s in SCENARIOS}
    assert by_scenario == {s: 48 for s in SCENARIOS}
    for name, board, _ in loaded:
        assert board.players == PARAMS["teams"]
        assert not hasattr(board, "traffic")
        tables[name].validate(board)


def test_dev_tr_reaches_the_target_busy_rate_on_every_map():
    for f in dev_tr_files():
        meta = json.loads(f.read_text("utf-8"))["metadata"]
        if meta["target"] is None:
            continue
        assert abs(meta["busy_rate_upper"] - meta["target"]) <= TOLERANCE, f.name
        assert meta["jam_rate_upper"] <= meta["busy_rate_upper"]


@pytest.mark.parametrize("base, scenario", [("DEV_A01", "light"), ("DEV_A22", "heavy"), ("DEV_B07", "mid")])
def test_stored_rate_is_the_rate_of_the_stored_table(base, scenario):
    """Recompute the calibrated rate from the file itself, without our own agents."""
    payload = json.loads((SETS["dev_tr"] / f"DEVTR{base[3:]}_{scenario}.json").read_text("utf-8"))
    table = ExtTraffic.from_dict(payload["data"]["traffic"])
    _, w, _ = shape_field(payload["data"], base)
    rate = busy_rate(list(table.ext), upper_half(w), payload["data"]["busyThreshold"])
    assert rate == pytest.approx(payload["metadata"]["busy_rate_upper"], abs=1e-4)
    assert abs(rate - SCENARIOS[scenario]) <= TOLERANCE


@pytest.mark.parametrize("base", ["DEV_A03", "DEV_B11"])
def test_dev_tr_files_are_what_the_generator_makes(base):
    for scenario in SCENARIOS:
        name = f"DEVTR{base[3:]}_{scenario}"
        made = json.dumps(make_variant(base_payload(base), name, scenario), separators=(",", ":"))
        assert made == (SETS["dev_tr"] / f"{name}.json").read_text("utf-8")


def test_changing_the_table_changes_the_fingerprint(tmp_path, monkeypatch):
    """R-013: two variants of one map must stay two instances, and the set fingerprint must follow ext."""
    base = base_payload("DEV_B01")
    for scenario in ("light", "heavy"):
        v = make_variant(base, f"V_{scenario}", scenario)
        (tmp_path / f"V_{scenario}.json").write_text(json.dumps(v), encoding="utf-8")
    monkeypatch.setitem(instances.SETS, "tmp", tmp_path)
    loaded, fp1, skipped = load_set("tmp")
    assert len(loaded) == 2 and skipped == []
    v = json.loads((tmp_path / "V_heavy.json").read_text("utf-8"))
    v["data"]["traffic"]["ext"][0][0] += 0.5
    (tmp_path / "V_heavy.json").write_text(json.dumps(v), encoding="utf-8")
    assert load_set("tmp")[1] != fp1


# --- from the file to the simulator, and never to the solver ----------------------------------------

class Spy(BaseSolver):
    """Waits all day and keeps everything it was given."""

    def __init__(self):
        super().__init__("spy")
        self.seen = []

    def select_agent_types(self, board, initial_agents):
        self.seen.append((board, initial_agents))
        return [0] * len(initial_agents)

    def solve_day(self, day, day_state, board, team_config):
        self.seen.append((day_state, board, team_config))
        return [[-board.day_steps[day]] for _ in day_state.agents]


def holds_table(obj, depth: int = 0) -> bool:
    if isinstance(obj, ExtTraffic):
        return True
    if depth > 6 or isinstance(obj, (str, int, float, bool, type(None))):
        return False
    if isinstance(obj, dict):
        return any(holds_table(v, depth + 1) for v in list(obj.keys()) + list(obj.values()))
    if isinstance(obj, (list, tuple, set)):
        return any(holds_table(v, depth + 1) for v in obj)
    return any(holds_table(v, depth + 1) for v in vars(obj).values()) if hasattr(obj, "__dict__") else False


def test_solver_gets_road_status_but_never_the_table():
    (name, board, team), = load_set("dev_tr", "DEVTR_B07_heavy")[0]
    table = load_traffic("dev_tr")[name]
    spy = Spy()
    res = LabRunner.run_offline(spy, board, team, traffic=table)
    assert res.valid
    assert not holds_table(spy.seen)
    states = [s[0] for s in spy.seen[1:]]
    assert states[0].traffics == {}                                  # day 0 is smooth
    assert any(t != SMOOTH for t in states[1].traffics.values())     # day 1 shows the outside load
    # Nobody moved, so the status the solver saw is exactly the table against the thresholds.
    for t, state in enumerate(states[1:], start=1):
        for c, status in state.traffics.items():
            load = window(list(table.ext), t, c)
            want = SMOOTH if load < board.busy_threshold else CONGESTED if load < board.jammed_threshold else JAMMED
            assert status == want


def test_benchmark_passes_each_instance_its_own_table():
    loaded, fingerprint, _ = load_set("dev_tr")
    picked = [i for i in loaded if i[0] in ("DEVTR_B07_quiet", "DEVTR_B07_heavy")]
    tables = load_traffic("dev_tr")
    for jobs in (1, 2):
        result = run_benchmark("wait", picked, "dev_tr", fingerprint, jobs=jobs, traffic=tables)
        recs = {r["instance"]: r for r in result["records"]}
        assert recs["DEVTR_B07_quiet"]["scenario"] == "quiet" and recs["DEVTR_B07_heavy"]["scenario"] == "heavy"
        assert recs["DEVTR_B07_heavy"]["base_map"] == "DEV_B07" and recs["DEVTR_B07_heavy"]["teams"] == 46
        assert sum(recs["DEVTR_B07_quiet"]["congested_next"]) + sum(recs["DEVTR_B07_quiet"]["jammed_next"]) == 0
        assert sum(recs["DEVTR_B07_heavy"]["congested_next"]) > 0


def test_first_day_is_the_same_in_every_scenario():
    """Control: the outside load starts to act on day 1, so day 0 cannot differ between scenarios."""
    tables = load_traffic("dev_tr")
    first = []
    for scenario in SCENARIOS:
        (name, board, team), = load_set("dev_tr", f"DEVTR_B03_{scenario}")[0]
        solver = make_solver("greedy", refuel_policy="need", path_metric="steps_fuel")
        res = LabRunner.run_offline(solver, board, team, traffic=tables[name])
        assert res.valid
        d0 = res.day_results[0]
        first.append((d0.actions, d0.servings_collected_today, sorted(d0.brands_collected_today)))
    assert all(f == first[0] for f in first)


def test_compare_reports_each_scenario_separately():
    def result(servings):
        return {"set": "dev_tr", "set_fingerprint": "x", "solver": "s",
                "records": [{"instance": n, "valid": True, "distinct": 1, "cumulative": 1, "servings": v,
                             "runtime_max_day": 0.1} for n, v in servings.items()]}
    base = result({"M1_quiet": 100, "M2_quiet": 100, "M1_heavy": 100, "M2_heavy": 100})
    cand = result({"M1_quiet": 110, "M2_quiet": 110, "M1_heavy": 90, "M2_heavy": 100})
    groups = {n: n.split("_")[1] for n in ("M1_quiet", "M2_quiet", "M1_heavy", "M2_heavy")}
    c = compare(base, cand, groups=groups)
    assert c["strata"] == {"heavy": (0, 1, 1), "quiet": (2, 0, 0)}
    assert c["strata_servings"]["quiet"] == pytest.approx(0.10)
    assert c["strata_servings"]["heavy"] == pytest.approx(-0.05)
