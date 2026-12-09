"""
04_network.py - world trade network and communities, 1913/1923/1928/1933 (Phase 4C).

Each function is one step, so it can be one notebook cell.
1 load_flows    cleaned RICardo flows; localities and combined partners resolved (resolve_names);
                reporters that disagree >3x with their partners dropped (suspect_reporters)
2 add_colonies  our own Taiwan and Korea files replace RICardo rows between a colony and
                the partners those files name
3 one_value     for each exporter -> importer pair keep the importer's report, otherwise
                the exporter's
4 build_graph   undirected; edge weight = trade both ways, in pounds
5 communities   Louvain, 100 seeds (0-99). Louvain is partly random, so we report how OFTEN
                two countries share a community rather than trusting one run. The single
                "example" partition is the run with the highest modularity.
6 COW check     same method on COW sovereign states, 1923/1928/1933 (not 1913, decision 18)
"""
from pathlib import Path
import tarfile
import unicodedata

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT, FIG = ROOT / "data/processed", ROOT / "outputs", ROOT / "outputs/figures"
YEARS, SEEDS = [1913, 1923, 1928, 1933], range(100)
JP, KR, TW = "Japan", "Korea", "Taiwan"
# one name per place; combined reporters that stand for one customs area get one node
SAME = {"Korea (Chosen)": KR, "Republic of China (Taiwan) (Formosa)": TW, "Kwangtung Territory": "Kwantung",
        "Dalian": "Kwantung", "Manchuria": "Manchukuo", "People's Republic of China (China)": "China",
        "Germany (Zollverein)": "Germany", "Indonesia (Dutch East Indies)": "Dutch East Indies",
        "Canada (Province of Canada)": "Canada", "Argentina (La Plata)": "Argentina", "Russia (USSR)": "USSR/Russia",
        "Egypt Arab Republic (Egypt)": "Egypt", "Belgium & Luxemburg": "Belgium", "Thailand (Siam)": "Siam",
        "Malaysia (British Malaya)": "British Malaya", "Straits Settlements": "British Malaya", "Singapore": "British Malaya",
        "Sri Lanka (Ceylon)": "Ceylon", "United States of America": "United States", "Turkey (Ottoman Empire)": "Turkey",
        "Danzig (Free City of Danzig) & Poland": "Poland", "Myanmar (Burma)": "India"}
for _n in ("Prussia", "Hamburg", "Bremen", "Mecklenburg Schwerin"):
    SAME[_n] = "Germany"
for _n in ("New South Wales", "Victoria", "Queensland", "South Australia", "Western Australia", "Tasmania"):
    SAME[_n] = "Australia"
for _n in ("Federated Malay States", "Penang", "Johore", "Malacca", "Perak", "Selangore", "Malaysia (British Malaya) (other)"):
    SAME[_n] = "British Malaya"
AH = {"Austria", "Hungary", "Bosnia-Herzegovina", "Trieste", "Austria-Hungary (Austrian Empire)"}
WHOLE = {"India", "Germany (Zollverein)", "Australia", "Malaysia (British Malaya)", "Austria-Hungary (Austrian Empire)",
         "Kwangtung Territory", "Belgium & Luxemburg"}
PARTS = {n for n, c in SAME.items() if n not in WHOLE}
# Taiwan files: match on the Japanese name (the English one has typos); others are left out
TWN = {"中国": "China", "アメリカ": "United States", "蘭領インド": "Dutch East Indies", "満州国": "Manchukuo", "ドイツ": "Germany",
       "香港": "Hong Kong", "英領インド": "India", "イギリス": "United Kingdom", "関東州": "Kwantung", "タイ": "Siam",
       "フランス": "France", "仏領インドシナ": "French Indochina", "オーストラリア": "Australia", "フィリピン": "Philippines",
       "英領マレイ": "British Malaya", "カナダ": "Canada", "イタリア": "Italy", "オランダ": "Netherlands", "ペルシャ": "Iran (Persia)"}
KRN = {1: JP, 2: "Manchukuo", 3: "China", 8: "United Kingdom", 9: "Germany", 10: "France", 12: "United States"}
FOCUS = [JP, KR, TW, "Kwantung", "Manchukuo", "China", "Hong Kong", "India", "British Malaya", "Dutch East Indies",
         "Philippines", "Siam", "Australia", "Canada", "United Kingdom", "United States", "Germany", "France"]


def suspect_reporters(g, cut=3):
    """Reporter-years whose own figures are >3x or <1/3 of what their partners report for the
    same trade (median over >=5 flows of at least 200,000 pounds). Cause found for Hong Kong
    1933 and Romania 1923: wrong exchange rate in RICardo. Their own reports are dropped;
    partners' reports of the same trade remain. No rate is corrected by us."""
    i = g[g.direction == "Imp"][["year", "reporter", "partner_std", "gbp"]].set_axis(["year", "dst", "src", "gi"], axis=1)
    x = g[g.direction == "Exp"][["year", "reporter", "partner_std", "gbp"]].set_axis(["year", "src", "dst", "gx"], axis=1)
    m = i.merge(x, on=["year", "src", "dst"])
    m = m[(m[["gi", "gx"]].max(axis=1)) > 2e5]
    r = pd.concat([m.assign(rep=m.dst, f=m.gi / m.gx), m.assign(rep=m.src, f=m.gx / m.gi)])
    r = r.groupby(["year", "rep"]).f.agg(["median", "size"]).reset_index()
    return r[(r["size"] >= 5) & ((r["median"] > cut) | (r["median"] < 1 / cut))]




def resolve_names(g, dominant=.8):
    """Give localities and combined partners one node.
    - locality ("Java", "United States of America (Atlantic Coast)") -> RICardo's parent_entity
    - combined partner ("India & Myanmar (Burma)") -> its biggest member, only if that member has
      more than 80% of the members' estimated world imports that year (Federico-Tena, RICardo);
      otherwise it stays out. Nothing is split."""
    with tarfile.open(ROOT / "data/raw/ricardo_data-2026.08.tar.gz") as t:
        rd = lambda n: pd.read_csv(t.extractfile(f"ricardo_data-2026.08/data/{n}.csv"), dtype=str, keep_default_na=False)
        ent, grp = rd("RICentities"), rd("RICentities_groups")
    parent = {a: b for a, b in zip(ent.RICname, ent.parent_entity) if b}
    kind = dict(zip(ent.RICname, ent.type))
    members = grp.groupby("RICname_group").RICname_part.apply(list).to_dict()
    ft = pd.read_csv(PROC / "ricardo_ft_imports.csv").set_index(["year", "entity"]).gbp.to_dict()
    used = {}
    def one(y, n):
        if n in SAME or kind.get(n) == "GPH_entity":
            return n
        if kind.get(n) == "locality":
            return parent.get(n)
        if n in members:
            ms = [parent.get(m, m) for m in members[n]]
            v = {m: ft.get((y, m), 0) for m in set(ms)}
            if sum(v.values()) > 0:
                top = max(v, key=v.get)
                if v[top] / sum(v.values()) > dominant:
                    used[(y, n)] = (top, round(v[top] / sum(v.values()), 3))
                    return top
        return None
    g["p1"] = [one(y, n) for y, n in zip(g.year, g.partner_std)]
    return g, pd.DataFrame([(y, n, *v) for (y, n), v in used.items()], columns=["year", "combined_partner", "assigned_to", "dominant_share"])


def load_flows(cut=3, dominant=.8, save=True):
    g = pd.read_csv(PROC / "ricardo_flows_1900_1938_large.csv", low_memory=False)
    g = g[g.year.isin(YEARS) & (g.gbp > 0)].copy()
    bad = suspect_reporters(g, cut)
    if save:
        bad.round(2).to_csv(OUT / "network_suspect_reporters.csv", index=False)
    drop = set(zip(bad.year, bad.rep))
    g = g[[(y, r) not in drop for y, r in zip(g.year, g.reporter)]]
    n0 = g.gbp.sum()
    g, assigned = resolve_names(g, dominant)
    if save:
        assigned.to_csv(OUT / "network_combined_partners.csv", index=False)
    out = g[g.p1.isna()]
    print(f"value left out (unassignable partners): {100 * out.gbp.sum() / n0:.1f}%; combined partners assigned: {len(assigned)}")
    g = g[g.p1.notna()].copy()
    g["r"], g["p"] = g.reporter.replace(SAME), g.p1.replace(SAME)
    ah = g.year.eq(1913)  # Austria and Hungary are one customs area in 1913 only
    for c in ("r", "p"):
        g.loc[ah & g[c].isin(AH), c] = "Austria-Hungary"
    g = g[g.r != g.p]
    # a report that lists the whole country AND its parts: use the whole only; otherwise add parts
    # (also drops "Java" etc. if the same report already lists the whole country)
    whole = g.partner_std.isin(WHOLE) | (g.partner_std == g.p1) & ~g.partner_std.isin(PARTS)
    k = ["year", "reporter", "r", "p", "direction"]
    g = g[whole | ~whole.groupby([g[c] for c in k]).transform("any")]
    g = g.groupby(k).gbp.sum().reset_index()
    # several reporters for one node (Straits + Malay States): largest, never the sum
    return g.groupby(["year", "r", "p", "direction"]).gbp.max().reset_index().rename(columns={"r": "reporter", "p": "partner"})


def yen_rates():
    g = pd.read_csv(PROC / "ricardo_flows_1900_1938_large.csv", low_memory=False)
    j = g[(g.reporter == "Japan") & g.currency.str.contains("yen", na=False) & (g.value > 0) & g.year.isin(YEARS)]
    return (j.value / j.gbp).groupby(j.year).median()


def add_colonies(f):
    import openpyxl
    rate, rows = yen_rates(), []
    c = pd.read_csv(PROC / "colony_japan_flows.csv")   # Taiwan-Japan only; Korea comes from its sheets
    for r in c[c.year.isin(YEARS) & (c.colony == "Taiwan")].itertuples():  # direction is Japan's -> flip to Taiwan's
        rows.append((r.year, TW, JP, "Exp" if r.direction == "Imp" else "Imp", r.value_yen / rate[r.year]))
    t = pd.read_csv(PROC / "taiwan_foreign_by_country.csv")
    t = t[t.year.isin(YEARS)]
    t["partner"] = t.country.map(lambda s: TWN.get(unicodedata.normalize("NFKC", s).split(" ")[0]))
    for r in t[t.partner.notna() & (t.value_yen > 0)].itertuples():
        rows.append((r.year, TW, r.partner, r.direction, r.value_yen / rate[r.year]))
    wb = openpyxl.load_workbook(ROOT / "data/raw/ashstat_korea_chapter06_6_3.xlsx", data_only=True)
    for sheet, d in (("CD6.3.1", "Exp"), ("CD6.3.2", "Imp")):
        for r in wb[sheet].iter_rows(values_only=True):
            y = str(r[0]).strip()
            if y.isdigit() and int(y) in YEARS:
                for i, p in KRN.items():
                    if isinstance(r[i], (int, float)) and r[i] > 0:
                        rows.append((int(y), KR, p, d, r[i] * 1000 / rate[int(y)]))
    n = pd.DataFrame(rows, columns=["year", "reporter", "partner", "direction", "gbp"])
    n = n.groupby(["year", "reporter", "partner", "direction"]).gbp.sum().reset_index()
    pairs = set(zip(n.year, n.reporter, n.partner))
    old = [((y, a, b) in pairs) or ((y, b, a) in pairs) for y, a, b in zip(f.year, f.reporter, f.partner)]
    return pd.concat([f[~pd.Series(old, index=f.index)], n], ignore_index=True)


def one_value(f):
    i = f[f.direction == "Imp"].rename(columns={"partner": "src", "reporter": "dst"})
    x = f[f.direction == "Exp"].rename(columns={"reporter": "src", "partner": "dst"})
    a = pd.concat([i.assign(p=0), x.assign(p=1)]).sort_values("p")
    return a.drop_duplicates(["year", "src", "dst"])[["year", "src", "dst", "gbp"]]


def build_graph(flows, y):
    G = nx.Graph()
    for r in flows[flows.year == y].itertuples():
        w = G.get_edge_data(r.src, r.dst, {"weight": 0})["weight"]
        G.add_edge(r.src, r.dst, weight=w + r.gbp / 1e6)
    return G


def communities(G, resolution=1.0):
    runs = [nx.community.louvain_communities(G, weight="weight", seed=s, resolution=resolution) for s in SEEDS]
    q = [nx.community.modularity(G, r, weight="weight") for r in runs]
    return runs, q, runs[max(range(len(q)), key=q.__getitem__)]


def together(runs, a, b):
    return sum(any(a in c and b in c for c in r) for r in runs) / len(runs)


RING_COL = {JP: "#d62728", "United Kingdom": "#4c8bf5", "United States": "#2ca02c", "Germany": "#9467bd", "France": "#e7ba52"}
SHORT = {"United Kingdom": "UK", "United States": "US", "Dutch East Indies": "D.E. Indies", "Algeria (Regency of Algiers)": "Algeria"}


def draw_ring(ax, G, best, y):
    """Same drawing as the notebook's Figure 4: the 22 largest traders plus Japan's empire on a
    ring, grouped by community (Japan's first), colored by the anchor country in that community."""
    of = {n: i for i, c in enumerate(best) for n in c}
    def color(n):
        a = [k for k in RING_COL if k in of and of[k] == of[n]]
        return "#8c564b" if {JP, "United States"} <= set(a) else RING_COL[a[0]] if a else "#bbbbbb"
    show = sorted(G, key=lambda n: -G.degree(n, weight="weight"))[:22]
    show += [n for n in (JP, KR, TW, "Kwantung", "Manchukuo", "China") if n in G and n not in show]
    H = G.subgraph(show)
    order = sorted(show, key=lambda n: (of[n] != of[JP], of[n], -G.degree(n, weight="weight")))
    pos = nx.circular_layout(order)
    nx.draw_networkx_edges(H, pos, ax=ax, alpha=.25, width=[.02 * w["weight"] ** .8 for *_, w in H.edges(data=True)])
    nx.draw_networkx_nodes(H, pos, ax=ax, node_size=[10 * G.degree(n, weight="weight") ** .5 + 20 for n in H],
                           node_color=[color(n) for n in H])
    for n in H:
        (px, py), name = pos[n], SHORT.get(n, "Manchuria" if n == "Manchukuo" and y < 1932 else n)
        ax.text(1.12 * px, 1.12 * py, name, fontsize=9, ha="left" if px > .1 else "right" if px < -.1 else "center", va="center")
    ax.set_title(str(y)); ax.axis("off"); ax.set_xlim(-1.75, 1.75); ax.set_ylim(-1.35, 1.35)


def main():
    flows = one_value(add_colonies(load_flows()))
    flows.to_csv(PROC / "network_edges.csv", index=False)
    summ, mem, co, res = [], [], [], []
    fig, axs = plt.subplots(2, 2, figsize=(17, 14))
    for ax, y in zip(axs.flat, YEARS):
        G = build_graph(flows, y)
        runs, q, best = communities(G)
        of = {n: i for i, c in enumerate(sorted(best, key=len, reverse=True)) for n in c}
        summ.append({"year": y, "nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
                     "trade_gbp_m": round(G.size("weight")), "modularity_best": round(max(q), 3),
                     "modularity_min": round(min(q), 3), "communities_best": len(best),
                     "japan_group_top": ", ".join(sorted((c for c in next(c for c in best if JP in c)),
                                                  key=lambda n: -G.degree(n, weight="weight"))[:14])})
        mem += [{"year": y, "node": n, "community": i, "trade_gbp_m": round(G.degree(n, weight="weight"), 2)} for n, i in of.items()]
        for b in FOCUS[1:]:
            for a in (JP, "United Kingdom", "United States", "Germany"):
                if a in G and b in G and a != b:
                    co.append({"year": y, "anchor": a, "node": b, "share_of_runs_together": together(runs, a, b)})
        for rs in (0.8, 1.0, 1.2, 1.5):
            rr, _, _ = communities(G, rs)
            res += [{"year": y, "resolution": rs, "node": b, "with_japan": together(rr, JP, b),
                     "n_communities": sum(map(len, rr)) / len(rr)}
                    for b in (KR, TW, "Kwantung", "China", "United States", "United Kingdom", "Germany", "India") if b in G]
        draw_ring(ax, G, best, y)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=c, label=f"{k}'s community") for k, c in RING_COL.items()]
               + [Patch(color="#8c564b", label="Japan and US together")], loc="lower center", ncol=6)
    fig.suptitle("Figure 4. Largest traders and Japan's empire, colored by best run (ring grouped by community)")
    fig.savefig(FIG / "fig4_networks.png", dpi=150, bbox_inches="tight"); plt.close(fig)
    S, C, R = pd.DataFrame(summ), pd.DataFrame(co), pd.DataFrame(res)
    S.to_csv(OUT / "network_summary.csv", index=False)
    pd.DataFrame(mem).to_csv(OUT / "network_membership.csv", index=False)
    C.to_csv(OUT / "network_together.csv", index=False)
    R.to_csv(OUT / "network_resolution_check.csv", index=False)
    print(S.to_string())
    print(C.pivot_table(index=["anchor", "node"], columns="year", values="share_of_runs_together").round(2).to_string())
    print(R.pivot_table(index=["node", "resolution"], columns="year", values="with_japan").round(2).to_string())
    # 6. COW comparison
    d = pd.read_csv(PROC / "cow_dyadic_1895_1940.csv", low_memory=False)
    out = []
    for y in (1923, 1928, 1933):
        G = nx.Graph()
        for r in d[d.year == y].itertuples():
            w = sum(v for v in (r.flow1, r.flow2) if pd.notna(v))
            if w > 0:
                G.add_edge(r.importer1, r.importer2, weight=w)
        runs, q, best = communities(G)
        out.append({"year": y, "nodes": len(G), "modularity": round(max(q), 3), "sizes_best_run": sorted(map(len, best))[::-1],
                    **{f"JP+{b}": together(runs, "Japan", b) for b in ("China", "United States of America", "United Kingdom", "Germany") if b in G}})
    pd.DataFrame(out).to_csv(OUT / "network_cow_comparison.csv", index=False)
    print(pd.DataFrame(out).to_string())


if __name__ == "__main__":
    main()
