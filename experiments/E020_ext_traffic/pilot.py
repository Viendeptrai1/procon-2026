#!/usr/bin/env python3
"""E020 pilot: E013 and E019 on 12 dev maps under the 4 traffic scenarios, solver seed 0.

    python experiments/E020_ext_traffic/pilot.py [--jobs 2]

A pilot, not the full measurement: one solver seed and a quarter of the maps, picked to cover the fuel
bins and agent counts of tier A and the fuel range of tier B. Run `bench --set dev_tr --seeds 0,1,2` for
the full table. Results go to experiments/E020_ext_traffic/results/pilot__<label>.json.
"""

from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.lab.benchmark import run_benchmark, summary_line
from src.lab.instances import load_set, load_traffic

MAPS = ["A01", "A06", "A09", "A12", "A15", "A18", "A20", "A27", "B01", "B04", "B07", "B10"]
E013 = {"iterations": 200, "depot": True, "rescue": True, "guard": True, "depot_lam": True, "beam": 200}
E019 = dict(E013, starts="0:0,0.5:0,0:1,0:0m", rollout=40, admit=1.25, mobile_gate=1.3, complete=8)
SOLVERS = {"planner_rr200_depot_guard_lam_beam": E013, "planner_e019_mstart": E019}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    loaded, fingerprint, _ = load_set("dev_tr")
    picked = [i for i in loaded if i[0].split("_")[1] in MAPS]
    tables = load_traffic("dev_tr")
    out = Path(__file__).resolve().parent / "results"
    out.mkdir(exist_ok=True)
    for label, params in SOLVERS.items():
        result = run_benchmark("planner", picked, "dev_tr", fingerprint, params=params, seeds=[0],
                               jobs=a.jobs, label=label, traffic=tables)
        result["label"] = label
        result["pilot_maps"] = MAPS
        (out / f"pilot__{label}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(summary_line(result), flush=True)


if __name__ == "__main__":
    main()
