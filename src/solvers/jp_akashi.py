"""`akashi`: a Python rebuild of the WORKFLOW of Akashi Kosen (Procon 37 Japan, 2nd place), VN rules.

What is taken from their write-up (docs/research/procon37_japan_top_teams.md §5), not from their code:
  * one plan for the whole team per day; the refuel agent has a schedule of up to 4 stops with departure
    times, and patrols carry "meet the refuel agent at stop k" events (§5.3);
  * six path cost modes, three of them deliberately routed through spots (§5.3);
  * value A = 100000*new brands + 1500*brands today + 20*servings, plus end-of-day fuel terms while a
    tomorrow exists (penalty per missing fuel unit to reach the refuel agent, small bonus per fuel left);
  * simulated annealing in 12 cycles, each cooling T = T0*(1-c)^2 + Tmin and restarting from the best;
    move list: insert/remove/replace/swap/2-opt/relocate in a route, move/segment/tail exchange/rotate
    between routes, path mode, refuel stops (add/remove/cell/departure/mode), rendezvous, ruin&recreate;
  * initial solutions: cheapest insertion, yesterday's plan for today, and the reversed routes;
  * tomorrow check: the best few plans of today are each followed by a quick plan of tomorrow (nominal
    traffic and, on maps with <= 16 spots, a worse one; the worse counts) and ranked by
    A0 + 0.75*S1 + 0.05*(S0 - A0) (§5.5);
  * agent kinds: each placement of exactly one refuel agent (and none when 2 tanks cover the match) is
    tried on day 1 (+ day 2 when time allows) and ranked the same way (§5.6).
Not rebuilt: the 77-thread, 3-machine search and its elite sharing; Python here is single-threaded.
"""

from __future__ import annotations

import math
import random
import time
from typing import Optional

from ..core.models import AgentKind, TrafficStatus
from ..core.simulator import HexudonSimulator
from .base import BaseSolver
from .jp_core import (MODES_AKASHI, Day, DayGrid, Plan, greedy_insert, neighbor, plan_signature,
                      refuel_candidates, repair_fuel, ruin_recreate, trim)


def worse_traffic(board, traffics: dict, road_steps: dict) -> dict:
    """Pessimistic scenario: every congested road one level worse, and roads we load a lot become busy."""
    out = dict(traffics)
    for p, st in traffics.items():
        if int(st) > 0:
            out[p] = TrafficStatus(min(2, int(st) + 1))
    for p, k in road_steps.items():
        if k >= board.busy_threshold and int(out.get(p, 0)) == 0:
            out[p] = TrafficStatus.CONGESTED
    return out


class AkashiSolver(BaseSolver):
    def __init__(self, seed: int = 0, time_frac: float = 0.35, kind_time: float = 12.0, w_short: float = 15.0,
                 future_weight: float = 0.75, max_stops: int = 4, cycles: int = 12, T0: float = 300.0,
                 Tmin: float = 20.0, tomorrow_frac: float = 0.33, elites: int = 4, time_limit: Optional[float] = None):
        super().__init__("Akashi-style SA")
        self.seed = seed
        self.time_frac, self.time_limit = time_frac, time_limit
        self.kind_time = kind_time
        self.w_short, self.future_weight = w_short, future_weight
        self.max_stops, self.cycles, self.T0, self.Tmin = max_stops, cycles, T0, Tmin
        self.tomorrow_frac, self.n_elites = tomorrow_frac, elites
        self.rng = random.Random(seed)
        self.global_brands: set = set()
        self.carry: Optional[Plan] = None          # tomorrow's plan found while choosing today's
        self.carry_pos: Optional[list[int]] = None

    # -------------------------------------------------------------------------------- search core
    def _objective(self, day: Day):
        w = self.w_short

        def f(res):
            return res.value() + day.fuel_terms(res, w) - 0.2 * sum(res.steps_used.values()) - 300.0 * res.missed
        return f

    def _anneal(self, day: Day, start: Plan, budget: float, cands: list[int]) -> list[tuple[float, Plan, object]]:
        """SA in `cycles` cycles; returns the best plan of each cycle (distinct), best first."""
        obj = self._objective(day)
        rng = self.rng
        cur = start
        cur_res = day.compile(cur)
        cur_v = obj(cur_res)
        best, best_v, best_res = cur, cur_v, cur_res
        elites: dict = {}
        t_start = time.perf_counter()
        end = t_start + budget
        seg = budget / max(1, self.cycles)
        nm = len(day.g.modes)
        it = 0
        while True:
            now = time.perf_counter()
            if now >= end:
                break
            frac = (now - t_start) / budget
            k = min(self.cycles - 1, int((now - t_start) / seg))
            c = ((now - t_start) - k * seg) / seg
            T = self.Tmin if frac > 0.8 else self.T0 * (1 - c) ** 2 + self.Tmin
            if k != getattr(self, "_cyc", -1):            # new cycle: restart from the best
                self._cyc = k
                cur, cur_v, cur_res = best, best_v, best_res
            it += 1
            if it % 40 == 0:
                cand = ruin_recreate(day, cur, rng, obj, modes=(rng.randrange(nm),))
            else:
                cand = neighbor(day, cur, rng, cands, nm, self.max_stops)
            if cand is None:
                continue
            r = day.compile(cand)
            v = obj(r)
            if v >= cur_v or rng.random() < math.exp((v - cur_v) / T):
                cand = trim(cand, r)
                cur, cur_v, cur_res = cand, v, r
                if v > best_v:
                    best, best_v, best_res = cand, v, r
                    sig = plan_signature(r)
                    elites[sig] = (v, cand, r)
        self._cyc = -1
        elites[plan_signature(best_res)] = (best_v, best, best_res)
        out = sorted(elites.values(), key=lambda x: -x[0])
        return out

    def _initial(self, day: Day, deadline: float) -> Plan:
        obj = self._objective(day)
        cands = []
        p0, _ = greedy_insert(day, day.empty_plan(), self.rng, obj, deadline=deadline)
        res = day.compile(p0)
        p0, _, res = repair_fuel(day, p0, obj, res)
        cands.append(p0)
        rev = p0.copy()
        for i in rev.routes:
            rev.routes[i] = rev.routes[i][::-1]
        cands.append(rev)
        if self.carry is not None and self.carry_pos == day.pos:
            cands.append(self.carry)
        return max(cands, key=lambda p: obj(day.compile(p)))

    def _plan_day(self, board, S: int, kinds, pos, fuel, traffics: dict, brands: set, last: bool,
                  budget: float) -> tuple[Plan, object, Day, list]:
        g = DayGrid(board, traffics, MODES_AKASHI)
        day = Day(board, g, S, kinds, pos, fuel, brands, last_day=last)
        t0 = time.perf_counter()
        start = self._initial(day, t0 + budget * 0.3)
        cands = refuel_candidates(board, g, pos)
        left = max(0.02, budget - (time.perf_counter() - t0))
        el = self._anneal(day, start, left, cands)
        return el[0][1], el[0][2], day, el

    # -------------------------------------------------------------------------------- kinds
    def select_agent_types(self, board, initial_agents: list[int]) -> list[int]:
        n = len(initial_agents)
        self.global_brands = set()
        self.carry = None
        options = [[1 if j == r else 0 for j in range(n)] for r in range(n)] if n > 1 else [[0]]
        if 2 * board.fuel_limits >= sum(board.day_steps):
            options.append([0] * n)
        per = self.kind_time / max(1, len(options))
        best, best_score = options[0], -math.inf
        for kinds in options:
            fuel = [board.fuel_limits if k == 0 else 0 for k in kinds]
            last = len(board.day_steps) == 1
            plan, res, day, _ = self._plan_day(board, board.day_steps[0], kinds, list(initial_agents), fuel, {},
                                               set(), last, per * (0.5 if not last else 1.0))
            score = res.value()
            if not last:
                p2, r2, d2, _ = self._plan_day(board, board.day_steps[1], kinds, res.end_pos, res.end_fuel, {},
                                               res.brands, len(board.day_steps) == 2, per * 0.5)
                score = res.value() + self.future_weight * (r2.value() + d2.fuel_terms(r2, self.w_short))
            if score > best_score:
                best, best_score = kinds, score
        self.carry = None
        return best

    # -------------------------------------------------------------------------------- day
    def solve_day(self, day_idx: int, day_state, board, team_config) -> list[list[int]]:
        t_all = time.perf_counter()
        D = len(board.day_steps)
        budget = self.time_limit if self.time_limit is not None else self.time_frac * float(board.day_seconds[day_idx])
        last = day_idx == D - 1
        kinds = [int(a.kind) for a in day_state.agents]
        pos = [a.pos for a in day_state.agents]
        fuel = [a.fuel for a in day_state.agents]
        S = board.day_steps[day_idx]
        today_budget = budget * (1.0 if last else 1.0 - self.tomorrow_frac)
        plan, res, day, elites = self._plan_day(board, S, kinds, pos, fuel, day_state.traffics, self.global_brands,
                                                last, today_budget)
        chosen = elites[: self.n_elites]
        best_choice = None
        if not last:
            per = max(0.05, (budget - (time.perf_counter() - t_all)) / max(1, len(chosen)))
            nxt_last = day_idx + 1 == D - 1
            for v, p, r in chosen:
                A0, S0 = r.value(), day.fuel_terms(r, self.w_short) + r.value()
                scen = [day_state.traffics]
                if len(board.spots) <= 16:
                    full = day.compile(p, record_roads=True)
                    scen.append(worse_traffic(board, day_state.traffics, full.road_steps))
                S1 = math.inf
                tom = None
                for k, trf in enumerate(scen):
                    p1, r1, d1, _ = self._plan_day(board, board.day_steps[day_idx + 1], kinds, r.end_pos, r.end_fuel,
                                                   trf, self.global_brands | r.brands, nxt_last, per / len(scen))
                    s1 = r1.value() + d1.fuel_terms(r1, self.w_short)
                    if s1 < S1:
                        S1 = s1
                    if k == 0:
                        tom = p1
                score = A0 + self.future_weight * S1 + 0.05 * (S0 - A0)
                if best_choice is None or score > best_choice[0]:
                    best_choice = (score, p, r, tom)
            order = [best_choice] + [(0, p, r, None) for v, p, r in chosen if p is not best_choice[1]]
        else:
            order = [(0, p, r, None) for v, p, r in sorted(chosen, key=lambda x: -x[2].value())]
        # exact check with the VN simulator, best first; waiting is always valid
        for _s, p, r, tom in order:
            sim = HexudonSimulator.from_day_state(board, day_state)
            out = sim.simulate_day(r.actions)
            if out.valid:
                self.global_brands |= set(out.brands_collected_today)
                self.carry, self.carry_pos = tom, (r.end_pos if tom is not None else None)
                return r.actions
        self.carry = None
        return [[-S] for _ in day_state.agents]
