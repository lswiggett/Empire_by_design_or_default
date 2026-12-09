"""
03_empire_share.py  -  colonial flows and Japan's empire share, 1900-1937 (Phases 2-4A).

In plain language
-----------------
1. Taiwan <-> Japan: printed yearly totals of taiwan_008 (Taiwan -> Japan = Japan imports)
   and taiwan_009 (Japan -> Taiwan = Japan exports). Yen.
2. Korea <-> Japan: 'Japan' column of ASHSTAT CD6.3.1 / CD6.3.2. Thousand yen -> yen.
   "Third countries" are NOT counted as Japan (decision 10).
3. Japan's foreign total: ricardo_japan_yen_totals.csv (approved by me).
   Japan's own return still lists Korea as foreign until annexation (1910 is part-year), so
   that Korea row is taken out of the foreign total and the ASHSTAT flow added instead,
   which counts Korea once.
   Total trade = (foreign total - Korea row) + Taiwan + Korea.
4. Core share = (Taiwan + Korea) / total. Wide share = core + Kwantung (listed 1907+)
   + Manchukuo/Manchuria (1932+), which are ALREADY inside the foreign total, so they are
   added to the numerator only. Sakhalin and the Mandate are not separately listed, so
   both shares are lower bounds. RICardo files some Kwantung import rows as "Dalian".
5. Western comparison: US, UK and China shares of the same total.
6. Reads Taiwan's foreign trade by country (001/002) at benchmark years and compares it
   with RICardo. Each country block ends with a printed grand total (全計); that is the value
   used, and the commodity rows are checked against it. Missing totals give a missing share; nothing is filled.

Outputs: data/processed/colony_japan_flows.csv, empire_share.csv, taiwan_foreign_by_country.csv,
outputs/empire_share_key_years.csv, outputs/check_taiwan_foreign_vs_ricardo.csv,
outputs/figures/fig1_empire_share.png, fig2_core_vs_wide.png, fig3_partners.png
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
KOREA, TAIWAN = "Korea (Chosen)", "Republic of China (Taiwan) (Formosa)"


def taiwan_totals(n, label):
    out = {}
    wb = openpyxl.load_workbook(RAW / f"taiwan_{n}.xlsx", data_only=True)
    for ws in wb:
        if "金額" not in ws.title:
            continue
        years = None
        for r in ws.iter_rows(values_only=True):
            if years is None and sum(isinstance(c, (int, float)) and 1890 < c < 1950 for c in r) >= 2:
                years = {i: int(c) for i, c in enumerate(r) if isinstance(c, (int, float)) and 1890 < c < 1950}
            if years and any(str(c).strip() == label for c in r if c is not None):
                for i, y in years.items():
                    if y != 1896 and isinstance(r[i], (int, float)):  # 1896 printed 0 = missing
                        out[y] = (float(r[i]), f"taiwan_{n}.xlsx / {ws.title.strip()} / {label}")
    return out


def korea_totals(sheet):
    ws = openpyxl.load_workbook(RAW / "ashstat_korea_chapter06_6_3.xlsx", data_only=True)[sheet]
    return {int(r[0]): (float(r[1]) * 1000, f"ashstat_korea 6.3 / {sheet} / Japan")
            for r in ws.iter_rows(values_only=True) if str(r[0]).strip().isdigit() and r[1] is not None}


def taiwan_foreign():
    rows = []
    for n, d in (("001", "Exp"), ("002", "Imp")):
        for ws in openpyxl.load_workbook(RAW / f"taiwan_{n}.xlsx", data_only=True):
            y = int(re.search(r"(\d{4})", ws.title).group(1))
            col, country = None, None
            for r in ws.iter_rows(values_only=True):
                cells = [str(c).strip() if c is not None else "" for c in r]
                if col is None:
                    if "金額" in cells:
                        col = cells.index("金額")
                    continue
                a = r[0]
                if isinstance(a, str) and a.strip() and not a.strip().startswith(("内国産", "外国産")):
                    if a.strip()[0].isdigit():
                        continue
                    country = re.sub(r"\s+", " ", a.strip())
                elif country and col < len(r) and isinstance(r[col], (int, float)):
                    names = [c for c in cells[:col]]
                    kind = "total" if any(c.endswith("全計") for c in names) else \
                        "subtotal" if any(c.endswith("通計") for c in names) else "item"
                    rows.append((y, d, country, kind, float(r[col])))
    t = pd.DataFrame(rows, columns=["year", "direction", "country", "kind", "value_yen"])
    t = t.groupby(["year", "direction", "country", "kind"]).value_yen.sum().unstack("kind").reset_index()
    t["items_minus_total"] = t["item"] - t["total"]
    return t.rename(columns={"total": "value_yen"})[["year", "direction", "country", "value_yen", "item", "items_minus_total"]]


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    series = {("Taiwan", "Imp"): taiwan_totals("008", "移出総合計"), ("Taiwan", "Exp"): taiwan_totals("009", "移入総合計"),
              ("Korea", "Imp"): korea_totals("CD6.3.1"), ("Korea", "Exp"): korea_totals("CD6.3.2")}
    # direction is seen from Japan: Imp = Japan buys from the colony
    col = pd.DataFrame([(y, c, d, v, s) for (c, d), x in series.items() for y, (v, s) in x.items() if 1900 <= y <= 1937],
                       columns=["year", "colony", "direction", "value_yen", "source"])
    col.sort_values(["colony", "direction", "year"]).to_csv(PROC / "colony_japan_flows.csv", index=False)
    C = col.pivot_table(index=["year", "direction"], columns="colony", values="value_yen")

    tot = pd.read_csv(PROC / "ricardo_japan_yen_totals.csv").set_index(["year", "direction"]).total_yen
    g = pd.read_csv(PROC / "ricardo_flows_1900_1938_large.csv", low_memory=False)
    j = g[(g.reporter == "Japan") & g.year.le(1937)]
    P = j.pivot_table(index=["year", "direction"], columns="partner_std", values="value", aggfunc="sum")
    d = pd.DataFrame(index=tot.index).join(C)
    d["foreign_total"] = tot
    d["korea_in_return"] = P.get(KOREA)
    d["total"] = d.foreign_total - d.korea_in_return.fillna(0) + d.Taiwan + d.Korea
    d["kwantung"] = P[["Kwangtung Territory", "Dalian"]].sum(axis=1, min_count=1)
    d["manchuria"] = P[["Manchukuo", "Manchuria"]].sum(axis=1, min_count=1)
    d["core"] = d.Taiwan + d.Korea
    d["wide"] = d.core + d.kwantung + d.manchuria.fillna(0)
    d.loc[d.index.get_level_values(0) < 1907, "wide"] = np.nan  # Kwantung not listed before 1907
    d["us"], d["uk"] = P["United States of America"], P["United Kingdom"]
    d["china"] = P["People's Republic of China (China)"]
    both = d.groupby("year").sum(min_count=2)  # both directions needed
    both["direction"] = "Total"
    d = pd.concat([d.reset_index(), both.reset_index()], ignore_index=True)
    for k in ("Taiwan", "Korea", "core", "wide", "kwantung", "manchuria", "us", "uk", "china"):
        d[f"{k}_pct"] = 100 * d[k] / d.total
    d = d.sort_values(["direction", "year"])
    d.to_csv(PROC / "empire_share.csv", index=False)
    key = d[d.year.isin([1900, 1905, 1907, 1910, 1913, 1918, 1920, 1924, 1928, 1929, 1931, 1933, 1935, 1937])]
    key = key[["direction", "year", "core_pct", "wide_pct", "us_pct", "uk_pct", "china_pct", "kwantung_pct", "manchuria_pct"]].round(1)
    key.to_csv(OUT / "empire_share_key_years.csv", index=False)
    print(key.to_string(index=False))

    tf = taiwan_foreign()
    tf.to_csv(PROC / "taiwan_foreign_by_country.csv", index=False)
    bad = tf[(tf.items_minus_total.abs() > 2) | tf.value_yen.isna()]
    bad.to_csv(OUT / "check_taiwan_items_vs_totals.csv", index=False)
    print(len(tf), "country blocks; items do not equal printed total in", len(bad))
    print(bad.to_string())
    r = g[(g.reporter == TAIWAN) & g.year.isin([1913, 1928]) & (~g.partner_std.str.startswith("Japan"))]
    cmp = tf[tf.year.isin([1913, 1928])].groupby(["year", "direction"]).value_yen.sum().to_frame("our_sum")
    cmp["ricardo_foreign_sum"] = r.groupby(["year", "direction"]).value.sum()
    cmp["ratio"] = (cmp.our_sum / cmp.ricardo_foreign_sum).round(3)
    cmp.to_csv(OUT / "check_taiwan_foreign_vs_ricardo.csv")
    print(cmp)
    print(tf[tf.year == 1928].sort_values("value_yen", ascending=False).groupby("direction").head(6))
    print(r[r.year == 1928].sort_values("value", ascending=False).groupby("direction").head(6)[["direction", "partner_std", "value"]])

    lab = {"Exp": "Exports", "Imp": "Imports", "Total": "Total trade"}
    colr = {"Exp": "#1f77b4", "Imp": "#d62728", "Total": "#333333"}
    def ser(x, c):
        s = d[d.direction == x].set_index("year")[c]
        return s.reindex(range(1900, 1938))  # keeps gaps as gaps
    def finish(ax, title):
        ax.set_title(title, loc="left", fontsize=11)
        ax.set_ylabel("% of Japan's exports or imports (incl. colonies)")
        ax.axvline(1929, color="grey", ls=":", lw=1)
        ax.set_ylim(0)
        ax.grid(axis="y", alpha=.3)
        ax.legend(frameon=False)
    f, ax = plt.subplots(figsize=(8, 4.6))
    for x in ("Exp", "Imp"):
        ax.plot(ser(x, "core_pct"), label=lab[x], color=colr[x], marker=".")
    finish(ax, "Core empire (Taiwan + Korea) share of Japan's trade")
    f.tight_layout(); f.savefig(FIG / "fig1_empire_share.png", dpi=180); plt.close(f)
    f, axs = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, x in zip(axs, ("Exp", "Imp")):
        ax.plot(ser(x, "core_pct"), label="Core: Taiwan + Korea", color="#1f77b4")
        ax.plot(ser(x, "wide_pct"), label="+ Kwantung, Manchukuo", color="#ff7f0e")
        ax.axvline(1932, color="red", ls="--", lw=.8)
        finish(ax, lab[x])
    f.tight_layout(); f.savefig(FIG / "fig2_core_vs_wide.png", dpi=180); plt.close(f)
    f, axs = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, x in zip(axs, ("Exp", "Imp")):
        for c, n in (("us_pct", "United States"), ("uk_pct", "United Kingdom"), ("china_pct", "China"), ("core_pct", "Core empire")):
            ax.plot(ser(x, c), label=n)
        finish(ax, lab[x])
    f.tight_layout(); f.savefig(FIG / "fig3_partners.png", dpi=180); plt.close(f)


if __name__ == "__main__":
    main()
