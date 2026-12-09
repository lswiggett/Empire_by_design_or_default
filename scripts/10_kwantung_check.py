"""
10_kwantung_check.py  -  are the Kwantung values in the wide empire share right for 1926-30?

In plain language
-----------------
The 1931 Imperial yearbook (1931_2_06_138.pdf, p. 169, Table 138 輸出入國別, section 内地,
row 關東州, thousand yen) prints Japan proper's trade with Kwantung for 1926-30. The values
below were read from a 400-dpi render of the page image, not from the OCR layer
(decision 7). Each was validated: the Asia block's printed subtotal (総額) minus every
other Asia row leaves the Kwantung value within 1 (rounding) for all ten cells. The 1928
export cell is smudged ("110,19?"); the subtotal gives 110,192 +/- 2 and RICardo's Annual
Return gives 110,190,388 yen, so 110,190 is used. These are validation constants, not data.
The script compares them with the Kwantung series used in empire_share.csv
(RICardo "Kwangtung Territory" + rows filed as "Dalian", decision 24).

Output: outputs/kwantung_table138_check.csv
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = "1931_2_06_138.pdf p.169 Table 138 内地 關東州"
T138 = {("Exp", 1930): 86814, ("Exp", 1929): 124476, ("Exp", 1928): 110190, ("Exp", 1927): 91271, ("Exp", 1926): 99607,
        ("Imp", 1930): 121405, ("Imp", 1929): 166322, ("Imp", 1928): 150439, ("Imp", 1927): 132448, ("Imp", 1926): 157034}


def main():
    d = pd.read_csv(ROOT / "data/processed/empire_share.csv").set_index(["direction", "year"])
    out = pd.DataFrame([{"direction": k[0], "year": k[1], "yearbook_kyen": v, "ours_kyen": d.kwantung[k] / 1000,
                         "pct_diff": 100 * (d.kwantung[k] / 1000 / v - 1), "source": SRC} for k, v in T138.items()])
    out.to_csv(ROOT / "outputs/kwantung_table138_check.csv", index=False)
    print(out.round(3).to_string(index=False))
    assert out.pct_diff.abs().max() < 0.01


if __name__ == "__main__":
    main()
