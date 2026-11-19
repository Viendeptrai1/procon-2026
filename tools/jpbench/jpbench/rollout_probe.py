"""E035 step 0: how often does the rollout pick a different plan than a strong judge would?

  PYTHONPATH=<repo>:. python3 -m jpbench.rollout_probe --set tune --seeds 0 1 --jobs 30 --out results/rollout_probe.json

The match is played by E033 (E019 + meet=true, rollout as in E019) with no time limit, so it is deterministic.
Every day, every plan that the rollout scores is also scored by:
  A      the quick planner with the rendezvous plan        (rollout_meet=true)
  B      A with 100 rounds and beam 50                       (rollout_meet=true, rollout=100, rollout_beam=50)
  judge  the real E033 planner plays tomorrow (200 rounds, beam 200, its 4 starts + meet, complete 8)
Each score is today + tomorrow, (new brands, brands, servings). For each day with two plans or more:
  agree   the evaluator's pick has the judge's best score (ties count as agreement)
  regret  judge score of the judge's best minus that of the evaluator's pick (servings; C1/C2 counted apart)
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

CH = {"iterations": 200, "depot": True, "rescue": True, "guard": True, "depot_lam": True, "beam": 200,
      "starts": "0:0,0.5:0,0:1,0:0m", "rollout": 40, "admit": 1.25, "mobile_gate": 1.3, "complete": 8}
JUDGE = {k: v for k, v in CH.items() if k not in ("rollout", "admit")}
JUDGE.update(meet=True, rollout=0, time_limit=1e9)
EVALS = {"base": None, "A": {"rollout_meet": True}, "B": {"rollout_meet": True, "rollout": 100, "rollout_beam": 50}}


def _play(args):
    name, seed = args
    from src.lab.runner import LabRunner
    from src.solvers.route_planner import RoutePlannerSolver

    _, board, team = next(i for i in _SET if i[0] == name)
    traffic = _TRAFFIC.get(name)

    class Probe(RoutePlannerSolver):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.probe: list[dict] = []

        def _tomorrow(self, day, sim, board, team_config, seen, score, seed_, t0, total, quick_kw=None):
            if quick_kw is not None:
                return super()._tomorrow(day, sim, board, team_config, seen, score, seed_, t0, total, quick_kw)
            row = {"day": day}
            for key, over in EVALS.items():
                kw = dict(self.quick_kwargs(), time_limit=1e9)
                if over:
                    kw.update(iterations=over.get("rollout", kw["iterations"]))
                    if over.get("rollout_meet"):
                        kw.update(meet=True, starts="0:0")
                    if over.get("rollout_beam"):
                        kw.update(beam=over["rollout_beam"])
                ts = time.perf_counter()
                row[key] = list(super()._tomorrow(day, copy.deepcopy(sim), board, team_config, set(seen), score,
                                                  seed_, t0, None, kw))
                row["t_" + key] = time.perf_counter() - ts
            ts = time.perf_counter()
            jkw = dict(JUDGE)
            row["judge"] = list(super()._tomorrow(day, copy.deepcopy(sim), board, team_config, set(seen), score,
                                                  seed_, t0, None, dict(jkw, iterations=jkw["iterations"])))
            row["t_judge"] = time.perf_counter() - ts
            self.probe.append(row)
            return super()._tomorrow(day, sim, board, team_config, seen, score, seed_, t0, total)

    s = Probe(**CH, meet=True, seed=seed, time_limit=1e9)
    res = LabRunner.run_offline(s, board, team, traffic=traffic)
    return {"instance": name, "seed": seed, "valid": res.valid,
            "score": [res.score.distinct_types, res.score.cumulative_daily_types, res.score.total_servings],
            "rows": s.probe}


_SET = None
_TRAFFIC: dict = {}


def _init(set_name):
    global _SET, _TRAFFIC
    from src.lab.instances import load_set, load_traffic
    _SET = load_set(set_name)[0]
    try:
        _TRAFFIC = load_traffic(set_name)
    except Exception:
        _TRAFFIC = {}


def summarize(results: list[dict]) -> dict:
    out = {k: {"days": 0, "agree": 0, "regret_c12": 0, "regret_c3": 0.0} for k in EVALS}
    times = {k: 0.0 for k in list(EVALS) + ["judge"]}
    calls = 0
    for r in results:
        days: dict[int, list] = {}
        for row in r["rows"]:
            days.setdefault(row["day"], []).append(row)
            calls += 1
            for k in times:
                times[k] += row["t_" + k]
        for d, rows in days.items():
            if len(rows) < 2:
                continue
            jbest = max(tuple(x["judge"]) for x in rows)
            for k in EVALS:
                pick = rows[0]
                for x in rows[1:]:  # the solver keeps the first strictly better score
                    if tuple(x[k]) > tuple(pick[k]):
                        pick = x
                j = tuple(pick["judge"])
                o = out[k]
                o["days"] += 1
                o["agree"] += j == jbest
                if j[:2] < jbest[:2]:
                    o["regret_c12"] += 1
                elif j[:2] == jbest[:2]:
                    o["regret_c3"] += jbest[2] - j[2]
    for k, o in out.items():
        o["agree_rate"] = o["agree"] / max(1, o["days"])
        o["regret_c3_per_day"] = o["regret_c3"] / max(1, o["days"])
    return {"evaluators": out, "seconds_per_call": {k: v / max(1, calls) for k, v in times.items()}, "calls": calls}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="tune")
    ap.add_argument("--seeds", nargs="+", type=int, default=[0])
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--out", default="results/rollout_probe.json")
    a = ap.parse_args()
    _init(a.set)
    names = [i[0] for i in _SET]
    tasks = [(n, s) for n in names for s in a.seeds]
    print(f"[probe] set={a.set} instances={len(names)} seeds={a.seeds} matches={len(tasks)} jobs={a.jobs}", flush=True)
    results, t0 = [], time.time()
    with ProcessPoolExecutor(max_workers=a.jobs, initializer=_init, initargs=(a.set,)) as ex:
        futs = {ex.submit(_play, t): t for t in tasks}
        for k, f in enumerate(as_completed(futs), 1):
            try:
                r = f.result()
            except Exception as e:  # keep going: one broken match must not lose the others
                n, s = futs[f]
                print(f"[probe] FAIL {n} s{s}: {e!r}", flush=True)
                continue
            results.append(r)
            print(f"[probe] {time.strftime('%H:%M:%S')} [{k}/{len(tasks)}] {r['instance']} s{r['seed']} "
                  f"valid={r['valid']} score={r['score']} days_scored={len(r['rows'])} "
                  f"elapsed={time.time() - t0:.0f}s", flush=True)
    summ = summarize(results)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"set": a.set, "seeds": a.seeds, "summary": summ, "results": results}, f)
    print(json.dumps(summ, indent=1))
    print(f"[probe] wrote {a.out}")


if __name__ == "__main__":
    main()
