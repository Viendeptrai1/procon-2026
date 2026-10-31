"""Biến "danh sách điểm cần đi của mỗi xe tuần tra" thành kế hoạch lệnh hợp lệ.

Dùng chung cho đội Dijkstra và đội luyện kim.

- Xe tuần tra đi lần lượt các điểm trong route theo đường Dijkstra (thời gian thật).
- Hết route thì (tuỳ chọn) chọn tiếp điểm bằng hàm `chooser`.
- Sắp hết xăng: gọi xe tiếp nhiên liệu tới gặp; xe tuần tra đứng chờ tại chỗ.
  Không có xe tiếp nhiên liệu tới kịp thì xe tuần tra đứng yên tới hết ngày.
- Cuối ngày: xe tiếp nhiên liệu rảnh tới đứng cạnh xe tuần tra ít xăng nhất,
  để đổ đầy trước khi sang ngày mới.

Kế hoạch tạo ra luôn hợp lệ với luật trong sim.py (giả định xăng thận trọng);
người gọi vẫn nên chấm lại bằng sim.simulate_day.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable, Optional

from ..board import ArenaBoard
from ..pathfind import DayGraph
from ..rules import PATROL, REFUEL


@dataclass
class DayContext:
    board: ArenaBoard
    graph: DayGraph
    kinds: list[int]
    positions: list[int]
    fuels: list[int]
    steps: int
    match_brands: set[int]          # loại đã lấy ở các ngày trước


@dataclass
class _Agent:
    idx: int
    kind: int
    pos: int
    time: int
    fuel: int
    plan: list[int] = field(default_factory=list)
    done: bool = False
    seen: set[int] = field(default_factory=set)
    route_i: int = 0
    targets: list[int] = field(default_factory=list)   # điểm đã thực sự nhắm tới (để luyện kim lấy làm route)


class RouteState:
    """Trạng thái chung trong lúc giải mã: kho, loại đã lấy hôm nay, điểm đang được nhắm."""

    def __init__(self, ctx: DayContext):
        self.ctx = ctx
        self.stock = dict(ctx.board.spot_stock)
        self.today: set[int] = set()
        self.reserved: dict[int, int] = {}   # brand -> xe đang nhắm (để 2 xe không cùng đuổi 1 loại mới)
        self.servings = 0


Chooser = Callable[[_Agent, RouteState], Optional[int]]


def _collect(agent: _Agent, st: RouteState) -> None:
    b = st.ctx.board
    p = agent.pos
    if p in b.spot_brand and p not in agent.seen:
        agent.seen.add(p)
        if st.stock[p] > 0:
            st.stock[p] -= 1
            st.today.add(b.spot_brand[p])
            st.servings += 1


def _wait(agent: _Agent, until: int) -> None:
    if until > agent.time:
        k = until - agent.time
        if agent.plan and agent.plan[-1] < 0:
            agent.plan[-1] -= k
        else:
            agent.plan.append(-k)
        agent.time = until


def _move_along(agent: _Agent, graph: DayGraph, path, limit: int) -> bool:
    """Xe tiếp nhiên liệu đi theo path, không quá step `limit`. True nếu đi hết path."""
    for d, nxt in path:
        dt = graph.dur[agent.pos]
        if agent.time + dt > limit:
            return False
        agent.plan.append(d)
        agent.time += dt
        agent.pos = nxt
    return True


def _request_refuel(agent: _Agent, refuelers: list[_Agent], st: RouteState) -> bool:
    ctx = st.ctx
    g = ctx.graph
    best, best_t = None, None
    for r in refuelers:
        tt = g.time(r.pos, agent.pos)
        if tt < 0:
            continue
        arrive = r.time + tt
        if best_t is None or arrive < best_t:
            best, best_t = r, arrive
    if best is None:
        return False
    meet = max(best_t, agent.time, 1)
    if meet >= ctx.steps:
        return False
    ok = _move_along(best, g, g.path(best.pos, agent.pos), meet)
    if not ok:
        return False
    _wait(best, meet)
    _wait(agent, meet)
    agent.fuel = ctx.board.fuel_limit
    return True


def execute_routes(
    ctx: DayContext,
    routes: list[list[int]],
    chooser: Optional[Chooser] = None,
    end_of_day_refuel: bool = True,
    refuel_key: Optional[Callable[[_Agent], float]] = None,
) -> tuple[list[list[int]], list[list[int]]]:
    """Trả về (kế hoạch, danh sách điểm thực sự nhắm tới của từng xe).

    refuel_key: thứ tự ưu tiên xe tuần tra được đổ xăng cuối ngày (nhỏ = cần trước).
    Mặc định (None) = ít xăng nhất trước, như cũ.
    """
    b, g, S = ctx.board, ctx.graph, ctx.steps
    st = RouteState(ctx)
    agents = [
        _Agent(i, ctx.kinds[i], ctx.positions[i], 0, ctx.fuels[i]) for i in range(len(ctx.kinds))
    ]
    patrols = [a for a in agents if a.kind == PATROL]
    refuelers = [a for a in agents if a.kind == REFUEL]

    for a in patrols:                       # đứng sẵn ở điểm udon -> lấy ở step 1
        _collect(a, st)

    while True:
        live = [a for a in patrols if not a.done]
        if not live:
            break
        a = min(live, key=lambda x: (x.time, x.idx))
        # --- chọn điểm tiếp theo
        target = None
        route = routes[a.idx] if a.idx < len(routes) else []
        while a.route_i < len(route):
            cand = route[a.route_i]
            a.route_i += 1
            if cand in a.seen or st.stock.get(cand, 0) <= 0 or cand == a.pos:
                continue
            tt = g.time(a.pos, cand)
            if tt < 0 or a.time + tt > S:
                continue
            target = cand
            break
        if target is None and chooser is not None:
            target = chooser(a, st)
        if target is None:
            a.done = True
            continue
        a.targets.append(target)
        brand = b.spot_brand[target]
        st.reserved.setdefault(brand, a.idx)
        # --- đi tới điểm
        for d, nxt in g.path(a.pos, target):
            dt, fc = g.dur[a.pos], g.fuel[a.pos]
            if a.time + dt > S:
                a.done = True
                break
            if a.fuel < fc:
                if not _request_refuel(a, refuelers, st) or a.time + dt > S:
                    a.done = True
                    break
            a.plan.append(d)
            a.time += dt
            a.fuel -= fc
            a.pos = nxt
            _collect(a, st)
        if st.reserved.get(brand) == a.idx:
            del st.reserved[brand]

    # --- cuối ngày: xe tiếp nhiên liệu tới cạnh xe tuần tra ít xăng nhất
    if end_of_day_refuel and refuelers and patrols:
        needy = sorted(patrols, key=refuel_key or (lambda p: p.fuel))
        used = set()
        for r in sorted(refuelers, key=lambda x: x.time):
            for p in needy:
                if p.idx in used or p.fuel >= b.fuel_limit:
                    continue
                if g.time(r.pos, p.pos) < 0:
                    continue
                used.add(p.idx)
                _move_along(r, g, g.path(r.pos, p.pos), S)
                break

    for a in agents:
        _wait(a, S)
    return [a.plan for a in agents], [a.targets for a in agents]


def make_greedy_chooser(priority: str = "types", noise: float = 0.0, rng=None) -> Chooser:
    """Chọn điểm tiếp theo theo thời gian Dijkstra.

    priority="types": loại chưa có trong trận -> loại chưa lấy hôm nay -> còn lại; trong mỗi
    nhóm chọn điểm tới nhanh nhất. priority="servings": chỉ chọn điểm tới nhanh nhất.
    noise > 0: cộng nhiễu ngẫu nhiên vào thời gian (tạo biến thể cho các đội).
    """

    def choose(a: _Agent, st: RouteState) -> Optional[int]:
        ctx = st.ctx
        b, S = ctx.board, ctx.steps
        times = ctx.graph.tree(a.pos)[0]
        best, best_key = None, None
        for p, brand in b.spot_brand.items():
            if p == a.pos or p in a.seen or st.stock[p] <= 0:
                continue
            tt = times[p]
            if tt < 0 or a.time + tt > S:
                continue
            if priority == "types":
                taken = brand in st.reserved and st.reserved[brand] != a.idx
                if brand not in ctx.match_brands and brand not in st.today and not taken:
                    tier = 0
                elif brand not in st.today and not taken:
                    tier = 1
                else:
                    tier = 2
            else:
                tier = 0
            cost = tt * (1.0 + noise * rng.random()) if noise and rng else tt
            key = (tier, cost)
            if best_key is None or key < best_key:
                best, best_key = p, key
        return best

    return choose
