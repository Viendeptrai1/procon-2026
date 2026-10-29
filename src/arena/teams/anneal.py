"""Đội Dijkstra + luyện kim (cách làm của các đội top bên Nhật).

Mỗi ngày:
1. Lời giải ban đầu: Dijkstra tham lam (giống DijkstraTeam) -> lấy danh sách điểm
   mỗi xe tuần tra đã đi làm "route".
2. Luyện kim trên các route: chèn / bỏ / chuyển sang xe khác / đổi chỗ / đảo đoạn /
   thay bằng điểm khác cùng loại. Mỗi phương án được giải mã thành lệnh rồi
   CHẤM BẰNG SIMULATOR THẬT (sim.simulate_day), so theo thứ tự tiêu chí BTC.
3. Trả về phương án tốt nhất từng thấy.

Chọn loại xe ("auto"): chạy thử cả trận bằng Dijkstra tham lam với 0, 1, 2 xe tiếp
nhiên liệu (giả định đường thông thoáng), lấy phương án điểm cao nhất.

Chưa có phần "AI" học máy: theo đo đạc của repo yss19411208, AI chưa học kỹ còn kém
tham lam; luyện kim + simulator mới là phần mang lại điểm.
"""

from __future__ import annotations
import math
import time

from ..board import ArenaBoard
from ..pathfind import DayGraph
from ..rules import PATROL
from ..sim import simulate_day
from .base import ArenaTeam, day_score
from .routing import DayContext, execute_routes, make_greedy_chooser


def rollout_match(board: ArenaBoard, starts: list[int], kinds: list[int], priority: str = "types"):
    """Chạy thử cả trận bằng Dijkstra tham lam, đường luôn thông thoáng. Trả về bộ 3 tiêu chí."""
    pos = list(starts)
    fuel = [board.fuel_limit if k == PATROL else 0 for k in kinds]
    brands_all, cum, serv = set(), 0, 0
    chooser = make_greedy_chooser(priority)
    graph = DayGraph(board, {})
    for d, S in enumerate(board.day_steps):
        ctx = DayContext(board, graph, kinds, pos, fuel, S, set(brands_all))
        plan, _ = execute_routes(ctx, [[] for _ in kinds], chooser)
        out = simulate_day(board, kinds, pos, fuel, plan, {}, S)
        if not out.valid:
            break
        brands_all |= out.brands
        cum += len(out.brands)
        serv += out.servings
        pos, fuel = out.end_pos, out.end_fuel
    return (len(brands_all), cum, serv)


OP_NAMES = ("chen", "bo", "chuyen_xe", "doi_cho", "dao_doan", "cung_loai")


class AnnealTeam(ArenaTeam):
    def __init__(self, name: str, n_refuel: int | str = "auto", seed: int = 0,
                 priority: str = "types", default_budget: float = 2.0, use_frac: float = 0.85,
                 t_start: float = 300.0, t_end: float = 3.0):
        super().__init__(name=name, n_refuel=n_refuel, seed=seed)
        self.priority = priority
        self.default_budget = default_budget
        self.use_frac = use_frac
        self.t_start, self.t_end = t_start, t_end
        self.stats: list[dict] = []          # số vòng lặp, điểm trước/sau mỗi ngày

    def choose_types(self, board: ArenaBoard, starts: list[int]) -> list[int]:
        if self.n_refuel != "auto":
            return self.kinds_for(board, starts, int(self.n_refuel))
        best, best_score = None, None
        for k in range(0, min(2, len(starts) - 1) + 1):
            kinds = self.kinds_for(board, starts, k)
            sc = rollout_match(board, starts, kinds, self.priority)
            if best_score is None or sc > best_score:      # hoà thì giữ ít xe tiếp nhiên liệu hơn
                best, best_score = kinds, sc
        return best

    # --- luyện kim
    def _neighbor(self, routes: list[list[int]], patrols: list[int], spots: list[int],
                  same_brand: dict[int, list[int]]) -> tuple[list[list[int]], int]:
        rng = self.rng
        r = [list(x) for x in routes]
        op = rng.randrange(6)
        a = rng.choice(patrols)
        if op == 0 or not any(r[i] for i in patrols):           # chèn điểm
            s = rng.choice(spots)
            r[a].insert(rng.randint(0, len(r[a])), s)
        elif op == 1:                                            # bỏ điểm
            cand = [i for i in patrols if r[i]]
            a = rng.choice(cand)
            r[a].pop(rng.randrange(len(r[a])))
        elif op == 2:                                            # chuyển sang xe khác
            cand = [i for i in patrols if r[i]]
            a = rng.choice(cand)
            s = r[a].pop(rng.randrange(len(r[a])))
            b = rng.choice(patrols)
            r[b].insert(rng.randint(0, len(r[b])), s)
        elif op == 3:                                            # đổi chỗ 2 điểm
            cand = [i for i in patrols if r[i]]
            a, b = rng.choice(cand), rng.choice(cand)
            i, j = rng.randrange(len(r[a])), rng.randrange(len(r[b]))
            r[a][i], r[b][j] = r[b][j], r[a][i]
        elif op == 4:                                            # đảo đoạn
            cand = [i for i in patrols if len(r[i]) >= 2]
            if cand:
                a = rng.choice(cand)
                i, j = sorted(rng.sample(range(len(r[a])), 2))
                r[a][i:j + 1] = reversed(r[a][i:j + 1])
        else:                                                    # thay bằng điểm cùng loại
            cand = [i for i in patrols if r[i]]
            a = rng.choice(cand)
            i = rng.randrange(len(r[a]))
            alts = same_brand.get(r[a][i], [])
            if alts:
                r[a][i] = rng.choice(alts)
        return r, op

    def plan_day(self, ctx: DayContext, day: int, traffics):
        t0 = time.perf_counter()
        budget = (self.time_budget if self.time_budget else self.default_budget) * self.use_frac
        deadline = t0 + budget
        b = ctx.board
        chooser = make_greedy_chooser(self.priority)
        n = len(ctx.kinds)
        patrols = [i for i in range(n) if ctx.kinds[i] == PATROL]

        def evaluate(routes):
            plans, targets = execute_routes(ctx, routes, chooser)
            out = simulate_day(b, ctx.kinds, ctx.positions, ctx.fuels, plans, traffics, ctx.steps)
            return day_score(ctx, out), plans, targets, out

        empty = [[] for _ in range(n)]
        init_score, init_plans, init_targets, init_out = evaluate(empty)
        if not patrols:
            return init_plans
        cur_routes = init_targets
        cur_score = init_score
        best_score, best_plans, best_out = init_score, init_plans, init_out

        spots = list(b.spot_brand)
        by_brand: dict[int, list[int]] = {}
        for p, br in b.spot_brand.items():
            by_brand.setdefault(br, []).append(p)
        same_brand = {p: [q for q in by_brand[br] if q != p] for p, br in b.spot_brand.items()}

        iters = 0
        best_at = 0.0
        tried, accepted, improved = [0] * 6, [0] * 6, [0] * 6
        while True:
            now = time.perf_counter()
            if now >= deadline:
                break
            frac = (now - t0) / budget
            temp = self.t_start * (self.t_end / self.t_start) ** frac
            cand, op = self._neighbor(cur_routes, patrols, spots, same_brand)
            sc, plans, targets, out = evaluate(cand)
            iters += 1
            tried[op] += 1
            delta = sc - cur_score
            if delta >= 0 or self.rng.random() < math.exp(delta / temp):
                accepted[op] += 1
                cur_routes, cur_score = targets, sc
                if sc > best_score:
                    improved[op] += 1
                    best_score, best_plans, best_out = sc, plans, out
                    best_at = time.perf_counter() - t0
        self.stats.append({
            "day": day, "iters": iters, "budget_s": round(budget, 3), "best_at_s": round(best_at, 3),
            "best_at_frac": round(best_at / budget, 3) if budget else 0.0,
            "init_score": init_score, "best_score": best_score,
            "gain_servings": best_out.servings - init_out.servings,
            "gain_types": len(best_out.brands) - len(init_out.brands),
            "gain_new_types": len(best_out.brands - ctx.match_brands) - len(init_out.brands - ctx.match_brands),
            "ops": {name: {"tried": tried[k], "accepted": accepted[k], "improved_best": improved[k]}
                    for k, name in enumerate(OP_NAMES)},
        })
        return best_plans
