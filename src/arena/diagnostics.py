"""Phân tích một ngày của một đội: điểm bị mất ở đâu, vì sao.

- team_day: "sổ hao hụt" của đội trong ngày (loại / phần so với mức tối đa, loại bỏ lỡ).
- agent_days: mỗi xe dùng step vào việc gì.
"""

from __future__ import annotations

from .board import ArenaBoard
from .pathfind import DayGraph
from .rules import PATROL, ROAD, ROAD_STEP_COST


def analyze_day(board: ArenaBoard, graph: DayGraph, kinds: list[int], start_pos: list[int],
                start_fuel: list[int], out, traffics: dict[int, int], steps: int,
                match_brands_before: set[int]) -> tuple[dict, list[dict]]:
    patrols = [i for i, k in enumerate(kinds) if k == PATROL]
    n_patrol = len(patrols)

    # --- loại bỏ lỡ: loại chưa lấy hôm nay mà có xe tuần tra tới kịp (từ vị trí đầu ngày)
    reachable_brands = set()
    for i in patrols:
        times = graph.tree(start_pos[i])[0]
        for p, br in board.spot_brand.items():
            t = times[p]
            if 0 <= t <= steps:
                reachable_brands.add(br)
    all_brands = set(board.spot_brand.values())
    missed = all_brands - out.brands
    missed_reachable = missed & reachable_brands
    missed_new = missed_reachable - match_brands_before

    serving_cap = sum(min(s, n_patrol) for s in board.spot_stock.values())
    collected_by_agent = {}
    for (_t, i, _p) in out.collections:
        collected_by_agent[i] = collected_by_agent.get(i, 0) + 1

    agent_rows = []
    stuck = 0
    for i, k in enumerate(kinds):
        moves = out.moves[i] if out.moves else []
        moving = sum(e - c for (c, e, *_rest) in moves)
        jam_extra = 0
        for (c, e, frm, _to, _f) in moves:
            if board.terrain[frm] == ROAD:
                jam_extra += (e - c) - ROAD_STEP_COST[0]
        last_arrival = moves[-1][1] if moves else 0
        tail = steps - last_arrival                 # đứng yên từ lần tới nơi cuối cùng tới hết ngày
        mid_wait = steps - moving - tail            # đứng chờ giữa ngày (thường là chờ xe tiếp nhiên liệu)
        end_fuel = out.end_fuel[i]
        end_pos = out.end_pos[i]
        row = {
            "agent": i, "kind": "tuan_tra" if k == PATROL else "tiep_NL",
            "move_steps": moving, "jam_extra_steps": jam_extra,
            "mid_wait_steps": mid_wait, "tail_idle_steps": tail,
            "moves": len(moves), "start_fuel": start_fuel[i], "end_fuel": end_fuel,
        }
        if k == PATROL:
            out_of_fuel = end_fuel < board.fuel_cost(end_pos)
            if out_of_fuel:
                stuck += 1
            arrivals_at_spots = sum(1 for (_c, _e, _f, to, _x) in moves if to in board.spot_brand)
            got = collected_by_agent.get(i, 0)
            row.update({
                "servings": got,
                "spot_arrivals": arrivals_at_spots,
                "wasted_spot_arrivals": max(0, arrivals_at_spots - got),
                "tail_reason": ("het_xang" if out_of_fuel else "ranh") if tail > 0 else "",
            })
        agent_rows.append(row)

    patrol_rows = [r for r in agent_rows if r["kind"] == "tuan_tra"]
    refuel_rows = [r for r in agent_rows if r["kind"] == "tiep_NL"]
    tot = max(1, steps * max(1, n_patrol))
    team_row = {
        "types": len(out.brands), "types_max": len(all_brands),
        "new_types": len(out.brands - match_brands_before),
        "missed_reachable": len(missed_reachable), "missed_new_reachable": len(missed_new),
        "missed_brands": sorted(missed_reachable),
        "servings": out.servings, "serving_cap": serving_cap,
        "refuels": out.refuels,
        "patrols_out_of_fuel": stuck,
        "patrol_fuel_min": min((r["end_fuel"] for r in patrol_rows), default=0),
        "patrol_fuel_avg": round(sum(r["end_fuel"] for r in patrol_rows) / max(1, len(patrol_rows)), 1),
        "pct_move": round(100 * sum(r["move_steps"] for r in patrol_rows) / tot, 1),
        "pct_jam": round(100 * sum(r["jam_extra_steps"] for r in patrol_rows) / tot, 1),
        "pct_mid_wait": round(100 * sum(r["mid_wait_steps"] for r in patrol_rows) / tot, 1),
        "pct_tail_idle": round(100 * sum(r["tail_idle_steps"] for r in patrol_rows) / tot, 1),
        "refueler_pct_idle": round(100 * sum(steps - r["move_steps"] for r in refuel_rows)
                                   / max(1, steps * len(refuel_rows)), 1) if refuel_rows else None,
    }
    return team_row, agent_rows
