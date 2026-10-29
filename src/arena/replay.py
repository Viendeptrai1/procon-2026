"""Dựng lại từng step của một đội từ file trận đấu trường, để xem trên giao diện web.

Đầu ra có cùng dạng với POST /api/simulate của giao diện cũ (days[].timeline_trace,
days[].traffics, agent_types, score), cộng thêm:
  - timeline_trace[].stocks     kho còn lại của từng điểm (theo thứ tự board.spots) cho đội này
  - timeline_trace[].refueled   các xe được đổ xăng ở step đó
  - days[].diag                 số liệu chẩn đoán của ngày (giống team_days.csv)
"""

from __future__ import annotations
import json
from pathlib import Path

from .board import ArenaBoard, load_question
from .rules import PATROL, REFUEL
from .sim import simulate_day

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"


def list_runs(results_dir: Path = RESULTS_DIR) -> list[dict]:
    runs = []
    if not results_dir.exists():
        return runs
    for d in sorted(results_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        mdir = d / "matches"
        if not mdir.is_dir():
            continue
        matches = []
        for f in sorted(mdir.glob("*.json")):
            matches.append({"id": f.stem})
        if matches:
            runs.append({"name": d.name, "matches": matches})
    return runs


def load_match(run: str, match: str, results_dir: Path = RESULTS_DIR) -> dict:
    f = results_dir / run / "matches" / f"{match}.json"
    if not f.resolve().is_relative_to(results_dir.resolve()) or not f.exists():
        raise FileNotFoundError(f"Không có trận {run}/{match}")
    return json.loads(f.read_text(encoding="utf-8"))


def match_summary(m: dict) -> dict:
    teams = []
    for t in sorted(m["teams"], key=lambda t: t["rank"]):
        teams.append({
            "name": t["name"], "rank": t["rank"], "kinds": t["kinds"],
            "distinct_types": t["distinct_types"], "cumulative_daily_types": t["cumulative_daily_types"],
            "total_servings": t["total_servings"], "invalid_days": t["invalid_days"],
            "response_time": t["response_time"],
        })
    return {
        "question": m["question"], "round": m.get("round", 0), "num_teams": m["num_teams"],
        "divisor": m["divisor"], "rules": m["rules"], "teams": teams,
        "has_plans": bool(m.get("plans")),
    }


def _day_frames(board: ArenaBoard, spot_order: list[int], kinds, pos, fuel, plan, traffics, steps):
    """Mô phỏng từng step (cùng ngữ nghĩa với sim.py) và ghi lại ảnh chụp mỗi step."""
    n = len(kinds)
    departures = [dict() for _ in range(n)]          # step tới nơi -> (ô mới, xăng)
    for i in range(n):
        cur, t = pos[i], 0
        for act in plan[i]:
            if act < 0:
                t += -act
                continue
            d = board.step_cost(cur, traffics)
            nxt = board.neighbor(cur, act)
            departures[i][t + d] = (nxt, board.fuel_cost(cur) if kinds[i] == PATROL else 0)
            t += d
            cur = nxt
    cur_pos, cur_fuel = list(pos), list(fuel)
    stock = dict(board.spot_stock)
    seen = [set() for _ in range(n)]
    brands, servings = set(), 0
    frames = [{
        "step": 0, "agents": [{"pos": cur_pos[i], "fuel": cur_fuel[i]} for i in range(n)],
        "collected": [], "refueled": [], "servings": 0, "types": 0,
        "stocks": [stock[p] for p in spot_order],
    }]
    for t in range(1, steps + 1):
        for i in range(n):
            if t in departures[i]:
                nxt, cost = departures[i][t]
                cur_fuel[i] -= cost
                cur_pos[i] = nxt
        collected = []
        for i in range(n):
            p = cur_pos[i]
            if kinds[i] == PATROL and p in board.spot_brand and p not in seen[i]:
                seen[i].add(p)
                if stock[p] > 0:
                    stock[p] -= 1
                    brands.add(board.spot_brand[p])
                    servings += 1
                    collected.append(p)
        rf_cells = {cur_pos[i] for i in range(n) if kinds[i] == REFUEL}
        refueled = []
        for i in range(n):
            if kinds[i] == PATROL and cur_pos[i] in rf_cells and cur_fuel[i] < board.fuel_limit:
                cur_fuel[i] = board.fuel_limit
                refueled.append(i)
        frames.append({
            "step": t, "agents": [{"pos": cur_pos[i], "fuel": cur_fuel[i]} for i in range(n)],
            "collected": collected, "refueled": refueled, "servings": servings, "types": len(brands),
            "stocks": [stock[p] for p in spot_order],
        })
    return frames, cur_pos, cur_fuel, brands, servings


def build_replay(m: dict, team_name: str) -> dict:
    board = load_question(m["question"])
    team = next((t for t in m["teams"] if t["name"] == team_name), None)
    if team is None:
        raise KeyError(f"Không có đội {team_name}")
    plans = (m.get("plans") or {}).get(team_name)
    if not plans:
        raise ValueError("Trận này chưa lưu kế hoạch. Chạy lại giải đấu (mặc định đã lưu kế hoạch).")
    spot_order = [s.pos for s in board.config.spots]
    kinds = team["kinds"]
    pos = list(board.start_positions)
    fuel = [board.fuel_limit if k == PATROL else 0 for k in kinds]
    days = []
    for d, S in enumerate(board.day_steps):
        if d >= len(plans):
            break
        cells = m["traffic_by_day"][d].get("cells", {})
        traffics = {int(p): int(s) for p, s in cells.items()}
        frames, end_pos, end_fuel, brands, servings = _day_frames(
            board, spot_order, kinds, pos, fuel, plans[d], traffics, S)
        check = simulate_day(board, kinds, pos, fuel, plans[d], traffics, S)
        info = team["daily"][d] if d < len(team["daily"]) else {}
        diag = {k: v for k, v in info.items() if k not in ("agents",)}
        days.append({
            "day": d + 1,
            "valid": bool(info.get("valid", True)),
            "error_message": info.get("error"),
            "brands_collected_today": sorted(brands),
            "servings_collected_today": servings,
            "refuel_events": sum(len(f["refueled"]) for f in frames),
            "timeline_trace": frames,
            "traffics": traffics,
            "diag": diag,
            "agents_diag": info.get("agents", []),
            "replay_matches_sim": check.valid and check.end_pos == end_pos and check.end_fuel == end_fuel
                                  and check.servings == servings,
        })
        pos, fuel = end_pos, end_fuel
    return {
        "solver": team_name,
        "question_id": m["question"],
        "agent_types": kinds,
        "rank": team["rank"],
        "num_teams": m["num_teams"],
        "score": {
            "distinct_types": team["distinct_types"],
            "cumulative_daily_types": team["cumulative_daily_types"],
            "total_servings": team["total_servings"],
            "cumulative_response_time": team["response_time"],
        },
        "valid": team["invalid_days"] == 0,
        "error_message": "; ".join(team.get("errors", [])[:3]) or None,
        "days": days,
    }
