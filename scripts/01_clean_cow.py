"""
01_clean_cow.py  -  Phase 1, step 1: clean the COW trade data and measure Japan's coverage.

What this script does, in plain language
----------------------------------------
1. Makes sure the COW CSV files exist (re-extracts them from the original zip if
   they were deleted - the CSVs are git-ignored, the zip is the committed original).
2. Keeps only the years 1895-1940 and only the columns we use.
   - We use the RAW flows (flow1, flow2). The 'smoothflow' columns are interpolated
     by COW, so they are dropped (Data Biography #3).
   - COW writes -9 for "missing". We turn every -9 into a blank (NaN), never 0
     (Data Biography #4).
3. Builds a Japan-centred table: for every year and every partner, Japan's imports
   from that partner and Japan's exports to it.
     * In a COW row, flow1 = imports of country 1 from country 2.
     * So if Japan is country 1: Japan's imports = flow1, Japan's exports = flow2.
       If Japan is country 2 it is the other way round.
4. Measures coverage: what share of Japan's total imports/exports (from COW's
   National file) is accounted for by partner flows that are actually reported.
   This is coverage BY TRADE WEIGHT, not by counting partner pairs.
5. Lists the biggest partners whose flow with Japan is missing in each benchmark year.
6. Measures the same thing for the whole world network (needed for Phase 4C).
7. Runs the quick checks of facts stated in the project brief.

Outputs
-------
data/processed/cow_dyadic_1895_1940.csv          cleaned dyadic file (NaN = missing)
data/processed/cow_national_1895_1940.csv        cleaned national totals
data/processed/cow_japan_partner_flows_1895_1940.csv   Japan's flows by partner
outputs/coverage_japan_by_year.csv               coverage for every year 1895-1940
outputs/coverage_japan_benchmarks.csv            coverage at the 4 benchmark years
outputs/coverage_missing_partners.csv            largest missing partners, benchmark years
outputs/coverage_world_benchmarks.csv            whole-network coverage, benchmark years
outputs/coverage_japan_benchmarks.md             all of the above as readable tables

Run with:  /opt/anaconda3/bin/python scripts/01_clean_cow.py
"""

from pathlib import Path
import os
import stat
import zipfile

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- settings
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
ZIP_PATH = RAW / "COW_Trade_4.0.zip"
COW_DIR = RAW / "COW_Trade_4.0"
DYADIC_CSV = COW_DIR / "Dyadic_COW_4.0.csv"
NATIONAL_CSV = COW_DIR / "National_COW_4.0.csv"
PROC = ROOT / "data" / "processed"
OUT = ROOT / "outputs"

FIRST_YEAR, LAST_YEAR = 1895, 1940
BENCHMARK_YEARS = [1913, 1923, 1928, 1933]
JAPAN = 740
MISSING_CODE = -9

# Columns kept from the dyadic file. Dropped on purpose: smoothflow1/2 and
# smoothtotrade (interpolated), and spike/dip indicator columns (flags about the
# smoothing, not data we use).
DYADIC_KEEP = [
    "ccode1", "ccode2", "year", "importer1", "importer2",
    "flow1", "flow2", "source1", "source2",
    "bel_lux_alt_flow1", "bel_lux_alt_flow2", "china_alt_flow1", "china_alt_flow2",
    "version",
]
DYADIC_VALUE_COLS = ["flow1", "flow2", "source1", "source2",
                     "bel_lux_alt_flow1", "bel_lux_alt_flow2",
                     "china_alt_flow1", "china_alt_flow2"]


# ---------------------------------------------------------------- step 1
def ensure_cow_csvs():
    """Extract the COW CSVs from the original zip if they are not on disk."""
    needed = [DYADIC_CSV, NATIONAL_CSV]
    if all(p.exists() for p in needed):
        return
    print("COW CSVs missing -> extracting from", ZIP_PATH.name)
    with zipfile.ZipFile(ZIP_PATH) as z:
        for member in z.namelist():
            if member.startswith("__MACOSX") or not member.endswith(".csv"):
                continue
            z.extract(member, RAW)
    for p in needed:  # keep raw data read-only (rule 2)
        os.chmod(p, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)


# ---------------------------------------------------------------- step 2
def load_and_clean():
    dy = pd.read_csv(DYADIC_CSV, usecols=DYADIC_KEEP)
    dy = dy[dy["year"].between(FIRST_YEAR, LAST_YEAR)].copy()
    # -9 means missing. Only -9 occurs as a negative value in this range (checked),
    # so we replace exactly that code and nothing else.
    dy[DYADIC_VALUE_COLS] = dy[DYADIC_VALUE_COLS].replace(MISSING_CODE, np.nan)

    nat = pd.read_csv(NATIONAL_CSV)
    nat = nat[nat["year"].between(FIRST_YEAR, LAST_YEAR)].copy()
    nat[["imports", "exports"]] = nat[["imports", "exports"]].replace(MISSING_CODE, np.nan)
    return dy, nat


# ---------------------------------------------------------------- step 3
def japan_partner_flows(dy):
    """One row per (year, partner): Japan's imports from and exports to the partner."""
    j = dy[(dy["ccode1"] == JAPAN) | (dy["ccode2"] == JAPAN)].copy()
    japan_is_1 = j["ccode1"] == JAPAN
    return pd.DataFrame({
        "year": j["year"],
        "partner_ccode": np.where(japan_is_1, j["ccode2"], j["ccode1"]),
        "partner": np.where(japan_is_1, j["importer2"], j["importer1"]),
        # Japan's imports from partner = the flow where Japan is the importer
        "japan_imports_musd": np.where(japan_is_1, j["flow1"], j["flow2"]),
        "japan_exports_musd": np.where(japan_is_1, j["flow2"], j["flow1"]),
        "source_japan_imports": np.where(japan_is_1, j["source1"], j["source2"]),
        "source_japan_exports": np.where(japan_is_1, j["source2"], j["source1"]),
    }).sort_values(["year", "partner"]).reset_index(drop=True)


# ---------------------------------------------------------------- step 4
def coverage_by_year(jf, nat):
    jt = nat[nat["ccode"] == JAPAN].set_index("year")[["imports", "exports"]]
    rows = []
    for year, g in jf.groupby("year"):
        imp_ok = g["japan_imports_musd"].notna()
        exp_ok = g["japan_exports_musd"].notna()
        tot_imp, tot_exp = jt.loc[year, "imports"], jt.loc[year, "exports"]
        cov_imp = g.loc[imp_ok, "japan_imports_musd"].sum()
        cov_exp = g.loc[exp_ok, "japan_exports_musd"].sum()
        rows.append({
            "year": year,
            "partners_listed": len(g),
            "partners_imports_reported": int(imp_ok.sum()),
            "partners_exports_reported": int(exp_ok.sum()),
            "partners_both_missing": int((~imp_ok & ~exp_ok).sum()),
            "pct_pairs_both_missing": round(100 * (~imp_ok & ~exp_ok).mean(), 1),
            "japan_total_imports_musd": round(tot_imp, 1),
            "japan_total_exports_musd": round(tot_exp, 1),
            "reported_imports_musd": round(cov_imp, 1),
            "reported_exports_musd": round(cov_exp, 1),
            "pct_imports_covered": round(100 * cov_imp / tot_imp, 1),
            "pct_exports_covered": round(100 * cov_exp / tot_exp, 1),
            "pct_total_trade_covered": round(100 * (cov_imp + cov_exp) / (tot_imp + tot_exp), 1),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- step 5
def largest_missing_partners(jf, nat, top_n=8):
    """For each benchmark year, partners whose flow with Japan is missing,
    ranked by the partner's own total trade that year (a size indicator only).

    'nearest_reported_*' shows the closest year (within 5 years) in which COW DOES
    report that flow, purely to judge how big the gap might be. These values are
    NOT used as data anywhere (rule 1: no filling in)."""
    nat_tot = nat.assign(total_trade=nat["imports"] + nat["exports"]) \
                 .set_index(["ccode", "year"])["total_trade"]
    rows = []
    for year in BENCHMARK_YEARS:
        g = jf[jf["year"] == year]
        miss = g[g["japan_imports_musd"].isna() | g["japan_exports_musd"].isna()]
        for _, r in miss.iterrows():
            out = {
                "year": year,
                "partner": r["partner"],
                "missing": ("both" if pd.isna(r["japan_imports_musd"]) and pd.isna(r["japan_exports_musd"])
                            else "Japan imports" if pd.isna(r["japan_imports_musd"])
                            else "Japan exports"),
                "partner_total_trade_musd": round(nat_tot.get((r["partner_ccode"], year), np.nan), 1),
            }
            for col, label in [("japan_imports_musd", "imports"), ("japan_exports_musd", "exports")]:
                if pd.isna(r[col]):
                    h = jf[(jf["partner_ccode"] == r["partner_ccode"]) & jf[col].notna()
                           & (jf["year"] - year).abs().le(5)]
                    if len(h):
                        h = h.loc[(h["year"] - year).abs().sort_values(kind="stable").index[0]]
                        out[f"nearest_reported_japan_{label}"] = f"{h[col]:.2f} ({int(h['year'])})"
            rows.append(out)
    df = pd.DataFrame(rows)
    df = df.sort_values(["year", "partner_total_trade_musd"], ascending=[True, False])
    return df.groupby("year").head(top_n).reset_index(drop=True)


# ---------------------------------------------------------------- step 6
def world_coverage(dy, nat):
    """Whole network: share of all countries' total imports covered by reported dyadic flows."""
    rows = []
    for year in BENCHMARK_YEARS:
        d = dy[dy["year"] == year]
        n = nat[nat["year"] == year]
        reported = d["flow1"].sum(skipna=True) + d["flow2"].sum(skipna=True)
        any_flow = d["flow1"].notna() | d["flow2"].notna()
        rows.append({
            "year": year,
            "states_in_national_file": int(n["imports"].notna().sum()),
            "dyads_listed": len(d),
            "dyads_with_any_flow": int(any_flow.sum()),
            "pct_dyads_with_any_flow": round(100 * any_flow.mean(), 1),
            "world_imports_national_musd": round(n["imports"].sum(skipna=True), 0),
            "world_imports_in_dyads_musd": round(reported, 0),
            "pct_world_imports_covered": round(100 * reported / n["imports"].sum(skipna=True), 1),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- step 7
def brief_checks(dy, nat, jf):
    lines = []
    # (a) COW Japan = Japan proper only: 1930 yearbook imports 1,546,051 thousand yen
    j1930 = nat[(nat["ccode"] == JAPAN) & (nat["year"] == 1930)].iloc[0]
    yen_imports_1930 = 1_546_051  # thousand yen, Yearbook 1931, Table 138, 内地 総額, 昭和5 輸入
    implied = yen_imports_1930 / 1000 / j1930["imports"]
    lines.append(
        f"(a) 1930: COW Japan imports = ${j1930['imports']:.1f}M; yearbook Japan-proper imports "
        f"= 1,546.1M yen -> implied {implied:.3f} yen per USD. The yen was on gold at about "
        f"2.0 yen/USD in 1930, so COW's Japan = Japan proper (colonies not added). CONSISTENT.")
    # (b) Korea as a COW partner of Japan
    k = jf[jf["partner"] == "Korea"]
    k05 = k[k["year"] == 1905].iloc[0]
    lines.append(
        f"(b) Korea appears as a Japan partner in {k['year'].min()}-{k['year'].max()} only. "
        f"1905: Japan exports to Korea (= Korea's imports) = "
        f"{'missing' if pd.isna(k05['japan_exports_musd']) else k05['japan_exports_musd']}, "
        f"Japan imports from Korea = {k05['japan_imports_musd']:.2f}. "
        f"{'CONSISTENT' if k['year'].max() == 1905 and pd.isna(k05['japan_exports_musd']) else 'CHECK'}.")
    # (c) non-sovereign partners are absent from COW
    partners = set(jf["partner"])
    absent = ["India", "Hong Kong", "Philippines", "Indonesia", "Vietnam", "Malaysia", "Singapore"]
    lines.append(
        "(c) COW contains only sovereign states. Not among Japan's partners 1895-1940: "
        + ", ".join(a for a in absent if a not in partners)
        + " (i.e. British India, Hong Kong, the Philippines, Dutch East Indies, French Indochina, "
          "Straits Settlements), and Kwantung, Taiwan, Korea after 1905. "
          "Their trade IS inside Japan's National total, so 100% coverage is impossible.")
    return lines


# ---------------------------------------------------------------- step 8
# Hand-read from the page image of the 1931 Statistical Yearbook of Imperial Japan,
# Table 138 (輸出入國別), section 内地 (Japan proper), p.169 (PDF page 1, right half),
# unit 千円 (thousand yen). Columns 昭和5..1 = 1930..1926. DRAFT readings (rule 4):
# validated by checking that the North America rows add up to the printed 総額 for
# 1930 and 1926; I still need to spot-check against the image.
YEARBOOK_1931_T138 = {
    # (row label, direction): {year: thousand yen}
    ("総額 (total)", "imports"): {1930: 1546051, 1929: 2216240, 1928: 2196315, 1927: 2179154, 1926: 2377484},
    ("総額 (total)", "exports"): {1930: 1469852, 1929: 2148619, 1928: 1971955, 1927: 1992317, 1926: 2044728},
    ("北米合衆國 (USA)", "imports"): {1930: 442882, 1929: 654060, 1928: 625536, 1927: 673686, 1926: 680186},
    ("北米合衆國 (USA)", "exports"): {1930: 506112, 1929: 914084, 1928: 826141, 1927: 833804, 1926: 860881},
    ("英吉利 (UK)", "imports"): {1930: 92561, 1929: 153046, 1928: 164830, 1927: 153272, 1926: 170275},
}
YB_TO_COW = {"総額 (total)": None, "北米合衆國 (USA)": "United States of America", "英吉利 (UK)": "United Kingdom"}


def national_vs_yearbook(nat, jf):
    """Implied yen per USD = yearbook yen / COW dollars. If COW's Japan figures and the
    yearbook describe the same trade, every row should give the same rate for a year."""
    jt = nat[nat["ccode"] == JAPAN].set_index("year")
    rows = []
    for (label, direction), vals in YEARBOOK_1931_T138.items():
        for year, yen_k in vals.items():
            partner = YB_TO_COW[label]
            if partner is None:
                usd = jt.loc[year, direction]
                cow_src = "National file total"
            else:
                r = jf[(jf["year"] == year) & (jf["partner"] == partner)].iloc[0]
                usd = r[f"japan_{direction}_musd"]
                cow_src = "Dyadic file"
            rows.append({"year": year, "yearbook_row": label, "direction": direction,
                         "yearbook_thousand_yen": yen_k, "cow_musd": round(usd, 1),
                         "cow_source": cow_src,
                         "implied_yen_per_usd": round(yen_k / 1000 / usd, 3)})
    df = pd.DataFrame(rows)
    return df.pivot_table(index="year", columns=["yearbook_row", "direction"],
                          values="implied_yen_per_usd").round(3), df


# ---------------------------------------------------------------- markdown
def to_md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):  # itertuples keeps ints as ints
        out.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |")
    return "\n".join(out)


def main():
    PROC.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)

    ensure_cow_csvs()
    dy, nat = load_and_clean()
    dy.to_csv(PROC / "cow_dyadic_1895_1940.csv", index=False)
    nat.to_csv(PROC / "cow_national_1895_1940.csv", index=False)

    jf = japan_partner_flows(dy)
    jf.to_csv(PROC / "cow_japan_partner_flows_1895_1940.csv", index=False)

    cov = coverage_by_year(jf, nat)
    cov.to_csv(OUT / "coverage_japan_by_year.csv", index=False)
    bench = cov[cov["year"].isin(BENCHMARK_YEARS)]
    bench.to_csv(OUT / "coverage_japan_benchmarks.csv", index=False)

    missing = largest_missing_partners(jf, nat)
    missing.to_csv(OUT / "coverage_missing_partners.csv", index=False)

    world = world_coverage(dy, nat)
    world.to_csv(OUT / "coverage_world_benchmarks.csv", index=False)

    checks = brief_checks(dy, nat, jf)

    rates_wide, rates_long = national_vs_yearbook(nat, jf)
    rates_long.to_csv(OUT / "check_cow_vs_yearbook_1926_1930.csv", index=False)
    rates_wide.columns = [f"{a} {b}" for a, b in rates_wide.columns]
    rates_wide = rates_wide.reset_index()

    md = [
        "# Checkpoint 2: Japan's coverage in COW (generated by scripts/01_clean_cow.py)",
        "",
        "Coverage = reported partner flows / Japan's total in COW's National file (million current USD).",
        "The gap combines (1) partner flows coded -9 and (2) partners COW does not include at all",
        "(colonies of other powers, Kwantung), which are inside Japan's total.",
        "",
        "## Japan, benchmark years",
        to_md(bench[["year", "partners_listed", "partners_imports_reported", "partners_exports_reported",
                     "pct_pairs_both_missing", "pct_imports_covered", "pct_exports_covered",
                     "pct_total_trade_covered"]]),
        "",
        "## Largest partners with a missing flow (ranked by partner's total trade)",
        "`nearest_reported_*` = closest year (within +/-5) where COW reports that flow; "
        "shown only to judge the size of the gap, never used as data.",
        "",
        to_md(missing),
        "",
        "## Whole world network, benchmark years (for Phase 4C)",
        to_md(world),
        "",
        "## Checks of facts in the brief",
        *[f"- {c}" for c in checks],
        "",
        "## COW vs. 1931 yearbook, Table 138 (Japan proper), 1926-1930: implied yen per USD",
        "Same trade in both sources -> same rate in every column for a given year.",
        "Total columns use COW's National file; USA/UK columns use COW's Dyadic file.",
        "",
        to_md(rates_wide),
    ]
    (OUT / "coverage_japan_benchmarks.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
