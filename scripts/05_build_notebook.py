"""
05_build_notebook.py - creates the report notebook ONCE.
It refuses to run if the notebook exists, so it can never overwrite my writing.
Later changes are edits to single cells in the notebook itself.
"""
from pathlib import Path
import sys

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks" / "empire_by_design_or_default.ipynb"
cells = []


def md(text, tag):
    c = nbf.v4.new_markdown_cell(text.strip())
    c.metadata["tags"] = [tag]
    cells.append(c)


def head(t):
    md(t, "heading")


def writing(title, *qs):
    md(f"**✍️ {title}**\n\n*(write here, then delete these questions)*\n\n" + "\n".join(f"- {q}" for q in qs), "prose")


def note(t):
    md("> **Process note.** " + t, "process-note")


def limit(t):
    md("> **Check / limit.** " + t, "limit")


def code(t):
    cells.append(nbf.v4.new_code_cell(t.strip()))


# ------------------------------------------------------------------ 0-2
head("# Empire by Design or by Default?\n## Japan's Turn Toward Its Colonies in World Trade, 1900–1937\n\nLuke Swiggett · HIST 280 (Data and History) · Denison University")
writing("Abstract (write last)", "Question, data, method, main finding, main limit: one sentence each.")
head("## 1. Introduction")
writing("Introduction", "What is the question, and why does it matter?", "What is your answer, in one or two sentences (thesis)?", "How does the report get there?")
head("## 2. The historians' debate")
writing("Debate", "What does the long-term-project view claim (Schiltz)?", "What does the later, reactive view claim (Ayuso-Díaz and Tena-Junguito)?", "What does the never-fully-closed view claim (Okubo)?", "What would each expect to see in trade data?")
writing("Definitions", "What counts as a 'turn toward the empire', and why shares rather than levels?", "Why keep a fixed core empire (Taiwan + Korea) apart from the expanding one?")

# ------------------------------------------------------------------ 3
head("## 3. Data and Data Biography")
code('''
from pathlib import Path
import importlib.util
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
from IPython.display import display, Markdown

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "CLAUDE.md").exists())
PROC, OUT = ROOT / "data/processed", ROOT / "outputs"

# reuse the project's network functions instead of copying them
spec = importlib.util.spec_from_file_location("net", ROOT / "scripts/04_network.py")
net = importlib.util.module_from_spec(spec)
spec.loader.exec_module(net)
%matplotlib inline
''')
head("### 3.1 Sources")
code('''
sources = pd.DataFrame([
    ["RICardo 2026.08", "Bilateral trade with colonies as separate entities; Japan's Annual Returns", "many currencies, converted to pounds", "world network; Japan's yen totals"],
    ["Returns of the Trade of Taiwan (taiwan_008/009)", "Taiwan to/from Japan, yearly totals", "yen", "empire share"],
    ["Taiwan by country (taiwan_001/002)", "Taiwan's foreign trade, 1903-1938 every 5 years", "yen", "network"],
    ["ASHSTAT Korea ch. 6.3", "Korea's trade by partner", "thousand yen", "empire share; network"],
    ["Statistical Yearbook of Imperial Japan 1931, Table 138", "Japan proper's trade by country, 1926-30", "thousand yen", "checking"],
    ["COW Trade 4.0", "Sovereign states only", "million USD", "secondary comparison"],
], columns=["Source", "Contents", "Unit", "Used for"])
display(sources.style.hide(axis="index"))
''')
writing("Sources", "Who made each source, when, and for whom?", "What did they choose to count?")
head("### 3.2 Japan's trade totals in yen")
note("Input `data/processed/ricardo_japan_yen_totals.csv`, made by `scripts/02_clean_ricardo.py` (decisions 17–22). The cell compares the totals with the 1931 yearbook and lists the gaps.")
code('''
tot = pd.read_csv(PROC / "ricardo_japan_yen_totals.csv")
yearbook = {"Imp": {1930: 1546051, 1929: 2216240, 1928: 2196315, 1927: 2179154, 1926: 2377484},
            "Exp": {1930: 1469852, 1929: 2148619, 1928: 1971955, 1927: 1992317, 1926: 2044728}}  # thousand yen, Table 138
T = tot.set_index(["year", "direction"]).total_yen
check = pd.DataFrame([(y, d, v, T[(y, d)] / 1000) for d, x in yearbook.items() for y, v in x.items()],
                     columns=["year", "direction", "yearbook (1,000 yen)", "RICardo (1,000 yen)"])
check["difference"] = (check.iloc[:, 3] - check.iloc[:, 2]).round(2)
display(check.sort_values(["direction", "year"]).style.hide(axis="index").format({"RICardo (1,000 yen)": "{:,.1f}", "yearbook (1,000 yen)": "{:,}"}))
print("Missing totals:", tot[tot.total_yen.isna()][["year", "direction"]].values.tolist())
''')
limit("1917 exports and 1922–23 imports have no usable total, so their shares are blank. Yearbook values were read from a page image; the spot-check is yours.")
writing("Building the yen series", "Why use yen shares instead of converting to dollars?", "Why leave gaps rather than add up partners?")
head("### 3.3 Colonial files")
note("`scripts/03_empire_share.py`. Each Taiwan country block ends with a printed total; the items are checked against it (decision 25). The second table compares Taiwan's totals with RICardo.")
code('''
t = pd.read_csv(PROC / "taiwan_foreign_by_country.csv")
bad = pd.read_csv(OUT / "check_taiwan_items_vs_totals.csv")
print(f"{len(t)} country blocks; {len(bad)} where items differ from the printed total by more than 2 yen")
display(bad)
display(pd.read_csv(OUT / "check_taiwan_foreign_vs_ricardo.csv").style.hide(axis="index"))
''')
limit("Korea's file separates only seven partners (Japan, Manchuria, China, US, UK, Germany, France). Regional lumps are not split (decision 27).")
writing("Colonial data", "Why were colonies missing from 'world' trade data?", "How did you build this part, and how do you know it is right?")
head("### 3.4 Why RICardo instead of only COW")
note("`outputs/ricardo_coverage_benchmarks.csv` and decisions 17–18. COW covers sovereign states, and its 1913 Japan import dyads imply 1.21 yen/$ against 2.01 in its own national total.")
code('''
display(pd.read_csv(OUT / "ricardo_coverage_benchmarks.csv").style.hide(axis="index").format(precision=1))
''')
writing("Choosing the source", "The brief asked for a COW network. What did you change, and why?", "What is lost by the change?")
head("### 3.5 Errors found and fixed")
note("Decisions 25, 28–30. The table lists reporter-years dropped because their figures differ more than 3x from their partners' (`scripts/04_network.py`).")
code('''
display(pd.read_csv(OUT / "network_suspect_reporters.csv").style.hide(axis="index").format(precision=2))
c = pd.read_csv(OUT / "network_combined_partners.csv")
print(len(c), "combined partner names assigned to a dominant member, e.g.")
display(c[c.combined_partner.isin(["India & Myanmar (Burma)", "Channel Is. & United Kingdom"])].style.hide(axis="index"))
''')
writing("Errors and what they taught you", "How were the Hong Kong 1933, Romania 1923 and Taiwan (3x) errors found?", "How did dropping combined names produce a false result for India in 1933?", "What does this say about trusting a plausible-looking network?")
head("### 3.6 Data Biography")
writing("Data Biography narrative", "Use the log below: which decisions changed results most?", "Which alternative would a critic prefer, and why did you reject it?")
code('''
text = (ROOT / "docs/data_biography.md").read_text()
rows = [r for r in text.splitlines() if r.startswith("| ") and r[2:3].isdigit()]
log = pd.DataFrame([[x.strip() for x in r.strip("|").split("|")][:6] for r in rows], columns=["#", "Date", "Phase", "Decision", "Why", "Rejected"])
pd.set_option("display.max_colwidth", None)
display(log[["#", "Phase", "Decision", "Why", "Rejected"]].style.hide(axis="index"))
''')
head("### 3.7 Silences")
writing("Silences", "What does calling this 'trade' hide about colonial rule?", "What is missing: quantities, smuggling, Sakhalin, the Mandate, people?")

# ------------------------------------------------------------------ 4
head("## 4. Methods")
code('''
cl = (ROOT / "CLAUDE.md").read_text()
part = cl.split("## Cause tests")[1].split("## ")[0]
display(Markdown("**Predictions, set before looking at results**\\n\\n" + part[part.index("| Cause"):]))
''')
writing("Shares", "How is the empire share built, in plain words?", "Why track exports and imports separately?")
writing("Network and community detection", "What are the nodes, links and weights?", "What does Louvain do, and why run it 100 times?", "What does modularity of 0.20–0.25 mean?")

# ------------------------------------------------------------------ 5
head("## 5. Results")
head("### 5.1 Empire share, 1900–1937")
writing("Why this test", "What would gradual policy look like? What would a post-1929 reaction look like?")
note("Input `data/processed/empire_share.csv` (`scripts/03_empire_share.py`). Share = (Taiwan + Korea) ÷ (foreign total − Korea row in Japan's return + Taiwan + Korea). Computed again here from the yen columns (decision 23).")
code('''
d = pd.read_csv(PROC / "empire_share.csv")
d["core_check"] = 100 * (d.Taiwan + d.Korea) / (d.foreign_total - d.korea_in_return.fillna(0) + d.Taiwan + d.Korea)
two = d[d.direction != "Total"]
assert ((two.core_check - two.core_pct).abs().dropna() < 1e-9).all()
DIR = {"Exp": "Exports", "Imp": "Imports"}
def ser(x, col):  # reindex keeps gaps as gaps
    return d[d.direction == x].set_index("year")[col].reindex(range(1900, 1938))
def style(ax, title, legend=True):
    ax.set_title(title, loc="left"); ax.set_ylim(0); ax.axvline(1929, color="grey", ls=":", lw=1)
    ax.grid(axis="y", alpha=.3)
    if legend: ax.legend(frameon=False)
fig, ax = plt.subplots(figsize=(8, 4.5))
for x, col in (("Exp", "#1f77b4"), ("Imp", "#d62728")):
    ax.plot(ser(x, "core_pct"), marker=".", color=col, label=DIR[x])
ax.set_ylabel("% of Japan's exports or imports (incl. colonies)")
style(ax, "Figure 1. Taiwan + Korea share of Japan's trade"); plt.show()
key = [1900, 1905, 1910, 1913, 1918, 1920, 1924, 1928, 1929, 1931, 1933, 1935, 1937]
display(two[two.year.isin(key)].pivot(index="year", columns="direction", values=["core_pct", "wide_pct"]).round(1))
''')
limit("Gaps: 1917 exports, 1922–23 imports. A share also rises when other trade shrinks, which matters for 1930–31.")
writing("What it shows", "Describe shape, speed, timing, exports vs. imports.", "How much of the rise came before 1929?")
writing("What it means for the argument", "Which causes does this support, and which can it not tell apart?")
head("### 5.2 Core and wide empire: conquest")
writing("Why this test", "Why does the gap between the two lines measure conquest?")
note("Wide = core + Kwantung (from 1907) + Manchukuo/Manchuria (from 1932), decision 24.")
code('''
fig, axs = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
for ax, x in zip(axs, DIR):
    ax.plot(ser(x, "core_pct"), label="Core: Taiwan + Korea"); ax.plot(ser(x, "wide_pct"), label="+ Kwantung, Manchukuo")
    ax.axvline(1932, color="red", ls="--", lw=.8); style(ax, DIR[x])
axs[0].set_ylabel("% of exports or imports"); fig.suptitle("Figure 2. Core and wide empire"); plt.show()
''')
limit("Manchukuo is a separate line only from 1932; some of that trade was counted under China before, so part of the jump may be relabelling (not yet tested). Wide shares leave out Sakhalin and the Mandate. Some Kwantung import rows are filed as 'Dalian'; only 1930 is checked against the yearbook.")
writing("What it shows", "Compare exports with imports after 1931.")
writing("What it means for the argument", "How much weight can conquest carry, given the relabelling problem?")
head("### 5.3 Other partners: Western exclusion")
writing("Why this test", "What order of events would exclusion predict?")
code('''
fig, axs = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
for ax, x in zip(axs, DIR):
    for col, name in (("us_pct", "United States"), ("uk_pct", "United Kingdom"), ("china_pct", "China"), ("core_pct", "Core empire")):
        ax.plot(ser(x, col), label=name)
    style(ax, DIR[x], legend=False)
axs[0].set_ylabel("% of exports or imports"); fig.suptitle("Figure 3. Main partners")
fig.legend(*axs[0].get_legend_handles_labels(), loc="lower center", ncol=4, frameon=False); fig.subplots_adjust(bottom=.16); plt.show()
display(two[two.year.between(1928, 1937)].pivot(index="year", columns="direction", values=["us_pct", "uk_pct", "core_pct"]).round(1))
''')
limit("UK means the United Kingdom only. British colonies are separate, so this is not the British Empire. The silk price collapse is not separated from tariffs.")
writing("What it shows", "Does US trade fall before, with, or after the empire share rises?")
writing("What it means for the argument", "Does the import side support the exclusion story?")
head("### 5.4 The world trade network")
writing("Why this test", "Why a whole-world network instead of a Japan-centered star?", "What would 'earlier' or 'same time as Britain and the US' imply?")
note("Input `data/processed/network_edges.csv` (`scripts/04_network.py`, decisions 28–31). The cell rebuilds the graphs and runs Louvain 100 times per year, using the script's own functions.")
code('''
edges = pd.read_csv(PROC / "network_edges.csv")
graphs = {y: net.build_graph(edges, y) for y in net.YEARS}
runs = {y: net.communities(G) for y, G in graphs.items()}
display(pd.DataFrame([{"year": y, "places": len(G), "links": G.number_of_edges(), "best modularity": round(max(runs[y][1]), 3),
                       "communities": len(runs[y][2])} for y, G in graphs.items()]).style.hide(axis="index").format(precision=3))
places = ["Korea", "Taiwan", "Kwantung", "Manchukuo", "China", "Hong Kong", "British Malaya", "Dutch East Indies", "India",
          "United States", "United Kingdom", "Germany", "France"]
tab = pd.DataFrame({y: {p: 100 * net.together(runs[y][0], "Japan", p) if p in G else float("nan") for p in places} for y, G in graphs.items()})
saved = pd.read_csv(OUT / "network_together.csv").query("anchor == 'Japan'").pivot(index="node", columns="year", values="share_of_runs_together") * 100
assert ((tab - saved.reindex(tab.index)).abs().max().max() < 1e-9)
print("% of 100 runs in which each place shares Japan's community")
display(tab.round(0))
''')
code('''
COL = {"Japan": "#d62728", "United Kingdom": "#4c8bf5", "United States": "#2ca02c", "Germany": "#9467bd", "France": "#e7ba52"}
SHORT = {"United Kingdom": "UK", "United States": "US", "Dutch East Indies": "D.E. Indies", "Algeria (Regency of Algiers)": "Algeria"}
fig, axs = plt.subplots(2, 2, figsize=(17, 14))
for ax, (y, G) in zip(axs.flat, graphs.items()):
    best = runs[y][2]; of = {n: i for i, c in enumerate(best) for n in c}
    def color(n):
        a = [k for k in COL if k in of and of[k] == of[n]]
        return "#8c564b" if {"Japan", "United States"} <= set(a) else COL[a[0]] if a else "#bbbbbb"
    show = sorted(G, key=lambda n: -G.degree(n, weight="weight"))[:22]
    show += [n for n in ("Japan", "Korea", "Taiwan", "Kwantung", "Manchukuo", "China") if n in G and n not in show]
    H = G.subgraph(show)
    order = sorted(show, key=lambda n: (of[n] != of["Japan"], of[n], -G.degree(n, weight="weight")))
    pos = nx.circular_layout(order)  # ring grouped by community; Japan's community first
    nx.draw_networkx_edges(H, pos, ax=ax, alpha=.25, width=[.02 * w["weight"] ** .8 for *_, w in H.edges(data=True)])
    nx.draw_networkx_nodes(H, pos, ax=ax, node_size=[10 * G.degree(n, weight="weight") ** .5 + 20 for n in H], node_color=[color(n) for n in H])
    for n in H:
        (px, py), name = pos[n], SHORT.get(n, "Manchuria" if n == "Manchukuo" and y < 1932 else n)
        ax.text(1.12 * px, 1.12 * py, name, fontsize=9, ha="left" if px > .1 else "right" if px < -.1 else "center", va="center")
    ax.set_title(str(y)); ax.axis("off"); ax.set_xlim(-1.75, 1.75); ax.set_ylim(-1.35, 1.35)
from matplotlib.patches import Patch
fig.legend(handles=[Patch(color=c, label=f"{k}'s community") for k, c in COL.items()] + [Patch(color="#8c564b", label="Japan and US together")], loc="lower center", ncol=6)
fig.suptitle("Figure 4. Largest traders and Japan's empire, colored by best run (ring grouped by community)"); plt.show()
''')
code('''
res = pd.read_csv(OUT / "network_resolution_check.csv")
print("% of runs with Japan, by Louvain resolution")
display((100 * res[res.node.isin(["Korea", "Taiwan", "China", "United States"])].pivot_table(index=["node", "resolution"], columns="year", values="with_japan")).round(0))
print("COW comparison (sovereign states only, not 1913)")
display(pd.read_csv(OUT / "network_cow_comparison.csv").style.hide(axis="index").format(precision=3))
''')
limit("Modularity is low (0.20–0.25). Japan and the US in 1933 depend on the resolution chosen. Places near each other trade more, so geography can explain a cluster. 1.3% of value could not be assigned. The 3x and 80% cutoffs have not been varied. Before 1932 the 'Manchukuo' node is Manchuria.")
writing("What it shows", "When is the East Asian cluster visible? Who is in it?", "What is stable across resolutions and what is not?", "How do Britain's and the US's clusters compare?")
writing("What it means for the argument", "Is this empire, geography, or both?", "What does 1933 say about a closed bloc?")
head("### 5.5 Tests not yet run")
md("> **NOT YET RUN:** food security (rice and sugar from ~1920), tariff integration across all goods, yen devaluation (export volumes after 1931). No conclusion may rest on them yet.", "limit")
head("### 5.6 Scorecard")
note("Evidence is filled from the results above. **The verdict column is my writing.**")
code('''
sc = pd.DataFrame([
    ["Food security", "Food imports rise from ~1920", "not yet run", ""],
    ["Tariff integration", "Early, gradual rise across all goods", "Core share rises before 1929 (Fig. 1); 'all goods' not yet run", ""],
    ["Western exclusion", "Break after 1930-32; US/UK fall first", "US export share falls; US import share does not (Fig. 3)", ""],
    ["Conquest", "Wide line jumps, core flat", "Export gap widens after 1931; imports do not; relabelling untested (Fig. 2)", ""],
    ["Yen devaluation", "Export volumes rise everywhere", "not yet run", ""],
    ["Other powers' blocs", "Same time = world; earlier = Japan", "East Asian cluster visible by 1913 (Sec. 5.4)", ""],
], columns=["Cause", "Prediction", "Evidence so far", "My verdict"])
display(sc.style.hide(axis="index"))
''')

# ------------------------------------------------------------------ 6-8
head("## 6. Discussion")
writing("Policy or reaction?", "How much of the turn is each, and for which years?", "What is the strongest counter-argument?")
writing("What the data cannot show", "Where do shares and clusters stop short of proving cause?")
head("## 7. Conclusion")
writing("Conclusion", "Answer the question. What would change your mind?")
head("## 8. References and AI use")
md("**Named in the project files; I still need to complete and check every entry**\n\n- Ayuso-Díaz and Tena-Junguito, \"Trade in the Shadow of Power\"\n- Barbieri and Keshk, COW Trade Data Set 4.0\n- Dedinger, Béatrice, and Paul Girard. 2017. \"Exploring trade globalization in the long run: The RICardo project.\" *Historical Methods* 50(1): 30–48. Dataset release used: 2026.08 (ODbL 1.0)\n- Mizoguchi, \"Foreign Trade in Taiwan and Korea under Japanese Rule,\" *Hitotsubashi Journal of Economics* 14(2), 1974\n- Okubo, CEPII paper on interwar blocs\n- Schiltz, *The Money Doctors from Japan*\n- ASHSTAT; Returns of the Trade of Taiwan; Statistical Yearbook of Imperial Japan 1931", "process-note")
writing("AI-use statement", "Facts to confirm: Claude wrote the Python scripts and this notebook's scaffold, process notes and limits, kept the decision log, and proposed sources and checks. The interpretation and prose are yours.", "Which example prompts will you include?", "How did you check the code and outputs yourself?")

if __name__ == "__main__":
    if NB.exists():
        sys.exit(f"{NB.name} already exists. Not overwriting my writing.")
    nb = nbf.v4.new_notebook(cells=cells)
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3 (Anaconda)", "language": "python"}
    nbf.write(nb, NB)
    print("wrote", NB, len(cells), "cells")
