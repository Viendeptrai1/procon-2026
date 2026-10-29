"""Ghi thư mục kết quả chi tiết của một lần chạy đấu trường.

results/<tên lần chạy>/
  README.txt        giải thích từng file và từng cột
  summary.txt       bảng xếp hạng theo chiến lược, theo yếu tố, top 3 mỗi trận
  flags.txt         "cờ đỏ" tự động: hạn chế của từng chiến lược kèm số liệu
  team_days.csv     tầng 2: mỗi dòng = 1 đội x 1 ngày (sổ hao hụt)
  agent_days.csv    tầng 3: mỗi dòng = 1 xe x 1 ngày (step dùng vào việc gì)
  anneal.csv        tầng 4: mỗi dòng = 1 ngày của 1 đội luyện kim
  traffic.csv       số ô đường thông thoáng / đông / tắc theo ngày, mỗi trận
  teams/<chiến lược>.txt   hồ sơ từng chiến lược: tổng hợp + bảng từng ngày ở mọi trận
  matches/<đề>_r<lượt>.json  dữ liệu đầy đủ của từng trận
"""

from __future__ import annotations
import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

from tabulate import tabulate

TEAM_DAY_COLS = [
    "question", "round", "team", "spec", "algo", "refuelers", "final_rank", "day", "valid", "time",
    "types", "types_max", "new_types", "types_so_far", "missed_reachable", "missed_new_reachable",
    "missed_brands", "servings", "serving_cap", "refuels", "patrols_out_of_fuel", "patrol_fuel_min",
    "patrol_fuel_avg", "pct_move", "pct_jam", "pct_mid_wait", "pct_tail_idle", "refueler_pct_idle", "error",
]
AGENT_DAY_COLS = [
    "question", "round", "team", "spec", "day", "agent", "kind", "move_steps", "jam_extra_steps",
    "mid_wait_steps", "tail_idle_steps", "tail_reason", "moves", "start_fuel", "end_fuel",
    "servings", "spot_arrivals", "wasted_spot_arrivals",
]
OPS = ("chen", "bo", "chuyen_xe", "doi_cho", "dao_doan", "cung_loai")
ANNEAL_COLS = ["question", "round", "team", "spec", "day", "iters", "budget_s", "best_at_s", "best_at_frac",
               "gain_servings", "gain_types", "gain_new_types"] + [f"{o}_{x}" for o in OPS for x in ("tried", "accepted", "improved_best")]

README = """Thư mục kết quả đấu trường HEXUDON
==================================

summary.txt   Bảng xếp hạng. "Vị trí TB" = (hạng - 1) / (số đội - 1), 0% = luôn nhất.
flags.txt     Hạn chế tự phát hiện của từng chiến lược. Đọc file này trước.

team_days.csv (mỗi dòng: 1 đội, 1 ngày, 1 trận)
  types / types_max        số loại lấy hôm nay / tổng số loại trên bản đồ
  new_types                loại lần đầu lấy trong trận
  types_so_far             số loại đã có tính tới hết hôm nay
  missed_reachable         số loại hôm nay KHÔNG lấy dù có xe tuần tra tới kịp (từ vị trí đầu ngày)
  missed_new_reachable     trong đó, số loại còn chưa có trong trận (bỏ lỡ nặng nhất)
  missed_brands            mã các loại bỏ lỡ
  servings / serving_cap   số phần / mức trần (tổng min(kho, số xe tuần tra) qua mọi điểm)
  refuels                  số lần xe tuần tra được đổ xăng
  patrols_out_of_fuel      số xe tuần tra cuối ngày không đủ xăng để đi tiếp 1 ô
  patrol_fuel_min/avg      xăng cuối ngày của xe tuần tra
  pct_move                 % step của xe tuần tra dùng để di chuyển
  pct_jam                  % step mất thêm vì đường đông/tắc (so với lúc thông thoáng)
  pct_mid_wait             % step đứng chờ giữa ngày (thường là chờ xe tiếp nhiên liệu)
  pct_tail_idle            % step đứng yên từ lần tới nơi cuối cùng tới hết ngày
  refueler_pct_idle        % step xe tiếp nhiên liệu không di chuyển

agent_days.csv (mỗi dòng: 1 xe, 1 ngày)
  move_steps, jam_extra_steps, mid_wait_steps, tail_idle_steps   chia step trong ngày
  tail_reason              het_xang = đứng cuối ngày vì hết xăng; ranh = còn xăng nhưng không đi
  spot_arrivals / wasted_spot_arrivals   số lần tới điểm udon / số lần tới mà không lấy được

anneal.csv (mỗi dòng: 1 ngày của 1 đội luyện kim)
  iters                    số phương án đã thử
  best_at_s / best_at_frac thời điểm tìm ra phương án tốt nhất (giây / tỉ lệ thời gian)
                           gần 1 = vẫn đang tốt lên lúc hết giờ -> cho thêm thời gian có lợi
  gain_servings / gain_types / gain_new_types
                           số phần / số loại hôm nay / số loại mới của trận tăng thêm so với tham lam
  <phép>_tried/accepted/improved_best   thống kê từng phép biến đổi

traffic.csv   số ô đường thông thoáng / đông / tắc mỗi ngày của mỗi trận.
teams/        hồ sơ từng chiến lược.
matches/      dữ liệu đầy đủ từng trận (JSON).
"""


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.=-]+", "_", s)


def _team_days(matches):
    for m in matches:
        for t in m["teams"]:
            for d in t["daily"]:
                yield m, t, d


def write_run(folder: Path, matches: list[dict], summary_text: str, args: dict) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "README.txt").write_text(README, encoding="utf-8")
    (folder / "matches").mkdir(exist_ok=True)
    (folder / "teams").mkdir(exist_ok=True)
    for m in matches:
        (folder / "matches" / f"{m['question']}_r{m['round']}.json").write_text(
            json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    (folder / "args.json").write_text(json.dumps(args, ensure_ascii=False, indent=1), encoding="utf-8")

    with open(folder / "team_days.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=TEAM_DAY_COLS, extrasaction="ignore")
        w.writeheader()
        for m, t, d in _team_days(matches):
            row = dict(d)
            row.update(question=m["question"], round=m["round"], team=t["name"], spec=t["strategy"]["spec"],
                       algo=t["strategy"]["algo"], refuelers=sum(t["kinds"]), final_rank=t["rank"])
            row["missed_brands"] = " ".join(map(str, d.get("missed_brands", [])))
            w.writerow(row)

    with open(folder / "agent_days.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=AGENT_DAY_COLS, extrasaction="ignore")
        w.writeheader()
        for m, t, d in _team_days(matches):
            for a in d.get("agents", []):
                row = dict(a)
                row.update(question=m["question"], round=m["round"], team=t["name"],
                           spec=t["strategy"]["spec"], day=d["day"])
                w.writerow(row)

    with open(folder / "anneal.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=ANNEAL_COLS, extrasaction="ignore")
        w.writeheader()
        for m, t, d in _team_days(matches):
            a = d.get("anneal")
            if not a:
                continue
            row = {k: a.get(k) for k in ("iters", "budget_s", "best_at_s", "best_at_frac", "gain_servings",
                                         "gain_types", "gain_new_types")}
            for op, st in a.get("ops", {}).items():
                for x in ("tried", "accepted", "improved_best"):
                    row[f"{op}_{x}"] = st[x]
            row.update(question=m["question"], round=m["round"], team=t["name"],
                       spec=t["strategy"]["spec"], day=d["day"])
            w.writerow(row)

    with open(folder / "traffic.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["question", "round", "day", "smooth", "congested", "jammed"])
        for m in matches:
            for tr in m["traffic_by_day"]:
                w.writerow([m["question"], m["round"], tr["day"], tr["smooth"], tr["congested"], tr["jammed"]])

    flags = compute_flags(matches)
    (folder / "flags.txt").write_text(flags, encoding="utf-8")
    (folder / "summary.txt").write_text(summary_text + "\n\n" + flags, encoding="utf-8")

    by_spec = defaultdict(list)
    for m in matches:
        for t in m["teams"]:
            by_spec[t["strategy"]["spec"]].append((m, t))
    for spec, items in by_spec.items():
        (folder / "teams" / f"{_slug(spec)}.txt").write_text(team_dossier(spec, items), encoding="utf-8")
    return folder


def team_dossier(spec: str, items) -> str:
    out = [f"Hồ sơ chiến lược: {spec}", "=" * (20 + len(spec))]
    rows = []
    for m, t in sorted(items, key=lambda x: (x[0]["question"], x[0]["round"], x[1]["name"])):
        rows.append([m["question"], m["round"], t["name"], f"{t['rank']}/{m['num_teams']}",
                     f"{len(t['kinds']) - sum(t['kinds'])}+{sum(t['kinds'])}", t["distinct_types"],
                     t["cumulative_daily_types"], t["total_servings"], t["invalid_days"]])
    out.append(tabulate(rows, headers=["Đề", "Lượt", "Đội", "Hạng", "Tuần tra+Tiếp NL", "Số loại",
                                       "Tổng loại/ngày", "Số phần", "Ngày sai"]))
    for m, t in sorted(items, key=lambda x: (x[0]["question"], x[0]["round"], x[1]["name"])):
        out.append(f"\n--- {m['question']} lượt {m['round']} | {t['name']} | hạng {t['rank']}/{m['num_teams']}")
        rows = []
        for d in t["daily"]:
            an = d.get("anneal") or {}
            rows.append([
                d["day"] + 1, "x" if not d["valid"] else "", f"{d['types']}/{d.get('types_max', '')}",
                d.get("missed_reachable", ""), d["servings"], d.get("serving_cap", ""), d["refuels"],
                d.get("patrols_out_of_fuel", ""), d.get("patrol_fuel_min", ""),
                d.get("pct_move", ""), d.get("pct_jam", ""), d.get("pct_mid_wait", ""), d.get("pct_tail_idle", ""),
                d.get("refueler_pct_idle", ""), an.get("iters", ""), an.get("best_at_frac", ""),
                an.get("gain_servings", ""),
            ])
        out.append(tabulate(rows, headers=[
            "Ngày", "Sai", "Loại", "Loại bỏ lỡ", "Phần", "Trần", "Đổ xăng", "Xe hết xăng", "Xăng min",
            "%đi", "%tắc", "%chờ giữa", "%đứng cuối", "%NL rảnh", "Vòng LK", "Tốt nhất lúc", "LK +phần"]))
        if t["errors"]:
            out.append("Lỗi: " + " | ".join(t["errors"][:5]))
    return "\n".join(out)


def compute_flags(matches: list[dict]) -> str:
    groups = defaultdict(list)
    for m, t, d in _team_days(matches):
        groups[t["strategy"]["spec"]].append((m, t, d))

    lines = ["CỜ ĐỎ — hạn chế tự phát hiện theo từng chiến lược",
             "(ngưỡng nằm trong src/arena/report.py: compute_flags)", ""]
    for spec in sorted(groups):
        rows = groups[spec]
        n = len(rows)
        flags = []
        invalid = sum(1 for _, _, d in rows if not d["valid"])
        if invalid:
            flags.append(f"{invalid} ngày nộp kế hoạch SAI (đứng yên cả ngày)")
        if "patrols_out_of_fuel" in rows[0][2]:
            out_days = sum(1 for *_, d in rows if d["patrols_out_of_fuel"] > 0)
            if out_days / n >= 0.1:
                flags.append(f"{100 * out_days / n:.0f}% số ngày có xe tuần tra kết thúc vì HẾT XĂNG "
                             f"(xăng min TB {mean(d['patrol_fuel_min'] for *_, d in rows):.0f})")
            idle = mean(d["pct_tail_idle"] for *_, d in rows)
            if idle >= 15:
                flags.append(f"xe tuần tra ĐỨNG YÊN CUỐI NGÀY trung bình {idle:.0f}% step")
            wait = mean(d["pct_mid_wait"] for *_, d in rows)
            if wait >= 10:
                flags.append(f"xe tuần tra CHỜ GIỮA NGÀY (thường là chờ xe tiếp NL) trung bình {wait:.0f}% step")
            jam = mean(d["pct_jam"] for *_, d in rows)
            if jam >= 5:
                flags.append(f"mất {jam:.0f}% step vì ĐƯỜNG ĐÔNG/TẮC")
            miss = [d["missed_reachable"] for *_, d in rows]
            miss_days = sum(1 for x in miss if x > 0)
            if miss_days / n >= 0.2:
                flags.append(f"{100 * miss_days / n:.0f}% số ngày BỎ LỠ loại tới kịp được "
                             f"(TB {mean(miss):.1f} loại/ngày)")
            miss_new = sum(d["missed_new_reachable"] for *_, d in rows)
            if miss_new:
                flags.append(f"tổng {miss_new} lần bỏ lỡ loại CHƯA CÓ trong trận dù tới kịp")
            ratio = sum(d["servings"] for *_, d in rows) / max(1, sum(d["serving_cap"] for *_, d in rows))
            flags.append(f"lấy được {100 * ratio:.0f}% mức trần số phần")
            rf = [d["refueler_pct_idle"] for *_, d in rows if d.get("refueler_pct_idle") is not None]
            if rf and mean(rf) >= 70:
                flags.append(f"xe tiếp nhiên liệu RẢNH {mean(rf):.0f}% step")
        an = [d["anneal"] for *_, d in rows if d.get("anneal")]
        if an:
            late = sum(1 for a in an if a["best_at_frac"] >= 0.8) / len(an)
            if late >= 0.4:
                flags.append(f"luyện kim: {100 * late:.0f}% số ngày còn tốt lên ở 20% thời gian cuối "
                             f"-> cho thêm thời gian / tăng tốc đánh giá sẽ có lợi")
            flat = sum(1 for a in an if a["best_score"] <= a["init_score"]) / len(an)
            if flat >= 0.3:
                flags.append(f"luyện kim: {100 * flat:.0f}% số ngày KHÔNG cải thiện được lời giải tham lam")
            flags.append(f"luyện kim: TB {mean(a['iters'] for a in an):.0f} vòng/ngày; so với tham lam: "
                         f"{mean(a['gain_servings'] for a in an):+.1f} phần/ngày, "
                         f"{mean(a.get('gain_types', 0) for a in an):+.2f} loại/ngày")
        lines.append(f"[{spec}]  ({n} đội-ngày)")
        lines.extend(f"  - {x}" for x in flags) if flags else lines.append("  - không có cờ đỏ")
        lines.append("")
    return "\n".join(lines)
