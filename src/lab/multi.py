"""Several teams on one board (E007): each team plays its own simulator (its own agents and stocks), and
road traffic is summed over every team and divided by the number of teams, as in a real match
(docs/official problem statement, "Các ô đường và lưu lượng giao thông"; context/rules.md §6).

Teams interact only through that traffic. Each solver sees the shared traffic in its day state, like the
server's `traffics`, and keeps whatever road history it records itself.
"""

from __future__ import annotations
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


def run_match(board: BoardConfig, team: TeamConfig, solvers: Sequence[BaseSolver],
              n_teams: Optional[int] = None) -> list[SimulationMatchResult]:
    """Play one match with one team per solver, all from the same start cells; results in solver order.
    n_teams > len(solvers) adds that many minus len(solvers) idle teams to the traffic divisor.
    A team whose plan is invalid on a day waits that day (as the server plays a day without a valid plan)."""
    sims = []
    for s in solvers:
        sim = HexudonSimulator(board, team)
        sim.initialize_match(s.select_agent_types(board, team.agents))
        sims.append(sim)
    for day in range(len(board.day_steps)):
        for s, sim in zip(solvers, sims):
            state = sim.get_day_state()
            try:
                actions = s.solve_day(day, state, board, team)
            except Exception:
                actions = None
            res = sim.simulate_day(actions) if actions is not None else None
            if res is None or not res.valid:
                if res is not None:  # an invalid plan leaves the day open; drop its record, then wait
                    sim.day_results.pop()
                sim.simulate_day([[-board.day_steps[day]] for _ in state.agents])
        if day + 1 < len(board.day_steps):
            traffic = shared_traffic(board, sims, day + 1, n_teams)
            for sim in sims:
                sim.traffics = dict(traffic)
    return [sim.get_match_result() for sim in sims]
