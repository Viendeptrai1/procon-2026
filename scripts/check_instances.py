#!/usr/bin/env python3
"""Check that a generated instance set looks like the official practice maps.

python scripts/check_instances.py --set dev --prefix DEV_O
python scripts/check_instances.py --set dev --prefix DEV_O --plot docs/evidence/<dir>   # also write figures

Re-run whenever new official maps arrive (e.g. a mock contest): if a row fails, recalibrate
src/lab/generator.py before trusting benchmark results on generated sets.
"""

from __future__ import annotations
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tabulate import tabulate

from src.lab.instances import load_set
from src.lab.realism import set_stats, compare_sets, official_maps

INK, INK2, SURFACE, GRID = "#0b0b0b", "#52514e", "#fcfcfb", "#e4e3df"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]          # practice, candidate, (third)
TERRAIN = {0: "#e8e4d4", 1: "#8f8c84", 2: "#b98c5e", 3: "#86b6ef"}


def _style(ax):
    ax.set_facecolor(SURFACE)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def draw_map(ax, board, team, title):
    from matplotlib.patches import RegularPolygon
    import matplotlib.pyplot as plt
    W, H = board.width, board.height
    r = 0.577
    brands = sorted({s.brand for s in board.spots})
    cmap = plt.get_cmap("tab20", max(len(brands), 1))
    spot_brand = {s.pos: s.brand for s in board.spots}
    for row in range(H):
        for col in range(W):
            x = col + (0.5 if row % 2 == 0 else 0.0)
            y = -row * 0.866
            p = row * W + col
            ax.add_patch(RegularPolygon((x, y), 6, radius=r, orientation=0, linewidth=0,
                                        facecolor=TERRAIN[board.cells[row][col]]))
            if p in spot_brand:
                ax.add_patch(RegularPolygon((x, y), 6, radius=r * 0.75, linewidth=0.6, edgecolor=INK,
                                            facecolor=cmap(brands.index(spot_brand[p]))))
            if p in team.agents:
                ax.plot(x, y, marker="o", markersize=5.5, color=INK, markeredgecolor=SURFACE, markeredgewidth=1.2)
    ax.set_xlim(-1, W + 0.5)
    ax.set_ylim(-H * 0.866, 1)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=9, color=INK, loc="left")


def plot(ref_inst, cand_inst, ref, cand, out: Path, cand_label: str, extra=None, extra_label=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out.mkdir(parents=True, exist_ok=True)

    # 1. map gallery: 4 practice vs 4 generated
    fig, axes = plt.subplots(2, 4, figsize=(16, 8.4), facecolor=SURFACE)
    for ax, (name, b, t) in zip(axes[0], ref_inst[:4]):
        draw_map(ax, b, t, f"Đề thật {name}  {b.width}×{b.height}, {len({s.brand for s in b.spots})} chuỗi, {len(t.agents)} xe")
    for ax, (name, b, t) in zip(axes[1], cand_inst[:4]):
        draw_map(ax, b, t, f"Đề sinh {name}  {b.width}×{b.height}, {len({s.brand for s in b.spots})} chuỗi, {len(t.agents)} xe")
    for row, items in ((axes[0], ref_inst), (axes[1], cand_inst)):
        for ax in row[len(items):]:
            ax.axis("off")
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    handles = [Patch(facecolor=TERRAIN[k], label=v) for k, v in [(0, "Đồng bằng"), (1, "Đường"), (2, "Núi"), (3, "Ao")]]
    handles += [Patch(facecolor="#ffffff", edgecolor=INK, label="Spot (màu = chuỗi)"),
                Line2D([], [], marker="o", color=INK, linestyle="", markersize=6, label="Vị trí xuất phát của xe")]
    fig.legend(handles=handles, loc="upper left", ncol=6, frameon=False, fontsize=9, bbox_to_anchor=(0.01, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(out / "maps_real_vs_generated.png", dpi=110, facecolor=SURFACE)
    plt.close(fig)

    # 2. z-score strip plot per statistic
    keys = [k for k in ref[0] if k.startswith("z_")]
    labels = {"z_terrain_clustering": "Địa hình kết cụm", "z_spot_road_nb": "Spot: số ô đường kề",
              "z_spot_spacing": "Spot: khoảng cách tới spot gần nhất", "z_spot_edge": "Spot: khoảng cách tới mép",
              "z_agent_spacing": "Xe: khoảng cách tới xe gần nhất", "z_agent_edge": "Xe: khoảng cách tới mép",
              "z_agent_road_nb": "Xe: số ô đường kề", "z_same_brand_distance": "Spot cùng chuỗi: khoảng cách"}
    fig, ax = plt.subplots(figsize=(10, 5.2), facecolor=SURFACE)
    _style(ax)
    for i, k in enumerate(keys):
        for j, (data, lab) in enumerate([(ref, f"Đề thật ({len(ref)})"), (cand, cand_label)]):
            ys = [m[k] for m in data]
            xs = [i + (j - 0.5) * 0.3] * len(ys)
            ax.scatter(xs, ys, s=22, color=SERIES[j], alpha=0.75, edgecolor=SURFACE, linewidth=0.8,
                       label=lab if i == 0 else None, zorder=3)
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.axhspan(-2, 2, color=GRID, alpha=0.5, zorder=0)
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([labels.get(k, k) for k in keys], rotation=22, ha="right", fontsize=8, color=INK2)
    ax.set_ylabel("z so với đặt ngẫu nhiên trên cùng bản đồ", fontsize=9, color=INK2)
    ax.set_title("Mỗi chấm là một bản đồ. Dải xám = |z| < 2 (không khác ngẫu nhiên)", fontsize=10, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    fig.tight_layout()
    fig.savefig(out / "realism_zscores.png", dpi=120, facecolor=SURFACE)
    plt.close(fig)

    # 3. agent min pair distance histogram
    fig, ax = plt.subplots(figsize=(7, 3.6), facecolor=SURFACE)
    _style(ax)
    groups = [(ref, f"Đề thật ({len(ref)})"), (cand, cand_label)] + ([(extra, extra_label)] if extra else [])
    lo = min(m["agent_min_pair_hex"] for d, _ in groups for m in d)
    hi = max(m["agent_min_pair_hex"] for d, _ in groups for m in d)
    xs = list(range(lo, hi + 1))
    width = 0.8 / len(groups)
    for j, (data, lab) in enumerate(groups):
        vals = [m["agent_min_pair_hex"] for m in data]
        ax.bar([x + (j - (len(groups) - 1) / 2) * width for x in xs], [vals.count(x) / len(vals) for x in xs],
               width=width - 0.04, color=SERIES[j], label=lab, zorder=3)
    ax.axvline(8.5, color=INK2, linestyle="--", linewidth=1)
    ax.text(8.6, ax.get_ylim()[1] * 0.92, "ngưỡng 9", fontsize=8, color=INK2)
    ax.set_xlabel("Khoảng cách hex giữa hai xe gần nhau nhất lúc xuất phát", fontsize=9, color=INK2)
    ax.set_ylabel("Tỉ lệ bản đồ", fontsize=9, color=INK2)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "agent_spacing.png", dpi=120, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--prefix", default="", help="only instances whose name starts with this")
    ap.add_argument("--tier", default="A", choices=["A", "B"], help="official tier used as reference (default A)")
    ap.add_argument("--plot", help="directory for figures")
    ap.add_argument("--null", type=int, default=200, help="null-model samples per map")
    a = ap.parse_args()
    ref_inst = official_maps(a.tier)
    cand_inst = [x for x in load_set(a.set)[0] if x[0].startswith(a.prefix)]
    ref, cand = set_stats(ref_inst, a.null), set_stats(cand_inst, a.null)
    rows = compare_sets(ref, cand)
    tested = sum(r["p"] is not None for r in rows)
    if tested:
        print(f"Verdict: MISMATCH below the Bonferroni threshold p < {0.05 / tested:.4f} ({tested} tests); WATCH if p < 0.05.")
    else:
        print("Too few official maps of this tier for statistical tests: only hard constraints are judged.")
    print(f"official tier {a.tier} ({len(ref)} maps: {', '.join(n for n, _, _ in ref_inst)}) vs {a.set}{'/' + a.prefix if a.prefix else ''} ({len(cand)} maps)\n")
    print(tabulate([[r["stat"], r["kind"], f"{r['ref']:.2f}", f"{r['cand']:.2f}",
                     "-" if r["p"] is None else f"{r['p']:.3f}", r["verdict"]] for r in rows],
                   headers=["Statistic", "Kind", "Official", "Candidate", "p", "Verdict"], tablefmt="github"))
    if a.plot:
        plot(ref_inst, cand_inst, ref, cand, Path(a.plot), f"{a.set}/{a.prefix or 'all'} ({len(cand)})")
        print(f"\nFigures written to {a.plot}")
    sys.exit(0 if all(r["ok"] for r in rows) else 1)


if __name__ == "__main__":
    main()
