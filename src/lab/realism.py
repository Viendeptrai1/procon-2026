"""Does a generated instance set look like the official maps? Per-map statistics + set-level comparison.

Each statistic is either a hard constraint (must hold on every map) or a z-score against a null
model built on the same map (shuffled terrain, or random plain cells for spots/agents). A generated
set reproduces the official generator when its per-map z-scores are distributed like the practice
maps' z-scores (two-sample Mann–Whitney test, Bonferroni-corrected over all tested statistics) and
every constraint holds.
"""

from __future__ import annotations
import random
from collections import Counter, deque
from typing import Any

import numpy as np
from scipy import stats

from ..core.hex_grid import HexGrid
from .generator import AGENT_MIN_SPACING, TIERS
from .instances import Instance, load_set

PLAIN, ROAD, MOUNTAIN, POND = 0, 1, 2, 3


def _nb(g: HexGrid, p: int) -> list[int]:
    return [v for _, v in g.get_all_neighbors(p)]


def _same_type_frac(flat: list[int], g: HexGrid) -> float:
    same = tot = 0
    for p in range(len(flat)):
        for v in _nb(g, p):
            if v > p:
                tot += 1
                same += flat[v] == flat[p]
    return same / tot


def _connected(flat: list[int], g: HexGrid) -> bool:
    passable = [p for p in range(len(flat)) if flat[p] != POND]
    seen, q = {passable[0]}, deque([passable[0]])
    while q:
        u = q.popleft()
        for v in _nb(g, u):
            if v not in seen and flat[v] != POND:
                seen.add(v)
                q.append(v)
    return len(seen) == len(passable)


def _cells_feats(g: HexGrid, flat: list[int], W: int, H: int, cells: list[int]) -> dict[str, float]:
    return {
        "road_nb": float(np.mean([sum(flat[v] == ROAD for v in _nb(g, p)) / len(_nb(g, p)) for p in cells])),
        "nn_hex": float(np.mean([min(g.hex_distance(p, q) for q in cells if q != p) for p in cells])),
        "edge": float(np.mean([min(p // W, H - 1 - p // W, p % W, W - 1 - p % W) for p in cells])),
    }


def _z(obs: float, null: list[float]) -> float:
    a = np.asarray(null)
    return float((obs - a.mean()) / (a.std() + 1e-12))


def map_stats(board, team, n_null: int = 200, seed: int = 0) -> dict[str, Any]:
    rng = random.Random(seed)
    W, H = board.width, board.height
    flat = [c for row in board.cells for c in row]
    g = HexGrid(W, H, board.cells)
    n = W * H
    cnt = Counter(flat)
    spots = [s.pos for s in board.spots]
    agents = list(team.agents)
    plains = [p for p in range(n) if flat[p] == PLAIN]

    shuffled = []
    for _ in range(20):
        f = flat[:]
        rng.shuffle(f)
        shuffled.append(_same_type_frac(f, HexGrid(W, H, [f[r * W:(r + 1) * W] for r in range(H)])))

    spot_pool = [p for p in plains if p not in agents]
    agent_pool = [p for p in plains if p not in spots]
    spot_obs, agent_obs = _cells_feats(g, flat, W, H, spots), _cells_feats(g, flat, W, H, agents)
    spot_null = [_cells_feats(g, flat, W, H, rng.sample(spot_pool, len(spots))) for _ in range(n_null)]
    agent_null = [_cells_feats(g, flat, W, H, rng.sample(agent_pool, len(agents))) for _ in range(n_null)]

    sizes = list(Counter(s.brand for s in board.spots).values())
    k = len(sizes)
    sim_var = [np.var(list(Counter(list(range(k)) + [rng.randrange(k) for _ in range(len(spots) - k)]).values()))
               for _ in range(n_null)]
    lab = [s.brand for s in board.spots]

    def brand_dist(labels):
        d = [g.hex_distance(spots[i], spots[j]) for i in range(len(spots)) for j in range(i + 1, len(spots))
             if labels[i] == labels[j]]
        return float(np.mean(d)) if d else 0.0
    brand_null = []
    for _ in range(n_null // 2):
        l2 = lab[:]
        rng.shuffle(l2)
        brand_null.append(brand_dist(l2))

    exact = any(all(cnt[t] == int(f * n) for t, f in tier["fracs"].items()) for tier in TIERS.values())
    agent_min = min(g.hex_distance(a, b) for i, a in enumerate(agents) for b in agents[i + 1:])
    return {
        # hard constraints of the official generator
        "c_exact_terrain_counts": exact,
        "c_connected": _connected(flat, g),
        "c_spots_on_plain": all(flat[p] == PLAIN for p in spots),
        "c_spots_road_adjacent": all(any(flat[v] == ROAD for v in _nb(g, p)) for p in spots),
        "c_agents_plain_nonspot": all(flat[a] == PLAIN and a not in spots for a in agents),
        "c_agent_spacing": agent_min >= AGENT_MIN_SPACING,
        # z-scores against the per-map null model
        "z_terrain_clustering": _z(_same_type_frac(flat, g), shuffled),
        "z_spot_road_nb": _z(spot_obs["road_nb"], [x["road_nb"] for x in spot_null]),
        "z_spot_spacing": _z(spot_obs["nn_hex"], [x["nn_hex"] for x in spot_null]),
        "z_spot_edge": _z(spot_obs["edge"], [x["edge"] for x in spot_null]),
        "z_agent_spacing": _z(agent_obs["nn_hex"], [x["nn_hex"] for x in agent_null]),
        "z_agent_edge": _z(agent_obs["edge"], [x["edge"] for x in agent_null]),
        "z_agent_road_nb": _z(agent_obs["road_nb"], [x["road_nb"] for x in agent_null]),
        "q_brand_size_var": float(np.mean(np.asarray(sim_var) < np.var(sizes))),   # ~U(0,1) under our brand model
        "z_same_brand_distance": _z(brand_dist(lab), brand_null),
        # raw values
        "agent_min_pair_hex": agent_min,
        "max_brand_size": max(sizes),
        "day_steps": list(board.day_steps),
        "fuel": board.fuel_limits,
    }


def tier_of(board) -> str:
    """Official difficulty tier, recognised by the exact terrain counts; '-' if none matches."""
    n = board.width * board.height
    cnt = Counter(c for row in board.cells for c in row)
    for name, tier in TIERS.items():
        if all(cnt[t] == int(f * n) for t, f in tier["fracs"].items()):
            return name
    return "-"


def official_maps(tier: str) -> list[Instance]:
    """Distinct official maps (practice set + Mock Contest) of one tier; identical maps counted once."""
    seen, out = set(), []
    for set_name in ("practice", "mock"):
        for name, board, team in load_set(set_name)[0]:
            key = (str(board.cells), tuple(team.agents))
            if key in seen or tier_of(board) != tier:
                continue
            seen.add(key)
            out.append((f"{set_name}:{name}", board, team))
    return out


MIN_REF_FOR_TESTS = 5


def compare_sets(ref: list[dict[str, Any]], cand: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per statistic: reference vs candidate summary and a verdict.

    With fewer than MIN_REF_FOR_TESTS reference maps only the hard constraints are judged.
    """
    rows = []
    few = len(ref) < MIN_REF_FOR_TESTS
    for key in ref[0]:
        if key.startswith("c_"):
            r = np.mean([m[key] for m in ref])
            c = np.mean([m[key] for m in cand])
            rows.append({"stat": key, "kind": "constraint", "ref": r, "cand": c,
                         "p": None, "ok": bool(c == r == 1.0 or (r < 1.0 and c <= 1.0))})
        elif key.startswith(("z_", "q_")):
            r = [m[key] for m in ref]
            c = [m[key] for m in cand]
            p = None if few else float(stats.mannwhitneyu(r, c).pvalue)
            rows.append({"stat": key, "kind": "z" if key.startswith("z_") else "quantile",
                         "ref": float(np.mean(r)), "cand": float(np.mean(c)), "p": p, "ok": True if few else p >= 0.05})
    steps_r = [x for m in ref for x in m["day_steps"]]
    steps_c = [x for m in cand for x in m["day_steps"]]
    p = None if few else float(stats.ks_2samp(steps_r, steps_c).pvalue)
    rows.append({"stat": "day_steps (KS)", "kind": "distribution", "ref": float(np.mean(steps_r)),
                 "cand": float(np.mean(steps_c)), "p": p, "ok": True})
    # Many tests at once: fail only below the Bonferroni threshold, flag 0.05 > p >= threshold as WATCH.
    tested = [r for r in rows if r["p"] is not None]
    alpha = 0.05 / max(len(tested), 1)
    for r in rows:
        if r["p"] is None:
            r["verdict"] = ("OK" if r["ok"] else "MISMATCH") if r["kind"] == "constraint" else "n/a (few maps)"
        else:
            r["ok"] = r["p"] >= alpha
            r["verdict"] = "MISMATCH" if not r["ok"] else ("WATCH" if r["p"] < 0.05 else "OK")
    return rows


def set_stats(instances: list[Instance], n_null: int = 200) -> list[dict[str, Any]]:
    return [dict(map_stats(b, t, n_null=n_null, seed=i), name=name) for i, (name, b, t) in enumerate(instances)]
