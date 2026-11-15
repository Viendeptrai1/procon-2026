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
    cases = {c["id"]: c for c in json.loads((HERE / "results" / "cases_draft.json").read_text(encoding="utf-8"))["cases"]}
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-id", default="draft1_seed0")
    a = ap.parse_args()
    maps = build_maps("case_batch_" + a.batch_id)
    n_inst = sum(len(m["sc"]) for m in maps)
    head = (HERE / "viewer_head.html").read_text(encoding="utf-8").replace(
        "__SUB__", f"{len(maps)} bản đồ của lô <code>case_batch/{a.batch_id}</code> (1 map seed). Mỗi bản đồ có 1 đến 4 mức giao thông, tổng {n_inst} đề.")
    html = head + "\n<script>\nconst MAPS = " + json.dumps(maps, separators=(",", ":"), ensure_ascii=False) + ";\n" + \
        (HERE / "viewer_script.js").read_text(encoding="utf-8") + "\n</script>\n"
    out = HERE / "results" / f"batch_{a.batch_id}_viewer.html"
    out.write_text(html, encoding="utf-8", newline="\n")
    print(out, len(html), "bytes;", len(maps), "maps;", n_inst, "instances")


if __name__ == "__main__":
    main()
