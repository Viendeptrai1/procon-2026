"""E007: does E015c keep its edge over E013 when several teams share the road traffic?
Per instance (tune + practice, seed 0): our team (E015c or E013) against opponents, N = 1, 2, 4, 6 teams."""

E013 = dict(iterations=200, depot=True, rescue=True, guard=True, depot_lam=True, beam=200)
E015C = dict(E013, starts="0:0,0.5:0,0:1", rollout=40, admit=1.25)
GSF = dict(refuel_policy="need", path_metric="steps_fuel")
SCEN = {
    1: [],
    2: [("planner", dict(E013, seed=7))],
    4: [("planner", dict(E013, seed=7)), ("planner", dict(E013, seed=8)), ("greedy", GSF)],
    6: [("planner", dict(E013, seed=7)), ("planner", dict(E015C, seed=9)), ("greedy", GSF), ("greedy", GSF),
        ("planner", dict(E013, seed=10))],
}


def jobs(sets, extra):
    from src.lab.instances import load_set
    out = []
    for S in ("tune", "practice"):
        for n, b, t in load_set(S)[0]:
            for k in SCEN:
                for us in ("E015c", "E013"):
                    out.append((n, b, t, k, us))
    return out


def run(job):
    from src.lab.multi import run_match
    from src.solvers import make_solver
    n, b, t, k, us = job
    ours = make_solver("planner", **dict(E015C if us == "E015c" else E013, seed=0))
    opps = [make_solver(name, **p) for name, p in SCEN[k]]
    res = run_match(b, t, [ours] + opps)
    key = lambda r: (r.score.distinct_types, r.score.cumulative_daily_types, r.score.total_servings)
    return n, k, us, key(res[0]), [key(r) for r in res[1:]]


def report(rows):
    import json
    from math import comb
    json.dump(rows, open("/Users/kotori/Documents/procon/runs/analysis/e007_rows.json", "w"))
    by = {}
    for n, k, us, mine, opp in rows:
        by.setdefault((n, k), {})[us] = (mine, opp)
    for k in sorted({r[1] for r in rows}):
        w = l = t = 0
        s15 = s13 = 0
        rank15 = rank13 = 0
        for (n, kk), d in by.items():
            if kk != k or len(d) < 2:
                continue
            a, b = d["E015c"][0], d["E013"][0]
            w += a > b; l += a < b; t += a == b
            s15 += a[2]; s13 += b[2]
            rank15 += 1 + sum(o > a for o in d["E015c"][1]); rank13 += 1 + sum(o > b for o in d["E013"][1])
        nn = w + l
        p = 1.0 if nn == 0 else min(1.0, 2 * sum(comb(nn, i) for i in range(min(w, l) + 1)) / 2 ** nn)
        cnt = w + l + t
        print(f"N={k}: E015c vs E013 as our team: {w} W / {l} L / {t} T (p {p:.4f}); servings {s15} vs {s13} ({(s15 - s13) / s13:+.2%}); mean rank {rank15 / cnt:.2f} vs {rank13 / cnt:.2f} of {k}")
