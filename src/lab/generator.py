"""Rule-valid random HEXUDON instance generator for dev/holdout benchmark sets.

Two profiles:
  - "practice": mirrors the 8 distinct practice maps (30–32 cells per side, fixed terrain mix
    21% plain / 34% road / 20% mountain / 25% pond scattered at random, 10 days, 4–6 agents,
    spots = width, 15 or 20 brands, stocks = agent count).
  - "rules": spans the full ranges allowed by the problem statement (8–32 per side, 4–10 days,
    3–8 agents, 1..spots brands, stocks 1..agents) with varied terrain mixes.
Output uses the server's question JSON schema so QuestionStorage can load it unchanged.
"""

from __future__ import annotations
import random
from collections import deque
from typing import Any

from ..core.hex_grid import HexGrid

GENERATOR_VERSION = 1
PLAIN, ROAD, MOUNTAIN, POND = 0, 1, 2, 3


def _terrain(rng: random.Random, w: int, h: int, fracs: dict[int, float]) -> list[list[int]]:
    n = w * h
    counts = {t: int(round(f * n)) for t, f in fracs.items() if t != PLAIN}
    flat = [t for t, c in counts.items() for _ in range(c)]
    flat += [PLAIN] * (n - len(flat))
    rng.shuffle(flat)
    return [flat[r * w:(r + 1) * w] for r in range(h)]


def _keep_largest_passable(cells: list[list[int]], w: int, h: int) -> None:
    """Statement: every passable cell is reachable. Turn smaller passable components into ponds."""
    grid = HexGrid(w, h, cells)
    seen: set[int] = set()
    comps: list[list[int]] = []
    for p in range(w * h):
        if p in seen or cells[p // w][p % w] == POND:
            continue
        comp, q = [], deque([p])
        seen.add(p)
        while q:
            u = q.popleft()
            comp.append(u)
            for _, v in grid.get_all_neighbors(u, check_passable=True):
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    for comp in comps[1:]:
        for p in comp:
            cells[p // w][p % w] = POND


def _params(rng: random.Random, profile: str) -> dict[str, Any]:
    if profile == "practice":
        w, h = rng.choice([30, 32]), rng.choice([30, 32])
        agents = rng.choice([4, 5, 5, 5, 6])
        busy = rng.randint(2, 5)
        return {
            "w": w, "h": h,
            "fracs": {ROAD: 0.34, MOUNTAIN: 0.20, POND: 0.25},
            "agents": agents, "days": 10,
            "day_steps": (61, 255), "day_seconds": rng.choice([30, 45]),
            "fuel": rng.randint(160, 470),
            "spots": w, "brands": rng.choice([15, 20]),
            "stocks": lambda: agents,
            "busy": busy, "jammed": busy + rng.randint(1, 5),
        }
    if profile == "rules":
        w, h = rng.randint(8, 32), rng.randint(8, 32)
        agents = rng.randint(3, 8)
        pond, mountain, road = rng.uniform(0.05, 0.30), rng.uniform(0.05, 0.30), rng.uniform(0.10, 0.40)
        n_plain = w * h * (1 - pond - mountain - road)
        spots = rng.randint(3, max(3, min(int(n_plain * 0.5) - agents, 2 * max(w, h))))
        busy = rng.randint(1, 6)
        return {
            "w": w, "h": h,
            "fracs": {ROAD: road, MOUNTAIN: mountain, POND: pond},
            "agents": agents, "days": rng.randint(4, 10),
            "day_steps": (rng.randint(20, 120), rng.randint(121, 260)), "day_seconds": rng.choice([30, 45]),
            "fuel": rng.randint(60, 500),
            "spots": spots, "brands": rng.randint(1, spots),
            "stocks": lambda: rng.randint(1, agents),
            "busy": busy, "jammed": busy + rng.randint(1, 6),
        }
    raise ValueError(f"Unknown profile '{profile}'")


def generate(profile: str, seed: int) -> dict[str, Any]:
    """Return a question payload (server schema) for `profile`, deterministic in `seed`."""
    rng = random.Random(f"{profile}:{seed}:v{GENERATOR_VERSION}")
    for _ in range(100):
        p = _params(rng, profile)
        w, h = p["w"], p["h"]
        cells = _terrain(rng, w, h, p["fracs"])
        _keep_largest_passable(cells, w, h)
        plains = [r * w + c for r in range(h) for c in range(w) if cells[r][c] == PLAIN]
        if len(plains) >= p["spots"] + p["agents"]:
            break
    else:
        raise RuntimeError(f"Could not place spots and agents for {profile}:{seed}")

    rng.shuffle(plains)
    spot_cells = sorted(plains[:p["spots"]])
    agent_cells = plains[p["spots"]:p["spots"] + p["agents"]]
    # Every brand gets at least one spot, the rest are spread at random.
    brands = list(range(p["brands"])) + [rng.randrange(p["brands"]) for _ in range(p["spots"] - p["brands"])]
    rng.shuffle(brands)
    lo, hi = p["day_steps"]
    return {
        "game_id": f"gen-{profile}-{seed}",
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
