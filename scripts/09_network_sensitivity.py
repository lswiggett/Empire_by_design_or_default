"""
09_network_sensitivity.py  -  do the network results depend on our two cutoffs?

In plain language
-----------------
Script 04 makes two judgment calls (decisions 28-29):
  cut       a reporter-year is dropped if its figures differ from its partners' by more
            than this factor (baseline 3x). Tried: 2x, 5x, and "no test" (nothing dropped).
  dominant  a combined partner ("India & Burma") goes whole to its biggest member if that
            member has more than this share of the members' imports (baseline 80%).
            Tried: 60%, 70%, 90%, and "never" (all combined partners left out, the
            alternative decision 29 rejected).
Each variant rebuilds the network from scratch (script 04's own functions) and reruns
Louvain with the same 100 seeds. If a result changes between variants, it is fragile.
Everything else (resolution 1.0, years, colonies) is held fixed.

Output: outputs/network_sensitivity.csv (one row per variant, year, place),
outputs/network_sensitivity_summary.csv
"""
from pathlib import Path
import importlib.util
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("net", ROOT / "scripts/04_network.py")
net = importlib.util.module_from_spec(spec); spec.loader.exec_module(net)

VARIANTS = {"baseline (3x, 80%)": (3, .8), "cut 2x": (2, .8), "cut 5x": (5, .8), "no mirror test": (float("inf"), .8),
            "dominant 60%": (3, .6), "dominant 70%": (3, .7), "dominant 90%": (3, .9), "combined never assigned": (3, 1.01)}
PAIRS = [("Japan", p) for p in ("Korea", "Taiwan", "Kwantung", "Manchukuo", "China", "Hong Kong", "British Malaya",
                                "Dutch East Indies", "India", "United States", "United Kingdom", "Germany")] + \
        [("United Kingdom", "India"), ("United Kingdom", "Australia"), ("United States", "Canada"), ("Germany", "France")]


def main():
    rows, summ = [], []
    for name, (cut, dom) in VARIANTS.items():
        print(name)
        flows = net.one_value(net.add_colonies(net.load_flows(cut, dom, save=False)))
        for y in net.YEARS:
            G = net.build_graph(flows, y)
            runs, q, _ = net.communities(G)
            summ.append({"variant": name, "year": y, "nodes": len(G), "trade_gbp_m": round(G.size("weight")),
                         "modularity_best": round(max(q), 3)})
            for a, b in PAIRS:
                if a in G and b in G:
                    rows.append({"variant": name, "year": y, "pair": f"{a} + {b}", "share_of_runs_together": net.together(runs, a, b)})
    r, s = pd.DataFrame(rows), pd.DataFrame(summ)
    r.to_csv(OUT / "network_sensitivity.csv", index=False)
    s.to_csv(OUT / "network_sensitivity_summary.csv", index=False)
    pd.set_option("display.width", 250)
    t = r.pivot_table(index=["pair", "year"], columns="variant", values="share_of_runs_together")
    t = t[list(VARIANTS)]
    t["range"] = t.max(axis=1) - t.min(axis=1)
    print(t.round(2).to_string())
    print(s.pivot_table(index="variant", columns="year", values="modularity_best").to_string())


if __name__ == "__main__":
    main()
