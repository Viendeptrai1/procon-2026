"""Display-only helpers: scores and stored benchmark records are not changed."""
import math


def format_eta(seconds):
    if seconds is None or not math.isfinite(seconds):
        return '?'
    seconds = max(0, int(round(seconds)))
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f'{hours}h{minutes:02d}m{seconds:02d}s'


def goal_bounds(solver, params, instances, seed=0):
    """Loose match ceiling for the selected fleet, not a claimed attainable optimum."""
    from src.solvers import make_solver
    kw = dict(params)
    kw.setdefault('seed', seed)
    result = {}
    for name, board, team in instances:
        roles = make_solver(solver, **kw).select_agent_types(board, team.agents)
        patrols = sum(int(role) == 0 for role in roles)
        days = len(board.day_steps)
        brands = len({spot.brand for spot in board.spots})
        servings_per_day = sum(min(spot.max_stocks, patrols) for spot in board.spots)
        result[name] = (brands, days * brands, days * servings_per_day)
    return result


def format_progress(label, completed, total, record, goal, eta):
    score = tuple(record[k] for k in ('distinct', 'cumulative', 'servings'))
    remaining = tuple(bound - value for bound, value in zip(goal, score))
    triple = lambda values: '/'.join(str(v) for v in values)
    return (f'{label} {completed}/{total} {record["instance"]}: valid={record["valid"]}'
            f' | score={triple(score)} | goal_bound={triple(goal)}'
            f' | remaining={triple(remaining)} | ETA={format_eta(eta)}')
