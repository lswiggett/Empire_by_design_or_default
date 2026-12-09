"""
02_clean_ricardo.py  -  clean the RICardo trade data (world network source, 1900-1938).

What this script does, in plain language
----------------------------------------
1. Reads RICardo release 2026.08 straight from the original archive in data/raw/
   (nothing is extracted or changed).
2. Joins its lookup tables: standard country names, source type, export/import labels,
   currency names, exchange rates. RICardo's rate is "currency units per pound", so
   pounds = flow * unit / rate.
3. Drops rows that are not a bilateral flow: re-exports/re-imports, subtotals
   (partner_sum), "World" rows, unidentified partners, blank flows, and a country
   "trading with itself". Printed zeros are kept as zeros.
4. Picks ONE source per reporter, year and direction, so the same trade is not counted
   twice: primary > primary_yearbook > secondary > other, then most partners, then the
   name. Inside that source it picks one variant (special/general trade, with/without
   bullion) per partner: the variant listing most partners first, then Special, then
   no-bullion. Choosing per partner keeps colony-mother country links some sources list apart.
5. Adds up rows when a source lists several places that RICardo files under one name.
   If the SAME original partner name appears twice (other than land + sea) we cannot
   tell which row is right, so the value is left blank and logged.
6. Never drops combined partners ("Japan & Formosa"); flags them, and flags those whose
   members the same report also lists separately (using both would double count).
7. Makes Japan's official yen totals, with a check that partners add up to the total.
   Known bad source values are left out, not corrected.

Outputs: data/processed/ricardo_flows_1900_1938_large.csv, data/processed/ricardo_japan_yen_totals.csv,
outputs/ricardo_*.csv, outputs/checkpoint_ricardo.md
Run with: /opt/anaconda3/bin/python scripts/02_clean_ricardo.py
"""
from pathlib import Path
import io
import tarfile

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TAR = ROOT / "data/raw/ricardo_data-2026.08.tar.gz"
PROC, OUT = ROOT / "data/processed", ROOT / "outputs"
BENCH = [1913, 1923, 1928, 1933]
RANK = {"primary": 0, "primary_yearbook": 1, "secondary": 2}
KEY = ["year", "reporter", "direction"]
# Japan totals that contradict the partner sum / a second source. Left out, not corrected.
BAD_TOTALS = {(1917, "Exp"), (1936, "Imp")}


def read_all():
    tables, flows = {}, []
    with tarfile.open(TAR) as t:
        for m in t:
            p = m.name.split("/", 1)[-1]
            if not (m.isfile() and p.startswith("data/") and p.endswith(".csv")):
                continue
            df = pd.read_csv(io.BytesIO(t.extractfile(m).read()), dtype=str, keep_default_na=False)
            if p.startswith("data/flows/"):
                flows.append(df)
            else:
                tables[p[5:-4]] = df
    return pd.concat(flows, ignore_index=True), tables


def join(f, t):
    f = f[pd.to_numeric(f.year).between(1900, 1938)].copy()
    n0 = len(f)
    names = dict(zip(t["entity_names"].original_name.str.lower(), t["entity_names"].RICname))
    ent = t["RICentities"].drop_duplicates("RICname").set_index("RICname")
    f["reporter"] = f.reporting.str.lower().map(names)
    f["partner_std"] = f.partner.str.lower().map(names)
    f["partner_type"] = f.partner_std.map(ent["type"])
    f["source_type"] = f.source.map(t["sources"].drop_duplicates("slug").set_index("slug")["type"])
    f = f.merge(t["expimp_spegen"].drop_duplicates(["export_import", "special_general"]),
                on=["export_import", "special_general"], how="left")
    f = f.merge(t["currencies"].drop_duplicates(["currency", "year", "reporting"]),
                on=["currency", "year", "reporting"], how="left")
    # conflicting duplicate rates for one currency-year would make the conversion arbitrary
    r = t["exchange_rates"].copy()
    r["rate"] = pd.to_numeric(r.rate_to_pounds, errors="coerce")
    r = r.dropna(subset=["rate"])
    spread = r.groupby(["year", "modified_currency"]).rate.agg(["min", "max"])
    conflicts = spread[spread["max"] / spread["min"] > 1.001]
    r = r.drop_duplicates(["year", "modified_currency"])
    f = f.merge(r[["year", "modified_currency", "rate"]], on=["year", "modified_currency"], how="left")
    assert len(f) == n0, "a lookup join multiplied rows"
    f["year"] = f.year.astype(int)
    f["value"] = pd.to_numeric(f.flow, errors="coerce") * pd.to_numeric(f.unit, errors="coerce")
    f["gbp"] = f.value / f.rate
    f["direction"] = f.modified_export_import
    f["spegen"] = f.modified_special_general.fillna("")
    return f, conflicts


def pick(d):
    """One source, then one variant, per reporter-year-direction."""
    d = d.assign(rank=d.source_type.map(RANK).fillna(9),
                 variant=d.spegen + "|" + d.species_bullions)
    s = d.groupby(KEY + ["source"]).agg(rank=("rank", "min"), n=("partner_std", "nunique")).reset_index()
    s = s.sort_values(KEY + ["rank", "n", "source"], ascending=[True] * 3 + [True, False, True])
    d = d.merge(s.drop_duplicates(KEY)[KEY + ["source"]], on=KEY + ["source"])
    v = d.groupby(KEY + ["variant"]).agg(n=("partner_std", "nunique")).reset_index()
    v["spe"] = (~v.variant.str.startswith("Spe|")).astype(int)
    v["nob"] = v.variant.str.endswith("|S").astype(int)
    v = v.sort_values(KEY + ["n", "spe", "nob", "variant"], ascending=[True] * 3 + [False, True, True, True])
    v["vrank"] = v.groupby(KEY).cumcount()
    d = d.merge(v[KEY + ["variant", "vrank"]], on=KEY + ["variant"])
    # each partner takes the best variant in which it is listed, so no partner is lost
    return d[d.vrank == d.groupby(KEY + ["partner_std"]).vrank.transform("min")]


def collapse(d):
    k = KEY + ["partner_std"]
    o = d.groupby(k + ["partner"]).agg(n=("value", "size"), tr=("transport_type", "nunique"),
                                       nv=("value", "nunique")).reset_index()
    bad = o[(o.n > 1) & (o.nv > 1) & (o.tr < o.n)][k].drop_duplicates()
    exact = d.drop_duplicates(k + ["partner", "value", "transport_type"])  # exact repeats count once
    g = exact.groupby(k).agg(partner_type=("partner_type", "first"), source=("source", "first"),
                             source_type=("source_type", "first"), spegen=("spegen", "first"),
                             species=("species_bullions", "first"),
                             currency=("modified_currency", "first"), value=("value", "sum"),
                             gbp=("gbp", lambda s: s.sum(min_count=len(s))),
                             rows=("value", "size")).reset_index()
    g = g.merge(bad.assign(ambiguous=True), on=k, how="left")
    g["ambiguous"] = g.ambiguous.eq(True)
    lost = g[g.ambiguous].copy()
    g.loc[g.ambiguous, ["value", "gbp"]] = float("nan")
    return g, lost


def main():
    f, t = read_all()
    f, conflicts = join(f, t)
    assert f.reporter.notna().all() and f.partner_std.notna().all()
    japan_world = f[(f.reporter == "Japan") & (f.partner_std == "World") & f.value.notna()]
    ft = f[(f.world_trade_type == "total_federicotena") & (f.direction == "Imp")].groupby(["year", "reporter"]).gbp.max()
    ft.rename("gbp").rename_axis(["year", "entity"]).reset_index().to_csv(PROC / "ricardo_ft_imports.csv", index=False)
    drop = {}
    d = f
    for why, keep in [
        ("not import/export (re-trade, blank)", lambda x: x.direction.isin(["Imp", "Exp"])),
        ("subtotal row", lambda x: ~x.partner_sum.astype(bool)),
        ("World or unidentified partner", lambda x: ~x.partner_std.str.startswith("World") & ~x.partner_std.str.contains(r"NA$")),
        ("blank flow", lambda x: x.value.notna()),
        ("reporter = partner", lambda x: x.reporter != x.partner_std),
    ]:
        m = keep(d)
        drop[why] = int((~m).sum())
        d = d[m]
    # Gowa-Hicks Japan imports mix colonies into foreign trade (and mis-scale them from 1935)
    m = ((d.reporter == "Japan") & d.source.str.startswith("Gowa") & (d.direction == "Imp")
         & d.partner_std.isin(["Korea (Chosen)", "Republic of China (Taiwan) (Formosa)"]))
    drop["Gowa-Hicks Japan imports from Korea/Taiwan"] = int(m.sum())
    d = d[~m]
    n_before = len(d)
    d = pick(d)
    drop["other source or variant for same reporter-year-direction"] = n_before - len(d)
    g, lost = collapse(d)
    # combined partners
    parts = t["RICentities_groups"].groupby("RICname_group").RICname_part.apply(set).to_dict()
    listed = g.groupby(KEY).partner_std.agg(set).to_dict()
    g["is_group"] = g.partner_type.eq("group")
    g["group_overlap"] = [bool(a and parts.get(p, set()) & listed[(y, r, x)])
                          for a, p, y, r, x in zip(g.is_group, g.partner_std, g.year, g.reporter, g.direction)]
    g.to_csv(PROC / "ricardo_flows_1900_1938_large.csv", index=False)
    lost.to_csv(OUT / "ricardo_ambiguous_duplicates.csv", index=False)
    conflicts.to_csv(OUT / "ricardo_rate_conflicts.csv")

    # Japan yen totals: Annual Return, else League of Nations, else Gowa-Hicks. Never Statistical
    # Abstract (mixes in colonies) and never a sum of partners.
    w = japan_world[japan_world.source.str.contains("AnnualReturnOfTheForeignTrade|StatistiquesDuCommerceExt|morandumSurLeCommerce|GowaJRHicks")
                    & japan_world.modified_currency.str.contains("yen") & japan_world.direction.isin(["Imp", "Exp"])].copy()
    w["pref"] = w.source.map(lambda s: 0 if s.startswith("AnnualReturn") else 2 if s.startswith("Gowa") else 1)
    w = w[~w.apply(lambda r: (r.year, r.direction) in BAD_TOTALS and r.pref != 1, axis=1)]
    w = w.sort_values(["year", "direction", "pref"]).drop_duplicates(["year", "direction"])
    ps = g[g.reporter == "Japan"].groupby(["year", "direction"]).agg(partner_sum=("value", "sum"), partner_source=("source", "first")).reset_index()
    idx = pd.MultiIndex.from_product([range(1900, 1938), ["Exp", "Imp"]], names=["year", "direction"]).to_frame(index=False)
    tot = idx.merge(w[["year", "direction", "value", "source"]].rename(columns={"value": "total_yen"}), how="left").merge(ps, how="left")
    tot["partner_sum_over_total"] = (tot.partner_sum / tot.total_yen).round(3)
    tot.to_csv(PROC / "ricardo_japan_yen_totals.csv", index=False)

    rows = []
    for y in BENCH:
        a = g[(g.year == y) & (g.direction == "Imp")]
        e = ft[y]
        s = set(a.reporter)
        single = a[a.partner_type == "GPH_entity"].gbp.sum()
        rows.append({"year": y, "import_reporters": len(s),
                     "pct_FT_world_imports_by_reporters": round(100 * e[e.index.isin(s)].sum() / e.sum(), 1),
                     "pct_value_single_entity": round(100 * single / a.gbp.sum(), 1),
                     "pct_value_groups": round(100 * a[a.is_group].gbp.sum() / a.gbp.sum(), 1),
                     "pct_value_overlapping_groups": round(100 * a[a.group_overlap].gbp.sum() / a.gbp.sum(), 1),
                     "ambiguous_cells": int(a.ambiguous.sum()), "no_rate_cells": int((a.gbp.isna() & ~a.ambiguous).sum())})
    cov = pd.DataFrame(rows)
    cov.to_csv(OUT / "ricardo_coverage_benchmarks.csv", index=False)
    # yearbook validation (Table 138 constants, thousand yen, same as script 01)
    yb = {"Imp": {1930: 1546051, 1929: 2216240, 1928: 2196315, 1927: 2179154, 1926: 2377484},
          "Exp": {1930: 1469852, 1929: 2148619, 1928: 1971955, 1927: 1992317, 1926: 2044728}}
    T = tot.set_index(["year", "direction"]).total_yen
    diffs = [abs(T[(y, x)] / 1000 - v) for x, c in yb.items() for y, v in c.items()]
    miss = tot[tot.total_yen.isna()][["year", "direction"]].values.tolist()
    off = tot[(tot.partner_sum_over_total - 1).abs() > 0.02][["year", "direction", "partner_sum_over_total"]].values.tolist()
    md = ["# RICardo checkpoint (generated by scripts/02_clean_ricardo.py)", "",
          f"Rows 1900-1938: {len(f)}. Clean flows: {len(g)}.", "", "Rows removed:"]
    md += [f"- {k}: {v}" for k, v in drop.items()]
    md += ["", "## Benchmark coverage (imports)", "```", cov.to_string(index=False), "```", "",
           f"Yearbook Table 138 check, 10 totals 1926-30: largest difference {max(diffs):.2f} thousand yen.",
           f"Japan totals missing 1900-37: {miss}", f"Partner sum differs >2% from total: {off}",
           f"Currency-years with conflicting rates: {len(conflicts)}; ambiguous cells blanked: {len(lost)} "
           f"({100 * lost.gbp.sum() / g.gbp.sum():.2f}% of value)"]
    (OUT / "checkpoint_ricardo.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
