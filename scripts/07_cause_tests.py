"""
07_cause_tests.py  -  food-security and tariff-integration tests (Phase 4B).

In plain language
-----------------
Classification: option A (my choice, 2026-12-08): SITC 1-digit, with rice and sugar shown
separately. Taiwan's item code (品目コード) lines up with SITC 2-digit divisions, so
SITC 1-digit = code // 10. Codes 98 (不詳, value not itemised) and 99 (再移出品, re-shipments)
are "unallocated". Boundary rules: decision 34 in docs/data_biography.md.

1. taiwan_items   every item row of taiwan_008 (Taiwan -> Japan) with value and quantity,
                  1900-1937. Items are checked against the printed total 移出総合計.
2. food_taiwan    rice, sugar, other food (SITC 0), other goods, unallocated: yen, % of
                  Taiwan's shipments to Japan, and % of Japan's total imports (same total
                  as script 03, so it can be read against Figure 1).
3. quantities     rice and sugar in 斤 (catty). 1 担 (picul) = 100 斤 and 1 百斤 = 100 斤 are
                  unit definitions, not estimates. Rice from 1936 is counted in 袋 (bags,
                  size not printed): left missing, never converted. Also given in thousand
                  metric tons, at 1 斤 = 0.6 kg (decision 40), so readers need no old units.
4. food_korea     SITC 0 share of Korea's exports to ALL partners (6.3.2). Korea has no
                  partner-by-goods table except 1910 and 1939 (6.3.4); 1910 is shown.
5. tariff         Japan's share of each colony's own trade (Korea yearly from CD6.3.1/2;
                  Taiwan at the years the by-country files exist), and Taiwan's shipments
                  to Japan by SITC group as % of Japan's total imports (does the rise come
                  from all goods, or only rice and sugar?).
Nothing is filled or interpolated. Prediction (set before results): food rises steadily
from about 1920, before the Depression.

Outputs: data/processed/taiwan_to_japan_items.csv; outputs/food_*.csv, tariff_*.csv;
outputs/figures/fig6_food.png, fig7_tariff.png
"""
from pathlib import Path
import re
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, OUT = ROOT / "data/raw", ROOT / "data/processed", ROOT / "outputs"
FIG = OUT / "figures"
Y0, Y1 = 1900, 1937
GROUPS = ["rice", "sugar", "other_food", "nonfood", "unallocated"]
LABEL = {"rice": "Rice", "sugar": "Sugar", "other_food": "Other food (SITC 0)",
         "nonfood": "All other goods", "unallocated": "Unallocated (98, 99)"}
CATTY = {"斤": 1, "担": 100, "百斤": 100}
KG_PER_CATTY = 0.6   # Japanese kin (斤) = 160 monme = 600 g; decision 40
SITC = {0: "0 Food", 1: "1 Beverages, tobacco", 2: "2 Crude materials", 3: "3 Fuels", 4: "4 Oils, fats",
        5: "5 Chemicals", 6: "6 Manufactures by material", 7: "7 Machinery", 8: "8 Misc. manufactures"}


def group(code, item):
    if code in (98, 99):
        return "unallocated", None
    s = code // 10
    if s == 0:
        if code == 4 and ("米" in item or item == "籾"):
            return "rice", 0
        if code == 6 and "砂糖" in item:
            return "sugar", 0          # molasses 糖蜜 and 糖水 stay in other food (decision 34)
        return "other_food", 0
    return "nonfood", s


def taiwan_items():
    wb = openpyxl.load_workbook(RAW / "taiwan_008.xlsx", data_only=True)
    sheets = {"1896-1935": ("移出1896－1935年金額", "移出1896－1935年数量"),
              "1936-1938": ("移出1936－1938年金額 ", "移出1936－1938年数量")}
    rows, totals = [], {}
    for period, (vs, qs) in sheets.items():
        v, q = [list(wb[s].iter_rows(values_only=True)) for s in (vs, qs)]
        vy = {i: c for i, c in enumerate(v[2]) if isinstance(c, int)}
        qy = {c: i for i, c in enumerate(q[2]) if isinstance(c, int)}
        qrow = {(r[0], r[3]): r for r in q[3:] if isinstance(r[0], int)}
        for r in v[3:]:
            if r[3] == "移出総合計":
                totals.update({y: r[i] for i, y in vy.items()})
            if not isinstance(r[0], int):
                continue
            qr = qrow.get((r[0], r[3]))
            unit = qr[4] if qr else None
            for i, y in vy.items():
                if Y0 <= y <= Y1 and isinstance(r[i], (int, float)):
                    g, s = group(r[1], r[3])
                    qty = qr[qy[y]] if qr and isinstance(qr[qy[y]], (int, float)) else np.nan
                    rows.append((y, r[1], r[3], g, s, float(r[i]), r[i] == 0, qty, unit,
                                 f"taiwan_008.xlsx / {vs.strip()} / no. {r[0]}"))
    t = pd.DataFrame(rows, columns=["year", "code", "item", "group", "sitc1", "value_yen", "zero_or_unlisted",
                                    "quantity", "unit", "source"])
    t.to_csv(PROC / "taiwan_to_japan_items.csv", index=False)
    return t, pd.Series(totals, name="printed_total").loc[Y0:Y1]


def japan_imports_total():
    d = pd.read_csv(PROC / "empire_share.csv")
    return d[d.direction == "Imp"].set_index("year").total


def food_taiwan(t, printed):
    f = t.pivot_table(index="year", columns="group", values="value_yen", aggfunc="sum")[GROUPS]
    f["items_sum"], f["printed_total"] = f.sum(axis=1), printed
    f["items_minus_printed"] = f.items_sum - f.printed_total
    jp = japan_imports_total()
    for g in GROUPS:
        f[f"{g}_pct_of_shipments"] = 100 * f[g] / f.printed_total
        f[f"{g}_pct_of_japan_imports"] = 100 * f[g] / jp.reindex(f.index)
    f["food_pct_of_shipments"] = f[[f"{g}_pct_of_shipments" for g in GROUPS[:3]]].sum(axis=1)
    f["food_pct_of_japan_imports"] = f[[f"{g}_pct_of_japan_imports" for g in GROUPS[:3]]].sum(axis=1, min_count=3)
    f.reset_index().to_csv(OUT / "food_taiwan.csv", index=False)
    return f


def quantities(t):
    q = t[t.group.isin(["rice", "sugar"])].copy()
    q["catty"] = q.quantity * q.unit.map(CATTY)          # 袋 (bags) -> NaN, not converted
    bad = q[q.catty.isna() & (q.value_yen > 0)].groupby(["year", "group"]).value_yen.sum()
    out = q.groupby(["year", "group"]).catty.sum(min_count=1).unstack()
    for g in ("rice", "sugar"):   # a year with any value in an unconvertible unit is missing, not partial
        out.loc[[y for (y, gg) in bad.index if gg == g], g] = np.nan
    out = pd.concat([(out / 1e6).add_suffix("_million_catty"),
                     (out * KG_PER_CATTY / 1e6).add_suffix("_thousand_t")], axis=1)   # kg / 1e6 = thousand t
    out.reset_index().to_csv(OUT / "food_taiwan_quantity.csv", index=False)
    return out


def korea_sheet(sheet):
    ws = openpyxl.load_workbook(RAW / "ashstat_korea_chapter06_6_3.xlsx", data_only=True)[sheet]
    rows = [r for r in ws.iter_rows(values_only=True) if str(r[0]).strip().isdigit()]
    return pd.DataFrame([[int(str(r[0]).strip()), *r[1:]] for r in rows]).set_index(0)


def food_korea():
    k = korea_sheet("6.3.2")
    k = pd.DataFrame({"sitc0_kyen": k[1].astype(float), "total_kyen": k[11].astype(float)}).loc[Y0:Y1]
    k["food_pct_of_all_exports"] = 100 * k.sitc0_kyen / k.total_kyen
    p = korea_sheet("CD6.3.1")       # Korea's exports by partner; col 1 = Japan, col 18 = total
    k["japan_pct_of_korea_exports"] = 100 * p[1].astype(float).reindex(k.index) / p[18].astype(float).reindex(k.index)
    k.index.name = "year"
    k.reset_index().to_csv(OUT / "food_korea.csv", index=False)
    m = openpyxl.load_workbook(RAW / "ashstat_korea_chapter06_6_3.xlsx", data_only=True)["6.3.4"]
    r = next(r for r in m.iter_rows(values_only=True) if str(r[0]).strip() == "1")   # first block = 1910
    return k, float(r[2]) / float(r[8])


def periods(f, q, k):
    cols = {"Taiwan food, % of shipments to Japan": f.food_pct_of_shipments,
            "Taiwan rice, % of Japan's imports": f.rice_pct_of_japan_imports,
            "Taiwan sugar, % of Japan's imports": f.sugar_pct_of_japan_imports,
            "Taiwan food, % of Japan's imports": f.food_pct_of_japan_imports,
            "Taiwan rice, thousand metric tons": q.rice_thousand_t,
            "Taiwan sugar, thousand metric tons": q.sugar_thousand_t,
            "Korea food, % of exports to all partners": k.food_pct_of_all_exports}
    d = pd.DataFrame(cols)
    bins = {"1900-09": (1900, 1909), "1910-19": (1910, 1919), "1920-29": (1920, 1929), "1930-37": (1930, 1937)}
    p = pd.DataFrame({b: d.loc[a:z].mean() for b, (a, z) in bins.items()})
    p["n_years_missing"] = d.isna().sum()
    p.index.name = "series"
    p.reset_index().to_csv(OUT / "food_periods.csv", index=False)
    return p


def tariff(t):
    kx, km = korea_sheet("CD6.3.1"), korea_sheet("CD6.3.2")
    k = pd.DataFrame({"Korea exports": 100 * kx[1].astype(float) / kx[18].astype(float),
                      "Korea imports": 100 * km[1].astype(float) / km[19].astype(float)}).loc[Y0:Y1]
    # Taiwan: Japan = 008 / 009 printed totals; foreign = sum of printed country totals (001/002)
    fx = pd.read_csv(PROC / "taiwan_foreign_by_country.csv").groupby(["year", "direction"]).value_yen.sum()
    c = pd.read_csv(PROC / "colony_japan_flows.csv").query("colony == 'Taiwan'").set_index(["year", "direction"]).value_yen
    tw = {}
    for y in sorted({y for y, _ in fx.index if Y0 <= y <= Y1}):
        # colony files: Japan's Imp = Taiwan's exports
        tw[y] = {"Taiwan exports": 100 * c[(y, "Imp")] / (c[(y, "Imp")] + fx[(y, "Exp")]),
                 "Taiwan imports": 100 * c[(y, "Exp")] / (c[(y, "Exp")] + fx[(y, "Imp")])}
    s = k.join(pd.DataFrame(tw).T, how="outer")
    s.index.name = "year"
    s.reset_index().to_csv(OUT / "tariff_japan_share_of_colony_trade.csv", index=False)
    jp = japan_imports_total()
    g = t[t.sitc1.notna()].groupby(["year", "sitc1"]).value_yen.sum().unstack()
    g = 100 * g.div(jp.reindex(g.index), axis=0)
    g.columns = [SITC[int(c)] for c in g.columns]
    g.reset_index().to_csv(OUT / "tariff_taiwan_sitc_pct_of_japan_imports.csv", index=False)
    return s, g


def figures(f, q, k, s, g):
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.6))
    a = axs[0]
    for col, c in (("rice", "#2a78d6"), ("sugar", "#eb6834"), ("other_food", "#1baf7a")):
        a.plot(f.index, f[f"{col}_pct_of_japan_imports"], label=LABEL[col], color=c)
    a.set_title("Taiwan's food to Japan, % of Japan's total imports", loc="left", fontsize=10)
    a = axs[1]
    a.plot(q.index, q.rice_thousand_t, label="Rice", color="#2a78d6")
    a.plot(q.index, q.sugar_thousand_t, label="Sugar", color="#eb6834")
    a.set_title("Taiwan to Japan, quantity (thousand metric tons)", loc="left", fontsize=10)
    a = axs[2]
    a.plot(k.index, k.food_pct_of_all_exports, label="Food (SITC 0), % of Korea's exports", color="#9467bd")
    a.plot(k.index, k.japan_pct_of_korea_exports, label="Japan, % of Korea's exports", color="#7f7f7f", ls="--")
    a.set_title("Korea (all partners)", loc="left", fontsize=10)
    for a in axs:
        a.axvline(1918.5, color="grey", ls=":", lw=.9); a.axvline(1929.5, color="grey", ls="--", lw=.8)
        a.legend(frameon=False, fontsize=8); a.spines[["top", "right"]].set_visible(False); a.set_xlim(Y0, Y1)
    fig.suptitle("Colonial food: dotted line = 1918 Rice Riots, dashed = 1929", x=.01, ha="left")
    fig.tight_layout(); fig.savefig(FIG / "fig6_food.png", dpi=150); plt.close(fig)

    fig, axs = plt.subplots(1, 2, figsize=(13, 4.6))
    a = axs[0]
    for col, st in (("Korea exports", "-"), ("Korea imports", "--")):
        a.plot(s.index, s[col], ls=st, color="#9467bd", label=col)
    for col, mk in (("Taiwan exports", "o"), ("Taiwan imports", "s")):
        a.plot(s[col].dropna().index, s[col].dropna(), mk, color="#eb6834", label=col)
    a.set_title("Japan's share of each colony's own trade (%)", loc="left", fontsize=10)
    a.axvline(1910, color="grey", ls=":", lw=.9); a.axvline(1920, color="grey", ls=":", lw=.9)
    a = axs[1]
    top = g.loc[:, g.max() > .3]
    bottom = 0 * top.iloc[:, 0]
    for c in top:   # bars, so 1922-23 (no Japan import total) stay empty
        a.bar(top.index, top[c].fillna(0), bottom=bottom, width=.85, label=c, alpha=.9); bottom = bottom + top[c].fillna(0)
    a.set_title("Taiwan's shipments to Japan by SITC group, % of Japan's imports", loc="left", fontsize=10)
    for a in axs:
        a.legend(frameon=False, fontsize=8, loc="upper left"); a.spines[["top", "right"]].set_visible(False); a.set_xlim(Y0 - .6, Y1 + .6)
    fig.suptitle("Tariff integration: dotted lines = Korea annexed 1910, Korea tariff change 1920 (dates I still need to verify)",
                 x=.01, ha="left")
    fig.tight_layout(); fig.savefig(FIG / "fig7_tariff.png", dpi=150); plt.close(fig)


def main():
    t, printed = taiwan_items()
    f = food_taiwan(t, printed)
    q = quantities(t)
    k, korea_1910_japan_food = food_korea()
    p = periods(f, q, k)
    s, g = tariff(t)
    figures(f, q, k, s, g)
    pd.set_option("display.width", 200)
    print("Taiwan items minus printed total (yen), worst years:")
    print(f.items_minus_printed.abs().sort_values().tail(5).round(0).to_string())
    print(f"\nKorea 1910: Japan took {100 * korea_1910_japan_food:.1f}% of Korea's food exports (6.3.4)")
    print("\nPeriod means:\n", p.round(2).to_string())
    print("\nJapan's share of colony trade:\n", s.loc[[1900, 1905, 1910, 1913, 1919, 1920, 1923, 1925, 1928, 1931, 1933, 1937]].round(1).to_string())
    print("\nTaiwan SITC % of Japan imports:\n", g.loc[[1905, 1913, 1919, 1925, 1929, 1933, 1937]].round(2).to_string())


if __name__ == "__main__":
    main()
