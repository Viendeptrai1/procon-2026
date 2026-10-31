"""Tạo đội từ chuỗi cấu hình chiến lược.

Cú pháp: "<thuật toán>:<tham số>=<giá trị>,..."
  thuật toán: wait | greedy_bfs | dijkstra | anneal | lookahead
  k      : số xe tiếp nhiên liệu (0, 1, 2) hoặc auto
  prio   : types (loại mới trước) | servings (gần nhất trước)   [dijkstra, anneal]
  noise  : nhiễu khi chọn điểm, ví dụ 0.15                       [dijkstra]
  budget : giây/ngày khi đấu trường không đặt giới hạn          [anneal, lookahead]
  w      : điểm phạt mỗi loại không tới được ngày mai (mặc định 50000) [lookahead]
  pick   : trial (thử mọi tổ hợp xe tiếp NL, mặc định) | central (như anneal) [lookahead]
Ví dụ: "dijkstra:k=1,prio=types", "anneal:k=auto", "greedy_bfs:k=0"
"""

from __future__ import annotations

from .simple import WaitTeam, GreedyBfsTeam, DijkstraTeam
from .anneal import AnnealTeam
from .lookahead import LookaheadTeam

ALGORITHMS = ("wait", "greedy_bfs", "dijkstra", "anneal", "lookahead")


def parse_spec(spec: str) -> tuple[str, dict]:
    algo, _, rest = spec.partition(":")
    params = {}
    for part in filter(None, rest.split(",")):
        key, _, val = part.partition("=")
        params[key.strip()] = val.strip()
    if algo not in ALGORITHMS:
        raise ValueError(f"Thuật toán không có: {algo} (có: {', '.join(ALGORITHMS)})")
    return algo, params


def _k(v: str | None, default):
    if v is None:
        return default
    return v if v == "auto" else int(v)


def make_team(spec: str, seed: int = 0, name: str | None = None):
    """Trả về (solver, strategy_dict)."""
    algo, p = parse_spec(spec)
    name = name or spec
    if algo == "wait":
        solver = WaitTeam(name, n_refuel=0, seed=seed)
        strat = {"algo": "wait", "k": 0}
    elif algo == "greedy_bfs":
        k = _k(p.get("k"), "auto")
        solver = GreedyBfsTeam(name, n_refuel=k, seed=seed)
        strat = {"algo": "greedy_bfs", "k": k}
    elif algo == "dijkstra":
        k = _k(p.get("k"), 0)
        prio = p.get("prio", "types")
        noise = float(p.get("noise", 0))
        solver = DijkstraTeam(name, n_refuel=k, seed=seed, priority=prio, noise=noise)
        strat = {"algo": "dijkstra", "k": k, "prio": prio, "noise": noise}
    elif algo == "anneal":
        k = _k(p.get("k"), "auto")
        prio = p.get("prio", "types")
        budget = float(p.get("budget", 2.0))
        solver = AnnealTeam(name, n_refuel=k, seed=seed, priority=prio, default_budget=budget)
        strat = {"algo": "anneal", "k": k, "prio": prio}
    else:
        k = _k(p.get("k"), "auto")
        prio = p.get("prio", "types")
        budget = float(p.get("budget", 2.0))
        kwargs = {"lookahead_weight": float(p["w"])} if "w" in p else {}
        if "pick" in p:
            kwargs["pick"] = p["pick"]
        solver = LookaheadTeam(name, n_refuel=k, seed=seed, priority=prio, default_budget=budget, **kwargs)
        strat = {"algo": "lookahead", "k": k, "prio": prio}
    return solver, strat


# Bộ chiến lược mặc định cho giải đấu (mỗi dòng là một "đội" khác nhau).
DEFAULT_POOL = [
    "greedy_bfs:k=auto",
    "greedy_bfs:k=0",
    "greedy_bfs:k=1",
    "dijkstra:k=0,prio=types",
    "dijkstra:k=1,prio=types",
    "dijkstra:k=2,prio=types",
    "lookahead:k=auto",           # thay "dijkstra:k=0,prio=servings" (đội yếu nhất giai_dau_v1)
    "dijkstra:k=1,prio=servings",
    "anneal:k=auto",
    "anneal:k=0",
    "anneal:k=1",
]
