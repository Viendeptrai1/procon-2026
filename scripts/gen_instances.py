#!/usr/bin/env python3
"""Generate the frozen instance sets into data/instances/ (dev, holdout, ..., and dev_tr with road noise).

python scripts/gen_instances.py                    # writes missing files, never overwrites
python scripts/gen_instances.py --replace dev      # delete and regenerate a whole set

Official-tier instances are stratified over the factors that drive scores: tier A by fuel bin × agents
× brands, tier B by fuel bin (see src/lab/generator.py). The sets are committed to git. Replacing one changes what every past
result was measured on, so do it only with a line in the "Thay đổi bộ đề" table of experiments/README.md.
"""

from __future__ import annotations
import sys
import json
import argparse
import itertools
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.lab.generator import generate, GENERATOR_VERSION, TIERS
from src.lab.instances import SETS
from src.lab.traffic import SCENARIOS, make_variant

# Tier A: fuel bin x agents x brands (18 cells). Tier B: fuel bin only (its maps fix agents/brands).
STRATA_A = list(itertools.product(range(len(TIERS["A"]["fuel_bins"])), [4, 5, 6], [15, 20]))
STRATA_B = list(range(len(TIERS["B"]["fuel_bins"])))
COUNTS = {  # set: (reps per A cell, reps per B cell, stress count, seed base)
    "dev": (2, 6, 12, 1),
    # Holdout is regenerated after ~5 promotions with a new seed base. History:
    # v2/v3 sets 1001 (served E000, E001, E003c, E003b); 2026-10-31 -> 2001 (served E003d, E005b);
    # 2026-10-31 -> 3001 (E005b failed on it, so its fix E005c needs unseen instances; served E005c, E011);
    # 2026-11-01 -> 4001 with 6 reps per B cell (12 HO_B): 3 per fuel bin made the per-stratum gate too noisy (E011);
    # served E011b, E013, E015c. 2026-11-02 -> 5001, twice as large (Modal makes it cheap), against overfitting.
    "holdout": (2, 12, 12, 5001),
    # Sealed final exam: never benchmarked during development. Run once, just before the contest, to confirm
    # the final champion beats earlier ones on maps no decision has seen (run_lab.py logs every look).
    "final": (2, 12, 12, 9001),
    # Pilot set for probes before a PROTOCOL (2026-11-03): practice and mock had been used for every probe,
    # and they hold one very low fuel map. Never used to accept or reject anything.
    "tune": (1, 6, 0, 7001),
    # Low-fuel sets (2026-11-03, E019): tier B, lowest fuel bin only (60-149), 30 maps each. Every other set
    # holds 3-4 maps whose longest day is >= 2 tanks, too few for a sign test on a change aimed at them.
    # lowtune is for probes; lowho decides, like holdout (opened once per promotion, logged).
    "lowtune": (0, 0, 0, 7501),
    "lowho": (0, 0, 0, 5501),
    # Tight-A (Tier C, Match #28 regime: 32x32, 32 spots = 32 brands, short days 64..112, fuel 90..115, busy 1..4)
    "tight_dev": (0, 0, 0, 8001),
    "tight_ho": (0, 0, 0, 8501),
}
LOWFUEL = {"lowtune": 30, "lowho": 30}
TIGHT_A = {"tight_dev": 20, "tight_ho": 20}
TAGS = {"dev": "DEV", "holdout": "HO", "final": "FN", "tune": "TU", "lowtune": "LT", "lowho": "LH",
        "tight_dev": "TD", "tight_ho": "TH"}


def plan(set_name: str):
    """Yield (name, profile, seed, pins)."""
    reps_a, reps_b, n_stress, seed0 = COUNTS[set_name]
    tag = TAGS[set_name]
    i = 0
    for rep in range(reps_a):
        for fuel_bin, agents, brands in STRATA_A:
            i += 1
            yield f"{tag}_A{i:02d}", "A", seed0 + rep, {"fuel_bin": fuel_bin, "agents": agents, "brands": brands}
    i = 0
    for rep in range(reps_b):
        for fuel_bin in STRATA_B:
            i += 1
            yield f"{tag}_B{i:02d}", "B", seed0 + rep, {"fuel_bin": fuel_bin}
    for j in range(1, n_stress + 1):
        yield f"{tag}_S{j:02d}", "stress", seed0 + j - 1, {}
    for j in range(1, LOWFUEL.get(set_name, 0) + 1):
        yield f"{tag}_B{j:02d}", "B", seed0 + j - 1, {"fuel_bin": 0}
    for j in range(1, TIGHT_A.get(set_name, 0) + 1):
        # Stratify busy_threshold evenly across 1, 2, 3, 4 (5 maps each -> 20 maps)
        yield f"{tag}_C{j:02d}", "C", seed0 + j - 1, {"fuel_bin": 0, "busy": 1 + ((j - 1) % 4)}


# Sets derived from another set: every tier A/B map of the source under each traffic scenario
# (src/lab/traffic.py, E020). The source set is never modified.
TRAFFIC_SETS = {"dev_tr": ("dev", "DEV", "DEVTR")}


def traffic_plan(set_name: str):
    """Yield (variant name, source file, scenario) in a fixed order."""
    source, src_tag, tag = TRAFFIC_SETS[set_name]
    for f in sorted(SETS[source].glob("*.json")):
        base = f.stem
        if not base.startswith((f"{src_tag}_A", f"{src_tag}_B")):
            continue
        for scenario in SCENARIOS:
            yield f"{tag}{base[len(src_tag):]}_{scenario}", f, scenario


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="append", choices=list(COUNTS) + list(TRAFFIC_SETS), default=[],
                    help="delete and regenerate this set")
    a = ap.parse_args()
    for set_name in COUNTS:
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

    for set_name in TRAFFIC_SETS:
        out_dir = SETS[set_name]
        out_dir.mkdir(parents=True, exist_ok=True)
        if set_name in a.replace:
            for f in out_dir.glob("*.json"):
                f.unlink()
        for name, source, scenario in traffic_plan(set_name):
            path = out_dir / f"{name}.json"
            if path.exists():
                continue
            payload = make_variant(json.loads(source.read_text(encoding="utf-8")), name, scenario)
            path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            m = payload["metadata"]
            print(f"{set_name:8s} {name}  teams={payload['data']['traffic']['teams']} " + (
                f"busy={m['busy_rate_upper']:.3f} jam={m['jam_rate_upper']:.3f} r={m['r']} hotspots={m['hotspots']}"
                if m["target"] is not None else "no outside load"))


if __name__ == "__main__":
    main()
