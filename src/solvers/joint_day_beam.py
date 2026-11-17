"""One-day, synchronous joint-state beam baseline (E024).

No E013/E019 planning code is called. Step/fuel distances are relaxed
heuristics; only an admissible upper bound prunes against a feasible incumbent.
Width truncation is approximate. CONTINUE is internal, never a submitted code.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import heapq
import math
import time

from .base import BaseSolver
from ..core.hex_grid import HexGrid
from ..core.simulator import HexudonSimulator

CONTINUE = 6
WAIT = -1
INF = 10**9


@dataclass(frozen=True, slots=True)
class Car:
    pos: int
    fuel: int
    target: int = -1
    remaining: int = 0
    cost: int = 0


@dataclass(frozen=True, slots=True)
class JointState:
    t: int
    cars: tuple[Car, ...]
    stocks: tuple[int, ...]
    picked: tuple[int, ...]
    brands: int = 0
    servings: int = 0


@dataclass(slots=True)
class Node:
    state: JointState
    parent: Node | None = None
    action: tuple[int, ...] = ()


class DayContext:
    def __init__(self, board, observation, seen):
        self.board = board
        self.S = board.day_steps[observation.day]
        self.roles = tuple(int(a.kind) for a in observation.agents)
        self.patrols = tuple(i for i, r in enumerate(self.roles) if r == 0)
        self.suppliers = tuple(i for i, r in enumerate(self.roles) if r == 1)
        self.grid = HexGrid(board.width, board.height, board.cells)
        self.spots = tuple(s.pos for s in board.spots)
        self.index = {p: k for k, p in enumerate(self.spots)}
        brands = sorted({s.brand for s in board.spots})
        brand_bits = {b: 1 << k for k, b in enumerate(brands)}
        self.bits = tuple(brand_bits[s.brand] for s in board.spots)
        self.seen = sum(bit for b, bit in brand_bits.items() if b in seen)
        size = board.width * board.height
        self.neighbors = [()] * size
        self.reverse = [[] for _ in range(size)]
        self.steps = [0] * size
        self.fuels = [0] * size
        for p in range(size):
            terrain = int(board.cells[p // board.width][p % board.width])
            if terrain == 3:
                continue
            self.neighbors[p] = tuple(self.grid.get_all_neighbors(p, check_passable=True))
            self.steps[p] = (2 if terrain == 0 else 3 if terrain == 2
                             else (1, 2, 4)[int(observation.traffics.get(p, 0))])
            self.fuels[p] = 1 if terrain == 0 else 2
            for _, q in self.neighbors[p]:
                self.reverse[q].append(p)
        self._distance_cache = OrderedDict()
        self.to_time = tuple(self.distances(p, False) for p in self.spots)
        self.to_fuel = tuple(self.distances(p, True) for p in self.spots)
        self.initial = JointState(0, tuple(Car(a.pos, a.fuel) for a in observation.agents),
                                  tuple(s.max_stocks for s in board.spots),
                                  (0,) * len(observation.agents))

    def distances(self, target, fuel=False):
        """Reverse Dijkstra: costs belong to SOURCE cells, not destinations."""
        key = target, fuel
        if key in self._distance_cache:
            self._distance_cache.move_to_end(key)
            return self._distance_cache[key]
        dist = [INF] * len(self.neighbors)
        dist[target] = 0
        queue = [(0, target)]
        costs = self.fuels if fuel else self.steps
        while queue:
            value, cell = heapq.heappop(queue)
            if value != dist[cell]:
                continue
            for source in self.reverse[cell]:
                alt = value + costs[source]
                if alt < dist[source]:
                    dist[source] = alt
                    heapq.heappush(queue, (alt, source))
        result = tuple(dist)
        self._distance_cache[key] = result
        if len(self._distance_cache) > 160:
            self._distance_cache.popitem(last=False)
        return result

    def legal(self, state, i):
        car = state.cars[i]
        if car.remaining:
            return (CONTINUE,)
        remaining = self.S - state.t
        if remaining <= 0:
            return ()
        if self.steps[car.pos] > remaining or (self.roles[i] == 0 and car.fuel < self.fuels[car.pos]):
            return (WAIT,)
        return (WAIT,) + tuple(d for d, _ in self.neighbors[car.pos])

    def advance(self, state, actions):
        """One joint action, one common tick. Exact frame semantics of simulator."""
        if state.t >= self.S or len(actions) != len(state.cars):
            raise ValueError('Invalid joint action length or terminal state')
        cars = []
        for i, (car, action) in enumerate(zip(state.cars, actions)):
            if action not in self.legal(state, i):
                raise ValueError(f'Illegal action for agent {i}: {action}')
            if not car.remaining:
                if action == WAIT:
                    cars.append(car)
                    continue
                target = next(q for d, q in self.neighbors[car.pos] if d == action)
                car = Car(car.pos, car.fuel, target, self.steps[car.pos],
                          self.fuels[car.pos] if self.roles[i] == 0 else 0)
            if car.remaining == 1:
                cars.append(Car(car.target, car.fuel - car.cost))
            else:
                cars.append(Car(car.pos, car.fuel, car.target, car.remaining - 1, car.cost))
        stocks, picked = list(state.stocks), list(state.picked)
        brands, servings = state.brands, state.servings
        for i in self.patrols:  # Simulator's deterministic agent-order stock allocation.
            k = self.index.get(cars[i].pos)
            if k is not None and stocks[k] and not (picked[i] & (1 << k)):
                stocks[k] -= 1
                picked[i] |= 1 << k
                brands |= self.bits[k]
                servings += 1
        supply_positions = {cars[i].pos for i in self.suppliers}
        for i in self.patrols:
            c = cars[i]
            if c.pos in supply_positions:
                cars[i] = Car(c.pos, self.board.fuel_limits, c.target, c.remaining, c.cost)
        return JointState(state.t + 1, tuple(cars), tuple(stocks), tuple(picked), brands, servings)

    def score(self, state):
        return ((state.brands & ~self.seen).bit_count(), state.brands.bit_count(), state.servings)

    def arrival_bound(self, state, i, k):
        """Earliest isolated pickup ignoring fuel/other agents, including in-flight source pickup."""
        c = state.cars[i]
        if c.remaining:
            bound = c.remaining + self.to_time[k][c.target]
            if c.remaining > 1 and c.pos == self.spots[k]:
                bound = min(bound, 1)
            return max(1, bound)
        return max(1, self.to_time[k][c.pos])

    def evaluate(self, state):
        """Returns SAFE optimistic bound and a separate, NON-admissible ranking key."""
        g = self.score(state)
        remain = self.S - state.t
        if not remain:
            return g, (*g, 0.0)
        reachable, upper_parts = 0, 0
        potential_types = {}
        extra_parts = 0.0
        for k, stock in enumerate(state.stocks):
            if not stock:
                continue
            eligible = []
            weights = []
            for i in self.patrols:
                if state.picked[i] & (1 << k):
                    continue
                tau = self.arrival_bound(state, i, k)
                if tau <= remain:
                    eligible.append(tau)
                    c = state.cars[i]
                    anchor = c.target if c.remaining else c.pos
                    # Fuel is a ranking signal only: refuelling can make an otherwise
                    # fuel-infeasible visit possible. Never put this discount in UB.
                    needed = self.to_fuel[k][anchor] + (c.cost if c.remaining else 0)
                    factor = 1.0 if needed <= c.fuel else 0.25 if self.suppliers else 0.05
                    weights.append(factor * (remain + 1 - tau) / (remain + 1))
            if eligible:
                reachable |= self.bits[k]
                upper_parts += min(stock, len(eligible))
                best = max(weights)
                potential_types[self.bits[k]] = max(potential_types.get(self.bits[k], 0.0), best)
                extra_parts += sum(sorted(weights, reverse=True)[:stock])
        upper = (g[0] + (reachable & ~(self.seen | state.brands)).bit_count(),
                 (state.brands | reachable).bit_count(), state.servings + upper_parts)
        new_h = sum(w for bit, w in potential_types.items() if not bit & (self.seen | state.brands))
        type_h = sum(w for bit, w in potential_types.items() if not bit & state.brands)
        supply_progress = 0.0
        if self.suppliers:
            for i in self.patrols:
                c = state.cars[i]
                p = c.target if c.remaining else c.pos
                distance = min(self.grid.hex_distance(p, state.cars[j].target if state.cars[j].remaining else state.cars[j].pos)
                               for j in self.suppliers)
                supply_progress -= distance / (1 + c.fuel)
        return upper, (g[0] + new_h, g[1] + type_h, g[2] + extra_parts, supply_progress)

    def toward(self, state, i, target):
        choices = self.legal(state, i)
        if choices == (CONTINUE,):
            return CONTINUE
        c = state.cars[i]
        if c.pos == target:
            return WAIT
        distances = self.distances(target)
        candidates = [(self.steps[c.pos] + distances[q], self.fuels[c.pos], d)
                      for d, q in self.neighbors[c.pos] if d in choices]
        if not candidates:
            return WAIT
        best = min(candidates)
        return best[2] if best[0] <= distances[c.pos] else WAIT

    def greedy_action(self, state, policy=0):
        """Feasible joint dispatch policy, not an optimal completion oracle."""
        actions = [CONTINUE if c.remaining else WAIT for c in state.cars]
        claimed = set()
        patrols = self.patrols if policy % 2 == 0 else self.patrols[::-1]
        for i in patrols:
            c = state.cars[i]
            if c.remaining:
                continue
            options = []
            for k, stock in enumerate(state.stocks):
                if not stock or state.picked[i] & (1 << k):
                    continue
                tau = self.arrival_bound(state, i, k)
                if tau > self.S - state.t or self.to_fuel[k][c.pos] > c.fuel:
                    continue
                bit = self.bits[k]
                priority = (0 if not bit & (self.seen | state.brands) else 1 if not bit & state.brands else 2)
                options.append((priority, bit in claimed, tau, self.to_fuel[k][c.pos], k))
            if options and c.fuel > 2:
                _, _, _, _, k = min(options)
                claimed.add(self.bits[k])
                actions[i] = self.toward(state, i, self.spots[k])
            elif self.suppliers:
                j = min(self.suppliers, key=lambda j:self.grid.hex_distance(c.pos, state.cars[j].pos))
                actions[i] = self.toward(state, i, state.cars[j].pos)
            elif options:
                actions[i] = self.toward(state, i, self.spots[min(options)[-1]])
        for j in self.suppliers:
            if state.cars[j].remaining or not self.patrols:
                continue
            # A supplier deliberately waits when the weakest patrol is already
            # committed to travel to its current cell, avoiding mutual oscillation.
            i = min(self.patrols, key=lambda i:(state.cars[i].fuel,
                    self.grid.hex_distance(state.cars[j].pos, state.cars[i].pos),i))
            patrol = state.cars[i]
            if patrol.remaining and patrol.target == state.cars[j].pos:
                actions[j] = WAIT
            else:
                target = patrol.target if patrol.remaining else patrol.pos
                actions[j] = self.toward(state, j, target)
        return tuple(actions)


class JointDayBeamSolver(BaseSolver):
    def __init__(self, name='JointDayBeam', width=16, partial_width=16,
                 rollout_every=16, rollout_candidates=4, refuel_count=1,
                 time_fraction=0.8, time_limit=None, seed=0):
        super().__init__(name)
        if any(isinstance(v, bool) or int(v) != v or v < 1 for v in (width, partial_width, rollout_every, rollout_candidates)):
            raise ValueError('Widths and rollout counts must be positive integers')
        if isinstance(refuel_count, bool) or int(refuel_count) != refuel_count or refuel_count < 0:
            raise ValueError('refuel_count must be a nonnegative integer')
        if not math.isfinite(time_fraction) or not 0 < time_fraction <= 1:
            raise ValueError('time_fraction must be in (0,1]')
        if time_limit is not None and (not math.isfinite(time_limit) or time_limit <= 0):
            raise ValueError('time_limit must be positive or None')
        self.width, self.partial_width = int(width), int(partial_width)
        self.rollout_every, self.rollout_candidates = int(rollout_every), int(rollout_candidates)
        self.refuel_count = int(refuel_count)
        self.time_fraction, self.time_limit, self.seed = time_fraction, time_limit, int(seed)
        self.collected_brands_all_match = set()
        self.capped_days = self.fallback_days = 0
        self.last_diagnostics = {}

    def select_agent_types(self, board, initial_agents):
        if self.refuel_count > len(initial_agents):
            raise ValueError('More refuel agents than available agents')
        return [0] * (len(initial_agents) - self.refuel_count) + [1] * self.refuel_count

    @staticmethod
    def _actions(node):
        frames = []
        while node.parent is not None:
            frames.append(node.action)
            node = node.parent
        frames.reverse()
        output = [[] for _ in node.state.cars]
        for frame in frames:
            for i, command in enumerate(frame):
                if command == CONTINUE:
                    continue
                if command == WAIT and output[i] and output[i][-1] < 0:
                    output[i][-1] -= 1
                else:
                    output[i].append(command)
        return output

    def _complete(self, ctx, node, policy, deadline):
        while node.state.t < ctx.S:
            if node.state.t % 8 == 0 and time.perf_counter() >= deadline:
                return None
            action = ctx.greedy_action(node.state, policy)
            node = Node(ctx.advance(node.state, action), node, action)
        return node

    def solve_day(self, day, day_state, board, team_config):
        start = time.perf_counter()
        if day == 0:
            self.collected_brands_all_match.clear()
        if day != day_state.day:
            raise ValueError('Day and observation disagree')
        budget = self.time_fraction * board.day_seconds[day] if board.day_seconds else float('inf')
        if self.time_limit is not None:
            budget = min(budget, self.time_limit)
        deadline = start + budget
        ctx = DayContext(board, day_state, self.collected_brands_all_match)
        root = Node(ctx.initial)
        # Always establish a valid complete incumbent, independent of search caps.
        best = root
        while best.state.t < ctx.S:
            a = tuple(CONTINUE if c.remaining else WAIT for c in best.state.cars)
            best = Node(ctx.advance(best.state, a), best, a)
        best_score = ctx.score(best.state)
        completions = 0
        for policy in (0, 1):
            done = self._complete(ctx, root, policy, deadline)
            if done:
                completions += 1
                if ctx.score(done.state) > best_score:
                    best, best_score = done, ctx.score(done.state)
        beam = [root]
        expanded = pruned = 0
        stopped = False
        for t in range(ctx.S):
            if time.perf_counter() >= deadline:
                stopped = True
                break
            partials = [(node, ()) for node in beam]
            # Change assignment order without changing physical execution order.
            order = tuple((i + t + self.seed) % len(ctx.roles) for i in range(len(ctx.roles)))
            for depth, i in enumerate(order):
                candidates = []
                for node, prefix in partials:
                    for action in ctx.legal(node.state, i):
                        assignments = prefix + (action,)
                        preview = [CONTINUE if c.remaining else WAIT for c in node.state.cars]
                        for assigned_i, command in zip(order, assignments):
                            preview[assigned_i] = command
                        future = ctx.advance(node.state, tuple(preview))
                        upper, rank = ctx.evaluate(future)
                        expanded += 1
                        if depth == len(order) - 1 and upper <= best_score:
                            pruned += 1
                            continue
                        candidates.append((rank, node, assignments))
                # Partial previews use WAIT for unassigned agents ONLY for ranking.
                # Such a preview is not an admissible bound on other completions!
                # Safe pruning above is therefore restricted to complete joint actions.
                if not candidates:
                    partials = []
                    break
                candidates.sort(key=lambda x:x[0], reverse=True)
                partials = [(node, prefix) for _, node, prefix in candidates[:self.partial_width]]
                if time.perf_counter() >= deadline:
                    stopped = True
                    break
            if stopped or not partials:
                break
            children = {}
            for parent, prefix in partials:
                action = [CONTINUE] * len(ctx.roles)
                for i, command in zip(order, prefix):
                    action[i] = command
                state = ctx.advance(parent.state, tuple(action))
                children.setdefault(state, Node(state, parent, tuple(action)))
            beam = sorted(children.values(), key=lambda n:ctx.evaluate(n.state)[1], reverse=True)[:self.width]
            if (t + 1) % self.rollout_every == 0 or t + 1 == ctx.S:
                completed = []
                for node in beam[:self.rollout_candidates]:
                    done = self._complete(ctx, node, (t // self.rollout_every) % 2, deadline)
                    if done is None:
                        stopped = True
                        break
                    completions += 1
                    score = ctx.score(done.state)
                    completed.append((score, node))
                    if score > best_score:
                        best, best_score = done, score
                # Keep some tested prefixes plus optimistic candidates. This is
                # explicit beam truncation, not an optimality-preserving prune.
                elite = [n for _, n in sorted(completed, key=lambda p:p[0], reverse=True)[:max(1,self.width//2)]]
                seen = {n.state for n in elite}
                beam = (elite + [n for n in beam if n.state not in seen])[:self.width]
        self.capped_days += int(stopped)
        actions = self._actions(best)
        check = HexudonSimulator.from_day_state(board, day_state).simulate_day(actions)
        if not check.valid:
            # Never silently replace an invalid internal plan with a different
            # algorithm. A mismatch is a correctness error and must fail tests.
            raise RuntimeError(f'Joint-state/simulator disagreement: {check.error_message}')
        actual = (len(check.brands_collected_today - self.collected_brands_all_match),
                  len(check.brands_collected_today), check.servings_collected_today)
        if actual != best_score:
            raise RuntimeError(f'Joint-state scoring mismatch: {best_score} != {actual}')
        self.collected_brands_all_match.update(check.brands_collected_today)
        self.last_diagnostics = dict(expanded=expanded, upper_pruned=pruned,
                                     completions=completions, capped=stopped, score=best_score)
        return actions
