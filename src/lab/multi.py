"""Several teams on one board (E007): each team plays its own simulator (its own agents and stocks), and
road traffic is summed over every team and divided by the number of teams, as in a real match
(docs/official problem statement, "Các ô đường và lưu lượng giao thông"; context/rules.md §6).

Teams interact only through that traffic. Each solver sees the shared traffic in its day state, like the
server's `traffics`, and keeps whatever road history it records itself.
"""

from __future__ import annotations
import copy
import time
from typing import Optional, Sequence

from ..core.models import BoardConfig, TeamConfig, TrafficStatus
from ..core.simulator import HexudonSimulator, SimulationMatchResult
from ..solvers.base import BaseSolver


def shared_traffic(board: BoardConfig, sims: Sequence[HexudonSimulator], next_day: int,
                   n_teams: Optional[int] = None) -> dict[int, TrafficStatus]:
    """Tomorrow's road status from every team's road stays of the last two days, divided by the team count.
    n_teams (default: one per simulator) adds idle teams that never move: they only enlarge the divisor, as the
    teams of a real match that do not play (docs/evidence/2026-10-31_live_rehearsal_q18.md)."""
    total: dict[int, int] = {}
    for sim in sims:
        for pos, stays in sim.road_stays.items():
            load = stays[0] if next_day == 1 else stays[next_day - 1] + stays[next_day - 2]
            total[pos] = total.get(pos, 0) + load
    out = {}
    for pos, load in total.items():
        per_team = load / (n_teams or len(sims))
        if per_team < board.busy_threshold:
            out[pos] = TrafficStatus.SMOOTH
        elif per_team < board.jammed_threshold:
            out[pos] = TrafficStatus.CONGESTED
        else:
            out[pos] = TrafficStatus.JAMMED
    return out


def run_match(
    board: BoardConfig,
    team: TeamConfig,
    solvers: Sequence[BaseSolver],
    n_teams: Optional[int] = None,
    *,
    pass_others: bool = False,
    live_board: bool = False,
    oracle_seats: Sequence[int] = (),
) -> list[SimulationMatchResult]:
    """Play one match with one team per solver, all from the same start cells; results in solver order.
    n_teams > len(solvers) adds that many minus len(solvers) idle teams to the traffic divisor.
    pass_others: populate DayState.others with opponent agents (live server format) before each solve_day.
    live_board: present a shallow-copied BoardConfig with is_practice=False and players=n_teams or len(solvers).
    A team whose plan is invalid on a day waits that day (as the server plays a day without a valid plan).
    oracle_seats (E065): those seats plan last each day and get, as solver.exo_next, the other teams' actual road
    stays that tomorrow's traffic will count: perfect knowledge of the rivals' plans, an upper bound for any
    opponent model. Other seats play exactly as without it."""
    eff_board = board
    if live_board:
        eff_board = copy.copy(board)
        eff_board.is_practice = False
        eff_board.players = int(n_teams or len(solvers))
    sims = []
    for s in solvers:
        sim = HexudonSimulator(eff_board, team)
        sim.initialize_match(s.select_agent_types(eff_board, team.agents))
        sims.append(sim)
    for day in range(len(eff_board.day_steps)):
        # Snapshot morning states before any team steps so every team sees simultaneous start-of-day positions.
        morning_states = []
        for idx, sim in enumerate(sims):
            st = sim.get_day_state()
            if pass_others:
                st.others = [
                    {
                        "team_id": j + 1,
                        "agents": [
                            {"kind": int(a.kind), "pos": a.pos, "fuel": a.fuel}
                            for a in other_sim.agents
                        ],
                    }
                    for j, other_sim in enumerate(sims)
                    if j != idx
                ]
            morning_states.append(st)
        order = [i for i in range(len(sims)) if i not in oracle_seats] + [i for i in oracle_seats]
        for i in order:
            s, sim, state = solvers[i], sims[i], morning_states[i]
            if i in oracle_seats:
                loads: dict[int, int] = {}
                for j, other in enumerate(sims):
                    if j == i:
                        continue
                    for pos, stays in other.road_stays.items():
                        v = stays[day] + (stays[day - 1] if day >= 1 else 0)
                        if v:
                            loads[pos] = loads.get(pos, 0) + v
                s.exo_next = (int(n_teams or len(sims)), loads)
            t_solve = time.perf_counter()
            try:
                actions = s.solve_day(day, state, eff_board, team)
            except Exception:
                actions = None
            elapsed = time.perf_counter() - t_solve
            res = sim.simulate_day(actions) if actions is not None else None
            if res is None or not res.valid:
                if res is not None:  # an invalid plan leaves the day open; drop its record, then wait
                    sim.day_results.pop()
                res = sim.simulate_day([[-eff_board.day_steps[day]] for _ in state.agents])
            res.day_duration_sec = elapsed
        if day + 1 < len(eff_board.day_steps):
            traffic = shared_traffic(eff_board, sims, day + 1, n_teams)
            for sim in sims:
                sim.traffics = dict(traffic)
    return [sim.get_match_result() for sim in sims]
