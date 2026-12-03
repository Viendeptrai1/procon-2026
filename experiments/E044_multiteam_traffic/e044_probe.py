"""E044: champion v5.0 in multi-team matches with shared traffic, our team in `multi` vs `self` traffic mode.

One Modal container (4 cores, the cpp image of src/lab/modal_bench.py) plays one whole match with
src/lab/multi.py::run_match. The field is fixed; only our team's traffic_mode changes between arms.

    MODAL_PROFILE=hzkhalid02 python3 experiments/E044_multiteam_traffic/e044_probe.py --stage official
    MODAL_PROFILE=hzkhalid02 python3 experiments/E044_multiteam_traffic/e044_probe.py --stage tight

Writes results/<stage>_<scenario>__ours_<mode>.json in the bench format, so `run_lab.py compare` reads them,
plus results/<stage>_raw.json with every team's score.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve()
# Locally the repo root is two levels up; in the Modal container the script sits alone in /root.
ROOT = _HERE.parents[2] if len(_HERE.parents) > 2 else _HERE.parent
sys.path.insert(0, str(ROOT))

import modal  # noqa: E402

from src.lab.modal_bench import cpp_image  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
app = modal.App("hexudon-e044")

# Our team first; the field is the same in every arm.
OURS_SEED = 0
FIELD = [
    ("cpp_planner", {"seed": 11, "traffic_mode": "multi", "threads": 8}),
    ("cpp_planner", {"seed": 12, "traffic_mode": "multi", "threads": 8}),
    ("planner", {"iterations": 200, "depot": True, "rescue": True, "guard": True, "depot_lam": True, "beam": 200,
                 "starts": "0:0,0.5:0,0:1,0:0m", "rollout": 40, "admit": 1.25, "mobile_gate": 1.3, "complete": 8}),
]
MODES = ("multi", "self")
# scenario -> traffic divisor (None: one per playing team). N8 = the same 4 playing teams + 4 idle teams.
SCENARIOS = {"N4": None, "N8": 8}
STAGES = {
    "official": [("practice", None, "PR"), ("mock", ("Q02", "Q05", "Q11", "Q18"), "MK"), ("practice_m28", None, "M28")],
    "tight": [("tight_dev", None, "TD")],
}


@app.function(image=cpp_image, cpu=(4.0, 4.0), memory=2048, timeout=3600, retries=1)
def play(task: tuple) -> dict:
    from src.lab.multi import run_match
    from src.solvers import make_solver

    label, board, team, scenario, mode = task
    t0 = time.time()
    solvers = [make_solver("cpp_planner", seed=OURS_SEED, traffic_mode=mode, threads=8)]
    solvers += [make_solver(name, **params) for name, params in FIELD]
    results = run_match(board, team, solvers, n_teams=SCENARIOS[scenario])
    teams = []
    for s, r in zip(solvers, results):
        teams.append({
            "valid": r.valid, "error": r.error_message or "",
            "distinct": r.score.distinct_types, "cumulative": r.score.cumulative_daily_types,
            "servings": r.score.total_servings,
            "runtime_max_day": round(max((d.day_duration_sec for d in r.day_results), default=0.0), 4),
            "fallback_days": getattr(s, "fallback_days", None), "capped_days": getattr(s, "capped_days", None),
            "daily": [[len(d.brands_collected_today), d.servings_collected_today] for d in r.day_results],
        })
    return {"instance": label, "scenario": scenario, "mode": mode, "teams": teams,
            "brands_total": len({sp.brand for sp in board.spots}), "days": len(board.day_steps),
            "wall": round(time.time() - t0, 1)}


def _instances(stage: str):
    from src.lab.instances import load_set
    out, fps = [], []
    for set_name, only, prefix in STAGES[stage]:
        inst, fp, _ = load_set(set_name)
        fps.append(fp)
        for name, board, team in inst:
            if only is None or name in only:
                out.append((f"{prefix}_{name}", board, team))
    return out, hashlib.sha256("|".join(fps).encode()).hexdigest()[:16]


def main() -> None:
    from src.lab.benchmark import git_fingerprint
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=sorted(STAGES), required=True)
    ap.add_argument("--limit", type=int, default=0, help="smoke test: run only the first N matches, write nothing")
    args = ap.parse_args()
    inst, fp = _instances(args.stage)
    tasks = [(label, board, team, sc, mode) for label, board, team in inst for sc in SCENARIOS for mode in MODES]
    if args.limit:
        tasks = tasks[:args.limit]
    print(f"E044 stage {args.stage}: {len(inst)} maps x {len(SCENARIOS)} scenarios x {len(MODES)} modes = {len(tasks)} matches")
    rows = []
    t0 = time.time()
    with app.run():
        for i, row in enumerate(play.map(tasks), 1):
            rows.append(row)
            print(f"  {i}/{len(tasks)} {row['instance']} {row['scenario']} {row['mode']}: ours "
                  f"{row['teams'][0]['distinct']}/{row['teams'][0]['cumulative']}/{row['teams'][0]['servings']} "
                  f"({row['wall']}s)", flush=True)
    if args.limit:
        print(f"smoke test done in {time.time() - t0:.0f}s wall; nothing written")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    git = git_fingerprint()
    (OUT / f"{args.stage}_raw.json").write_text(json.dumps({"git": git, "field": FIELD, "rows": rows}, indent=1))
    total_wall = sum(r["wall"] for r in rows)
    for sc in SCENARIOS:
        for mode in MODES:
            recs = []
            for r in rows:
                if r["scenario"] != sc or r["mode"] != mode:
                    continue
                o = r["teams"][0]
                recs.append({"instance": r["instance"], "seed": OURS_SEED, "valid": o["valid"], "error": o["error"],
                             "distinct": o["distinct"], "cumulative": o["cumulative"], "servings": o["servings"],
                             "runtime_total": 0.0, "runtime_max_day": o["runtime_max_day"],
                             "brands_total": r["brands_total"], "days": r["days"],
                             "fallback_days": o["fallback_days"], "capped_days": o["capped_days"]})
            recs.sort(key=lambda x: x["instance"])
            doc = {"created": dt.datetime.now().isoformat(timespec="seconds"), "git": git,
                   "set": f"e044_{args.stage}_{sc}", "set_fingerprint": fp, "solver": "cpp_planner",
                   "label": f"ours_{mode}", "params": {"traffic_mode": mode, "threads": 8},
                   "seeds": [OURS_SEED], "records": recs, "partial": False, "runner": "modal"}
            (OUT / f"{args.stage}_{sc}__ours_{mode}.json").write_text(json.dumps(doc, indent=1))
    print(f"done in {time.time() - t0:.0f}s wall; container time {total_wall / 3600:.2f} h "
          f"(~${total_wall * 4 * 0.0000131 + total_wall * 2 * 0.00000222:.2f} at 4 cores + 2 GiB)")


if __name__ == "__main__":
    main()
