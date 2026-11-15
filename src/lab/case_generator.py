"""Case -> map generator (E022, step 2): builds one instance from one row of experiments/E022_cases/results/cases_draft.json.

Contract (experiments/E022_cases/CASE_TO_MAP.md):
  - never changes a requested value silently: realized values are measured on the finished instance and returned;
    a case that cannot be built raises CaseNotRealizable with the reason;
  - day steps: integers, per-day shape drawn iid uniform in [0.386, 1.614] x the mean (the A-template ratio 61/158 .. 255/158),
    then scaled so that sum = round(s * (W + H) * days) exactly (largest remainder), hence |realized s - s| <= 0.5 / (days * (W + H));
  - fuel = round(phi * daySteps[0]), so |realized phi - phi| <= 0.5 / daySteps[0];
  - terrain: exact floor counts of road/mountain/pond from the case's `terrain` blend (same routine as the A and B profiles),
    redrawn until all passable cells are connected; spots on plain cells with at least one road neighbour; agents on plain
    non-spot cells preferring pairwise spacing 9, lowered when a bounded search (2000 tries per level) finds none (the realized minimum spacing is reported, not claimed maximal);
  - stocks = number of agents on every spot; every brand has at least one spot, the others uniform;
  - one start list for the (single) team; `players` = 1, as in dev. Traffic is added afterwards by src/lab/traffic.py.
src/lab/generator.py (profiles A, B, stress) is not touched, so every frozen set keeps its fingerprint.
"""

from __future__ import annotations
import hashlib
import json
import math
import random
from typing import Any

from ..core.hex_grid import HexGrid
from .generator import PLAIN, ROAD, MOUNTAIN, POND, _terrain, _place_agents, AGENT_MIN_SPACING

CASE_GENERATOR_VERSION = 2   # v2: input validation + post-conditions, shared metadata schema, L1 config hash (gameplay of v1 maps unchanged)
RNG_TAG = 1                  # part of the seed string; kept at 1 so v2 maps are byte-identical to v1 maps
STEP_SHAPE = (61 / 158, 255 / 158)


class CaseNotRealizable(RuntimeError):
    pass


def _day_steps(rng: random.Random, mean: float, days: int) -> list[int]:
    total = int(mean * days + 0.5)
    raw = [rng.uniform(*STEP_SHAPE) for _ in range(days)]
    scale = total / sum(raw)
    exact = [x * scale for x in raw]
    steps = [int(x) for x in exact]
    for i in sorted(range(days), key=lambda i: (-(exact[i] - steps[i]), i))[: total - sum(steps)]:
        steps[i] += 1
    if min(steps) < 1:
        raise CaseNotRealizable(f"a day with {min(steps)} steps (mean {mean:.1f}, {days} days)")
    return steps


# Bounds of the Vietnam statement (docs/official/2026_Procon_Problem VI.md): side 8-32, 4-10 days, 3-8 agents.
# These are RULE limits, not the narrower survey domain of the design (sides 16-32, days 4-7, agents 4-7), which is a
# design choice checked elsewhere. s, phi and the thresholds have no verified Vietnamese bound and are not capped here.
RULE_LIMITS = {"W": (8, 32), "H": (8, 32), "days": (4, 10), "agents": (3, 8)}
_INT_KEYS = ("W", "H", "days", "agents", "spots", "brands", "busy", "jam")
_NUM_KEYS = ("s", "phi", "t")


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate_case(case: dict[str, Any]) -> None:
    """Reject a case that cannot be built exactly as asked (never repaired silently): CaseNotRealizable with the reason."""
    for k in ("id", "layer", "terrain") + _INT_KEYS + _NUM_KEYS:
        if k not in case:
            raise CaseNotRealizable(f"case has no field '{k}'")
    for k in _INT_KEYS:
        if not _is_int(case[k]) or case[k] < 1:
            raise CaseNotRealizable(f"{k} must be an integer >= 1, got {case[k]!r}")
    for k, (lo, hi) in RULE_LIMITS.items():
        if not lo <= case[k] <= hi:
            raise CaseNotRealizable(f"{k}={case[k]} is outside the rule limits {lo}..{hi} of the statement")
    for k in _NUM_KEYS:
        if not _is_num(case[k]):
            raise CaseNotRealizable(f"{k} must be a finite number, got {case[k]!r}")
    if case["s"] <= 0 or case["phi"] <= 0:
        raise CaseNotRealizable("s and phi must be > 0")
    if not 0.0 <= case["t"] <= 1.0:
        raise CaseNotRealizable(f"t must be in [0, 1], got {case['t']}")
    terr = case["terrain"]
    if not isinstance(terr, (list, tuple)) or len(terr) != 4 or not all(_is_num(x) and x >= 0 for x in terr) or abs(sum(terr) - 1) > 1e-3:
        raise CaseNotRealizable(f"terrain must be four fractions summing to 1, got {terr!r}")
    if case["brands"] > case["spots"]:
        raise CaseNotRealizable(f"{case['brands']} brands cannot be placed on {case['spots']} spots (every brand needs a spot)")
    if case["spots"] + case["agents"] > case["W"] * case["H"]:
        raise CaseNotRealizable("more spots and agents than cells")
    if case["busy"] >= case["jam"]:
        raise CaseNotRealizable(f"busy threshold {case['busy']} must be below jammed threshold {case['jam']}")


def config_hash(data: dict[str, Any]) -> str:
    """Hash of everything in a question that the rules read: map, spots and stocks, day steps and seconds, fuel, both
    thresholds, selection time and the distinct start lists. Names, ids, `players` and `traffic` are left out."""
    starts = sorted({tuple(t["agents"]) for t in data.get("teams", [])})
    keep = {k: data.get(k) for k in ("map", "spots", "daySteps", "daySeconds", "fuelLimits", "busyThreshold", "jammedThreshold",
                                    "agent_selection_time_limit")}
    keep["start_lists"] = [list(x) for x in starts]
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:16]


def case_hash(case: dict[str, Any]) -> str:
    keep = {k: case[k] for k in ("id", "W", "H", "days", "agents", "spots", "brands", "s", "phi", "busy", "jam", "t", "terrain")}
    if "config_sha256" in case:                       # L1: also pins the whole recorded match configuration
        keep["config_sha256"] = case["config_sha256"]
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:16]


def generate_case(case: dict[str, Any], map_seed: int = 0) -> dict[str, Any]:
    """Return a payload {"id","name","data","metadata"} for the case; deterministic in (case, map_seed)."""
    validate_case(case)
    W, H, days, k = case["W"], case["H"], case["days"], case["agents"]
    n_spots, n_brands = case["spots"], case["brands"]
    plain_f, road_f, mountain_f, pond_f = case["terrain"]
    fracs = {ROAD: road_f, MOUNTAIN: mountain_f, POND: pond_f}
    rng = random.Random(f"case:{case['id']}:{map_seed}:v{RNG_TAG}")
    reason = "no attempt"
    for _ in range(200):
        try:
            cells = _terrain(rng, W, H, fracs)
        except RuntimeError as e:
            raise CaseNotRealizable(str(e)) from e
        grid = HexGrid(W, H, cells)
        flat = [c for row in cells for c in row]
        plains = [q for q in range(W * H) if flat[q] == PLAIN]
        road_adj = [q for q in plains if any(flat[v] == ROAD for _, v in grid.get_all_neighbors(q))]
        if len(road_adj) < n_spots:
            reason = f"only {len(road_adj)} plain cells next to a road for {n_spots} spots"
            continue
        spot_cells = sorted(rng.sample(road_adj, n_spots))
        taken = set(spot_cells)
        agent_cells = _place_agents(rng, grid, [q for q in plains if q not in taken], k)
        if agent_cells:
            break
        reason = f"could not place {k} agents"
    else:
        raise CaseNotRealizable(reason)
    brands = list(range(n_brands)) + [rng.randrange(n_brands) for _ in range(n_spots - n_brands)]
    rng.shuffle(brands)
    steps = _day_steps(rng, case["s"] * (W + H), days)
    fuel = int(case["phi"] * steps[0] + 0.5)
    if fuel < 1:
        raise CaseNotRealizable("fuel < 1")
    day_seconds = 45 if case["t"] >= 0.5 else rng.choice([30, 45])
    name = f"CASE_{case['id']}"
    data = {
        "game_id": f"gen-case-{case['id']}-{map_seed}",
        "is_practice": True,
        "map": {"width": W, "height": H, "cells": cells},
        "players": 1,
        "daySteps": steps,
        "daySeconds": [day_seconds] * days,
        "fuelLimits": fuel,
        "spots": [{"pos": pos, "brand": b, "stocks": k} for pos, b in zip(spot_cells, brands)],
        "busyThreshold": case["busy"],
        "jammedThreshold": case["jam"],
        "agent_selection_time_limit": 60.0,
        "teams": [{"team_id": 1, "agents": agent_cells}],
    }
    got = realized(data, case)
    if (got["spots"], got["brands"], got["agents"]) != (n_spots, n_brands, k) or any(sp["stocks"] != k for sp in data["spots"]):
        raise CaseNotRealizable(f"built instance differs from case {case['id']}: spots/brands/agents {got['spots']}/{got['brands']}/{got['agents']}")
    return {"id": data["game_id"], "name": name, "data": data,
            "metadata": _metadata(case, "synthetic", map_seed, got)}


def _metadata(case: dict[str, Any], origin: str, map_seed: int | None, got: dict[str, Any]) -> dict[str, Any]:
    """One schema for synthetic and real-wrapper instances."""
    return {"case_id": case["id"], "case_hash": case_hash(case), "layer": case["layer"], "origin_kind": origin,
            "map_seed": map_seed, "case_generator_version": CASE_GENERATOR_VERSION, "realized": got}


def realized(data: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    """Values measured on the finished instance, next to what the case asked for."""
    m = data["map"]
    W, H = m["width"], m["height"]
    grid = HexGrid(W, H, m["cells"])
    flat = [c for row in m["cells"] for c in row]
    steps = data["daySteps"]
    starts = data["teams"][0]["agents"]
    spacing = min((grid.hex_distance(a, b) for i, a in enumerate(starts) for b in starts[i + 1:]), default=None)
    n = W * H
    spots = [int(s["pos"]) for s in data["spots"]]
    return {
        "s": round(sum(steps) / len(steps) / (W + H), 4), "phi": round(data["fuelLimits"] / steps[0], 4),
        "rho": round(len({s["brand"] for s in data["spots"]}) / len(spots), 4), "sigma": round(len(spots) / max(W, H), 4),
        "terrain": [round(flat.count(t) / n, 4) for t in (PLAIN, ROAD, MOUNTAIN, POND)],
        "day_steps": steps, "fuel": data["fuelLimits"], "agent_min_spacing": spacing, "agent_spacing_target": AGENT_MIN_SPACING,
        "agents": len(starts), "spots": len(spots), "brands": len({s["brand"] for s in data["spots"]}),
        "busy": data["busyThreshold"], "jam": data["jammedThreshold"],
        "requested": {k: case[k] for k in ("s", "phi", "rho", "sigma", "terrain")},
    }


def wrap_real(case: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """L1: the real map, unchanged, as a payload of its own (a deep copy; the source file is never modified).

    Refuses a source file whose map/spots hash or whole match configuration (config_hash) differs from what the case recorded."""
    data = json.loads(json.dumps(payload["data"]))
    key = hashlib.sha256(json.dumps(data["map"], sort_keys=True).encode() + json.dumps(data["spots"], sort_keys=True).encode()).hexdigest()[:16]
    if key != case["map_spots_sha256"]:
        raise CaseNotRealizable(f"source file does not match case {case['id']} (hash {key})")
    if "config_sha256" not in case:
        raise CaseNotRealizable(f"case {case['id']} has no config_sha256; regenerate cases_draft.json")
    cfg = config_hash(data)
    if cfg != case["config_sha256"]:
        raise CaseNotRealizable(f"source configuration of case {case['id']} changed (config hash {cfg}, case has {case['config_sha256']})")
    name = f"CASE_{case['id']}"
    meta = _metadata(case, "real", None, realized(data, case))
    meta.update({"source_file": case["source_file"], "map_spots_sha256": key, "config_sha256": cfg, "real_team_count": len(data.get("teams", []))})
    return {"id": data["game_id"], "name": name, "data": data, "metadata": meta}
