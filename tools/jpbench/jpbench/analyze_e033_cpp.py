"""Compare two arms (default: E033 vs cpp_planner) on case_batch_v3_seed0 from jpbench result files + detail logs.

  PYTHONPATH=<repo>:. python3 -m jpbench.analyze_e033_cpp \
      --a results/e033_cpp/e033__s0.json results/e033_cpp/e033__s1.json results/e033_cpp/e033__s2.json \
      --b results/e033_cpp/cpp__s0.json  results/e033_cpp/cpp__s1.json  results/e033_cpp/cpp__s2.json \
      --name-a E033 --name-b cpp_v45 --out results/e033_cpp/analysis

  PYTHONPATH=<repo>:. python3 -m jpbench.analyze_e033_cpp estimate --a <smoke e033 json> --b <smoke cpp json>

Method (experiments/E023_solver_protocol/PROTOCOL.md):
  - unit = case (148): every scenario and seed of a case averaged, then compared lexicographically (C1, C2, C3);
    two-sided sign test on W / L; also per layer (L1..L4).
  - instance level (400) and per traffic scenario: descriptive only.
  - sensitivity table (R-052): without the `heavy` scenario and without cases K004 K005 K019 K024 K033 K034 K053.
  - both sides must cover the same instances and seeds (refuses otherwise, unless --partial-ok).
Outputs in --out: REPORT.md, cases.csv, instances.csv, days.csv, agents.csv (one row per agent-day)."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

R052_CASES = {"K004", "K005", "K019", "K024", "K033", "K034", "K053"}
HERE = Path(__file__).resolve().parent


# ------------------------------------------------------------------------------------------------ loading

def load_results(paths: list[str]) -> tuple[dict, list[dict]]:
    """(instance, seed) -> record, plus the file headers. A record's seed comes from the record itself."""
    recs, heads = {}, []
    for p in paths:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        heads.append({k: v for k, v in d.items() if k != "records"} | {"_path": p})
        for r in d["records"]:
            if "fatal" in r:
                continue
            k = (r["instance"], r.get("seed"))
            if k in recs:
                raise SystemExit(f"duplicate record {k} in {p}")
            r["_file"] = p
            recs[k] = r
    return recs, heads


def case_of(inst: str) -> tuple[str, str]:
    """CASE_K013_mid -> (K013, mid); K013__mid (--files runs) -> (K013, mid)."""
    s = inst[5:] if inst.startswith("CASE_") else inst
    if "__" in s:
        c, sc = s.split("__", 1)
    else:
        c, sc = s.rsplit("_", 1)
    return c, sc


def load_layers(repo: Path) -> dict[str, str]:
    f = repo / "experiments" / "E022_cases" / "results" / "cases_v3.json"
    if not f.exists():
        return {}
    return {c["id"]: c["layer"] for c in json.loads(f.read_text(encoding="utf-8"))["cases"]}


def detail_path(rec: dict) -> Path | None:
    if not rec.get("detail_file"):
        return None
    out = Path(rec["_file"])
    # run_e033_cpp.sh layout: <dir>/<arm>__s<seed>.json and <dir>/detail/<arm>/s<seed>/<file>
    arm = out.stem.rsplit("__s", 1)[0]
    cand = [out.parent / "detail" / arm / f"s{rec.get('seed')}" / rec["detail_file"],
            out.parent / "detail" / rec["detail_file"]]
    for c in cand:
        if c.exists():
            return c
    return None


def read_detail(p: Path) -> dict:
    with gzip.open(p, "rt", encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------------------------------------------ statistics

def sign_p(w: int, l: int) -> float:
    n = w + l
    if n == 0:
        return 1.0
    k = min(w, l)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def lex(a: tuple, b: tuple) -> str:
    return "W" if b > a else "L" if b < a else "T"


def mean(xs):
    xs = list(xs)
    return st.mean(xs) if xs else float("nan")


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = min(len(xs) - 1, max(0, int(math.ceil(q * len(xs))) - 1))
    return xs[i]


def fmt_p(p: float) -> str:
    return f"{p:.2g}" if p >= 1e-4 else "< 1e-4"


# ------------------------------------------------------------------------------------------------ comparison

def compare(A: dict, B: dict, keys: list, layers: dict, filt=lambda case, sc: True) -> dict:
    """Case-level W/L/T of B against A over `keys` (instance, seed) passing filt."""
    per_case = defaultdict(lambda: {"a": [], "b": []})
    for k in keys:
        c, sc = case_of(k[0])
        if not filt(c, sc):
            continue
        for side, R in (("a", A), ("b", B)):
            r = R[k]
            per_case[c][side].append((r["distinct"], r["cumulative"], r["servings"], r["servings_bound"], r["valid"]))
    rows = []
    for c, v in sorted(per_case.items()):
        ta = tuple(mean(x[i] for x in v["a"]) for i in range(3))
        tb = tuple(mean(x[i] for x in v["b"]) for i in range(3))
        valid_a = all(x[4] for x in v["a"])
        valid_b = all(x[4] for x in v["b"])
        res = lex((valid_a,) + ta, (valid_b,) + tb)
        rows.append({"case": c, "layer": layers.get(c, "?"), "n": len(v["a"]), "res": res,
                     "a_c1": ta[0], "a_c2": ta[1], "a_c3": ta[2], "b_c1": tb[0], "b_c2": tb[1], "b_c3": tb[2],
                     "a_ratio": mean(x[2] / max(1, x[3]) for x in v["a"]),
                     "b_ratio": mean(x[2] / max(1, x[3]) for x in v["b"]),
                     "valid_a": valid_a, "valid_b": valid_b})
    return summarize_rows(rows)


def summarize_rows(rows: list[dict]) -> dict:
    w = sum(r["res"] == "W" for r in rows)
    l = sum(r["res"] == "L" for r in rows)
    t = sum(r["res"] == "T" for r in rows)
    sa = sum(r["a_c3"] for r in rows) or 1
    return {"rows": rows, "n": len(rows), "W": w, "L": l, "T": t, "p": sign_p(w, l),
            "dC1": sum(r["b_c1"] - r["a_c1"] for r in rows), "dC2": sum(r["b_c2"] - r["a_c2"] for r in rows),
            "dC3": sum(r["b_c3"] - r["a_c3"] for r in rows),
            "pct": 100 * (sum(r["b_c3"] for r in rows) - sa) / sa,
            "ratio_a": mean(r["a_ratio"] for r in rows), "ratio_b": mean(r["b_ratio"] for r in rows),
            "c12_losses": [r["case"] for r in rows if (r["b_c1"], r["b_c2"]) < (r["a_c1"], r["a_c2"])],
            "c12_wins": [r["case"] for r in rows if (r["b_c1"], r["b_c2"]) > (r["a_c1"], r["a_c2"])]}


def table_line(label: str, s: dict) -> str:
    return (f"| {label} | {s['n']} | {s['W']} / {s['L']} / {s['T']} | {fmt_p(s['p'])} | {s['dC1']:+.2f} | "
            f"{s['dC2']:+.2f} | {s['dC3']:+.1f} | {s['pct']:+.2f}% | {s['ratio_a']:.3f} → {s['ratio_b']:.3f} |")


# ------------------------------------------------------------------------------------------------ detail rows

def detail_rows(arm: str, R: dict, layers: dict, days_out: list, agents_out: list) -> int:
    missing = 0
    for (inst, seed), rec in sorted(R.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        p = detail_path(rec)
        if p is None:
            missing += 1
            continue
        d = read_detail(p)
        c, sc = case_of(inst)
        for day in d["days"]:
            pats = [a for a in day["agents"] if a["kind"] == "patrol"]
            base = {"arm": arm, "instance": inst, "case": c, "layer": layers.get(c, "?"), "scenario": sc,
                    "seed": seed, "day": day["day"]}
            days_out.append({**base, "steps": day["steps"], "day_seconds": day["day_seconds"],
                             "solve_seconds": day["solve_seconds"], "solve_frac": day["solve_frac"],
                             "solve_cpu_seconds": day.get("solve_cpu_seconds"), "cores_busy": day.get("cores_busy"),
                             "valid": day["valid"], "brands": day.get("brands"), "brands_total": day.get("brands_total"),
                             "missed_brands": len(day.get("missed_brands", [])),
                             "servings": day.get("servings"), "refuel_events": day.get("refuel_events"),
                             "road_congested_today": day["road_today"]["congested"],
                             "road_jammed_today": day["road_today"]["jammed"],
                             "road_congested_next": (day.get("road_next") or {}).get("congested"),
                             "road_jammed_next": (day.get("road_next") or {}).get("jammed"),
                             "road_stay_steps": day.get("road_stay_steps"),
                             "patrol_moves": sum(a["moves"] for a in pats),
                             "patrol_wait_steps": sum(a["wait_steps"] for a in pats),
                             "traffic_extra_steps": sum(a["traffic_extra_steps"] for a in day["agents"]),
                             "patrol_fuel_used": sum(a.get("fuel_used", 0) for a in pats),
                             "patrol_refuels": sum(a.get("refuels", 0) for a in pats),
                             "end_on_spot": sum(bool(a.get("end_on_spot")) for a in pats),
                             "start_pick": day["solver_diag"].get("start_pick"),
                             "multi_team_detected": day["solver_diag"].get("multi_team_detected"),
                             "kinds": "".join(str(k) for k in d["selection"]["kinds"]),
                             "select_seconds": d["selection"]["seconds"]})
            for a in day["agents"]:
                agents_out.append({**base, "agent": a["agent"], "kind": a["kind"], "start": a["start"],
                                   "end": a.get("end", a["end_planned"]), "fuel_start": a["fuel_start"],
                                   "fuel_end": a.get("fuel_end"), "fuel_used": a.get("fuel_used"),
                                   "fuel_refilled": a.get("fuel_refilled"), "refuels": a.get("refuels"),
                                   "moves": a["moves"], "wait_steps": a["wait_steps"], "move_steps": a["move_steps"],
                                   "plain_moves": a["moves_by_terrain"].get("plain", 0),
                                   "road_moves": a["moves_by_terrain"].get("road", 0),
                                   "mountain_moves": a["moves_by_terrain"].get("mountain", 0),
                                   "road_smooth": a["road_moves_by_status"]["smooth"],
                                   "road_congested": a["road_moves_by_status"]["congested"],
                                   "road_jammed": a["road_moves_by_status"]["jammed"],
                                   "traffic_extra_steps": a["traffic_extra_steps"],
                                   "servings": a.get("servings"), "n_brands": len(a.get("brands", [])),
                                   "distinct_cells": a["distinct_cells"], "end_on_spot": a.get("end_on_spot"),
                                   "collected_at_step1": a.get("collected_at_step1"),
                                   "route": " ".join(map(str, a["path"]))})
    return missing


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    keys = list(rows[0])
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def behaviour(days: list[dict], agents: list[dict], arm: str, scen: str | None = None) -> dict:
    D = [d for d in days if d["arm"] == arm and (scen is None or d["scenario"] == scen) and d["valid"]]
    P = [a for a in agents if a["arm"] == arm and a["kind"] == "patrol" and (scen is None or a["scenario"] == scen)
         and a["servings"] is not None]
    F = [a for a in agents if a["arm"] == arm and a["kind"] == "refuel" and (scen is None or a["scenario"] == scen)]
    steps = sum(a["move_steps"] + a["wait_steps"] for a in P) or 1
    road = sum(a["road_moves"] for a in P)
    return {
        "patrol_days": len(P),
        "servings / patrol-day": mean(a["servings"] for a in P),
        "moves / patrol-day": mean(a["moves"] for a in P),
        "wait share of steps": sum(a["wait_steps"] for a in P) / steps,
        "road share of moves": road / max(1, sum(a["moves"] for a in P)),
        "road moves congested+jammed": (sum(a["road_congested"] + a["road_jammed"] for a in P)) / max(1, road),
        "steps lost to traffic / patrol-day": mean(a["traffic_extra_steps"] for a in P),
        "fuel used / patrol-day": mean(a["fuel_used"] for a in P),
        "refuels / patrol-day": mean(a["refuels"] for a in P),
        "end day on a spot": mean(bool(a["end_on_spot"]) for a in P),
        "collect at step 1": mean(bool(a["collected_at_step1"]) for a in P),
        "refuel-agent moves / day": mean(a["moves"] for a in F) if F else float("nan"),
        "days missing ≥1 brand": sum(1 for d in D if d["missed_brands"]) / max(1, len(D)),
        "own road stays / day": mean(d["road_stay_steps"] for d in D),
    }


# ------------------------------------------------------------------------------------------------ report

def report(args) -> int:
    repo = Path(args.repo).resolve()
    layers = load_layers(repo)
    A, ha = load_results(args.a)
    B, hb = load_results(args.b)
    ka, kb = set(A), set(B)
    if ka != kb and not args.partial_ok:
        print(f"[analyze] the two sides cover different runs: only {args.name_a} {len(ka - kb)}, "
              f"only {args.name_b} {len(kb - ka)} (use --partial-ok to compare the common part)", file=sys.stderr)
        return 2
    keys = sorted(ka & kb, key=lambda k: (k[0], str(k[1])))
    fps = {h.get("set_fingerprint") for h in ha + hb}
    seeds = sorted({str(k[1]) for k in keys})
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    na, nb = args.name_a, args.name_b

    full = compare(A, B, keys, layers)
    by_layer = {L: compare(A, B, keys, layers, lambda c, sc, L=L: layers.get(c) == L) for L in ("L1", "L2", "L3", "L4")}
    sens = compare(A, B, keys, layers, lambda c, sc: sc != "heavy" and c not in R052_CASES)

    # instance level, per scenario (descriptive)
    inst_rows, by_scen = [], defaultdict(lambda: {"W": 0, "L": 0, "T": 0, "a": 0.0, "b": 0.0})
    per_inst = defaultdict(lambda: {"a": [], "b": []})
    for k in keys:
        per_inst[k[0]]["a"].append(A[k])
        per_inst[k[0]]["b"].append(B[k])
    for inst, v in sorted(per_inst.items()):
        c, sc = case_of(inst)
        ta = tuple(mean(r[f] for r in v["a"]) for f in ("distinct", "cumulative", "servings"))
        tb = tuple(mean(r[f] for r in v["b"]) for f in ("distinct", "cumulative", "servings"))
        res = lex(ta, tb)
        by_scen[sc][res] += 1
        by_scen[sc]["a"] += ta[2]
        by_scen[sc]["b"] += tb[2]
        inst_rows.append({"instance": inst, "case": c, "layer": layers.get(c, "?"), "scenario": sc, "res": res,
                          f"{na}_c1": ta[0], f"{na}_c2": ta[1], f"{na}_c3": ta[2],
                          f"{nb}_c1": tb[0], f"{nb}_c2": tb[1], f"{nb}_c3": tb[2],
                          f"{na}_maxday_frac": max(r["runtime_max_day"] / (r["day_seconds_min"] or 1) for r in v["a"]),
                          f"{nb}_maxday_frac": max(r["runtime_max_day"] / (r["day_seconds_min"] or 1) for r in v["b"]),
                          f"{na}_wall": mean(r.get("wall_seconds", 0) for r in v["a"]),
                          f"{nb}_wall": mean(r.get("wall_seconds", 0) for r in v["b"]),
                          f"{na}_kinds": "|".join(sorted({"".join(map(str, r.get("detail", {}).get("kinds", []))) for r in v["a"]})),
                          f"{nb}_kinds": "|".join(sorted({"".join(map(str, r.get("detail", {}).get("kinds", []))) for r in v["b"]}))})

    # detail
    days, agents = [], []
    miss_a = detail_rows(na, A, layers, days, agents) if not args.no_detail else len(A)
    miss_b = detail_rows(nb, B, layers, days, agents) if not args.no_detail else len(B)
    write_csv(out / "cases.csv", full["rows"])
    write_csv(out / "instances.csv", inst_rows)
    write_csv(out / "days.csv", days)
    write_csv(out / "agents.csv", agents)

    def tstats(R, arm):
        recs = [R[k] for k in keys]
        dfr = [d["solve_frac"] for d in days if d["arm"] == arm and d["solve_frac"] is not None]
        if not dfr:
            dfr = [r["runtime_max_day"] / (r["day_seconds_min"] or 1) for r in recs]
        sel = [r.get("detail", {}).get("select_seconds") for r in recs if r.get("detail")]
        dd = [d for d in days if d["arm"] == arm and d.get("solve_cpu_seconds") is not None]
        cores = (sum(d["solve_cpu_seconds"] for d in dd) / max(1e-9, sum(d["solve_seconds"] for d in dd))) if dd else float("nan")
        return {"valid": sum(r["valid"] for r in recs), "runs": len(recs),
                "fallback": sum(r.get("fallback_days", 0) for r in recs),
                "capped": sum(r.get("capped_days", 0) for r in recs),
                "wall_h": sum(r.get("wall_seconds", 0) for r in recs) / 3600,
                "wall_match": mean(r.get("wall_seconds", 0) for r in recs),
                "p50": pct(dfr, 0.5), "p95": pct(dfr, 0.95), "max": max(dfr) if dfr else float("nan"),
                "sel_max": max(sel) if sel else float("nan"), "cores": cores,
                "checks": all(r.get("detail", {}).get(c, True) for r in recs
                              for c in ("servings_check_ok", "refuel_check_ok", "fuel_check_ok"))}

    ta_, tb_ = tstats(A, na), tstats(B, nb)
    L = []
    L.append(f"# So sánh {na} và {nb} trên `case_batch_v3_seed0`\n")
    L.append(f"- File {na}: {', '.join(h['_path'] for h in ha)}")
    L.append(f"- File {nb}: {', '.join(h['_path'] for h in hb)}")
    L.append(f"- Fingerprint bộ đề: {', '.join(sorted(map(str, fps)))}; seed: {', '.join(seeds)}; "
             f"{len(keys)} lượt mỗi bên ({len(per_inst)} instance, {full['n']} case)")
    for h in ha + hb:
        L.append(f"  - `{h.get('label')}` git `{h.get('git', {}).get('sha')}`{' (dirty)' if h.get('git', {}).get('dirty') else ''}, "
                 f"máy `{(h.get('host') or {}).get('hostname')}` {(h.get('host') or {}).get('cpu_count')} nhân, jobs {(h.get('host') or {}).get('jobs')}, "
                 f"params `{json.dumps(h.get('params'), ensure_ascii=False)}`")
    if len(fps) != 1:
        L.append("\n**Cảnh báo:** hai bên có fingerprint khác nhau.")
    L.append("\n## 1. Kết quả theo case (đơn vị quyết định, E023 mục 2)\n")
    L.append(f"W / L / T là {nb} so với {na}. Mỗi case lấy trung bình mọi mức nhiễu và seed, so theo (hợp lệ, C1, C2, C3).\n")
    L.append("| Tập | Case | W / L / T | p | ΔC1 | ΔC2 | ΔC3 | ΔC3 % | số phần / trần |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    L.append(table_line("Tất cả", full))
    for k, s in by_layer.items():
        if s["n"]:
            L.append(table_line(k, s))
    L.append(table_line("Độ nhạy R-052 (bỏ heavy và 7 case)", sens))
    L.append(f"\n- Case {nb} thua ở C1 hoặc C2: {', '.join(full['c12_losses']) or 'không có'}")
    L.append(f"- Case {nb} thắng ở C1 hoặc C2: {', '.join(full['c12_wins']) or 'không có'}")
    flip = (full["W"] > full["L"]) != (sens["W"] > sens["L"])
    L.append(f"- Kết luận có đảo chiều giữa bảng đầy đủ và bảng độ nhạy không: **{'có' if flip else 'không'}**")
    L.append("\n## 2. Theo mức nhiễu giao thông (theo instance, chỉ để đọc)\n")
    L.append(f"| Mức | W / L / T | Số phần {na} | Số phần {nb} | Δ % |")
    L.append("|---|---:|---:|---:|---:|")
    for sc in ("quiet", "light", "mid", "heavy"):
        v = by_scen.get(sc)
        if v:
            L.append(f"| {sc} | {v['W']} / {v['L']} / {v['T']} | {v['a']:.0f} | {v['b']:.0f} | {100 * (v['b'] - v['a']) / max(1, v['a']):+.2f}% |")
    L.append("\n## 3. Hợp lệ và thời gian\n")
    L.append(f"| | {na} | {nb} |")
    L.append("|---|---:|---:|")
    L.append(f"| Hợp lệ | {ta_['valid']}/{ta_['runs']} | {tb_['valid']}/{tb_['runs']} |")
    L.append(f"| Ngày lùi về greedy (`fallback_days`) | {ta_['fallback']} | {tb_['fallback']} |")
    L.append(f"| Ngày chạm chốt thời gian (`capped_days`) | {ta_['capped']} | {tb_['capped']} |")
    L.append(f"| Thời gian giải mỗi ngày / `daySeconds`: trung vị | {ta_['p50']:.1%} | {tb_['p50']:.1%} |")
    L.append(f"| … p95 | {ta_['p95']:.1%} | {tb_['p95']:.1%} |")
    L.append(f"| … lớn nhất | {ta_['max']:.1%} | {tb_['max']:.1%} |")
    L.append(f"| Chọn loại xe, lâu nhất (giây) | {ta_['sel_max']:.2f} | {tb_['sel_max']:.2f} |")
    L.append(f"| Số nhân CPU bận trung bình khi giải (thời gian CPU / thời gian thực) | {ta_['cores']:.2f} | {tb_['cores']:.2f} |")
    L.append(f"| Thời gian mỗi trận, trung bình (giây) | {ta_['wall_match']:.1f} | {tb_['wall_match']:.1f} |")
    L.append(f"| Tổng thời gian chạy (giờ, cộng mọi trận) | {ta_['wall_h']:.2f} | {tb_['wall_h']:.2f} |")
    L.append(f"| Kiểm số phần / đổ xăng / nhiên liệu với simulator | {'khớp' if ta_['checks'] else '**LỆCH**'} | {'khớp' if tb_['checks'] else '**LỆCH**'} |")
    L.append("\nThời gian chỉ dùng làm cổng khi đo trên laptop với `--jobs 1` (E023 mục 4).")
    if days:
        L.append("\n## 4. Hành vi (từ log chi tiết)\n")
        scen_list = [None, "quiet", "heavy"]
        hdr = ["Chỉ số"] + [f"{arm} ({sc or 'tất cả'})" for sc in scen_list for arm in (na, nb)]
        L.append("| " + " | ".join(hdr) + " |")
        L.append("|---" + "|---:" * (len(hdr) - 1) + "|")
        bh = {(arm, sc): behaviour(days, agents, arm, sc) for sc in scen_list for arm in (na, nb)}
        for metric in bh[(na, None)]:
            vals = []
            for sc in scen_list:
                for arm in (na, nb):
                    x = bh[(arm, sc)][metric]
                    vals.append(f"{x:.1%}" if ("share" in metric or "day on" in metric or "step 1" in metric
                                                or "missing" in metric or "congested" in metric) else
                                (f"{x:.0f}" if metric == "patrol_days" else f"{x:.2f}"))
            L.append(f"| {metric} | " + " | ".join(vals) + " |")
        L.append(f"\nLog chi tiết thiếu: {na} {miss_a}, {nb} {miss_b} lượt.")
    L.append("\n## 5. Case chênh lệch nhiều nhất (theo C3, cùng C1 và C2)\n")
    rows = sorted(full["rows"], key=lambda r: r["b_c3"] - r["a_c3"])
    L.append(f"| Case | Lớp | {na} C1/C2/C3 | {nb} C1/C2/C3 | Δ C3 |")
    L.append("|---|---|---|---|---:|")
    pick = rows if len(rows) <= 16 else rows[:8] + rows[-8:]
    for r in pick:
        L.append(f"| {r['case']} | {r['layer']} | {r['a_c1']:.1f}/{r['a_c2']:.1f}/{r['a_c3']:.1f} | "
                 f"{r['b_c1']:.1f}/{r['b_c2']:.1f}/{r['b_c3']:.1f} | {r['b_c3'] - r['a_c3']:+.1f} |")
    L.append("\n## 6. File\n")
    L.append("- `cases.csv`: một dòng mỗi case (đơn vị quyết định).")
    L.append("- `instances.csv`: một dòng mỗi instance (trung bình seed), kèm thời gian và đội hình xe.")
    L.append("- `days.csv`: một dòng mỗi (thuật toán, instance, seed, ngày): thời gian, loại, số phần, đường tắc, phương án được chọn.")
    L.append("- `agents.csv`: một dòng mỗi (thuật toán, instance, seed, ngày, xe): tuyến (dãy ô), số bước, nhiên liệu, đổ xăng, số phần.")
    (out / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:40]))
    print(f"\n[analyze] wrote {out}/REPORT.md, cases.csv, instances.csv, days.csv, agents.csv")
    return 0


def estimate(args) -> int:
    """Extrapolate the time of a full run from a smoke sample, using E019's per-instance time on the same batch
    (refs/e019_v3_seed0.json, khoa-gpu) as the weight of each instance."""
    ref = {r["instance"]: r for r in json.loads((HERE.parent / "refs" / "e019_v3_seed0.json").read_text())["records"]}
    total = sum(r["runtime_total"] for r in ref.values())
    print(f"E019 trên 400 instance (khoa-gpu, refs): tổng {total / 3600:.2f} giờ thời gian giải")
    for name, paths in (("A", args.a), ("B", args.b)):
        R, h = load_results(paths)
        if not R:
            continue
        w = e = 0.0
        for (inst, _s), r in R.items():
            key = inst if inst in ref else "CASE_" + inst.replace("__", "_")
            if key in ref:
                w += r.get("wall_seconds", r["runtime_total"])
                e += ref[key]["runtime_total"]
        if not e:
            continue
        ratio = w / e
        jobs = (h[0].get("host") or {}).get("jobs") or 1
        one_seed = total * ratio / 3600
        print(f"{name} `{h[0].get('label')}`: mẫu {len(R)} trận, {w:.0f} s (E019 cùng mẫu {e:.0f} s, tỉ lệ {ratio:.2f}); "
              f"ước tính 1 seed tuần tự ≈ {one_seed:.1f} giờ, 3 seed ≈ {3 * one_seed:.1f} giờ; "
              f"chia cho số trận song song (mẫu chạy với jobs={jobs})")
    return 0


def sweep(args) -> int:
    """E040: every setting in --b (comma list, first = base) from the result files in directory --a."""
    d = Path(args.a[0])
    labels = [x for x in args.b[0].split(",") if x]
    data = {}
    for lab in labels:
        files = sorted(d.glob(f"{lab}__s*.json"))
        if files:
            data[lab] = load_results([str(f) for f in files])[0]
    if not data or labels[0] not in data:
        print(f"[sweep] no result for the base {labels[0]} in {d}", file=sys.stderr)
        return 2
    base = labels[0]
    B = data[base]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    def per_map(R, seeds):
        m = defaultdict(list)
        for (inst, seed), r in R.items():
            if seed in seeds:
                m[inst].append(r)
        return {i: (all(r["valid"] for r in v), mean(r["distinct"] for r in v), mean(r["cumulative"] for r in v),
                    mean(r["servings"] for r in v), mean(r["servings"] / max(1, r["servings_bound"]) for r in v))
                for i, v in m.items()}

    def cmp(PA, PB):
        keys = sorted(set(PA) & set(PB))
        w = sum(PB[k][:4] > PA[k][:4] for k in keys)
        l = sum(PB[k][:4] < PA[k][:4] for k in keys)
        sa = sum(PA[k][3] for k in keys) or 1
        return {"n": len(keys), "W": w, "L": l, "T": len(keys) - w - l, "p": sign_p(w, l),
                "dC1": sum(PB[k][1] - PA[k][1] for k in keys), "dC2": sum(PB[k][2] - PA[k][2] for k in keys),
                "dC3": sum(PB[k][3] - PA[k][3] for k in keys),
                "pct": 100 * (sum(PB[k][3] for k in keys) - sa) / sa,
                "c12_loss": [k for k in keys if PB[k][1:3] < PA[k][1:3]]}

    def times(R, seeds):
        rs = [r for (i, s_), r in R.items() if s_ in seeds]
        used = [r["runtime_total"] / max(1e-9, r["days"] * (r["day_seconds_min"] or 1)) for r in rs]
        mx = [r.get("detail", {}).get("max_solve_frac", r["runtime_max_day"] / (r["day_seconds_min"] or 1)) for r in rs]
        cores = [r.get("detail", {}).get("cores_busy_mean") for r in rs if r.get("detail", {}).get("cores_busy_mean")]
        return {"mean": mean(used), "max": max(mx) if mx else float("nan"), "cores": mean(cores) if cores else float("nan"),
                "capped": sum(r.get("capped_days", 0) for r in rs), "fallback": sum(r.get("fallback_days", 0) for r in rs),
                "valid": sum(r["valid"] for r in rs), "runs": len(rs), "wall": sum(r.get("wall_seconds", 0) for r in rs)}

    L = [f"# E040: cpp_planner với nhiều thời gian tìm kiếm hơn ({d})\n",
         f"Mốc so sánh: `{base}`. W / L / T theo map (trung bình các seed chung), thứ tự (hợp lệ, C1, C2, C3).\n",
         "| Cấu hình | Seed | Hợp lệ | W / L / T so với mốc | p | ΔC1 | ΔC2 | ΔC3 | ΔC3 % | Số phần / trần | "
         "Thời gian dùng / `daySeconds` (TB / lớn nhất) | Ngày chạm chốt | Nhân CPU bận | Thời gian chạy (phút) |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|"]
    rows = []
    for lab in labels:
        if lab not in data:
            L.append(f"| `{lab}` | chưa chạy | | | | | | | | | | | | |")
            continue
        R = data[lab]
        seeds = sorted({k[1] for k in R} & {k[1] for k in B})
        PA, PB = per_map(B, seeds), per_map(R, seeds)
        c = cmp(PA, PB)
        t = times(R, seeds)
        ratio = mean(v[4] for v in PB.values())
        L.append(f"| `{lab}` | {','.join(map(str, seeds))} | {t['valid']}/{t['runs']} | "
                 f"{c['W']} / {c['L']} / {c['T']} | {fmt_p(c['p'])} | {c['dC1']:+.2f} | {c['dC2']:+.2f} | "
                 f"{c['dC3']:+.1f} | {c['pct']:+.2f}% | {ratio:.4f} | {t['mean']:.1%} / {t['max']:.1%} | "
                 f"{t['capped']} | {t['cores']:.2f} | {t['wall'] / 60:.1f} |")
        for inst in sorted(PB):
            rows.append({"config": lab, "instance": inst, "seeds": len(seeds), "valid": PB[inst][0],
                         "c1": PB[inst][1], "c2": PB[inst][2], "c3": PB[inst][3],
                         "base_c3": PA.get(inst, (None,) * 5)[3], "c12_loss_vs_base": inst in c["c12_loss"]})
        if c["c12_loss"] and lab != base:
            L.append(f"|  ↳ map giảm C1/C2 so với mốc: {', '.join(c['c12_loss'])} | | | | | | | | | | | | | |")
    # noise reference: base seed against base seed
    bseeds = sorted({k[1] for k in B})
    if len(bseeds) >= 2:
        s0, s1 = bseeds[0], bseeds[1]
        c = cmp(per_map(B, [s0]), per_map(B, [s1]))
        L.append(f"\n**Mức nhiễu tham chiếu:** chính `{base}` seed {s1} so với seed {s0}: {c['W']} / {c['L']} / {c['T']}, "
                 f"ΔC3 {c['pct']:+.2f}%. Chênh lệch của một cấu hình nhỏ hơn mức này thì chưa phân biệt được với đổi seed.")
    L.append("\nTiêu chí: xem `experiments/E040_cpp_time_sweep/PROTOCOL.md` mục 4.")
    (out / "SWEEP.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    write_csv(out / "sweep_maps.csv", rows)
    print("\n".join(L))
    print(f"\n[sweep] wrote {out / 'SWEEP.md'} and sweep_maps.csv")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="report", choices=["report", "estimate", "sweep"])
    ap.add_argument("--a", nargs="+", required=True, help="result JSONs of the base arm (one per seed)")
    ap.add_argument("--b", nargs="+", required=True, help="result JSONs of the candidate arm")
    ap.add_argument("--name-a", default="E033")
    ap.add_argument("--name-b", default="cpp_v45")
    ap.add_argument("--out", default="results/e033_cpp/analysis")
    ap.add_argument("--repo", default=str(HERE.parents[2]))
    ap.add_argument("--partial-ok", action="store_true")
    ap.add_argument("--no-detail", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "sweep":
        return sweep(a)
    return estimate(a) if a.mode == "estimate" else report(a)


if __name__ == "__main__":
    raise SystemExit(main())
