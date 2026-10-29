"""Mô phỏng chính xác 1 ngày của 1 đội (kiểm tra + chấm), theo luật trong rules.py.

Cách tính theo "đoạn" (segment) thay vì lặp từng step, nên đủ nhanh để luyện kim
gọi hàng nghìn lần mỗi ngày. Ngữ nghĩa giống simulator cũ của repo:

- Lệnh đi hướng d bắt đầu ở step c, mất D step (theo ô xuất phát): xe ở ô cũ trong
  các step c..c+D-1 và có mặt ở ô mới từ step c+D.
- Xăng phải đủ ngay lúc bắt đầu (step c); xăng bị trừ khi tới nơi (step c+D).
- Thứ tự xử lý trong một step: trừ xăng/tới nơi -> lấy udon -> tiếp xăng.
- Lấy udon ở step 1..S; cùng step thì xe số thứ tự nhỏ hơn được trước.
- Tiếp xăng: xe tuần tra cùng ô với xe tiếp nhiên liệu ở một step 1..S -> đầy bình.
- Lưu lượng: mỗi step 1..S xe có mặt ở ô đường thì cộng 1.
"""

from __future__ import annotations
from bisect import bisect_right
from dataclasses import dataclass, field

from .board import ArenaBoard
from .rules import POND, ROAD, PATROL, REFUEL, RuleConfig, DEFAULT_RULES


@dataclass
class DayOutcome:
    valid: bool
    error: str | None
    end_pos: list[int]
    end_fuel: list[int]
    brands: set[int] = field(default_factory=set)
    servings: int = 0
    refuels: int = 0
    stays: dict[int, int] = field(default_factory=dict)   # ô đường -> số step dừng
    collections: list[tuple[int, int, int]] = field(default_factory=list)  # (step, xe, ô)
    segments: list[list[tuple[int, int, int]]] = field(default_factory=list)  # (ô, từ step, tới step)
    moves: list[list[tuple[int, int, int, int, int]]] = field(default_factory=list)  # (bắt đầu, tới nơi, từ ô, tới ô, xăng)


def wait_plan(num_agents: int, steps: int) -> list[list[int]]:
    return [[-steps] for _ in range(num_agents)]


def _build_moves(board: ArenaBoard, start: int, plan, steps: int, is_patrol: bool, traffics: dict[int, int]):
    """Trả về (moves, segments, error). moves = [(c, e, from, to, fuel)]."""
    if not isinstance(plan, (list, tuple)):
        return None, None, "kế hoạch của xe không phải danh sách"
    cur, t = start, 0
    moves = []
    for act in plan:
        if isinstance(act, bool) or not isinstance(act, int):
            return None, None, f"hành động {act!r} không phải số nguyên"
        if act < 0:
            t += -act
            continue
        if act > 5:
            return None, None, f"hướng {act} không hợp lệ"
        nxt = board.neighbor(cur, act)
        if nxt is None:
            return None, None, f"đi ra ngoài bản đồ từ ô {cur} theo hướng {act}"
        if board.terrain[nxt] == POND:
            return None, None, f"đi vào ao {nxt} từ ô {cur}"
        d = board.step_cost(cur, traffics)
        moves.append((t, t + d, cur, nxt, board.fuel_cost(cur) if is_patrol else 0))
        t += d
        cur = nxt
    if t != steps:
        return None, None, f"tổng {t} step, ngày này cần đúng {steps}"
    segs = []
    seg_start, p = 0, start
    for (c, e, f, to, _) in moves:
        segs.append((f, seg_start, e - 1))
        seg_start, p = e, to
    segs.append((p, seg_start, steps))
    return moves, segs, None


def _merge(intervals: list[tuple[int, int]]) -> tuple[list[int], list[int]]:
    intervals.sort()
    starts, ends = [], []
    for a, b in intervals:
        if ends and a <= ends[-1] + 1:
            if b > ends[-1]:
                ends[-1] = b
        else:
            starts.append(a)
            ends.append(b)
    return starts, ends


def simulate_day(
    board: ArenaBoard,
    kinds: list[int],
    positions: list[int],
    fuels: list[int],
    plan: list[list[int]],
    traffics: dict[int, int],
    steps: int,
    rules: RuleConfig = DEFAULT_RULES,
    want_segments: bool = False,
) -> DayOutcome:
    n = len(kinds)
    if not isinstance(plan, (list, tuple)) or len(plan) != n:
        return DayOutcome(False, f"cần kế hoạch cho {n} xe", list(positions), list(fuels))

    all_moves, all_segs = [], []
    for i in range(n):
        moves, segs, err = _build_moves(board, positions[i], plan[i], steps, kinds[i] == PATROL, traffics)
        if err:
            return DayOutcome(False, f"xe {i}: {err}", list(positions), list(fuels))
        all_moves.append(moves)
        all_segs.append(segs)

    # --- Tiếp xăng: khoảng step mà mỗi xe tuần tra đứng cùng ô với xe tiếp nhiên liệu
    refuel_by_pos: dict[int, list[tuple[int, int]]] = {}
    for i in range(n):
        if kinds[i] == REFUEL:
            for (p, a, b) in all_segs[i]:
                refuel_by_pos.setdefault(p, []).append((a, b))

    end_fuel = list(fuels)
    refuels = 0
    full = board.fuel_limit
    for i in range(n):
        if kinds[i] != PATROL:
            continue
        iv = []
        if refuel_by_pos:
            for (p, a, b) in all_segs[i]:
                for (ra, rb) in refuel_by_pos.get(p, ()):
                    lo, hi = max(a, ra, 1), min(b, rb)
                    if lo <= hi:
                        iv.append((lo, hi))
        starts, ends = _merge(iv)

        def coloc(a: int, b: int) -> bool:   # có step nào trong (a, b] đứng cùng xe tiếp nhiên liệu?
            if b <= a or not starts:
                return False
            k = bisect_right(starts, b) - 1
            return k >= 0 and ends[k] >= a + 1

        fuel, t = fuels[i], 0
        for (c, e, _f, _to, cost) in all_moves[i]:
            if coloc(t, c):
                if fuel < full:
                    refuels += 1
                fuel = full
            if fuel < cost:
                return DayOutcome(
                    False,
                    f"xe {i}: bắt đầu đi ở step {c} khi chỉ còn {fuel} xăng (cần {cost})",
                    list(positions), list(fuels),
                )
            if coloc(c, e - 1):
                if fuel < full:
                    refuels += 1
                fuel = full
            fuel -= cost
            if coloc(e - 1, e):
                refuels += 1
                fuel = full
            t = e
        if coloc(t, steps):
            if fuel < full:
                refuels += 1
            fuel = full
        end_fuel[i] = fuel

    # --- Lấy udon
    events = []
    for i in range(n):
        if kinds[i] != PATROL:
            continue
        for (p, a, b) in all_segs[i]:
            if p in board.spot_brand:
                if a == 0 and not rules.collect_on_start_cell:
                    continue
                ts = max(a, 1)
                if ts <= b:
                    events.append((ts, i, p))
    events.sort()
    stock = dict(board.spot_stock)
    seen: set[tuple[int, int]] = set()
    brands: set[int] = set()
    collections = []
    for (ts, i, p) in events:
        if (i, p) in seen:
            continue
        seen.add((i, p))
        if stock[p] > 0:
            stock[p] -= 1
            brands.add(board.spot_brand[p])
            collections.append((ts, i, p))

    # --- Lưu lượng
    stays: dict[int, int] = {}
    terrain = board.terrain
    if rules.traffic_count == "per_agent":
        for i in range(n):
            if kinds[i] == REFUEL and not rules.traffic_include_refuel:
                continue
            for (p, a, b) in all_segs[i]:
                if terrain[p] == ROAD:
                    lo, hi = max(a, 1), min(b, steps)
                    if lo <= hi:
                        stays[p] = stays.get(p, 0) + hi - lo + 1
    else:  # per_cell: hợp các khoảng của mọi xe trong đội trên cùng ô
        by_pos: dict[int, list[tuple[int, int]]] = {}
        for i in range(n):
            if kinds[i] == REFUEL and not rules.traffic_include_refuel:
                continue
            for (p, a, b) in all_segs[i]:
                if terrain[p] == ROAD:
                    lo, hi = max(a, 1), min(b, steps)
                    if lo <= hi:
                        by_pos.setdefault(p, []).append((lo, hi))
        for p, iv in by_pos.items():
            s, e = _merge(iv)
            stays[p] = sum(y - x + 1 for x, y in zip(s, e))

    return DayOutcome(
        valid=True,
        error=None,
        end_pos=[segs[-1][0] for segs in all_segs],
        end_fuel=end_fuel,
        brands=brands,
        servings=len(collections),
        refuels=refuels,
        stays=stays,
        collections=collections,
        segments=all_segs if want_segments else [],
        moves=all_moves if want_segments else [],
    )
