"""
08_partners_devaluation.py  -  Japan's partners by bloc, partner concentration (4D), and the
yen-devaluation test.

In plain language
-----------------
1. by_category  Japan's trade by partner category (data/entered/japan_partner_categories.csv,
                decision 35), as % of the same total trade as script 03. Taiwan and Korea
                come from the colonial files; the Korea row in Japan's own return (to 1910)
                is left out, as in decision 23. Kwantung rows filed as "Dalian" count as
                Kwantung (decision 24).
2. concentration Herfindahl index (sum of squared partner shares; 1 = one partner only) of
                Japan's trade, (a) with Taiwan and Korea as partners and (b) foreign trade
                only. If the empire made Japan MORE dependent on few partners, (a) rises.
                Shares are of the sum of listed partners, so the index sums to 1.
3. devaluation  The yen left gold in December 1931. Prediction: exports rise after 1932 in
                all markets, not only the empire. We have NO Japanese export price or volume
                index, so this uses VALUES: in yen, and in pounds at RICardo's own yen/pound
                rate (median of value / pounds over Japan's rows each year). A rise in yen
                to foreign markets partly reflects the cheaper yen itself, so the yen series
                overstates volume and the pound series understates it. Index 1931 = 100.

Outputs: outputs/japan_by_category.csv, concentration_hhi.csv, devaluation_exports.csv,
yen_per_pound.csv; figures fig8_categories.png, fig9_devaluation.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT, ENT = ROOT / "data/processed", ROOT / "outputs", ROOT / "data/entered"
FIG = OUT / "figures"
ORDER = ["Core empire", "Kwantung & Manchuria", "China", "Other Asia", "British Empire",
         "US & possessions", "Continental Europe & Russia", "Rest of world", "Unallocated"]
COLORS = ["#d62728", "#ff9896", "#8c564b", "#bcbd22", "#4c8bf5", "#2ca02c", "#9467bd", "#bbbbbb", "#eeeeee"]


def partner_flows():
    """year, direction (Japan's), partner, category, yen: Japan's return + colonial files."""
    cat = pd.read_csv(ENT / "japan_partner_categories.csv", keep_default_na=False).set_index("partner_std").category
    g = pd.read_csv(PROC / "ricardo_flows_1900_1938_large.csv", low_memory=False,
                    usecols=["year", "reporter", "direction", "partner_std", "value", "gbp"])
    j = g[(g.reporter == "Japan") & g.year.between(1900, 1937) & (g.partner_std != "Korea (Chosen)")]
    rate = (j.value / j.gbp)[j.gbp > 0].groupby(j.year).median().rename("yen_per_pound")
    j = j.groupby(["year", "direction", "partner_std"]).value.sum().reset_index()
    j["category"] = j.partner_std.map(cat)
    assert j.category.notna().all(), j[j.category.isna()].partner_std.unique()
    c = pd.read_csv(PROC / "colony_japan_flows.csv")
    c = c.assign(partner_std=c.colony, category="Core empire", value=c.value_yen)
    f = pd.concat([j, c[["year", "direction", "partner_std", "value", "category"]]], ignore_index=True)
    return f, rate


def by_category(f):
    tot = pd.read_csv(PROC / "empire_share.csv").set_index(["year", "direction"]).total
    t = f.pivot_table(index=["year", "direction"], columns="category", values="value", aggfunc="sum")[ORDER]
    p = 100 * t.div(tot.reindex(t.index), axis=0)
    p["listed_pct_of_total"] = p[ORDER].sum(axis=1, min_count=1)
    p.reset_index().to_csv(OUT / "japan_by_category.csv", index=False)
    return p


def concentration(f):
    out = []
    for (y, d), x in f.groupby(["year", "direction"]):
        x = x[x.category != "Unallocated"]
        for label, keep in (("with colonies", x), ("foreign only", x[~x.partner_std.isin(["Taiwan", "Korea"])])):
            s = keep.value / keep.value.sum()
            out.append({"year": y, "direction": d, "version": label, "hhi": (s ** 2).sum(),
                        "top_partner": keep.loc[keep.value.idxmax(), "partner_std"], "top_share": s.max()})
    h = pd.DataFrame(out)
    h.to_csv(OUT / "concentration_hhi.csv", index=False)
    return h


def devaluation(f, rate):
    e = f[(f.direction == "Exp") & f.year.between(1928, 1937)].copy()
    e["market"] = np.select([e.category.eq("Core empire"), e.category.eq("Kwantung & Manchuria"),
                             e.category.eq("Unallocated")], ["Core empire", "Kwantung & Manchuria", "Unallocated"],
                            "Foreign (outside the yen bloc)")
    v = e.pivot_table(index="year", columns="market", values="value", aggfunc="sum")
    for c in ("Core empire", "Foreign (outside the yen bloc)"):
        pass
    sub = {"US": "US & possessions", "British Empire": "British Empire", "China": "China", "Other Asia": "Other Asia"}
    for k, c in sub.items():
        v[k] = e[e.category == c].groupby("year").value.sum()
    v = v.drop(columns="Unallocated", errors="ignore")
    out = []
    for c in v:
        for unit, s in (("yen", v[c]), ("pounds", v[c] / rate.reindex(v.index))):
            for y in v.index:
                out.append({"year": y, "market": c, "unit": unit, "value_m": s[y] / 1e6,
                            "index_1931": 100 * s[y] / s[1931], "index_1929": 100 * s[y] / s[1929]})
    d = pd.DataFrame(out)
    d.to_csv(OUT / "devaluation_exports.csv", index=False)
    rate.reset_index().to_csv(OUT / "yen_per_pound.csv", index=False)
    return d


def figures(p, h, d, rate):
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.8), sharey=True)
    for ax, x in zip(axs, ("Exp", "Imp")):
        s = p.xs(x, level="direction")[ORDER]
        bottom = 0 * s[ORDER[0]]
        for c, col in zip(ORDER, COLORS):   # bars: a year with no total is simply empty, nothing drawn across it
            ax.bar(s.index, s[c].fillna(0), bottom=bottom, color=col, width=.85, label=c); bottom = bottom + s[c].fillna(0)
        ax.set_title({"Exp": "Japan's exports", "Imp": "Japan's imports"}[x], loc="left")
        ax.set_xlim(1899.4, 1937.6); ax.set_ylim(0, 102); ax.spines[["top", "right"]].set_visible(False)
    axs[0].set_ylabel("% of Japan's total trade"); axs[1].legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1, .5))
    fig.suptitle("Figure 8. Japan's trade by partner group (blank years = total missing)", x=.01, ha="left")
    fig.tight_layout(); fig.savefig(FIG / "fig8_categories.png", dpi=150); plt.close(fig)

    fig, axs = plt.subplots(1, 3, figsize=(16, 4.6))
    for ax, unit in zip(axs[:2], ("yen", "pounds")):
        s = d[d.unit == unit].pivot(index="year", columns="market", values="index_1931")
        for c, col in (("Core empire", "#d62728"), ("Kwantung & Manchuria", "#ff9896"), ("Foreign (outside the yen bloc)", "#333333"),
                       ("US", "#2ca02c"), ("British Empire", "#4c8bf5"), ("Other Asia", "#bcbd22")):
            ax.plot(s.index, s[c], label=c, color=col, lw=2.2 if c.startswith(("Core", "Foreign")) else 1.2)
        ax.axhline(100, color="grey", lw=.6); ax.axvline(1931.9, color="grey", ls="--", lw=.8)
        ax.set_title(f"Japan's exports in {unit}, 1931 = 100", loc="left", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    axs[0].legend(frameon=False, fontsize=8)
    r = rate.loc[1928:1937]
    axs[2].plot(r.index, r.values, color="#333333"); axs[2].set_title("Yen per pound (RICardo)", loc="left", fontsize=10)
    axs[2].spines[["top", "right"]].set_visible(False)
    fig.suptitle("Figure 9. Devaluation test (values, not volumes: no export price index); dashed line = yen off gold, Dec 1931",
                 x=.01, ha="left")
    fig.tight_layout(); fig.savefig(FIG / "fig9_devaluation.png", dpi=150); plt.close(fig)


def main():
    f, rate = partner_flows()
    p = by_category(f)
    h = concentration(f)
    d = devaluation(f, rate)
    figures(p, h, d, rate)
    pd.set_option("display.width", 220)
    yrs = [1900, 1910, 1913, 1920, 1925, 1929, 1931, 1933, 1935, 1937]
    for x in ("Exp", "Imp"):
        print(f"\n{x}: % of total trade\n", p.xs(x, level="direction").reindex(yrs).round(1).to_string())
    print("\nHHI\n", h.pivot_table(index="year", columns=["direction", "version"], values="hhi").reindex(yrs).round(3).to_string())
    print("\nExports, index 1931=100\n", d.pivot_table(index="year", columns=["unit", "market"], values="index_1931").round(0).to_string())
    print("\nyen per pound\n", rate.loc[1928:1937].round(2).to_string())


if __name__ == "__main__":
    main()
