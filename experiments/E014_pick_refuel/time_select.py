"""E014: time of the refuel-agent choice (select_agent_types) on practice + mock, run serially."""
import sys, time
sys.path.insert(0, '.')
from src.lab.instances import load_set
from src.solvers import make_solver

worst = 0.0
for set_name in ("practice", "mock"):
    for name, board, team in load_set(set_name)[0]:
        s = make_solver("planner", iterations=200, depot=True, rescue=True, guard=True, depot_lam=True, beam=200,
                        pick_refuel=True)
        t0 = time.perf_counter()
        types = s.select_agent_types(board, team.agents)
        secs = time.perf_counter() - t0
        limit = board.agent_selection_time_limit or 30.0
        worst = max(worst, secs / limit)
        print(f"{set_name} {name}: {secs:.1f}s of {limit:.0f}s, types {types}")
print(f"worst fraction of the selection window: {worst:.3f}")
