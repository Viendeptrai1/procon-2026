#!/usr/bin/env python3
"""Generate the frozen dev and holdout instance sets into data/instances/.

python scripts/gen_instances.py            # writes any missing files, never overwrites
python scripts/gen_instances.py --force    # regenerate dev; holdout still needs --force-holdout

The sets are committed to git. Regenerating them changes what every past result was measured on,
so do it only together with a note in experiments/README.md.
"""

from __future__ import annotations
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.lab.generator import generate, GENERATOR_VERSION
from src.lab.instances import SETS

# (set, name prefix, profile, seeds)
PLAN = [
    ("dev", "DEV_P", "practice", range(1, 13)),
    ("dev", "DEV_R", "rules", range(1, 13)),
    ("holdout", "HO_P", "practice", range(1001, 1013)),
    ("holdout", "HO_R", "rules", range(1001, 1013)),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="overwrite dev instances")
    ap.add_argument("--force-holdout", action="store_true", help="overwrite holdout instances")
    a = ap.parse_args()
    for set_name, prefix, profile, seeds in PLAN:
        out_dir = SETS[set_name]
        out_dir.mkdir(parents=True, exist_ok=True)
        force = a.force_holdout if set_name == "holdout" else a.force
        for i, seed in enumerate(seeds, 1):
            name = f"{prefix}{i:02d}"
            path = out_dir / f"{name}.json"
            if path.exists() and not force:
                continue
            data = generate(profile, seed)
            payload = {"id": data["game_id"], "name": name, "data": data,
                       "metadata": {"profile": profile, "seed": seed, "generator_version": GENERATOR_VERSION}}
            path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            m = data["map"]
            print(f"{set_name:8s} {name}  {m['width']}x{m['height']}  days={len(data['daySteps'])} "
                  f"agents={len(data['teams'][0]['agents'])} spots={len(data['spots'])} "
                  f"brands={len({s['brand'] for s in data['spots']})} fuel={data['fuelLimits']}")


if __name__ == "__main__":
    main()
