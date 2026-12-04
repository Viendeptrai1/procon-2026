"""Out-of-distribution (OOD) structured HEXUDON instance generator.

Built separately from `src/lab/generator.py` so existing frozen benchmark sets
(`dev`, `holdout`, `final`, `tight_dev`, `tight_ho`) keep their exact fingerprints.

Every generated instance obeys 100% of the official HEXUDON statement rules
(`context/rules.md`):
  - width, height in [8, 32]
  - days in [4, 10], daySteps >= 40
  - agents in [3, 8]
  - all non-pond cells form one connected component
  - spots are unique plain cells, each adjacent to >= 1 road cell
  - brands cover 0..n_brands-1 (every brand appears at least once)
  - spot stocks in [1, agents]
  - agents start on unique plain non-spot cells, spaced as far apart as feasible
  - 1 <= busyThreshold < jammedThreshold, fuelLimits >= 60

Four structural families cover blind spots of i.i.d. uniform-terrain maps:
  - "chokepoint" (CH): pond rivers / lake barriers crossed by 2-3 narrow road bridges
                       and arterial corridors; spots balanced across regions.
  - "clustered"  (CL): dense 2-3 spot hubs for C3 farming + 4-6 isolated perimeter
                       unique-brand spots + sawtooth long/short daySteps.
  - "extreme"    (EX): five hard parameter regimes within official statement limits
                       (7-8 agents tight fuel, scarce stocks 1-2, wild day swings,
                        compact high-density crush, mountain-heavy low-road).
  - "arena"      (AR): realistic semi-clustered contest maps with arterial road loops,
                       calibrated for both solo and multi-team shared-traffic arenas.
"""

from __future__ import annotations

import random
from collections import deque
from typing import Any, Optional

from ..core.hex_grid import HexGrid
from .generator import AGENT_MIN_SPACING, MOUNTAIN, PLAIN, POND, ROAD, _connected, _place_agents

OOD_GENERATOR_VERSION = 1
FAMILIES = ("chokepoint", "clustered", "extreme", "arena")


def _neighbors_map(w: int, h: int) -> list[list[int]]:
    grid = HexGrid(w, h, [[PLAIN] * w for _ in range(h)])
    return [[v for _, v in grid.get_all_neighbors(u)] for u in range(w * h)]


def _to_2d(flat: list[int], w: int, h: int) -> list[list[int]]:
    return [flat[r * w : (r + 1) * w] for r in range(h)]


def _grow_blobs(
    rng: random.Random,
    nbrs: list[list[int]],
    flat: list[int],
    terrain: int,
    target_count: int,
    n_seeds: int,
    protected: set[int],
    spread_prob: float = 0.65,
) -> None:
    """Grow clustered blobs of `terrain` on PLAIN cells outside `protected`."""
    N = len(flat)
    avail = [c for c in range(N) if flat[c] == PLAIN and c not in protected]
    if not avail or target_count <= 0:
        return
    seeds = rng.sample(avail, min(n_seeds, len(avail)))
    placed = 0
    frontier: list[int] = []
    for s in seeds:
        if placed >= target_count:
            break
        flat[s] = terrain
        placed += 1
        frontier.append(s)

    attempts = 0
    while placed < target_count and attempts < target_count * 25:
        attempts += 1
        if frontier and rng.random() < spread_prob:
            u = frontier[rng.randrange(len(frontier))]
            cand = [v for v in nbrs[u] if flat[v] == PLAIN and v not in protected]
            if not cand:
                frontier.remove(u)
                continue
            v = cand[rng.randrange(len(cand))]
            flat[v] = terrain
            placed += 1
            frontier.append(v)
        else:
            c = rng.randrange(N)
            if flat[c] == PLAIN and c not in protected:
                flat[c] = terrain
                placed += 1
                frontier.append(c)


def _carve_road_path(
    rng: random.Random,
    nbrs: list[list[int]],
    flat: list[int],
    src: int,
    dst: int,
    avoid_pond: bool = True,
) -> list[int]:
    """Carve a mildly randomized shortest path of ROAD cells from src to dst."""
    N = len(flat)
    prev = [-1] * N
    prev[src] = src
    q = deque([src])
    while q:
        u = q.popleft()
        if u == dst:
            break
        order = list(nbrs[u])
        rng.shuffle(order)
        for v in order:
            if prev[v] != -1:
                continue
            if avoid_pond and flat[v] == POND:
                continue
            prev[v] = u
            q.append(v)
    if prev[dst] == -1:
        # Fallback allowing pond carve when connecting across a barrier
        prev = [-1] * N
        prev[src] = src
        q = deque([src])
        while q:
            u = q.popleft()
            if u == dst:
                break
            order = list(nbrs[u])
            rng.shuffle(order)
            for v in order:
                if prev[v] != -1:
                    continue
                prev[v] = u
                q.append(v)
    path: list[int] = []
    cur = dst
    while cur != src and cur != -1:
        path.append(cur)
        cur = prev[cur]
    path.append(src)
    for c in path:
        flat[c] = ROAD
    return path


def _repair_connectivity(
    rng: random.Random,
    nbrs: list[list[int]],
    flat: list[int],
    w: int,
    h: int,
) -> bool:
    """Connect disconnected passable islands by converting blocking POND cells to PLAIN/ROAD."""
    N = w * h
    for _ in range(30):
        passable = [c for c in range(N) if flat[c] != POND]
        if not passable:
            return False
        comp_id = [-1] * N
        comps: list[list[int]] = []
        for start in passable:
            if comp_id[start] != -1:
                continue
            cid = len(comps)
            comp = []
            q = deque([start])
            comp_id[start] = cid
            while q:
                u = q.popleft()
                comp.append(u)
                for v in nbrs[u]:
                    if flat[v] != POND and comp_id[v] == -1:
                        comp_id[v] = cid
                        q.append(v)
            comps.append(comp)
        if len(comps) == 1:
            return True
        # Merge every small component into the largest via shortest path through ponds
        comps.sort(key=len, reverse=True)
        main_set = set(comps[0])
        for comp in comps[1:]:
            src = comp[rng.randrange(len(comp))]
            # BFS across entire grid to nearest cell in main_set
            prev = [-1] * N
            prev[src] = src
            q = deque([src])
            hit = -1
            while q:
                u = q.popleft()
                if u in main_set:
                    hit = u
                    break
                for v in nbrs[u]:
                    if prev[v] == -1:
                        prev[v] = u
                        q.append(v)
            if hit < 0:
                return False
            cur = hit
            while cur != src:
                if flat[cur] == POND:
                    flat[cur] = PLAIN
                cur = prev[cur]
            main_set.update(comp)
    return _connected(_to_2d(flat, w, h), w, h)


def _place_spots_chokepoint(
    rng: random.Random,
    w: int,
    h: int,
    road_adj: list[int],
    n_spots: int,
    vertical_split: bool,
    split_line: int,
) -> Optional[list[int]]:
    """Ensure spots appear on BOTH sides of the barrier so teams must cross bridges."""
    side_a = [c for c in road_adj if ((c % w) < split_line if vertical_split else (c // w) < split_line)]
    side_b = [c for c in road_adj if ((c % w) > split_line if vertical_split else (c // w) > split_line)]
    min_each = max(2, int(n_spots * 0.35))
    if len(side_a) < min_each or len(side_b) < min_each or len(road_adj) < n_spots:
        return None
    n_a = rng.randint(min_each, min(len(side_a), n_spots - min_each))
    n_b = n_spots - n_a
    if n_b > len(side_b):
        n_b = len(side_b)
        n_a = n_spots - n_b
    if n_a > len(side_a):
        return None
    chosen = rng.sample(side_a, n_a) + rng.sample(side_b, n_b)
    return sorted(chosen)


def _gen_chokepoint(rng: random.Random, seed: int) -> dict[str, Any]:
    """Pond river / lake barrier with 2-3 narrow road bridges and arterial corridors."""
    for _ in range(120):
        w = rng.choice([26, 28, 30, 32])
        h = rng.choice([26, 28, 30, 32])
        N = w * h
        nbrs = _neighbors_map(w, h)
        flat = [PLAIN] * N
        protected: set[int] = set()

        vertical = rng.random() < 0.5
        split_line = (w // 2 if vertical else h // 2) + rng.randint(-2, 2)
        river_width = rng.choice([1, 2])
        n_bridges = rng.choice([2, 2, 3])

        # Draw meandering pond barrier
        river_cells: list[int] = []
        span = h if vertical else w
        offset = 0
        for idx in range(span):
            if idx > 0 and rng.random() < 0.25:
                offset = max(-2, min(2, offset + rng.choice([-1, 1])))
            base = max(3, min((w if vertical else h) - 4, split_line + offset))
            for dw in range(river_width):
                pos = idx * w + (base + dw) if vertical else (base + dw) * w + idx
                if 0 <= pos < N:
                    flat[pos] = POND
                    river_cells.append(pos)

        # Cut 2-3 narrow road bridges at well-spaced positions along the river
        step_b = span / (n_bridges + 1)
        bridge_entries: list[tuple[int, int]] = []
        for bi in range(n_bridges):
            center_idx = max(2, min(span - 3, int(round(step_b * (bi + 1))) + rng.randint(-1, 1)))
            # Carve a 1-cell wide road straight through the river band
            for cross in range(max(0, split_line - 3), min((w if vertical else h), split_line + river_width + 4)):
                pos = center_idx * w + cross if vertical else cross * w + center_idx
                if flat[pos] == POND or abs(cross - split_line) <= river_width + 1:
                    flat[pos] = ROAD
                    protected.add(pos)
            left_end = max(1, split_line - 3)
            right_end = min((w if vertical else h) - 2, split_line + river_width + 3)
            p_a = center_idx * w + left_end if vertical else left_end * w + center_idx
            p_b = center_idx * w + right_end if vertical else right_end * w + center_idx
            bridge_entries.append((p_a, p_b))

        # Add arterial road loops on each side connecting the bridges to regional anchors
        for side_idx in (0, 1):
            anchors = [pair[side_idx] for pair in bridge_entries]
            # Add 2-3 interior anchors on this side
            for _ in range(3):
                if vertical:
                    rr = rng.randint(2, h - 3)
                    cc = rng.randint(2, max(3, split_line - 3)) if side_idx == 0 else rng.randint(min(w - 4, split_line + river_width + 2), w - 3)
                else:
                    cc = rng.randint(2, w - 3)
                    rr = rng.randint(2, max(3, split_line - 3)) if side_idx == 0 else rng.randint(min(h - 4, split_line + river_width + 2), h - 3)
                anchors.append(rr * w + cc)
            for a, b in zip(anchors, anchors[1:]):
                path = _carve_road_path(rng, nbrs, flat, a, b, avoid_pond=True)
                protected.update(path)

        # Protect some plain neighbors of roads so spots can always be placed
        road_plain_guard = [
            v for c in range(N) if flat[c] == ROAD for v in nbrs[c] if flat[v] == PLAIN
        ]
        rng.shuffle(road_plain_guard)
        for c in road_plain_guard[: max(50, int(0.14 * N))]:
            protected.add(c)

        # Grow extra clustered ponds and mountain ridges
        target_pond = int(rng.uniform(0.18, 0.25) * N)
        cur_pond = flat.count(POND)
        if target_pond > cur_pond:
            _grow_blobs(rng, nbrs, flat, POND, target_pond - cur_pond, n_seeds=rng.randint(3, 6), protected=protected, spread_prob=0.72)

        target_mtn = int(rng.uniform(0.15, 0.22) * N)
        _grow_blobs(rng, nbrs, flat, MOUNTAIN, target_mtn, n_seeds=rng.randint(4, 8), protected=protected, spread_prob=0.68)

        # Top up local road density slightly
        target_road = int(rng.uniform(0.26, 0.33) * N)
        cur_road = flat.count(ROAD)
        if target_road > cur_road:
            _grow_blobs(rng, nbrs, flat, ROAD, target_road - cur_road, n_seeds=rng.randint(5, 10), protected=set(), spread_prob=0.50)

        if not _repair_connectivity(rng, nbrs, flat, w, h):
            continue

        cells = _to_2d(flat, w, h)
        grid = HexGrid(w, h, cells)
        plains = [q for q in range(N) if flat[q] == PLAIN]
        road_adj = [q for q in plains if any(flat[v] == ROAD for v in nbrs[q])]

        agents = rng.choice([4, 5, 5, 6])
        n_spots = rng.randint(24, min(32, max(24, w)))
        n_brands = rng.randint(max(16, int(n_spots * 0.65)), n_spots)
        spot_cells = _place_spots_chokepoint(rng, w, h, road_adj, n_spots, vertical, split_line)
        if not spot_cells:
            continue
        taken = set(spot_cells)
        agent_cells = _place_agents(rng, grid, [q for q in plains if q not in taken], agents)
        if not agent_cells:
            continue

        # Assign brands so rare brands exist on both sides of the chokepoint
        brands = list(range(n_brands)) + [rng.randrange(n_brands) for _ in range(n_spots - n_brands)]
        rng.shuffle(brands)

        days = rng.randint(7, 10)
        day_steps = [rng.randint(64, 220) for _ in range(days)]
        day_seconds = [rng.choice([30, 45])] * days
        fuel = rng.randint(85, 145) if (seed % 2 == 0) else rng.randint(150, 240)
        busy = rng.randint(1, 3)
        jammed = busy + rng.randint(1, 4)
        mixed_stocks = (seed % 2 == 1)
        spots = [
            {
                "pos": pos,
                "brand": b,
                "stocks": rng.randint(max(1, agents - 2), agents) if mixed_stocks else agents,
            }
            for pos, b in zip(spot_cells, brands)
        ]
        return {
            "game_id": f"ood-chokepoint-{seed}",
            "is_practice": True,
            "map": {"width": w, "height": h, "cells": cells},
            "players": 1,
            "daySteps": day_steps,
            "daySeconds": day_seconds,
            "fuelLimits": fuel,
            "spots": spots,
            "busyThreshold": busy,
            "jammedThreshold": jammed,
            "agent_selection_time_limit": 60.0,
            "teams": [{"team_id": 1, "agents": agent_cells}],
        }
    raise RuntimeError(f"Failed to generate chokepoint map for seed {seed}")


def _gen_clustered(rng: random.Random, seed: int) -> dict[str, Any]:
    """Dense 2-3 spot hubs + 4-6 isolated perimeter unique-brand spots + sawtooth days."""
    for _ in range(120):
        w = rng.choice([28, 30, 32])
        h = rng.choice([28, 30, 32])
        N = w * h
        nbrs = _neighbors_map(w, h)
        flat = [PLAIN] * N

        # Organic clustered terrain + road web
        _grow_blobs(rng, nbrs, flat, ROAD, int(rng.uniform(0.28, 0.34) * N), n_seeds=rng.randint(8, 14), protected=set(), spread_prob=0.58)
        road_guard = [v for c in range(N) if flat[c] == ROAD for v in nbrs[c] if flat[v] == PLAIN]
        rng.shuffle(road_guard)
        protected = set(road_guard[: max(60, int(0.15 * N))])

        _grow_blobs(rng, nbrs, flat, POND, int(rng.uniform(0.18, 0.24) * N), n_seeds=rng.randint(5, 10), protected=protected, spread_prob=0.65)
        _grow_blobs(rng, nbrs, flat, MOUNTAIN, int(rng.uniform(0.15, 0.20) * N), n_seeds=rng.randint(5, 10), protected=protected, spread_prob=0.60)
        if not _repair_connectivity(rng, nbrs, flat, w, h):
            continue

        cells = _to_2d(flat, w, h)
        grid = HexGrid(w, h, cells)
        plains = [q for q in range(N) if flat[q] == PLAIN]
        road_adj = [q for q in plains if any(flat[v] == ROAD for v in nbrs[q])]

        agents = rng.choice([4, 5, 5, 6])
        n_spots = rng.randint(26, 34)
        n_isolated = rng.randint(4, 6)
        n_hub_spots = n_spots - n_isolated
        if len(road_adj) < n_spots + agents:
            continue

        # Pick 2-3 interior hubs
        n_hubs = rng.choice([2, 3])
        interior = [
            c for c in road_adj
            if (h // 5 <= c // w <= 4 * h // 5) and (w // 5 <= c % w <= 4 * w // 5)
        ]
        if len(interior) < n_hubs:
            continue
        hubs = [rng.choice(interior)]
        while len(hubs) < n_hubs:
            best = max(interior, key=lambda c: min(grid.hex_distance(c, hb) for hb in hubs))
            if best in hubs:
                break
            hubs.append(best)

        # Pick isolated spots greedily maximizing min distance from hubs (and from each other)
        isolated: list[int] = []
        chosen_set: set[int] = set()
        for _ in range(n_isolated):
            cand = [c for c in road_adj if c not in chosen_set]
            # Weighted score: far from hubs, and far from already picked isolated spots
            cand.sort(
                key=lambda c: (
                    min(grid.hex_distance(c, hb) for hb in hubs)
                    + (0.65 * min(grid.hex_distance(c, iso) for iso in isolated) if isolated else 0.0)
                ),
                reverse=True,
            )
            pick = cand[rng.randrange(min(4, len(cand)))]
            isolated.append(pick)
            chosen_set.add(pick)

        # Pick hub spots strongly concentrated around the hubs
        hub_pool = [c for c in road_adj if c not in chosen_set]
        hub_pool.sort(key=lambda c: min(grid.hex_distance(c, hb) for hb in hubs))
        near_slice = hub_pool[: min(len(hub_pool), int(n_hub_spots * 1.45) + 4)]
        if len(near_slice) < n_hub_spots:
            continue
        hub_spots = rng.sample(near_slice, n_hub_spots)
        spot_cells = sorted(isolated + hub_spots)
        taken = set(spot_cells)
        agent_cells = _place_agents(rng, grid, [q for q in plains if q not in taken], agents)
        if not agent_cells:
            continue

        # Force each isolated spot to have a UNIQUE brand (freq = 1), hub spots share remaining brands
        n_hub_brands = rng.randint(max(10, int(n_hub_spots * 0.55)), max(11, int(n_hub_spots * 0.85)))
        hub_brands = list(range(n_isolated, n_isolated + n_hub_brands)) + [
            rng.randrange(n_isolated, n_isolated + n_hub_brands)
            for _ in range(n_hub_spots - n_hub_brands)
        ]
        rng.shuffle(hub_brands)
        brand_by_pos: dict[int, int] = {}
        for idx, pos in enumerate(isolated):
            brand_by_pos[pos] = idx
        for pos, b in zip(hub_spots, hub_brands):
            brand_by_pos[pos] = b

        # Sawtooth days: long farming days alternating with tight short C2-trap days
        days = rng.randint(8, 10)
        day_steps = []
        for d in range(days):
            if d % 2 == 0:
                day_steps.append(rng.randint(150, 235))
            else:
                day_steps.append(rng.randint(58, 94))
        day_seconds = [rng.choice([30, 45])] * days
        fuel = rng.randint(95, 215)
        busy = rng.randint(1, 3)
        jammed = busy + rng.randint(1, 4)
        spots = [{"pos": pos, "brand": brand_by_pos[pos], "stocks": agents} for pos in spot_cells]
        return {
            "game_id": f"ood-clustered-{seed}",
            "is_practice": True,
            "map": {"width": w, "height": h, "cells": cells},
            "players": 1,
            "daySteps": day_steps,
            "daySeconds": day_seconds,
            "fuelLimits": fuel,
            "spots": spots,
            "busyThreshold": busy,
            "jammedThreshold": jammed,
            "agent_selection_time_limit": 60.0,
            "teams": [{"team_id": 1, "agents": agent_cells}],
        }
    raise RuntimeError(f"Failed to generate clustered map for seed {seed}")


def _gen_extreme(rng: random.Random, seed: int, variant: int) -> dict[str, Any]:
    """Five hard unseen parameter combinations strictly inside official HEXUDON rules."""
    v = variant % 5
    for _ in range(150):
        if v == 0:
            # High-agent (7-8) + tight fuel (65-120)
            w, h = rng.choice([(30, 30), (32, 30), (32, 32)])
            road_f, mtn_f, pond_f = 0.30, 0.18, 0.20
            agents = rng.choice([7, 8])
            days = rng.randint(8, 10)
            day_steps = [rng.randint(75, 185) for _ in range(days)]
            fuel = rng.randint(65, 120)
            n_spots = rng.randint(32, 40)
            n_brands = rng.randint(24, min(34, n_spots))
            busy = rng.randint(1, 3)
            jammed = busy + rng.randint(1, 4)
            stock_fn = lambda: agents
            subtag = "hi_agents_low_fuel"
        elif v == 1:
            # Scarce mixed stocks (mostly 1-2)
            w, h = rng.choice([(26, 26), (28, 28), (30, 30)])
            road_f, mtn_f, pond_f = 0.30, 0.18, 0.22
            agents = rng.choice([5, 6])
            days = rng.randint(8, 10)
            day_steps = [rng.randint(70, 210) for _ in range(days)]
            fuel = rng.randint(100, 210)
            n_spots = rng.randint(28, 34)
            n_brands = rng.randint(22, min(30, n_spots))
            busy = rng.randint(1, 3)
            jammed = busy + rng.randint(1, 4)
            stock_fn = lambda: rng.choices([1, 2, agents], weights=[50, 30, 20])[0]
            subtag = "scarce_stocks"
        elif v == 2:
            # Wild day-step volatility + harsh traffic
            w, h = rng.choice([(28, 30), (30, 32), (32, 32)])
            road_f, mtn_f, pond_f = 0.32, 0.20, 0.22
            agents = rng.choice([4, 5, 6])
            days = rng.randint(8, 10)
            day_steps = [
                rng.randint(48, 68) if (d % 2 == 1) else rng.randint(195, 255)
                for d in range(days)
            ]
            fuel = rng.randint(85, 150)
            n_spots = rng.randint(28, 32)
            n_brands = rng.randint(24, n_spots)
            busy = rng.randint(1, 2)
            jammed = busy + rng.randint(1, 2)
            stock_fn = lambda: agents
            subtag = "volatile_days"
        elif v == 3:
            # Compact high-density crush (16..22, 6-8 agents, low fuel, busy 1-2)
            w = rng.randint(16, 22)
            h = rng.randint(16, 22)
            road_f, mtn_f, pond_f = 0.30, 0.14, 0.16
            agents = rng.choice([6, 7, 8])
            days = rng.randint(6, 9)
            day_steps = [rng.randint(60, 145) for _ in range(days)]
            fuel = rng.randint(60, 105)
            n_spots = rng.randint(20, 26)
            n_brands = rng.randint(16, min(24, n_spots))
            busy = rng.randint(1, 2)
            jammed = busy + rng.randint(1, 3)
            stock_fn = lambda: rng.choice([max(1, agents - 2), agents])
            subtag = "compact_crush"
        else:
            # Mountain-heavy low-road high-fuel-burn map
            w, h = rng.choice([(26, 28), (28, 30), (30, 32)])
            road_f, mtn_f, pond_f = rng.uniform(0.16, 0.22), rng.uniform(0.26, 0.30), rng.uniform(0.18, 0.22)
            agents = rng.choice([4, 5, 6])
            days = rng.randint(7, 10)
            day_steps = [rng.randint(70, 195) for _ in range(days)]
            fuel = rng.randint(90, 170)
            n_spots = rng.randint(22, 28)
            n_brands = rng.randint(18, min(26, n_spots))
            busy = rng.randint(1, 2)
            jammed = busy + rng.randint(1, 3)
            stock_fn = lambda: agents
            subtag = "mountain_burn"

        N = w * h
        nbrs = _neighbors_map(w, h)
        flat = [PLAIN] * N
        _grow_blobs(rng, nbrs, flat, ROAD, int(road_f * N), n_seeds=rng.randint(6, 14), protected=set(), spread_prob=0.52)
        road_guard = [c for c in range(N) if flat[c] == PLAIN and any(flat[nb] == ROAD for nb in nbrs[c])]
        rng.shuffle(road_guard)
        protected = set(road_guard[: max(n_spots + agents + 8, int(0.15 * N))])
        _grow_blobs(rng, nbrs, flat, POND, int(pond_f * N), n_seeds=rng.randint(4, 10), protected=protected, spread_prob=0.58)
        _grow_blobs(rng, nbrs, flat, MOUNTAIN, int(mtn_f * N), n_seeds=rng.randint(5, 12), protected=protected, spread_prob=0.60)
        if not _repair_connectivity(rng, nbrs, flat, w, h):
            continue

        cells = _to_2d(flat, w, h)
        grid = HexGrid(w, h, cells)
        plains = [q for q in range(N) if flat[q] == PLAIN]
        road_adj = [q for q in plains if any(flat[nb] == ROAD for nb in nbrs[q])]
        if len(road_adj) < n_spots or len(plains) < n_spots + agents:
            continue
        spot_cells = sorted(rng.sample(road_adj, n_spots))
        taken = set(spot_cells)
        agent_cells = _place_agents(rng, grid, [q for q in plains if q not in taken], agents)
        if not agent_cells:
            continue

        brands = list(range(n_brands)) + [rng.randrange(n_brands) for _ in range(n_spots - n_brands)]
        rng.shuffle(brands)
        day_seconds = [rng.choice([30, 45])] * days
        spots = [{"pos": pos, "brand": b, "stocks": stock_fn()} for pos, b in zip(spot_cells, brands)]
        return {
            "game_id": f"ood-extreme-{subtag}-{seed}",
            "is_practice": True,
            "map": {"width": w, "height": h, "cells": cells},
            "players": 1,
            "daySteps": day_steps,
            "daySeconds": day_seconds,
            "fuelLimits": fuel,
            "spots": spots,
            "busyThreshold": busy,
            "jammedThreshold": jammed,
            "agent_selection_time_limit": 60.0,
            "teams": [{"team_id": 1, "agents": agent_cells}],
        }
    raise RuntimeError(f"Failed to generate extreme(v={v}) map for seed {seed}")


def _gen_arena(rng: random.Random, seed: int) -> dict[str, Any]:
    """Contest-realistic semi-clustered map with arterial road loops, tuned for solo + multi-team arenas."""
    for _ in range(120):
        w = rng.choice([26, 28, 30, 32])
        h = rng.choice([26, 28, 30, 32])
        N = w * h
        nbrs = _neighbors_map(w, h)
        flat = [PLAIN] * N
        protected: set[int] = set()

        # Build a ring of 4-5 arterial road corridors connecting map quadrants
        ring_pts = [
            (rng.randint(3, h // 3), rng.randint(3, w // 3)),
            (rng.randint(3, h // 3), rng.randint(2 * w // 3, w - 4)),
            (rng.randint(2 * h // 3, h - 4), rng.randint(2 * w // 3, w - 4)),
            (rng.randint(2 * h // 3, h - 4), rng.randint(3, w // 3)),
        ]
        ring_cells = [r * w + c for r, c in ring_pts]
        center_cell = (h // 2 + rng.randint(-2, 2)) * w + (w // 2 + rng.randint(-2, 2))
        for a, b in zip(ring_cells, ring_cells[1:] + ring_cells[:1]):
            protected.update(_carve_road_path(rng, nbrs, flat, a, b, avoid_pond=False))
        # Connect 2 spokes through center
        for idx in (0, 2):
            protected.update(_carve_road_path(rng, nbrs, flat, ring_cells[idx], center_cell, avoid_pond=False))

        # Top up local roads mildly
        target_road = int(rng.uniform(0.27, 0.34) * N)
        cur_road = flat.count(ROAD)
        if target_road > cur_road:
            _grow_blobs(rng, nbrs, flat, ROAD, target_road - cur_road, n_seeds=rng.randint(8, 15), protected=set(), spread_prob=0.45)

        road_guard = [c for c in range(N) if flat[c] == PLAIN and any(flat[nb] == ROAD for nb in nbrs[c])]
        rng.shuffle(road_guard)
        protected.update(road_guard[: max(55, int(0.14 * N))])

        _grow_blobs(rng, nbrs, flat, POND, int(rng.uniform(0.18, 0.25) * N), n_seeds=rng.randint(8, 16), protected=protected, spread_prob=0.50)
        _grow_blobs(rng, nbrs, flat, MOUNTAIN, int(rng.uniform(0.15, 0.22) * N), n_seeds=rng.randint(8, 16), protected=protected, spread_prob=0.48)
        if not _repair_connectivity(rng, nbrs, flat, w, h):
            continue

        cells = _to_2d(flat, w, h)
        grid = HexGrid(w, h, cells)
        plains = [q for q in range(N) if flat[q] == PLAIN]
        road_adj = [q for q in plains if any(flat[nb] == ROAD for nb in nbrs[q])]

        agents = rng.choice([4, 5, 5, 6])
        n_spots = rng.randint(24, min(34, max(24, w + 2)))
        tight_brands = (seed % 2 == 0)
        n_brands = rng.randint(int(n_spots * 0.90), n_spots) if tight_brands else rng.randint(int(n_spots * 0.60), int(n_spots * 0.80))
        if len(road_adj) < n_spots:
            continue
        spot_cells = sorted(rng.sample(road_adj, n_spots))
        taken = set(spot_cells)
        agent_cells = _place_agents(rng, grid, [q for q in plains if q not in taken], agents)
        if not agent_cells:
            continue

        brands = list(range(n_brands)) + [rng.randrange(n_brands) for _ in range(n_spots - n_brands)]
        rng.shuffle(brands)
        days = rng.randint(7, 10)
        day_steps = [rng.randint(60, 140) if tight_brands else rng.randint(65, 220) for _ in range(days)]
        day_seconds = [rng.choice([30, 45])] * days
        fuel = rng.randint(75, 130) if (seed % 3 == 0) else rng.randint(135, 260)
        busy = rng.randint(1, 3)
        jammed = busy + rng.randint(1, 4)
        mixed_stocks = (seed % 3 == 1)
        spots = [
            {
                "pos": pos,
                "brand": b,
                "stocks": rng.choice([max(1, agents - 1), agents]) if mixed_stocks else agents,
            }
            for pos, b in zip(spot_cells, brands)
        ]
        return {
            "game_id": f"ood-arena-{seed}",
            "is_practice": True,
            "map": {"width": w, "height": h, "cells": cells},
            "players": 1,
            "daySteps": day_steps,
            "daySeconds": day_seconds,
            "fuelLimits": fuel,
            "spots": spots,
            "busyThreshold": busy,
            "jammedThreshold": jammed,
            "agent_selection_time_limit": 60.0,
            "teams": [{"team_id": 1, "agents": agent_cells}],
        }
    raise RuntimeError(f"Failed to generate arena map for seed {seed}")


def generate_ood(family: str, seed: int, variant: int = 0) -> dict[str, Any]:
    """Generate one deterministic OOD instance in the server question schema."""
    if family not in FAMILIES:
        raise ValueError(f"Unknown OOD family '{family}'. Expected one of {FAMILIES}")
    rng = random.Random(f"ood:{family}:{seed}:var={variant}:v{OOD_GENERATOR_VERSION}")
    if family == "chokepoint":
        return _gen_chokepoint(rng, seed)
    if family == "clustered":
        return _gen_clustered(rng, seed)
    if family == "extreme":
        return _gen_extreme(rng, seed, variant=variant)
    return _gen_arena(rng, seed)
