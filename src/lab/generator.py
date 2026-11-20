"""Rule-valid HEXUDON instance generator, calibrated against the official maps.

Constraints measured on the 12 distinct official maps (practice + Mock Contest #14,
docs/evidence/2026-10-31_instance_realism.md), identical in both difficulty tiers seen so far:
  - terrain counts are exact: road/mountain/pond = floor(fraction × cells), the rest plain;
    cells are shuffled independently and the map is redrawn until it is connected (the official
    maps show a very weak extra clustering, +0.005 same-type neighbour pairs, not modelled);
  - every spot is a plain cell with at least one road neighbour;
  - agents start on plain non-spot cells, pairwise hex distance >= 9;
  - brands: each brand has >= 1 spot, the remaining spots get uniform random brands;
  - stocks = agent count.

Profiles (tier parameters in TIERS; `fuel_bin`, `agents`, `brands` can be pinned for stratified sets):
  - "A": practice tier and mock Q01–Q06: 30/32 per side, 10 days, 34/20/25% road/mountain/pond,
    spots = width, 4–6 agents, 15 or 20 brands, fuel 160–530.
  - "B": mock Q11/Q18: 25 × 25–30, 7 days, 24/15/15%, 20 spots, 16 brands, 4 agents, fuel 60–240.
  - "stress": the full ranges the statement allows (8–32 per side, 4–10 days, 3–8 agents, any
    brand count, stocks 1..agents), with the official placement constraints where they fit.
Output uses the server's question JSON schema so QuestionStorage can load it unchanged.
"""

from __future__ import annotations
import random
from collections import deque
from typing import Any, Optional

from ..core.hex_grid import HexGrid

GENERATOR_VERSION = 3
PLAIN, ROAD, MOUNTAIN, POND = 0, 1, 2, 3
AGENT_MIN_SPACING = 9
TIERS = {
    "A": {"fracs": {ROAD: 0.34, MOUNTAIN: 0.20, POND: 0.25},
          "fuel_bins": [(160, 282), (283, 406), (407, 530)]},
    "B": {"fracs": {ROAD: 0.24, MOUNTAIN: 0.15, POND: 0.15},
          "fuel_bins": [(60, 149), (150, 240)]},
    # Tier C ("Tight-A", Practice Match #28 regime): 32x32 Tier-A terrain, 32 spots = 32 unique brands,
    # short days (64-112), tight fuel (90-115), busy/jam thresholds down to 1/2.
    "C": {"fracs": {ROAD: 0.34, MOUNTAIN: 0.20, POND: 0.25},
          "fuel_bins": [(90, 115)]},
}


def _connected(cells: list[list[int]], w: int, h: int) -> bool:
    grid = HexGrid(w, h, cells)
    passable = [p for p in range(w * h) if cells[p // w][p % w] != POND]
    if not passable:
        return False
    seen, q = {passable[0]}, deque([passable[0]])
    while q:
        u = q.popleft()
        for _, v in grid.get_all_neighbors(u, check_passable=True):
            if v not in seen:
                seen.add(v)
                q.append(v)
    return len(seen) == len(passable)


def _terrain(rng: random.Random, w: int, h: int, fracs: dict[int, float]) -> list[list[int]]:
    """Exact floor counts, independent shuffle, redrawn until all passable cells are connected."""
    n = w * h
    flat = [t for t, f in fracs.items() for _ in range(int(f * n))]
    flat += [PLAIN] * (n - len(flat))
    for _ in range(10_000):
        rng.shuffle(flat)
        cells = [flat[r * w:(r + 1) * w] for r in range(h)]
        if _connected(cells, w, h):
            return cells
    raise RuntimeError(f"No connected {w}x{h} map with fractions {fracs}")


def _place_agents(rng: random.Random, grid: HexGrid, pool: list[int], k: int) -> Optional[list[int]]:
    """k cells from pool with pairwise hex distance >= the largest feasible spacing (9 when it fits)."""
    for spacing in range(AGENT_MIN_SPACING, 0, -1):
        for _ in range(2000):
            chosen: list[int] = []
            for p in rng.sample(pool, len(pool)):
                if all(grid.hex_distance(p, q) >= spacing for q in chosen):
                    chosen.append(p)
                    if len(chosen) == k:
                        return chosen
    return None


def _params(rng: random.Random, profile: str, pins: dict[str, Any]) -> dict[str, Any]:
    if profile in TIERS:
        bins = TIERS[profile]["fuel_bins"]
        lo, hi = bins[pins["fuel_bin"]] if "fuel_bin" in pins else (bins[0][0], bins[-1][1])
    if profile == "A":
        w, h = rng.choice([(32, 32), (32, 30), (30, 30), (30, 30)])
        agents = pins.get("agents") or rng.choice([4, 5, 5, 6])
        busy = rng.randint(2, 5)
        mixed = rng.random() < 1 / 8   # one official map mixes stocks agents-1 / agents
        return {
            "w": w, "h": h, "fracs": TIERS["A"]["fracs"],
            "agents": agents, "days": 10, "day_steps": (61, 255), "day_seconds": rng.choice([30, 45]),
            "fuel": rng.randint(lo, hi),
            "spots": w, "brands": pins.get("brands") or rng.choice([15, 20]),
            "stocks": (lambda: rng.choice([agents - 1, agents])) if mixed else (lambda: agents),
            "busy": busy, "jammed": busy + rng.randint(1, 6),
        }
    if profile == "B":
        agents = pins.get("agents") or 4
        busy = rng.randint(1, 4)
        return {
            "w": 25, "h": rng.randint(25, 30), "fracs": TIERS["B"]["fracs"],
            "agents": agents, "days": 7, "day_steps": (59, 210), "day_seconds": 45,
            "fuel": rng.randint(lo, hi),
            "spots": 20, "brands": pins.get("brands") or 16,
            "stocks": lambda: agents,
            "busy": busy, "jammed": busy + rng.randint(2, 6),
        }
    if profile == "C":
        agents = pins.get("agents") or 5
        busy = pins.get("busy") or rng.randint(1, 4)
        return {
            "w": 32, "h": 32, "fracs": TIERS["C"]["fracs"],
            "agents": agents, "days": 10, "day_steps": (64, 112), "day_seconds": 30,
            "fuel": rng.randint(lo, hi),
            "spots": 32, "brands": 32,
            "stocks": lambda: agents,
            "busy": busy, "jammed": busy + rng.randint(1, 4),
        }
    if profile == "stress":
        w, h = rng.randint(8, 32), rng.randint(8, 32)
        agents = rng.randint(3, 8)
        pond, mountain, road = rng.uniform(0.05, 0.30), rng.uniform(0.05, 0.30), rng.uniform(0.10, 0.40)
        n_plain = w * h * (1 - pond - mountain - road)
        spots = rng.randint(3, max(3, min(int(n_plain * 0.4) - agents, 2 * max(w, h))))
        busy = rng.randint(1, 6)
        return {
            "w": w, "h": h, "fracs": {ROAD: road, MOUNTAIN: mountain, POND: pond},
            "agents": agents, "days": rng.randint(4, 10),
            "day_steps": (rng.randint(20, 120), rng.randint(121, 260)), "day_seconds": rng.choice([30, 45]),
            "fuel": rng.randint(60, 500),
            "spots": spots, "brands": rng.randint(1, spots),
            "stocks": lambda: rng.randint(1, agents),
            "busy": busy, "jammed": busy + rng.randint(1, 6),
        }
    raise ValueError(f"Unknown profile '{profile}'")


def generate(profile: str, seed: int, **pins: Any) -> dict[str, Any]:
    """Return a question payload (server schema), deterministic in (profile, seed, pins).

    pins (tier profiles only): fuel_bin (index into TIERS[profile]["fuel_bins"]), agents, brands.
    """
    tag = ",".join(f"{k}={v}" for k, v in sorted(pins.items()))
    rng = random.Random(f"{profile}:{seed}:{tag}:v{GENERATOR_VERSION}")
    for _ in range(200):
        p = _params(rng, profile, pins)
        w, h = p["w"], p["h"]
        cells = _terrain(rng, w, h, p["fracs"])
        grid = HexGrid(w, h, cells)
        flat = [c for row in cells for c in row]
        plains = [q for q in range(w * h) if flat[q] == PLAIN]
        road_adj = [q for q in plains if any(flat[v] == ROAD for _, v in grid.get_all_neighbors(q))]
        if len(road_adj) < p["spots"]:
            continue
        spot_cells = sorted(rng.sample(road_adj, p["spots"]))
        taken = set(spot_cells)
        agent_cells = _place_agents(rng, grid, [q for q in plains if q not in taken], p["agents"])
        if agent_cells:
            break
    else:
        raise RuntimeError(f"Could not place spots and agents for {profile}:{seed}")

    # Every brand gets at least one spot, the rest are spread at random.
    brands = list(range(p["brands"])) + [rng.randrange(p["brands"]) for _ in range(p["spots"] - p["brands"])]
    rng.shuffle(brands)
    lo, hi = p["day_steps"]
    return {
        "game_id": f"gen-{profile}-{seed}" + (f"-{tag}" if tag else ""),
        "is_practice": True,
        "map": {"width": w, "height": h, "cells": cells},
        "players": 1,
        "daySteps": [rng.randint(lo, hi) for _ in range(p["days"])],
        "daySeconds": [p["day_seconds"]] * p["days"],
        "fuelLimits": p["fuel"],
        "spots": [{"pos": pos, "brand": b, "stocks": p["stocks"]()} for pos, b in zip(spot_cells, brands)],
        "busyThreshold": p["busy"],
        "jammedThreshold": p["jammed"],
        "agent_selection_time_limit": 60.0,
        "teams": [{"team_id": 1, "agents": agent_cells}],
    }
