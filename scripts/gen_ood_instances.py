#!/usr/bin/env python3
"""Generate independent out-of-distribution (OOD) benchmark sets into data/instances/.

Creates two completely disjoint sets (40 maps each, 10 per structural family):
  - `ood_dev`    (seed base 20001): open development & diagnosis set (OD_CH/CL/EX/AR01..10)
  - `ood_sealed` (seed base 30001): sealed blind verification set   (OS_CH/CL/EX/AR01..10)

Never touches existing frozen sets (`dev`, `holdout`, `final`, `tight_dev`, `tight_ho`, etc.).

Usage:
  python3 scripts/gen_ood_instances.py
  python3 scripts/gen_ood_instances.py --replace ood_dev
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.lab.instances import SETS
from src.lab.ood_generator import OOD_GENERATOR_VERSION, generate_ood

OOD_SETS = {
    "ood_dev": ("OD", 20001, 10),
    "ood_sealed": ("OS", 30001, 10),
}

FAMILY_SPECS = (
    ("chokepoint", "CH", 0),
    ("clustered", "CL", 100),
    ("extreme", "EX", 200),
    ("arena", "AR", 300),
)


def plan_ood(set_name: str):
    tag, seed0, per_family = OOD_SETS[set_name]
    for family, ftag, offset in FAMILY_SPECS:
        for i in range(per_family):
            name = f"{tag}_{ftag}{i + 1:02d}"
            seed = seed0 + offset + i
            variant = i if family == "extreme" else 0
            yield name, family, seed, variant


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="append", choices=sorted(OOD_SETS), default=[],
                    help="delete and regenerate this OOD set")
    args = ap.parse_args()

    for set_name in OOD_SETS:
        out_dir = SETS[set_name]
        out_dir.mkdir(parents=True, exist_ok=True)
        if set_name in args.replace:
            for f in out_dir.glob("*.json"):
                f.unlink()
        for name, family, seed, variant in plan_ood(set_name):
            path = out_dir / f"{name}.json"
            if path.exists():
                continue
            data = generate_ood(family, seed, variant=variant)
            payload = {
                "id": data["game_id"],
                "name": name,
                "data": data,
                "metadata": {
                    "family": family,
                    "seed": seed,
                    "variant": variant,
                    "ood_generator_version": OOD_GENERATOR_VERSION,
                },
            }
            path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            m = data["map"]
            n_brands = len({s["brand"] for s in data["spots"]})
            stocks = {s["stocks"] for s in data["spots"]}
            print(
                f"{set_name:10s} {name:9s} [{family:10s}] {m['width']:2d}x{m['height']:2d} "
                f"days={len(data['daySteps']):2d} steps={min(data['daySteps']):3d}..{max(data['daySteps']):3d} "
                f"ag={len(data['teams'][0]['agents'])} sp={len(data['spots']):2d} br={n_brands:2d} "
                f"fuel={data['fuelLimits']:3d} th={data['busyThreshold']}/{data['jammedThreshold']} "
                f"st={min(stocks)}..{max(stocks)}"
            )


if __name__ == "__main__":
    main()
