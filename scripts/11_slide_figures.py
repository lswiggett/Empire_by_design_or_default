"""
11_slide_figures.py  -  figures for the presentation slides.

In plain language
-----------------
The notebook's figures have several panels and small type, which is fine on screen but
unreadable on a projector. This script redraws five of them for slides: one message per
chart, large type, the deck's colours. It reads ONLY saved results (no new numbers):
  slide_share.png      fig1_empire_share.png (core empire share, exports and imports)
  slide_food.png       fig6_food.png, middle panel (Taiwan rice and sugar to Japan, thousand metric tons)
  slide_depression.png Figures 2-3 (US vs. core vs. wide share of Japan's exports)
  slide_network.png    fig4_networks.png, 1913 and 1933 only (best of 100 Louvain runs)
  slide_blocs.png      fig8_categories.png as four bars (1929 and 1937, exports and imports)
Images are sized for a 1920x1080 slide: width in inches x 100 = pixels on the slide,
saved at 2x for sharpness.

Output: outputs/figures/slides/*.png
"""
from pathlib import Path
import importlib.util
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT = ROOT / "data/processed", ROOT / "outputs"
FIG = OUT / "figures/slides"
sys.dont_write_bytecode = True

PAPER, INK, MUTED, GRID = "#F5F1E8", "#1C2430", "#5A5F66", "#DDD6C8"
RED, PINK, BLUE, GREEN = "#B8382B", "#E3A08F", "#2F5D8A", "#5B8C5A"
plt.rcParams.update({"font.family": "Helvetica Neue", "font.size": 19, "axes.edgecolor": MUTED, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.facecolor": PAPER, "figure.facecolor": PAPER,
                     "savefig.facecolor": PAPER, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 1})


def save(fig, name):
    fig.savefig(FIG / name, dpi=200, bbox_inches="tight", pad_inches=.15)
    plt.close(fig)


def end_label(ax, x, y, text, color, dy=0):
    ax.annotate(text, (x, y), xytext=(10, dy), textcoords="offset points", color=color, fontsize=19, fontweight="bold", va="center")


def share():
    d = pd.read_csv(PROC / "empire_share.csv")
    fig, ax = plt.subplots(figsize=(10.6, 6.2))
    ax.axvspan(1929.5, 1937.5, color="#EAE3D4", lw=0, zorder=0)
    ax.text(1933.5, 1, "Depression\nand after", ha="center", va="bottom", color=MUTED, fontsize=17)
    for x, c, lab in (("Exp", RED, "Exports"), ("Imp", BLUE, "Imports")):
        s = d[d.direction == x].set_index("year").core_pct
        ax.plot(s.index, s, color=c, lw=3.5)
        end_label(ax, 1937, s[1937], f"{lab} {s[1937]:.0f}%", c, dy=8 if x == "Exp" else -8)
        for y in (1900, 1928):
            ax.plot(y, s[y], "o", color=c, ms=8)
            ax.annotate(f"{s[y]:.0f}%", (y, s[y]), xytext=(0, 16 if (x == "Exp") == (y == 1900) else -26), textcoords="offset points",
                        ha="center", color=c, fontsize=18)
    ax.set_xlim(1899, 1937.5); ax.set_ylim(0, 30)
    ax.set_ylabel("Taiwan + Korea, % of Japan's trade")
    save(fig, "slide_share.png")


def food():
    q = pd.read_csv(OUT / "food_taiwan_quantity.csv").set_index("year")
    fig, ax = plt.subplots(figsize=(10.6, 6.2))
    ax.plot(q.index, q.sugar_thousand_t, color=RED, lw=3.5)
    ax.plot(q.index, q.rice_thousand_t, color=BLUE, lw=3.5)
    end_label(ax, 1937, q.sugar_thousand_t[1937], "Sugar", RED)
    end_label(ax, 1935, q.rice_thousand_t[1935], "Rice", BLUE)
    ax.axvline(1918, color=INK, ls="--", lw=1.4)
    ax.text(1918.4, 890, "1918\nRice Riots", color=INK, fontsize=17, va="top")
    ax.set_xlim(1900, 1937.5); ax.set_ylim(0, 930)
    ax.set_ylabel("Taiwan to Japan, thousand metric tons")
    save(fig, "slide_food.png")


def depression():
    d = pd.read_csv(PROC / "empire_share.csv")
    s = d[(d.direction == "Exp") & d.year.between(1920, 1937)].set_index("year")
    fig, ax = plt.subplots(figsize=(10.6, 6.2))
    ax.axvline(1931.9, color=MUTED, ls=":", lw=1.3)
    ax.text(1931.7, 44, "Manchuria\n1931–32", ha="right", va="top", color=MUTED, fontsize=16)
    ax.plot(s.index, s.us_pct, color=GREEN, lw=3.5)
    ax.plot(s.index, s.wide_pct, color=PINK, lw=3.5)
    ax.plot(s.index, s.core_pct, color=RED, lw=3.5)
    end_label(ax, 1937, s.us_pct[1937], "United States", GREEN)
    end_label(ax, 1937, s.wide_pct[1937], "Wide empire", "#C46F5E")
    end_label(ax, 1937, s.core_pct[1937], "Core empire", RED)
    ax.set_xlim(1920, 1937.5); ax.set_ylim(0, 45)
    ax.set_ylabel("% of Japan's exports")
    save(fig, "slide_depression.png")


def network():
    spec = importlib.util.spec_from_file_location("net", ROOT / "scripts/04_network.py")
    net = importlib.util.module_from_spec(spec); spec.loader.exec_module(net)
    edges = pd.read_csv(PROC / "network_edges.csv")
    col = {"Japan": RED, "United Kingdom": BLUE, "United States": GREEN, "Germany": "#8C7FB0", "France": "#C9A43B"}
    short = {"United Kingdom": "UK", "United States": "US", "Dutch East Indies": "Dutch E. Indies", "British Malaya": "Malaya"}
    fig, axs = plt.subplots(1, 2, figsize=(16.6, 7.4))
    for ax, y in zip(axs, (1913, 1933)):
        G = net.build_graph(edges, y)
        best = net.communities(G)[2]
        of = {n: i for i, c in enumerate(best) for n in c}
        def color(n):
            a = [k for k in col if k in of and of[k] == of[n]]
            return "#7A4E3A" if {"Japan", "United States"} <= set(a) else col[a[0]] if a else "#BDB6A8"
        show = sorted(G, key=lambda n: -G.degree(n, weight="weight"))[:16]
        show += [n for n in ("Japan", "Korea", "Taiwan", "Kwantung", "Manchukuo", "China") if n in G and n not in show]
        H = G.subgraph(show)
        order = sorted(show, key=lambda n: (of[n] != of["Japan"], of[n], -G.degree(n, weight="weight")))
        pos = nx.circular_layout(order)
        nx.draw_networkx_edges(H, pos, ax=ax, alpha=.22, edge_color=INK,
                               width=[.025 * w["weight"] ** .8 for *_, w in H.edges(data=True)])
        nx.draw_networkx_nodes(H, pos, ax=ax, node_size=[14 * G.degree(n, weight="weight") ** .5 + 60 for n in H],
                               node_color=[color(n) for n in H], edgecolors=PAPER, linewidths=1.5)
        for n in H:
            (px, py) = pos[n]
            name = short.get(n, "Manchuria" if n == "Manchukuo" and y < 1932 else n)
            ax.text(1.14 * px, 1.14 * py, name, fontsize=17, color=INK,
                    ha="left" if px > .1 else "right" if px < -.1 else "center", va="center",
                    fontweight="bold" if of[n] == of["Japan"] else "normal")
        ax.set_title(str(y), fontsize=26, color=INK, fontweight="bold")
        ax.axis("off"); ax.set_xlim(-1.75, 1.75); ax.set_ylim(-1.3, 1.3)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=c, label=f"{k}’s community") for k, c in col.items()]
               + [Patch(color="#7A4E3A", label="Japan + US together")],
               loc="lower center", ncol=6, frameon=False, fontsize=16, bbox_to_anchor=(.5, -.04))
    save(fig, "slide_network.png")


def blocs():
    p = pd.read_csv(OUT / "japan_by_category.csv").set_index(["year", "direction"])
    groups = [("Yen bloc", ["Core empire", "Kwantung & Manchuria"], RED), ("China", ["China"], "#8A6E55"),
              ("Other Asia", ["Other Asia"], "#C9B458"), ("British Empire", ["British Empire"], "#7FA3C6"),
              ("United States", ["US & possessions"], BLUE), ("Europe & Russia", ["Continental Europe & Russia"], "#9A8FB5"),
              ("Rest", ["Rest of world", "Unallocated"], "#CFC8BA")]
    rows = [("Exports 1929", 1929, "Exp"), ("Exports 1937", 1937, "Exp"), ("Imports 1929", 1929, "Imp"), ("Imports 1937", 1937, "Imp")]
    fig, ax = plt.subplots(figsize=(16.6, 5.6))
    ax.grid(False)
    for i, (lab, y, d) in enumerate(rows):
        r = p.loc[(y, d)]
        tot = sum(r[c] for _, cs, _ in groups for c in cs if pd.notna(r[c]))
        left = 0
        for name, cs, c in groups:
            v = 100 * sum(r[x] for x in cs if pd.notna(r[x])) / tot   # share of listed partners (~99%)
            ax.barh(len(rows) - 1 - i - (.25 if i >= 2 else 0), v, left=left, color=c, height=.62, edgecolor=PAPER, lw=2)
            if v >= 5:
                ax.text(left + v / 2, len(rows) - 1 - i - (.25 if i >= 2 else 0), f"{v:.0f}%", ha="center", va="center",
                        fontsize=19, color=PAPER if c in (RED, BLUE, "#8A6E55") else INK, fontweight="bold")
            left += v
    ax.set_yticks([3, 2, .75, -.25]); ax.set_yticklabels([r[0] for r in rows], fontsize=20, color=INK)
    ax.set_xlim(0, 100); ax.set_xticks([]); ax.spines[["left", "bottom"]].set_visible(False); ax.tick_params(length=0)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=c, label=n) for n, _, c in groups], loc="upper center", bbox_to_anchor=(.5, -.04),
              ncol=7, frameon=False, fontsize=17)
    save(fig, "slide_blocs.png")


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    share(); food(); depression(); network(); blocs()
    print(sorted(p.name for p in FIG.glob("*.png")))


if __name__ == "__main__":
    main()
