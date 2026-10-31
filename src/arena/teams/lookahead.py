"""Đội `lookahead`: luyện kim nhìn trước ngày sau.

Giữ nguyên toàn bộ luyện kim của `anneal` (lời giải đầu bằng Dijkstra tham lam, 6 phép
sửa lộ trình, chấm bằng simulator), chỉ thêm 3 thay đổi rút ra từ giải `giai_dau_v1`:

1. CHỌN XE TIẾP NHIÊN LIỆU BẰNG CHẠY THỬ MỌI CÁCH CHỌN (không dùng luật "xe ở giữa").
   Với k = 0, 1, 2 và mọi tổ hợp k xe, chạy thử cả trận bằng Dijkstra tham lam dưới
   2 kịch bản đường: luôn thông thoáng, và từ ngày 2 mọi ô đường đều đông.
   Ở Q01 và Q03, luật "xe ở giữa" chọn đúng phương án tệ nhất (mất 2–3 điểm tiêu chí 2).

2. PHẠT NẾU CUỐI NGÀY ĐỂ MẤT LOẠI CHO NGÀY MAI.
   Từ chỗ dừng của các xe tuần tra, với số step của NGÀY MAI (đã biết trước), đếm các
   loại không xe nào tới kịp. Mỗi loại như vậy bị trừ LOOKAHEAD_WEIGHT điểm: nhỏ hơn 1 loại
   chắc chắn của hôm nay (100.000), lớn hơn mọi số phần trong một ngày (100/phần).
   Ngày cuối trận thì không phạt. Sửa lỗi Q01 ngày 6 (69 step) làm `anneal` tụt hạng.

3. ĐỔ XĂNG CUỐI NGÀY THEO NHU CẦU NGÀY MAI.
   Xe tiếp nhiên liệu ưu tiên xe tuần tra thiếu xăng nhiều nhất so với lượng cần cho
   ngày mai (ước tính: FUEL_PER_STEP x số step ngày mai), thay vì xe ít xăng nhất.
"""

from __future__ import annotations
import math
import time
from itertools import combinations

from ..board import ArenaBoard
from ..pathfind import DayGraph
from ..rules import PATROL, REFUEL, CONGESTED
from ..sim import simulate_day
from .anneal import AnnealTeam, OP_NAMES
from .base import day_score
from .routing import DayContext, execute_routes, make_greedy_chooser

LOOKAHEAD_WEIGHT = 50_000      # điểm phạt cho mỗi loại không tới được ngày mai
FUEL_PER_STEP = 0.55           # xăng trung bình mỗi step khi chạy liên tục (ước tính)
TOMORROW_MARGIN = 0.9          # chỉ tính 90% số step ngày mai (đường ngày mai có thể tắc hơn)


def rollout_scenarios(board: ArenaBoard, starts: list[int], kinds: list[int], priority: str = "types"):
    """Chạy thử cả trận dưới 2 kịch bản đường, cộng điểm 2 kịch bản (theo thứ tự tiêu chí)."""
    chooser = make_greedy_chooser(priority)
    smooth = {}
    busy = {p: CONGESTED for p in board.road_cells}
    graphs = {"smooth": DayGraph(board, smooth), "busy": DayGraph(board, busy)}
    total = [0, 0, 0]
    for scenario in ("smooth", "busy"):
        pos = list(starts)
        fuel = [board.fuel_limit if k == PATROL else 0 for k in kinds]
        brands_all, cum, serv = set(), 0, 0
        for d, S in enumerate(board.day_steps):
            key = "smooth" if (scenario == "smooth" or d == 0) else "busy"
            tr = smooth if key == "smooth" else busy
            graph = graphs[key]
            ctx = DayContext(board, graph, kinds, pos, fuel, S, set(brands_all))
            plan, _ = execute_routes(ctx, [[] for _ in kinds], chooser)
            out = simulate_day(board, kinds, pos, fuel, plan, tr, S)
            if not out.valid:
                break
            brands_all |= out.brands
            cum += len(out.brands)
            serv += out.servings
            pos, fuel = out.end_pos, out.end_fuel
        total[0] += len(brands_all)
        total[1] += cum
        total[2] += serv
    return tuple(total)


class LookaheadTeam(AnnealTeam):
    def __init__(self, name: str, n_refuel: int | str = "auto", seed: int = 0, priority: str = "types",
                 default_budget: float = 2.0, lookahead_weight: float = LOOKAHEAD_WEIGHT,
                 pick: str = "trial"):
        super().__init__(name=name, n_refuel=n_refuel, seed=seed, priority=priority,
                         default_budget=default_budget)
        self.lookahead_weight = lookahead_weight
        self.pick = pick              # "trial": thử mọi tổ hợp | "central": như anneal (xe ở giữa)
        self.type_choice: dict = {}

    # --- 1. chọn xe tiếp nhiên liệu bằng chạy thử mọi cách chọn
    def choose_types(self, board: ArenaBoard, starts: list[int]) -> list[int]:
        if self.pick == "central":
            return AnnealTeam.choose_types(self, board, starts)
        n = len(starts)
        ks = range(0, min(2, n - 1) + 1) if self.n_refuel == "auto" else [int(self.n_refuel)]
        best, best_score, tried = None, None, []
        for k in ks:
            for combo in combinations(range(n), k):
                kinds = [REFUEL if i in combo else PATROL for i in range(n)]
                sc = rollout_scenarios(board, starts, kinds, self.priority)
                tried.append({"refuelers": list(combo), "score": sc})
                if best_score is None or sc > best_score:   # hoà thì giữ phương án thử trước (ít xe hơn)
                    best, best_score = kinds, sc
        self.type_choice = {"chosen": [i for i, k in enumerate(best) if k == REFUEL], "tried": tried}
        return best

    # --- 2. điểm phạt nhìn trước
    def _missing_tomorrow(self, ctx: DayContext, end_pos: list[int], steps_next: int) -> int:
        """Ước lượng số loại cả đội KHÔNG phủ được ngày mai, xuất phát từ chỗ dừng hôm nay.

        Các xe tuần tra chia nhau phủ loại theo kiểu tham lam: xe đang ở thời điểm sớm nhất
        chọn điểm gần nhất của một loại chưa ai nhận, nếu tới kịp trong số step ngày mai.
        Bỏ qua xăng và kho (ước lượng), dùng thời gian đi của hôm nay.
        """
        b, g = ctx.board, ctx.graph
        agents = [[0, end_pos[i]] for i, k in enumerate(ctx.kinds) if k == PATROL]
        covered = set()
        for _, p in agents:                       # đứng sẵn ở điểm -> có loại đó ngay
            if p in b.spot_brand:
                covered.add(b.spot_brand[p])
        live = list(range(len(agents)))
        while live and len(covered) < b.num_brands:
            j = min(live, key=lambda x: agents[x][0])
            t, pos = agents[j]
            times = g.tree(pos)[0]
            best, best_t = None, None
            for p, br in b.spot_brand.items():
                if br in covered:
                    continue
                tt = times[p]
                if tt < 0 or t + tt > steps_next:
                    continue
                if best_t is None or tt < best_t:
                    best, best_t = p, tt
            if best is None:
                live.remove(j)
                continue
            covered.add(b.spot_brand[best])
            agents[j] = [t + best_t, best]
        return b.num_brands - len(covered)

    def plan_day(self, ctx: DayContext, day: int, traffics):
        t0 = time.perf_counter()
        budget = (self.time_budget if self.time_budget else self.default_budget) * self.use_frac
        deadline = t0 + budget
        b = ctx.board
        chooser = make_greedy_chooser(self.priority)
        n = len(ctx.kinds)
        patrols = [i for i in range(n) if ctx.kinds[i] == PATROL]
        last_day = day >= b.num_days - 1
        steps_next = 0 if last_day else b.day_steps[day + 1]

        # --- 3. đổ xăng cuối ngày theo nhu cầu ngày mai
        need = FUEL_PER_STEP * steps_next
        refuel_key = (lambda p: p.fuel - need) if not last_day else None

        def evaluate(routes):
            plans, targets = execute_routes(ctx, routes, chooser, refuel_key=refuel_key)
            out = simulate_day(b, ctx.kinds, ctx.positions, ctx.fuels, plans, traffics, ctx.steps)
            sc = day_score(ctx, out)
            miss = 0
            if out.valid and not last_day:
                miss = self._missing_tomorrow(ctx, out.end_pos, int(steps_next * TOMORROW_MARGIN))
                sc -= self.lookahead_weight * miss
            return sc, plans, targets, out, miss

        empty = [[] for _ in range(n)]
        init_score, init_plans, init_targets, init_out, init_miss = evaluate(empty)
        if not patrols:
            return init_plans
        cur_routes, cur_score = init_targets, init_score
        best_score, best_plans, best_out, best_miss = init_score, init_plans, init_out, init_miss

        spots = list(b.spot_brand)
        by_brand: dict[int, list[int]] = {}
        for p, br in b.spot_brand.items():
            by_brand.setdefault(br, []).append(p)
        same_brand = {p: [q for q in by_brand[br] if q != p] for p, br in b.spot_brand.items()}

        iters, best_at = 0, 0.0
        tried, accepted, improved = [0] * 6, [0] * 6, [0] * 6
        while True:
            now = time.perf_counter()
            if now >= deadline:
                break
            frac = (now - t0) / budget
            temp = self.t_start * (self.t_end / self.t_start) ** frac
            cand, op = self._neighbor(cur_routes, patrols, spots, same_brand)
            sc, plans, targets, out, miss = evaluate(cand)
            iters += 1
            tried[op] += 1
            delta = sc - cur_score
            if delta >= 0 or self.rng.random() < math.exp(delta / temp):
                accepted[op] += 1
                cur_routes, cur_score = targets, sc
                if sc > best_score:
                    improved[op] += 1
                    best_score, best_plans, best_out, best_miss = sc, plans, out, miss
                    best_at = time.perf_counter() - t0
        self.stats.append({
            "day": day, "iters": iters, "budget_s": round(budget, 3), "best_at_s": round(best_at, 3),
            "best_at_frac": round(best_at / budget, 3) if budget else 0.0,
            "init_score": init_score, "best_score": best_score,
            "gain_servings": best_out.servings - init_out.servings,
            "gain_types": len(best_out.brands) - len(init_out.brands),
            "gain_new_types": len(best_out.brands - ctx.match_brands) - len(init_out.brands - ctx.match_brands),
            "missing_tomorrow_init": init_miss, "missing_tomorrow_best": best_miss,
            "ops": {name: {"tried": tried[k], "accepted": accepted[k], "improved_best": improved[k]}
                    for k, name in enumerate(OP_NAMES)},
        })
        return best_plans
