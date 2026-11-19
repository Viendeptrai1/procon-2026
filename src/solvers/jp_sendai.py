"""`sendai`: a Python rebuild of the WORKFLOW of Sendai Kosen Hirose (Procon 37 Japan, 3rd place), VN rules.

Taken from their SOLUTION.md (ideas only):
  * plans as visit / refuel EVENTS compiled to moves along three path trees (time-first 10000t+f,
    fuel-first 10000f+t, compromise 3t+4f), with fuel repair by adding a rendezvous (§5);
  * a PORTFOLIO of differently-minded searches every day (coverage-first, balanced, servings-heavy,
    servings-high), each an insertion + ruin&recreate search that keeps a small elite pool (§3, §5);
  * every candidate is rolled out to the END of the match (later days planned by a fast planner) and the
    match tuple (C1 distinct, C2 daily types, C3 servings) decides, not today's score alone (§6);
  * rollouts under a nominal and a bad traffic scenario; a challenger replaces the primary candidate only
    if it is not worse on C1/C2 in any scenario it was evaluated in (§9);
  * an all-wait plan is always kept as the fallback; every submitted plan is replayed exactly (§7);
  * agent kinds: all placements of 0, 1 or 2 refuel agents (1 + A + A(A-1)/2), screened with a fast
    full-match rollout, the best few re-evaluated with a stronger one (§4);
  * the chosen candidate's planned next day is kept as tomorrow's warm start (§10).
Not rebuilt: the 8 C++ binaries, the multi-day pattern repetition of planner_v10, the dynamic CPU
allocator. One process, Python.
"""

from __future__ import annotations

import itertools
import random
import time
from typing import Optional

from ..core.simulator import HexudonSimulator
from .base import BaseSolver
from .jp_akashi import worse_traffic
from .jp_core import (MODES_SENDAI, Day, DayGrid, Plan, greedy_insert, plan_signature, repair_fuel,
                      ruin_recreate, trim)

PROFILES = {               # (w_new_brand, w_brand_today, w_serving, w_fuel_short)
    "coverage": (100000.0, 1500.0, 5.0, 15.0),
    "balanced": (100000.0, 1500.0, 20.0, 15.0),
    "balls": (100000.0, 1500.0, 45.0, 10.0),
    "balls_high": (100000.0, 1200.0, 90.0, 6.0),
}


class SendaiSolver(BaseSolver):
    def __init__(self, seed: int = 0, time_frac: float = 0.35, kind_time: float = 15.0, gen_frac: float = 0.55,
                 elite: int = 4, max_refuel: int = 2, profiles: str = "coverage,balanced,balls,balls_high",
                 time_limit: Optional[float] = None):
        super().__init__("Sendai-style portfolio")
        self.seed = seed
        self.time_frac, self.time_limit, self.kind_time = time_frac, time_limit, kind_time
        self.gen_frac, self.elite, self.max_refuel = gen_frac, elite, max_refuel
        self.profiles = [p for p in profiles.split(",") if p in PROFILES]
        self.rng = random.Random(seed)
        self.global_brands: set = set()
        self.carry: Optional[Plan] = None
        self.carry_pos = None

    # ------------------------------------------------------------------------------- one-day search
    @staticmethod
    def _obj(day: Day, prof: str):
        wk, wd, ws, wf = PROFILES[prof]

        def f(res):
            return res.value(wk, wd, ws) + day.fuel_terms(res, wf) - 0.1 * sum(res.steps_used.values()) - 300 * res.missed
        return f

    def _construct(self, day: Day, obj, deadline: float = float("inf")) -> tuple[Plan, object]:
        p, _ = greedy_insert(day, day.empty_plan(), self.rng, obj, modes=(0,), deadline=deadline)
        res = day.compile(p)
        p, _, res = repair_fuel(day, p, obj, res)
        return p, res

    def _lns(self, day: Day, obj, start: list[Plan], budget: float) -> list[tuple[float, Plan, object]]:
        """Insertion + ruin&recreate with an elite pool (Sendai keeps several good plans to avoid one optimum)."""
        rng = self.rng
        pool = []
        for p in start:
            r = day.compile(p)
            pool.append((obj(r), p, r))
        pool.sort(key=lambda x: -x[0])
        end = time.perf_counter() + budget
        nm = len(day.g.modes)
        while time.perf_counter() < end:
            v0, p0, _ = rng.choice(pool)
            q = ruin_recreate(day, p0, rng, obj, modes=(rng.randrange(nm),), n_routes=rng.choice((1, 2)))
            r = day.compile(q)
            q, v, r = repair_fuel(day, q, obj, r) if (r.cut or r.missed) else (q, obj(r), r)
            sig = plan_signature(r)
            if any(plan_signature(x[2]) == sig for x in pool):
                continue
            if len(pool) < self.elite or v > pool[-1][0]:
                pool.append((v, q, r))
                pool.sort(key=lambda x: -x[0])
                del pool[self.elite:]
        return pool

    def _quick_day(self, board, d: int, kinds, pos, fuel, traffics, brands, warm: Optional[Plan] = None):
        """Fast planner used inside rollouts: construction + fuel repair (+ warm start if it still applies)."""
        D = len(board.day_steps)
        g = DayGrid(board, traffics, MODES_SENDAI)
        day = Day(board, g, board.day_steps[d], kinds, pos, fuel, brands, last_day=(d == D - 1))
        obj = self._obj(day, "balanced")
        p, r = self._construct(day, obj)
        if warm is not None:
            rw = day.compile(warm)
            if obj(rw) > obj(r):
                p, r = warm, rw
        return p, r

    def _rollout(self, board, d0: int, kinds, res0, traffics, brands0: set, deadline: float):
        """Play the rest of the match with the fast planner; returns ((C1, C2, C3), next_day_plan, complete)."""
        D = len(board.day_steps)
        brands = brands0 | res0.brands
        c2, c3 = res0.kday, res0.servings
        pos, fuel = res0.end_pos, res0.end_fuel
        first = None
        for d in range(d0 + 1, D):
            if time.perf_counter() > deadline:
                return (len(brands), c2, c3), first, False
            p, r = self._quick_day(board, d, kinds, pos, fuel, traffics, brands)
            if first is None:
                first = p
            brands |= r.brands
            c2 += r.kday
            c3 += r.servings
            pos, fuel = r.end_pos, r.end_fuel
        return (len(brands), c2, c3), first, True

    # ------------------------------------------------------------------------------- kinds
    def select_agent_types(self, board, initial_agents: list[int]) -> list[int]:
        n = len(initial_agents)
        self.global_brands = set()
        self.carry = None
        opts = []
        for k in range(0, min(self.max_refuel, n - 1) + 1):
            for comb in itertools.combinations(range(n), k):
                opts.append([1 if j in comb else 0 for j in range(n)])
        t_end = time.perf_counter() + self.kind_time
        scored = []
        for kinds in opts:                                  # stage 1: fast rollout of the whole match
            if time.perf_counter() > t_end - 1.0 and scored:
                break
            fuel = [board.fuel_limits if k == 0 else 0 for k in kinds]
            p, r = self._quick_day(board, 0, kinds, list(initial_agents), fuel, {}, set())
            tup, _, done = self._rollout(board, 0, kinds, r, {}, set(), t_end)
            scored.append((tup, kinds))
        scored.sort(key=lambda x: x[0], reverse=True)
        best = scored[0][1] if scored else [0] * (n - 1) + [1]
        # stage 2: a stronger day 1 (portfolio search) for the top few, then the same rollout
        top = [k for _, k in scored[:3]]
        left = t_end - time.perf_counter()
        if left > 1.0 and len(top) > 1:
            per = left / len(top)
            best_t = None
            for kinds in top:
                fuel = [board.fuel_limits if k == 0 else 0 for k in kinds]
                g = DayGrid(board, {}, MODES_SENDAI)
                day = Day(board, g, board.day_steps[0], kinds, list(initial_agents), fuel, set(),
                          last_day=len(board.day_steps) == 1)
                obj = self._obj(day, "coverage")
                p, r = self._construct(day, obj)
                pool = self._lns(day, obj, [p], per * 0.5)
                tup, _, _ = self._rollout(board, 0, kinds, pool[0][2], {}, set(), time.perf_counter() + per * 0.5)
                if best_t is None or tup > best_t:
                    best_t, best = tup, kinds
        return best

    # ------------------------------------------------------------------------------- day
    def solve_day(self, day_idx: int, day_state, board, team_config) -> list[list[int]]:
        t0 = time.perf_counter()
        D = len(board.day_steps)
        budget = self.time_limit if self.time_limit is not None else self.time_frac * float(board.day_seconds[day_idx])
        last = day_idx == D - 1
        kinds = [int(a.kind) for a in day_state.agents]
        pos = [a.pos for a in day_state.agents]
        fuel = [a.fuel for a in day_state.agents]
        S = board.day_steps[day_idx]
        g = DayGrid(board, day_state.traffics, MODES_SENDAI)
        day = Day(board, g, S, kinds, pos, fuel, self.global_brands, last_day=last)

        # 1) portfolio: each profile builds and improves its own plans
        gen = budget * (1.0 if last else self.gen_frac)
        per = gen / max(1, len(self.profiles))
        cands: dict = {}
        primary_sig = None
        for k, prof in enumerate(self.profiles):
            obj = self._obj(day, prof)
            starts = [self._construct(day, obj)[0]]
            if self.carry is not None and self.carry_pos == pos:
                starts.append(self.carry)
            pool = self._lns(day, obj, starts, max(0.02, per - 0.01))
            for v, p, r in pool[:2]:
                sig = plan_signature(r)
                cands.setdefault(sig, (prof, p, r))
                if k == 0 and primary_sig is None:
                    primary_sig = sig

        # 2) choose: last day by today's tuple; otherwise by full-match rollouts (nominal, then bad)
        items = list(cands.values())
        chosen = None
        if last:
            items.sort(key=lambda x: x[2].key(), reverse=True)
            order = items
        else:
            deadline = t0 + budget
            ranked = []
            for prof, p, r in sorted(items, key=lambda x: x[2].key(), reverse=True):
                if time.perf_counter() > deadline:
                    break
                tup, nxt, done = self._rollout(board, day_idx, kinds, r, day_state.traffics, self.global_brands, deadline)
                if done:
                    ranked.append([tup, prof, p, r, nxt, None])
            ranked.sort(key=lambda x: x[0], reverse=True)
            # bad-traffic scenario for the top two; robust rule: no C1/C2 loss vs. the primary candidate
            for row in ranked[:2]:
                if time.perf_counter() > deadline:
                    break
                full = day.compile(row[2], record_roads=True)
                bad = worse_traffic(board, day_state.traffics, full.road_steps)
                tup, _, done = self._rollout(board, day_idx, kinds, row[3], bad, self.global_brands, deadline)
                row[5] = tup if done else None
            if ranked:
                prim = next((x for x in ranked if plan_signature(x[3]) == primary_sig), ranked[0])
                best = prim
                for row in ranked:
                    if row is prim:
                        continue
                    ok = row[0][:2] >= prim[0][:2] and (row[5] is None or prim[5] is None or row[5][:2] >= prim[5][:2])
                    if ok and row[0] > best[0]:
                        best = row
                chosen = best
                order = [(best[1], best[2], best[3])] + [(x[1], x[2], x[3]) for x in ranked if x is not best]
            else:
                items.sort(key=lambda x: x[2].key(), reverse=True)
                order = items
        for prof, p, r in order:
            sim = HexudonSimulator.from_day_state(board, day_state)
            out = sim.simulate_day(r.actions)
            if out.valid:
                self.global_brands |= set(out.brands_collected_today)
                if chosen is not None and p is chosen[2]:
                    self.carry, self.carry_pos = chosen[4], r.end_pos
                else:
                    self.carry = None
                return r.actions
        self.carry = None
        return [[-S] for _ in day_state.agents]
