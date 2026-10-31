#!/usr/bin/env python3
"""Generate the frozen dev and holdout instance sets into data/instances/.

python scripts/gen_instances.py                    # writes missing files, never overwrites
python scripts/gen_instances.py --replace dev      # delete and regenerate a whole set

Official-like instances are stratified over the factors that drive scores: fuel bin × agents × brands
(see src/lab/generator.py). The sets are committed to git. Replacing one changes what every past
result was measured on, so do it only with a line in the "Thay đổi bộ đề" table of experiments/README.md.
"""

from __future__ import annotations
import sys
import json
import argparse
import itertools
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.lab.generator import generate, GENERATOR_VERSION, FUEL_BINS
from src.lab.instances import SETS

STRATA = list(itertools.product(range(len(FUEL_BINS)), [4, 5, 6], [15, 20]))   # 18 cells


def plan(set_name: str):
    """Yield (name, profile, seed, pins)."""
    if set_name == "dev":
        reps, seed0, stress = 2, 1, range(1, 13)
    else:
        reps, seed0, stress = 1, 1001, range(1001, 1013)
    i = 0
    for rep in range(reps):
        for fuel_bin, agents, brands in STRATA:
            i += 1
            yield (f"{'DEV' if set_name == 'dev' else 'HO'}_O{i:02d}", "official", seed0 + rep,
                   {"fuel_bin": fuel_bin, "agents": agents, "brands": brands})
    for j, seed in enumerate(stress, 1):
        yield f"{'DEV' if set_name == 'dev' else 'HO'}_S{j:02d}", "stress", seed, {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="append", choices=["dev", "holdout"], default=[],
                    help="delete and regenerate this set")
    a = ap.parse_args()
    for set_name in ("dev", "holdout"):
        out_dir = SETS[set_name]
        out_dir.mkdir(parents=True, exist_ok=True)
        if set_name in a.replace:
            for f in out_dir.glob("*.json"):
                f.unlink()
        for name, profile, seed, pins in plan(set_name):
            path = out_dir / f"{name}.json"
            if path.exists():
                continue
            data = generate(profile, seed, **pins)
            payload = {"id": data["game_id"], "name": name, "data": data,
                       "metadata": {"profile": profile, "seed": seed, "pins": pins,
                                    "generator_version": GENERATOR_VERSION}}
            path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            m = data["map"]
            print(f"{set_name:8s} {name}  {m['width']}x{m['height']}  days={len(data['daySteps'])} "
                  f"agents={len(data['teams'][0]['agents'])} spots={len(data['spots'])} "
                  f"brands={len({s['brand'] for s in data['spots']})} fuel={data['fuelLimits']}")


if __name__ == "__main__":
    main()
