"""
06_manchukuo_check.py  -  is the 1931-33 jump in the wide empire share just relabelling?

In plain language
-----------------
Until 1931 Japan's "China" row includes Manchuria; from 1932 Manchukuo/Manchuria is its own
row. Kwantung has its own row throughout (exports) but the source files some as "Dalian".
1. Label test. The League of Nations (also in RICardo) keeps one label, "chine (+mandchourie,
   mongolie)", from 1929 to 1937. If its figure = our China + Manchuria rows, then the new
   row was split out of China. This compares them, within the League's rounding.
2. Combined share. China + Manchuria + Kwantung as % of Japan's total trade (same total as
   script 03). A change of label WITHIN that group cannot move it.
3. Where the 1931-33 change in the wide share came from, piece by piece, plus a lower
   bound that leaves the Manchuria row out (as if ALL of it had been in China before).
   1931 is a depressed starting year, so 1926-29 averages are shown too.
No pre-1932 Manchuria figure is estimated. Missing years stay missing.

What this cannot show: whether trade really moved from other ports to Dairen (Kwantung), or
from China proper to Manchuria. The combined share hides both.

Outputs: outputs/manchukuo_label_check.csv, manchukuo_combined_share.csv,
manchukuo_decomposition.csv, figures/fig5_manchukuo_check.png
"""
from pathlib import Path
import importlib.util
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT = ROOT / "data/processed", ROOT / "outputs"
sys.dont_write_bytecode = True
LABEL = "chine (+mandchourie, mongolie)"
PARTS = ["china", "manchuria", "kwantung"]


def league_rows():
    spec = importlib.util.spec_from_file_location("s02", ROOT / "scripts/02_clean_ricardo.py")
    s02 = importlib.util.module_from_spec(spec); spec.loader.exec_module(s02)
    f, _ = s02.read_all()
    f["year"] = pd.to_numeric(f.year, errors="coerce")
    f = f[(f.reporting == "japon") & f.source.str.startswith("StatistiquesDuCommerceExt")
          & f.partner.eq(LABEL) & f.year.between(1929, 1937)].copy()
    f["unit"] = f.unit.astype(float)
    f["league_yen"] = f.flow.astype(float) * f.unit
    f["direction"] = f.export_import.str.strip().str.lower().map({"exp": "Exp", "imp": "Imp"})
    return f[["year", "direction", "league_yen", "unit", "source"]]


def main():
    d = pd.read_csv(PROC / "empire_share.csv")
    d = d[d.direction.isin(["Exp", "Imp"]) & d.year.between(1907, 1937)].copy()
    # before 1932 the Manchuria row does not exist (it is inside China): nothing to add.
    # From 1932 it must exist, otherwise the combined figure is missing.
    man = d.manchuria.where(d.year >= 1932, 0)
    d["region"] = d.china + man + d.kwantung
    d["region_pct"] = 100 * d.region / d.total

    lg = league_rows()
    assert not lg.duplicated(["year", "direction"]).any()
    c = lg.merge(d[["year", "direction", "china", "manchuria"]], on=["year", "direction"], how="left")
    c["our_china_plus_manchuria"] = c.china + c.manchuria.where(c.year >= 1932, 0)
    c["diff_yen"] = c.our_china_plus_manchuria - c.league_yen
    c["within_rounding"] = c.diff_yen.abs() <= c.unit / 2 + 1
    c["diff_without_manchuria"] = c.china - c.league_yen
    c.sort_values(["direction", "year"]).to_csv(OUT / "manchukuo_label_check.csv", index=False)
    print(c.sort_values(["direction", "year"])[["year", "direction", "league_yen", "our_china_plus_manchuria", "diff_yen", "within_rounding"]].to_string(index=False))

    keep = ["direction", "year", "china_pct", "manchuria_pct", "kwantung_pct", "region_pct", "core_pct", "wide_pct"]
    d[keep].round(2).to_csv(OUT / "manchukuo_combined_share.csv", index=False)

    rows = []
    for x in ("Exp", "Imp"):
        s = d[d.direction == x].set_index("year")
        base = {"1926-29 mean": s.loc[1926:1929].mean(numeric_only=True), "1930": s.loc[1930], "1931": s.loc[1931]}
        for b, v in base.items():
            for y in (1932, 1933, 1935):
                e = s.loc[y]
                rows.append({"direction": x, "from": b, "to": y,
                             "wide": e.wide_pct - v.wide_pct, "core": e.core_pct - v.core_pct,
                             "kwantung": e.kwantung_pct - v.kwantung_pct, "manchuria_row": e.manchuria_pct,
                             "wide_without_manchuria": e.wide_pct - v.wide_pct - e.manchuria_pct,
                             "china": e.china_pct - v.china_pct, "region": e.region_pct - v.region_pct})
    r = pd.DataFrame(rows).round(1)  # percentage points
    r.to_csv(OUT / "manchukuo_decomposition.csv", index=False)
    print(r.to_string(index=False))

    col = {"china": "#2a78d6", "manchuria": "#eb6834", "kwantung": "#1baf7a"}
    name = {"china": "China (incl. Manchuria to 1931)", "manchuria": "Manchuria/Manchukuo (own row from 1932)", "kwantung": "Kwantung"}
    f, axs = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    for ax, x, t in zip(axs, ("Exp", "Imp"), ("Exports", "Imports")):
        s = d[(d.direction == x) & d.year.between(1924, 1937)].set_index("year")
        bottom = 0
        for k in PARTS:
            h = s[f"{k}_pct"].where(s.index >= 1932, 0) if k == "manchuria" else s[f"{k}_pct"]
            ax.bar(s.index, h, bottom=bottom, color=col[k], label=name[k], width=.8, edgecolor="white", linewidth=1)
            bottom = bottom + h
        for y in (1928, 1931, 1933, 1937):
            ax.text(y, bottom[y] + .3, f"{bottom[y]:.1f}", ha="center", fontsize=9, color="#333333")
        ax.axvline(1931.5, color="grey", ls="--", lw=.8)
        ax.set_title(t, loc="left", fontsize=11)
        ax.grid(axis="y", alpha=.3); ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axs[0].set_ylabel("% of Japan's exports or imports (incl. colonies)")
    h, l = axs[0].get_legend_handles_labels()
    f.legend(h, l, loc="lower center", ncol=3, frameon=False)
    f.suptitle("China, Manchuria and Kwantung combined (dashed line: Manchuria gets its own row)", x=.01, ha="left", fontsize=12)
    f.tight_layout(rect=(0, .07, 1, 1))
    f.savefig(OUT / "figures/fig5_manchukuo_check.png", dpi=180)


if __name__ == "__main__":
    main()
