#!/usr/bin/env python3
"""Single-page viewer of a draft batch (maps, outside road load per day), in the style of the dev_tr viewer.

    python experiments/E022_cases/build_viewer.py [--batch-id draft1_seed0]

Reads the batch manifest and the instance files it lists (hash-checked through src.lab.instances), writes
results/batch_<id>_viewer.html (self-contained, one case per map, up to four traffic levels each). Display only:
no solver, no server, no holdout / lowho / final.
"""
from __future__ import annotations
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from src.lab.instances import BATCHES, _batch_rows   # noqa: E402  (verified rows: success, bytes match the manifest)

ORDER = ["quiet", "light", "mid", "heavy"]


def build_maps(batch: str) -> list[dict]:
    rows = _batch_rows(batch)
    by_case = defaultdict(list)
    for r in rows:
        by_case[r["case_id"]].append(r)
    cases = {c["id"]: c for c in json.loads((ROOT / json.loads(BATCHES[batch].read_text(encoding="utf-8"))["batch"]["cases_file"]).read_text(encoding="utf-8"))["cases"]}
    maps = []
    for cid in sorted(by_case):
        sc, base = {}, None
        for r in sorted(by_case[cid], key=lambda r: ORDER.index(r["scenario"])):
            p = json.loads((ROOT / r["file"]).read_text(encoding="utf-8"))
            base = base or p
            t, md = p["data"]["traffic"], p["metadata"]
            sc[r["scenario"]] = {"cells": t["cells"], "ext": [[round(v, 2) for v in row] for row in t["ext"]],
                                 "busyUp": md.get("busy_rate_upper"), "jamUp": md.get("jam_rate_upper"),
                                 "busyAll": md.get("busy_rate_all"), "jamAll": md.get("jam_rate_all")}
        d, md, c = base["data"], base["metadata"], cases[cid]
        flat = [x for row in d["map"]["cells"] for x in row]
        rz = md["realized"]
        desc = {"real": "Map thật " + c["note"].replace("real questions:", ""),
                "ofat": "OFAT: đổi trục «" + str(c["target_axis"]) + "», các trục khác giữ ở mức nền",
                "space-filling": "Case rút ngẫu nhiên hợp lệ (phủ không gian)",
                "corner": "Góc miền: " + c["note"].replace("corner ", "")}[c["kind"]]
        desc += f" · s {rz['s']:.2f} · φ {rz['phi']:.2f} · ρ {rz['rho']:.2f} · σ {rz['sigma']:.2f}"
        maps.append({"name": cid, "layer": c["layer"], "desc": desc, "w": d["map"]["width"], "h": d["map"]["height"],
                     "cells": "".join(str(x) for x in flat), "roads": [i for i, x in enumerate(flat) if x == 1],
                     "spots": [[s["pos"], s["brand"], s["stocks"]] for s in d["spots"]], "starts": d["teams"][0]["agents"],
                     "steps": d["daySteps"], "secs": d["daySeconds"], "busy": d["busyThreshold"], "jam": d["jammedThreshold"],
                     "fuel": d["fuelLimits"], "sc": sc})
    return maps


def task3_panel(batch: str) -> str:
    """Panel for task 3 (E023): protocol summary and the pipeline check with the two light solvers, from the saved result files."""
    res_dir = ROOT / "experiments" / "E023_solver_protocol" / "results"
    files = {s: res_dir / f"{batch}__{s}.json" for s in ("wait", "greedy")}
    if not all(p.exists() for p in files.values()):
        return ""
    meta = {r["case_id"]: r["layer"] for r in _batch_rows(batch)}
    by_name = {r["_payload"]["name"]: (r["case_id"], r["layer"]) for r in _batch_rows(batch)}
    R = {s: json.loads(p.read_text(encoding="utf-8")) for s, p in files.items()}
    rows = []
    for layer in ("L1", "L2", "L3", "L4"):
        out = {}
        for s, r in R.items():
            rs = [x for x in r["records"] if by_name[x["instance"]][1] == layer]
            out[s] = rs
        g = out["greedy"]
        cases = {by_name[x["instance"]][0] for x in g}
        rows.append((layer, len(cases), len(g), sum(1 for x in g if x["valid"]),
                     sum(x["distinct"] for x in g) / len(g), sum(x["servings"] for x in g) / len(g),
                     max(x["runtime_max_day"] for x in g)))
    tr = "".join(f"<tr><td>{l}</td><td>{c}</td><td>{i}</td><td>{v}/{i}</td><td>{d:.1f}</td><td>{s:.0f}</td><td>{t:.3f}</td></tr>" for l, c, i, v, d, s, t in rows)
    return f"""<details class="t3" open>
<summary>Bước 3 · chống overfit (E023) <span class="tag">protocol đã đặt trước, mới chạy 2 solver nhẹ</span></summary>
<h3>Cách đo</h3>
<ul>
<li>Lô đóng băng, fingerprint <code>d36d904f404db87c</code>. <b>Đơn vị so sánh là case (148)</b>, không phải đề (400): 4 mức giao thông của một map dùng chung hình học nên không độc lập.</li>
<li>Thứ tự xếp hạng: hợp lệ → số loại udon → loại theo ngày → số phần. Sign test p ≤ 0,05 trên 148 case, không thua đa số ở lớp nào (L1–L4).</li>
<li>Thời gian: ngày chậm nhất ≤ 30% <code>daySeconds</code>, đo trên laptop, một tiến trình. Solver có seed: 0, 1, 2.</li>
<li>Holdout hình học <code>v3_holdout_seed1</code> (map seed 1, L2–L4): <b>chưa sinh</b>, chỉ mở một lần mỗi lần thăng hạng. Tập <code>fresh</code> (48 case tham số mới) cũng chưa sinh.</li>
<li>Giao thông nặng là nhiễu tổng hợp để stress (R-052), không phải tải đối thủ thật; báo thêm bảng bỏ 7 case nặng vượt cận.</li>
</ul>
<h3>Kiểm tra đường ống: greedy trên cả 400 đề</h3>
<div class="scroll"><table><thead><tr><th>Lớp</th><th>Case</th><th>Đề</th><th>Hợp lệ</th><th>Loại udon TB</th><th>Phần TB</th><th>Ngày chậm nhất (s)</th></tr></thead><tbody>{tr}</tbody></table></div>
<p class="note"><b>greedy so với wait: 148 thắng / 0 thua / 0 hòa</b> theo case (L1 12, L2 72, L3 48, L4 16), quyết định ở số loại udon. Số đo chạy trên cloud, git chưa commit: chỉ để kiểm tra đường ống, chưa phải so sánh champion với ứng viên. Chưa chạy: <code>planner</code>, đo thời gian trên laptop, holdout.</p>
</details>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-id", default="draft1_seed0")
    a = ap.parse_args()
    from src.lab.holdout import is_protected_batch
    if is_protected_batch("case_batch_" + a.batch_id):
        sys.exit("a protected holdout batch is never rendered (src/lab/holdout.py)")
    maps = build_maps("case_batch_" + a.batch_id)
    n_inst = sum(len(m["sc"]) for m in maps)
    head = (HERE / "viewer_head.html").read_text(encoding="utf-8").replace("__TASK3__", task3_panel("case_batch_" + a.batch_id)).replace(
        "__SUB__", f"{len(maps)} bản đồ của lô <code>case_batch/{a.batch_id}</code> (1 map seed). Mỗi bản đồ có 1 đến 4 mức giao thông, tổng {n_inst} đề.")
    html = head + "\n<script>\nconst MAPS = " + json.dumps(maps, separators=(",", ":"), ensure_ascii=False) + ";\n" + \
        (HERE / "viewer_script.js").read_text(encoding="utf-8") + "\n</script>\n"
    out = HERE / "results" / f"batch_{a.batch_id}_viewer.html"
    out.write_text(html, encoding="utf-8", newline="\n")
    print(out, len(html), "bytes;", len(maps), "maps;", n_inst, "instances")


if __name__ == "__main__":
    main()
