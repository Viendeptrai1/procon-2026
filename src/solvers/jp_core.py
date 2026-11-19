"""Shared core for the two solvers rebuilt from the Procon 37 (Japan) top teams' write-ups (Akashi, Sendai).

Ideas taken from the teams (not their code):
  * Plans are EVENT sequences, not raw moves (Sendai §5, Akashi §5.3): each patrol has a list of events
    "visit spot p" or "refuel at stop k of refuel agent r"; each refuel agent has a list of stops with a
    departure time. A compiler turns events into moves along shortest paths and checks time and fuel.
  * Several path cost modes (Akashi: time / balanced / fuel / pass-through-spot; Sendai: time, fuel,
    compromise), each a reverse Dijkstra tree per target so a path exists from every cell.
  * Exact day replay under the VN rules: fuel is checked when a move starts (from the cell it starts on)
    and charged on arrival; a refuel happens on a step when patrol and refuel agent share a cell, so a
    patrol that waits for the refuel agent may leave on the refuel step. A plan that runs out of time or
    fuel is cut at that point and padded with a wait (Akashi C013: "simulate until infeasible, then cut").
  * Collection is scored exactly like src/core/simulator.py: an agent collects a spot on the first step it
    stands there (step >= 1), once per spot per day, while stock lasts, earlier step / lower index first.

Every plan a solver submits is still re-checked with HexudonSimulator before it is returned.
"""

from __future__ import annotations

import heapq
import random
from dataclasses import dataclass, field
from typing import Optional

from ..core.hex_grid import HexGrid
from ..core.models import AgentKind, TerrainType, TrafficStatus

INF = float("inf")

# Path cost modes: weight of a move starting on cell u = a*steps(u) + b*fuel(u) - bonus(u is a spot).
MODES_AKASHI = [(100, 3, 0), (100, 100, 0), (10, 100, 0), (100, 3, 20), (100, 3, 80), (100, 3, 160)]
MODES_SENDAI = [(10000, 1, 0), (1, 10000, 0), (3, 4, 0)]


class DayGrid:
    """Costs of one day (terrain + that day's road status) and cached reverse-Dijkstra trees."""

    def __init__(self, board, traffics: dict, modes: list[tuple[int, int, int]]):
        self.board = board
        self.W, self.H = board.width, board.height
        n = self.W * self.H
        self.n = n
        g = HexGrid(board.width, board.height, board.cells)
        self.grid = g
        flat = [board.cells[r][c] for r in range(self.H) for c in range(self.W)]
        self.terrain = flat
        self.passable = [t != TerrainType.POND for t in flat]
        self.tstep = [0] * n
        self.fuel = [0] * n
        for u in range(n):
            t = flat[u]
            if t == TerrainType.PLAIN:
                self.tstep[u], self.fuel[u] = 2, 1
            elif t == TerrainType.ROAD:
                st = traffics.get(u, TrafficStatus.SMOOTH)
                self.tstep[u] = (1, 2, 4)[int(st)]
                self.fuel[u] = 2
            elif t == TerrainType.MOUNTAIN:
                self.tstep[u], self.fuel[u] = 3, 2
        self.nbr: list[list[tuple[int, int]]] = [[] for _ in range(n)]     # u -> [(dir, v)]
        self.rnbr: list[list[tuple[int, int]]] = [[] for _ in range(n)]    # v -> [(u, dir)] with u --dir--> v
        for u in range(n):
            if not self.passable[u]:
                continue
            for d in range(6):
                v = g.get_neighbor_pos(u, d)
                if v is not None and self.passable[v]:
                    self.nbr[u].append((d, v))
                    self.rnbr[v].append((u, d))
        self.spots = {s.pos: s for s in board.spots}
        self.modes = modes
        self._trees: dict = {}
        self._legs: dict = {}

    def weight(self, u: int, mode: int) -> int:
        a, b, bonus = self.modes[mode]
        w = a * self.tstep[u] + b * self.fuel[u]
        if bonus and u in self.spots:
            w = max(1, w - bonus)
        return w

    def tree(self, target: int, mode: int):
        key = (target, mode)
        tr = self._trees.get(key)
        if tr is not None:
            return tr
        dist = [INF] * self.n
        nxt = [-1] * self.n          # direction to move from u
        dist[target] = 0
        pq = [(0, target)]
        w = [self.weight(u, mode) if self.passable[u] else 0 for u in range(self.n)]
        while pq:
            dv, v = heapq.heappop(pq)
            if dv > dist[v]:
                continue
            for u, d in self.rnbr[v]:
                nd = dv + w[u]
                if nd < dist[u]:
                    dist[u] = nd
                    nxt[u] = d
                    heapq.heappush(pq, (nd, u))
        tr = (dist, nxt)
        self._trees[key] = tr
        return tr

    def leg(self, src: int, target: int, mode: int):
        """Moves from src to target: list of (dir, from_cell, to_cell, steps, fuel); None if unreachable."""
        key = (src, target, mode)
        lg = self._legs.get(key)
        if lg is not None or key in self._legs:
            return lg
        if src == target:
            self._legs[key] = []
            return []
        dist, nxt = self.tree(target, mode)
        if dist[src] == INF:
            self._legs[key] = None
            return None
        out, u = [], src
        g = self.grid
        guard = 0
        while u != target and guard < self.n:
            d = nxt[u]
            v = g.get_neighbor_pos(u, d)
            out.append((d, u, v, self.tstep[u], self.fuel[u]))
            u = v
            guard += 1
        self._legs[key] = out
        return out

    def leg_cost(self, src: int, target: int, mode: int) -> tuple[float, float]:
        lg = self.leg(src, target, mode)
        if lg is None:
            return INF, INF
        return sum(m[3] for m in lg), sum(m[4] for m in lg)


# ----------------------------------------------------------------------------------------------- plans

@dataclass
class Plan:
    """routes[i]: events of patrol agent i, ('s', spot_pos, 0, mode) or ('r', refuel_agent, stop_id, mode).
    stops[r]: stops of refuel agent r, [stop_id, cell, depart_step, mode]; stops[r][0] is its start cell."""
    routes: dict[int, list[tuple]]
    stops: dict[int, list[list]]
    next_sid: int = 1

    def copy(self) -> "Plan":
        return Plan({i: list(r) for i, r in self.routes.items()},
                    {r: [list(s) for s in st] for r, st in self.stops.items()}, self.next_sid)


@dataclass
class Result:
    actions: list[list[int]]
    brands: set
    servings: int
    knew: int
    kday: int
    end_pos: list[int]
    end_fuel: list[int]
    steps_used: dict[int, int]
    cut: dict[int, int] = field(default_factory=dict)      # patrol -> number of events dropped
    missed: int = 0                                         # refuel rendezvous missed
    rend: dict = field(default_factory=dict)                # refuel agent -> end cell
    road_steps: dict = field(default_factory=dict)          # road cell -> agent-steps spent today

    def value(self, wk: float = 100000.0, wd: float = 1500.0, ws: float = 20.0) -> float:
        return wk * self.knew + wd * self.kday + ws * self.servings

    def key(self) -> tuple:
        return (self.knew, self.kday, self.servings)


class Day:
    """Everything needed to compile and score plans for one day from a given state."""

    def __init__(self, board, grid: DayGrid, S: int, kinds: list[int], pos: list[int], fuel: list[int],
                 global_brands: set, last_day: bool = False):
        self.board, self.g, self.S = board, grid, S
        self.kinds, self.pos, self.fuel0 = kinds, pos, fuel
        self.F = board.fuel_limits
        self.global_brands = set(global_brands)
        self.patrols = [i for i, k in enumerate(kinds) if k == AgentKind.PATROL]
        self.refuels = [i for i, k in enumerate(kinds) if k == AgentKind.REFUEL]
        self.last_day = last_day
        self.spot_list = [s.pos for s in board.spots]

    def empty_plan(self) -> Plan:
        return Plan({i: [] for i in self.patrols}, {r: [[0, self.pos[r], 0, 0]] for r in self.refuels})

    # ------------------------------------------------------------------------- compile
    def compile(self, plan: Plan, record_roads: bool = False) -> Result:
        g, S = self.g, self.S
        n_ag = len(self.kinds)
        actions: list[list[int]] = [[] for _ in range(n_ag)]
        end_pos = list(self.pos)
        end_fuel = list(self.fuel0)
        # refuel agents: presence windows per stop
        windows: dict[tuple[int, int], tuple[int, int, int]] = {}   # (r, sid) -> (cell, from, to)
        rend = {}
        paths_r = {}
        for r in self.refuels:
            st = plan.stops.get(r) or [[0, self.pos[r], 0, 0]]
            t, u = 0, self.pos[r]
            acts: list[int] = []
            arrive = 1
            trace = []
            for k, (sid, cell, dep, mode) in enumerate(st):
                if k > 0:
                    lg = g.leg(u, cell, mode)
                    if lg is None:
                        break
                    dur = sum(m[3] for m in lg)
                    if t + dur > S:
                        break
                    for (d, a_, b_, ts, _f) in lg:
                        acts.append(d)
                        trace.append((t, a_, ts))
                        t += ts
                    u = cell
                    arrive = max(1, t)
                last = (k == len(st) - 1)
                leave = S if last else max(t, min(dep, S))
                if not last:
                    # will it make the next leg in time? if not, it stays here
                    nxt = st[k + 1]
                    lg2 = g.leg(u, nxt[1], nxt[3])
                    if lg2 is None or leave + sum(m[3] for m in lg2) > S:
                        leave = S
                        last = True
                if leave > t:
                    acts.append(-(leave - t))
                    t = leave
                end = S if last else t + g.tstep[u] - 1
                windows[(r, sid)] = (u, arrive, end)
                if last:
                    break
            if t < S:
                acts.append(-(S - t))
            actions[r] = acts
            end_pos[r] = u
            rend[r] = u
            paths_r[r] = trace
        # patrols
        visits: list[tuple[int, int, int]] = []     # (step, agent, cell)
        cut: dict[int, int] = {}
        missed = 0
        steps_used: dict[int, int] = {}
        road_steps: dict[int, int] = {}
        for i in self.patrols:
            t, u, f = 0, self.pos[i], self.fuel0[i]
            acts = []
            first_arrival = None
            ev = plan.routes.get(i, [])
            done = 0
            stop = False
            for e in ev:
                if e[0] == "s":
                    target = e[1]
                    win = None
                else:
                    win = windows.get((e[1], e[2]))
                    if win is None:
                        done += 1         # stop never reached: event is void
                        continue
                    target = win[0]
                lg = g.leg(u, target, e[3])
                if lg is None:
                    break
                for (d, a_, b_, ts, fu) in lg:
                    if f < fu or t + ts > S:
                        stop = True
                        break
                    acts.append(d)
                    if record_roads and g.terrain[a_] == TerrainType.ROAD:
                        road_steps[a_] = road_steps.get(a_, 0) + ts
                    t += ts
                    f -= fu
                    u = b_
                    if first_arrival is None:
                        first_arrival = t
                    if u in g.spots:
                        visits.append((t, i, u))
                if stop:
                    break
                if win is not None:
                    cell, a, b = win
                    if t <= b:
                        r_at = max(t, a)
                        if r_at > S:
                            stop = True
                            break
                        if r_at > t:
                            acts.append(-(r_at - t))
                            t = r_at
                        f = self.F
                    else:
                        missed += 1
                done += 1
            if done < len(ev):
                cut[i] = len(ev) - done
            # start cell collected at step 1 unless the first move already completed at step 1
            if self.pos[i] in g.spots and (first_arrival is None or first_arrival > 1):
                visits.append((1, i, self.pos[i]))
            if record_roads and g.terrain[u] == TerrainType.ROAD:
                road_steps[u] = road_steps.get(u, 0) + (S - t)
            steps_used[i] = t
            if t < S:
                acts.append(-(S - t))
            actions[i] = acts
            end_pos[i] = u
            end_fuel[i] = f
        if record_roads:
            for r, tr in paths_r.items():
                for (t0, a_, ts) in tr:
                    if g.terrain[a_] == TerrainType.ROAD:
                        road_steps[a_] = road_steps.get(a_, 0) + ts
        # collection (exact order: step, then agent index)
        visits.sort()
        stock = {p: s.max_stocks for p, s in g.spots.items()}
        got: set = set()
        brands: set = set()
        serv = 0
        for (t, i, c) in visits:
            if (i, c) in got or stock[c] <= 0:
                continue
            got.add((i, c))
            stock[c] -= 1
            serv += 1
            brands.add(g.spots[c].brand)
        return Result(actions, brands, serv, len(brands - self.global_brands), len(brands), end_pos, end_fuel,
                      steps_used, cut, missed, rend, road_steps)

    # ------------------------------------------------------------------------- objective pieces
    def fuel_terms(self, res: Result, w_short: float) -> float:
        """Akashi's end-of-day terms: penalty for a patrol that cannot reach a refuel agent tomorrow,
        small bonus for fuel left. Zero on the last day."""
        if self.last_day:
            return 0.0
        pen = 0.0
        g = self.g
        for i in self.patrols:
            p, f = res.end_pos[i], res.end_fuel[i]
            if self.refuels:
                need = min(g.leg_cost(p, res.rend[r], 2 if len(g.modes) > 2 else 0)[1] for r in self.refuels)
            else:
                need = 0
            short = max(0.0, need - f) if need < INF else self.F
            pen += w_short * short - 0.1 * f
        return -pen


# ------------------------------------------------------------------------------------------- utilities

def refuel_candidates(board, grid: DayGrid, pos: list[int], limit: int = 60) -> list[int]:
    """Akashi §5.3: spots, agent cells, and one representative cell per 5x5 block (all cells on small maps)."""
    cand = set(s.pos for s in board.spots) | {p for p in pos}
    W, H = board.width, board.height
    if W * H <= 256:
        cand |= {u for u in range(W * H) if grid.passable[u]}
    else:
        for r0 in range(0, H, 5):
            for c0 in range(0, W, 5):
                best, bd = None, INF
                cr, cc = r0 + 2, c0 + 2
                for r in range(r0, min(H, r0 + 5)):
                    for c in range(c0, min(W, c0 + 5)):
                        u = r * W + c
                        if grid.passable[u] and grid.terrain[u] != TerrainType.ROAD:
                            dd = abs(r - cr) + abs(c - cc)
                            if dd < bd:
                                best, bd = u, dd
                if best is not None:
                    cand.add(best)
    out = sorted(cand)
    return out[:limit] if len(out) > limit else out


def event_cell(day: "Day", plan: Plan, e) -> Optional[int]:
    if e[0] == "s":
        return e[1]
    for st in plan.stops.get(e[1], []):
        if st[0] == e[2]:
            return st[1]
    return None


def route_cells(day: "Day", plan: Plan, i: int) -> list[int]:
    cells = [day.pos[i]]
    for e in plan.routes[i]:
        c = event_cell(day, plan, e)
        cells.append(c if c is not None else cells[-1])
    return cells


def rank_insertions(day: "Day", plan: Plan, res: "Result", spots, modes=(0,), per_patrol: bool = False,
                    patrols=None):
    """Pre-rank spot insertions by (estimated gain) / (extra steps), the way Sendai orders insertions:
    a new brand of the match >> a brand new today >> one more serving. Returns [(score, i, k, event)]."""
    g = day.g
    today = res.brands
    out = []
    for i in (patrols if patrols is not None else day.patrols):
        route = plan.routes[i]
        have = {e[1] for e in route if e[0] == "s"}
        cells = route_cells(day, plan, i)
        slack = day.S - res.steps_used.get(i, 0)
        for p in spots:
            if p in have:
                continue
            b = g.spots[p].brand
            gain = 100000 if b not in day.global_brands and b not in today else (1500 if b not in today else 20)
            best = None
            for k in range(len(route) + 1):
                a = cells[k]
                t1 = g.leg_cost(a, p, modes[0])[0]
                if t1 == INF:
                    continue
                if k < len(route):
                    c = cells[k + 1]
                    t2 = g.leg_cost(p, c, modes[0])[0]
                    t0 = g.leg_cost(a, c, modes[0])[0]
                    extra = t1 + t2 - t0
                else:
                    extra = t1
                if best is None or extra < best[0]:
                    best = (extra, k)
            if best is None:
                continue
            extra, k = best
            if k == len(route) and extra > slack + 4:
                continue
            out.append((gain / (max(0.0, extra) + 2.0), i, k, ("s", p, 0, modes[0])))
    out.sort(key=lambda x: -x[0])
    return out


def greedy_insert(day: "Day", plan: Plan, rng: random.Random, objective, spots=None, modes=(0,),
                  max_rounds: int = 200, top: int = 10, deadline: float = INF) -> tuple[Plan, float]:
    """Cheapest-insertion construction (initial solution of both teams): rank insertions cheaply, compile
    the best `top` for real, keep the best improving one, repeat until nothing improves."""
    import time as _t
    res = day.compile(plan)
    best_val = objective(res)
    spots = list(spots if spots is not None else day.spot_list)
    for _ in range(max_rounds):
        if _t.perf_counter() > deadline:
            break
        ranked = rank_insertions(day, plan, res, spots, modes)
        best = None
        for c0 in range(0, len(ranked), top):          # next batch only if this one has no improvement
            for _sc, i, k, ev in ranked[c0:c0 + top]:
                route = plan.routes[i]
                route.insert(k, ev)
                r2 = day.compile(plan)
                v = obj_v = objective(r2)
                del route[k]
                if v > best_val + 1e-9 and (best is None or v > best[0]):
                    best = (v, i, k, ev, r2)
            if best is not None or _t.perf_counter() > deadline:
                break
        if best is None:
            break
        v, i, k, ev, res = best
        plan.routes[i].insert(k, ev)
        best_val = v
    return plan, best_val


def repair_fuel(day: "Day", plan: Plan, objective, res: "Result") -> tuple[Plan, float, "Result"]:
    """Sendai's fuel repair: for a patrol whose route was cut or that ends low, try a rendezvous with a
    refuel stop at each position of its route and keep the best."""
    best_val = objective(res)
    if not day.refuels:
        return plan, best_val, res
    for i in day.patrols:
        if not res.cut.get(i) and res.end_fuel[i] > day.F // 3:
            continue
        route = plan.routes[i]
        best = None
        for r in day.refuels:
            for st in plan.stops[r]:
                ev = ("r", r, st[0], 0)
                for k in range(len(route) + 1):
                    route.insert(k, ev)
                    r2 = day.compile(plan)
                    v = objective(r2)
                    del route[k]
                    if v > best_val + 1e-9 and (best is None or v > best[0]):
                        best = (v, k, ev, r2)
        if best is not None:
            v, k, ev, res = best
            route.insert(k, ev)
            best_val = v
    return plan, best_val, res


# ------------------------------------------------------------------------------------------- neighbourhood

def neighbor(day: "Day", plan: Plan, rng: random.Random, cands: list[int], n_modes: int, max_stops: int,
             weights: Optional[dict] = None) -> Optional[Plan]:
    """One random local change (Akashi §5.4 move list, reduced): single-route edits, inter-route edits,
    refuel-agent schedule edits. Returns a new plan or None when the move does not apply."""
    ops = weights or OPS_DEFAULT
    names = list(ops)
    op = rng.choices(names, weights=[ops[k] for k in names])[0]
    p = plan.copy()
    pats = day.patrols
    if not pats:
        return None
    i = rng.choice(pats)
    R = p.routes[i]
    if op == "insert":
        R.insert(rng.randint(0, len(R)), ("s", rng.choice(day.spot_list), 0, rng.randrange(n_modes)))
    elif op == "insert_best":
        # a few random spots, each at its cheapest position in this route (by leg steps); keep the cheapest
        g = day.g
        cells = route_cells(day, p, i)
        have = {e[1] for e in R if e[0] == "s"}
        best = None
        for sp in rng.sample(day.spot_list, min(6, len(day.spot_list))):
            if sp in have:
                continue
            for k in range(len(R) + 1):
                t1 = g.leg_cost(cells[k], sp, 0)[0]
                extra = t1 + (g.leg_cost(sp, cells[k + 1], 0)[0] - g.leg_cost(cells[k], cells[k + 1], 0)[0]
                              if k < len(R) else 0)
                if best is None or extra < best[0]:
                    best = (extra, k, sp)
        if best is None:
            return None
        R.insert(best[1], ("s", best[2], 0, 0))
    elif op == "remove":
        if not R:
            return None
        del R[rng.randrange(len(R))]
    elif op == "replace":
        if not R:
            return None
        k = rng.randrange(len(R))
        e = R[k]
        R[k] = ("s", rng.choice(day.spot_list), 0, e[3])
    elif op == "swap":
        if len(R) < 2:
            return None
        a, b = rng.sample(range(len(R)), 2)
        R[a], R[b] = R[b], R[a]
    elif op == "reverse":
        if len(R) < 2:
            return None
        a, b = sorted(rng.sample(range(len(R) + 1), 2))
        R[a:b] = R[a:b][::-1]
    elif op == "relocate":
        if len(R) < 2:
            return None
        e = R.pop(rng.randrange(len(R)))
        R.insert(rng.randint(0, len(R)), e)
    elif op == "move":
        if not R or len(pats) < 2:
            return None
        j = rng.choice([x for x in pats if x != i])
        e = R.pop(rng.randrange(len(R)))
        p.routes[j].insert(rng.randint(0, len(p.routes[j])), e)
    elif op == "move_seg":
        if len(R) < 2 or len(pats) < 2:
            return None
        j = rng.choice([x for x in pats if x != i])
        a = rng.randrange(len(R))
        b = min(len(R), a + rng.randint(1, 3))
        seg = R[a:b]
        del R[a:b]
        k = rng.randint(0, len(p.routes[j]))
        p.routes[j][k:k] = seg
    elif op == "tails":
        if len(pats) < 2:
            return None
        j = rng.choice([x for x in pats if x != i])
        Rj = p.routes[j]
        a, b = rng.randint(0, len(R)), rng.randint(0, len(Rj))
        R[a:], Rj[b:] = Rj[b:], R[a:]
    elif op == "rotate3":
        if len(pats) < 3:
            return None
        a, b, c = rng.sample(pats, 3)
        ra, rb, rc = p.routes[a], p.routes[b], p.routes[c]
        if not (ra and rb and rc):
            return None
        ka, kb, kc = rng.randrange(len(ra)), rng.randrange(len(rb)), rng.randrange(len(rc))
        ra[ka], rb[kb], rc[kc] = rc[kc], ra[ka], rb[kb]
    elif op == "mode":
        if not R:
            return None
        k = rng.randrange(len(R))
        e = R[k]
        R[k] = (e[0], e[1], e[2], rng.randrange(n_modes))
    elif op == "add_rdv":
        if not day.refuels:
            return None
        r = rng.choice(day.refuels)
        st = rng.choice(p.stops[r])
        R.insert(rng.randint(0, len(R)), ("r", r, st[0], rng.randrange(n_modes)))
    elif op in ("stop_add", "stop_del", "stop_cell", "stop_dep", "stop_mode"):
        if not day.refuels:
            return None
        r = rng.choice(day.refuels)
        st = p.stops[r]
        if op == "stop_add":
            if len(st) - 1 >= max_stops:
                return None
            k = rng.randint(1, len(st))
            st.insert(k, [p.next_sid, rng.choice(cands), rng.randint(0, day.S), rng.randrange(n_modes)])
            p.next_sid += 1
        elif op == "stop_del":
            if len(st) < 2:
                return None
            k = rng.randrange(1, len(st))
            sid = st[k][0]
            del st[k]
            for j in pats:
                p.routes[j] = [e for e in p.routes[j] if not (e[0] == "r" and e[1] == r and e[2] == sid)]
        elif op == "stop_cell":
            if len(st) < 2:
                return None
            k = rng.randrange(1, len(st))
            st[k][1] = rng.choice(cands)
        elif op == "stop_dep":
            k = rng.randrange(0, len(st))
            st[k][2] = max(0, min(day.S, st[k][2] + rng.choice([-1, 1]) * rng.randint(1, max(2, day.S // 6))))
        else:
            if len(st) < 2:
                return None
            k = rng.randrange(1, len(st))
            st[k][3] = rng.randrange(n_modes)
    return p


OPS_DEFAULT = {"insert": 2, "insert_best": 8, "remove": 4, "replace": 3, "swap": 2, "reverse": 2, "relocate": 3, "move": 3,
               "move_seg": 2, "tails": 1, "rotate3": 1, "mode": 2, "add_rdv": 2, "stop_add": 1, "stop_del": 1,
               "stop_cell": 2, "stop_dep": 2, "stop_mode": 1}


def ruin_recreate(day: "Day", plan: Plan, rng: random.Random, objective, modes=(0,), frac: tuple = (0.3, 0.6),
                  n_routes: int = 2, top: int = 6, rounds: int = 12) -> Plan:
    """LNS step used by both teams: drop a share of the spot visits of 1-2 patrols, re-insert greedily."""
    p = plan.copy()
    pats = rng.sample(day.patrols, min(n_routes, len(day.patrols)))
    for i in pats:
        R = p.routes[i]
        if not R:
            continue
        k = max(1, int(len(R) * rng.uniform(*frac)))
        if rng.random() < 0.5:                         # a random block
            a = rng.randrange(len(R))
            idx = set(range(a, min(len(R), a + k)))
        else:                                          # random scattered visits
            idx = set(rng.sample(range(len(R)), min(k, len(R))))
        p.routes[i] = [e for j, e in enumerate(R) if j not in idx or e[0] == "r"]
    p, _ = greedy_insert(day, p, rng, objective, modes=modes, max_rounds=rounds, top=top)
    return p


def trim(plan: Plan, res: "Result") -> Plan:
    """Drop the events a compile had to cut (out of time or fuel): they do nothing and would mislead the
    cheapest-position estimates of later insertions."""
    if not res.cut:
        return plan
    for i, k in res.cut.items():
        if k > 0:
            plan.routes[i] = plan.routes[i][:len(plan.routes[i]) - k]
    return plan


def plan_signature(res: "Result") -> tuple:
    return (res.knew, res.kday, res.servings, tuple(res.end_pos), tuple(res.end_fuel))
