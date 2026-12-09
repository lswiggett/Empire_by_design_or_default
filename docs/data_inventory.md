# Raw data inventory

All files are in `data/raw/` (read-only). I identified each one by opening it, not by its filename. The survey was done on 2026-12-01. **⚠** marks a point that differs from or adds to the kickoff brief.

---

## 1. COW Trade Data Set v4.0 (`COW_Trade_4.0.zip` → `COW_Trade_4.0/`)
Barbieri & Keshk. The zip (12 MB) is committed to git. The extracted CSVs are git-ignored and get re-extracted by `scripts/01_clean_cow.py`. The `__MACOSX/` folder in the zip was skipped.

### `Dyadic_COW_4.0.csv` (82 MB)
- **Columns:** `ccode1, ccode2, year, importer1, importer2, flow1, flow2, smoothflow1, smoothflow2, smoothtotrade, spike1, spike2, dip1, dip2, trdspike, tradedip, bel_lux_alt_flow1/2, china_alt_flow1/2, source1, source2, version`.
- **Unit:** millions of current USD. `flow1` = imports of ccode1 from ccode2. `flow2` = imports of ccode2 from ccode1.
- **Years:** 1870–2014. Each pair of countries appears once per year (undirected rows).
- **Missing:** `-9`, never 0.
- **Quirks:**
  - ⚠ `smoothflow*` / `smoothtotrade` are **smoothed (interpolated) values** (codebook p. "Variables"). Excluded under rule 1.
  - The codebook says missing importer reports were sometimes filled with the exporter's report of the same flow. `source1/2` record the source.
  - Japan (740), 1895–1940: 2,381 pair-year rows. Count of pairs where both flows are missing: 1905 27/44, 1913 24/43, 1918 47/49, 1923 7/60, 1928 8/63, 1933 7/64.
  - ⚠ The 1913 count of missing pairs (56%) is below the brief's "65–75% before 1914". Phase 1 measures this by trade weight.
  - Korea–Japan rows run 1895–1905 only. In 1905 `flow1` (Korea's imports from Japan) = -9. Confirms the brief.
- **Use:** Phase 1 (Japan coverage, country categories), Phase 3 (Japan proper totals by partner), Phase 4C (world network).

### `National_COW_4.0.csv` (0.8 MB)
- **Columns:** `ccode, statename, stateabb, year, imports, exports, alt_imports, alt_exports, source1, source2, version`. Million current USD.
- Japan: 1913 imports 362.9 / exports 314.7; **1930 imports 767.3** / exports 727.7; 1933 imports 631.8 / exports 602.8.
- ⚠ **Japan's National totals don't match the 1931 yearbook for 1926–29** (found in Phase 1). Yearbook yen ÷ COW National USD gives 1.70–1.80 yen/USD, while the same calculation on COW's dyadic US and UK flows gives 2.05–2.16, roughly the market rate. Only 1930 matches (2.015). So the National Japan totals are about 20% too high in USD for 1926–29. The dyads look sound. Other warning signs in the National Japan series: 1914 imports = exports = 335.5; round numbers in 1935 (700/708) and 1938 (804/824); erratic jumps in 1934–38. Details: `outputs/check_cow_vs_yearbook_1926_1930.csv`.
- **Use:** ~~Japan's total trade (the denominator), implied yen/USD rate~~. Neither use is safe until the issue above is resolved. The brief's fallback exchange-rate method (COW National USD vs. yen totals) would give wrong rates for 1926–29.

### `COW Trade Data Set Codebook.pdf` (14 pp., real text layer)
- It says pre-WWII values were converted from local currencies with exchange rates from the UN (2015), Barbieri (2002), Officer (2015) and Hicks (2015). It also says "**supplementary files** contain currency names and exchange rates". **Those files are not in this zip.**

---

## 2. `taiwan_008.xlsx`: Taiwan → Japan shipments (移出), by commodity
Source: *Returns of the Trade of Taiwan for Forty Years* (per the brief).

| Sheet | Years | Layout |
|---|---|---|
| `移出1896－1935年数量` | 1896–1935 | quantity. Columns: no., 品目コード, —, 品目名, 単位, then one column per year; header on row 3 |
| `移出1896－1935年金額` | 1896–1935 | value (yen). Same layout but **no 単位 column**. Total row 295 `移出総合計` |
| `移出1936－1938年数量` / `金額 ` (note the trailing space in the sheet name) | 1936–38 | total row 134 |
| `移出1939－1940年数量` / `金額` | 1939–40 | total row 164 (outside the window) |
| `移出1941－1942年数量` / `金額` | 1941–42 | total row 163 (outside the window) |

- **Unit:** yen (円). Quantity units vary by row (袋, 頭, 斤, `*` = no quantity).
- **Quirks:**
  - The 1896 total = **0, so treat as missing** (the brief agrees).
  - Commodity cells use **0 for both "nothing shipped" and "item not listed that year"**. The two can't be told apart in the commodity layer. Totals are unaffected.
  - Commodity lists and names change between period sheets (e.g. 1936+ separates 玄米（蓬莱米）). Harmonizing them is a Phase 2 task.
  - The `品目コード` column is a numeric group code (e.g. 0 animals, 4 rice, 29 plants). Its meaning isn't documented in the file, so it needs checking before we rely on it.
- **Example totals (yen):** 1897 2,104,648; 1935 314,200,483; 1937 410,258,886; 1938 420,103,914.
- ⚠ The sheet title says 移出（**日本帝国**）, shipments to the *Japanese Empire*, so after 1910 it may include small Taiwan→Korea or other colonial flows, not only Japan proper. To be tested in Phase 3 (decision 12).
- **Use:** Phase 2, the Taiwan→Japan flow (totals plus the commodity layer, e.g. rice and sugar for the food-security test).

## 3. `taiwan_009.xlsx`: Japan → Taiwan shipments (移入), by commodity
Same structure as 008. The value sheets have an extra blank column (品目名 is in column E). Total rows `移入総合計`: 1896–1935 sheet row 433; 1936–38 row 207; 1939–40 row 273; 1941–42 row 268.
- ⚠ **The 1896 total is also 0**, not only 008's. Treat as missing.
- **Example totals (yen):** 1897 3,723,722; 1935 218,140,837; 1938 327,950,050.
- **Use:** Phase 2, the Japan→Taiwan flow.

## 4. `taiwan_001.xlsx` / `taiwan_002.xlsx`: Taiwan foreign exports (輸出) / imports (輸入), by country × commodity
- **Sheets:** one per year: `輸出1903年` … `輸出1938年` and `輸入1903年` … `輸入1938年` (1903, 1908, 1913, 1918, 1923, 1928, 1933, 1938).
- **Layout:** title row 1, `金額：円` on row 2, header row 4 (`国コード, 品目コード, —, 品目名, 単位, 数量, 金額`). The column positions **shift by one in some sheets** (an extra blank column in 1928/1938 exports and most import sheets). Country blocks start with a header row in column A, e.g. `中国  China`, followed by commodity rows. Sub-headers 内国産 / 外国産 = domestic / foreign origin.
- **Unit:** yen.
- **Quirks:**
  - **Correction (2026-12-02):** each country block DOES end with a printed total (`輸出全計` / `輸入全計`, plus 通計 subtotals by origin). Items must not be summed together with these rows. There is no all-country grand total. Outside checks: yearbook Table 138, Taiwan section, 1925–29 (overlap: **1928**).
  - The number of countries grows from 5 (1903 exports) to 25 (1933 exports). 満洲国 (Manchoukuo) appears from 1933, 関東州 from 1908/1913.
  - ⚠ English names contain typos and full-width letters (`Kinｇdom`, `Ameirica`, `Swizerland`, `Chili`) and need a hand-made lookup table.
  - ⚠ **Korea is a "foreign" partner** in 1903 and 1908 (imports, and 1908 exports). Korea was annexed in 1910, so it drops out of the foreign tables after that.
  - Catch-all rows: `Other Countries`, `Unknown`, bonded warehouses/depots.
- Does **not** include trade with Japan (that is in 008/009).
- **Use:** Phase 2, Taiwan's foreign partners at the benchmark years, so Taiwan's total trade = foreign (001/002) + Japan (008/009). This gives the denominator for Japan's share of Taiwan's trade.

## 5. `ashstat_korea_chapter06_6_3.xlsx`: Korea (ASHSTAT Asian Historical Statistics, ch. 6.3)
All values are **thousand yen (千円)**. Headers are bilingual. Years run down the rows from 1877 to 1944.

| Sheet | Contents |
|---|---|
| `6.3.1` | Exports, imports, revised exports/imports, real values, price indices (1935 = 100) |
| `6.3.2` / `6.3.3` | Exports / imports by SITC 1-digit group (columns 0–9) |
| `6.3.4` | Trade matrix by region × SITC group, **1910 and 1939 only** |
| `CD6.3.1` | Exports by partner: Japan, Manchuria, China, Russian Far East, SE/S Asia, West Asia, Europe (of which UK, Germany, France), North America (of which USA), Central/South America, Africa, Oceania, Other/unknown, Re-export, Total |
| `CD6.3.2` | Imports by partner: same columns plus "**Third countries**" (第三国) and "Re-export and bonded works", Total |

- **Quirks:**
  - The year column in the CD sheets is stored as **text** (`'1910'`). Notes sit at the bottom of the sheet.
  - ⚠ **Manchuria is blank (not 0) through 1913 and starts in 1914.** The sheet's own note says "China after 1914 does not contain Manchuria", so before 1914 Manchuria is counted inside China. (The brief guessed ~1920 with a value of 0.)
  - ⚠ "**Third countries**" (CD6.3.2, 1877–1906) = goods made in other countries that were imported **through Japan** (sheet note 2). Whether they count as Japan or as other partners is a Phase 2 decision.
  - "Re-export and bonded works" (CD6.3.2) has values from about 1930 on.
  - "(of which UK/Germany/France/USA)" columns are **sub-items** of the regional totals. Don't add them twice.
  - ✔ Checked: the partner columns (regional totals only) add up to `総計 Total` in **every year** in both CD sheets.
  - ✔ Cross-check: 1910 exports to Japan 15,379 / 19,914 = 77.2%; imports 25,348 / 39,783 = 63.7%. Both match **Mizoguchi Table 1 exactly**.
- **Use:** Phase 2, the Korea partner flows (core empire) and the commodity layer (SITC); 6.3.1 price indices for real values.

## 6. `1931_2_06_138.pdf`: *Statistical Yearbook of Imperial Japan* (日本帝国統計年鑑), 1931 edition, pp. 168–171
- ⚠ **2 PDF pages, each a two-page spread** (pp. 168–169, 170–171). There **is** a text layer, but it is unusable OCR (digits run together, e.g. `1，546，05112，216，240`). For numbers, treat it as an image.
- **p. 168:** Table 135, trade by port (Japan proper, 1926–30, thousand yen); Table 136, by month (1921–30); Table 137, shipping.
- **p. 169:** **Table 138, foreign trade by country, 内地 (Japan proper), Shōwa 5 → 1 = 1930 → 1926**, exports and imports, plus per-mille shares (千分比例) for 1930. Totals: 1930 exports 1,469,852, imports **1,546,051** thousand yen (confirms the brief).
  - ⚠ **關東州 (Kwantung) is listed as a foreign partner of Japan proper** (1930: exports 86,814, imports 121,405). So **Kwantung is inside Japan proper's foreign-trade totals**, and probably inside COW's Japan figures too. Taiwan and Korea are not. This matters in Phase 3 to avoid double-counting if Kwantung is added.
  - Also: 保税工場 (bonded factories), 積戻 (re-exports), 不詳 (unknown) rows. Footnote: North America includes Central America.
- **p. 170:** Table 138 continued. **Korea (朝鮮) and Taiwan (臺灣), Shōwa 4 → Taishō 14 = 1929 → 1925**, foreign trade only, by country (thousand yen). **Kwantung (關東州), in thousand taels (單位千兩)**, is broken down into **only China / Hong Kong-India-Philippines / Other**. It is foreign trade, not trade with Japan.
- **p. 171:** Table 139, "輸移出品々目別" (exports **and shipments to the colonies** by commodity, Japan proper, 1927–30, quantity and value). The brief calls it exports only. **Not used** (decision 13). If it's ever needed, first check what the title covers.
- **Use:** Phase 3 validation (Japan proper totals in yen against COW USD, the implied exchange rate, Taiwan 1928 foreign total against the sum of taiwan_001/002, Korea 1925–29 foreign totals against ASHSTAT). Hand entry, if needed, goes in `data/entered/` with a spot-check list.

## 7. `HJeco0140200370.pdf`: Mizoguchi, "Foreign Trade in Taiwan and Korea under Japanese Rule," *Hitotsubashi Journal of Economics* 14(2), 1974
- 17 pages (journal pp. 37–53). There is a text layer (good for finding things, but don't trust its numbers). ⚠ Only **one** copy is in the folder.
- **Table 1** (PDF p. 2, journal p. 38): Japan's share of trade (%). Taiwan 1897/1905/1915/1925/1935; Korea 1910/1915/1925/1935. The scan is clean.
- **Table 2** (PDF p. 3): the 5-group commodity classification.
- **Table 3** (p. 4): trade composition. **Table 4** (p. 5): price indices. **Table 5** (p. 9): growth rates. **Table 6** (p. 11): income elasticities.
- **Appendix** (PDF pp. 14–17): **Table A.1** (number of price series), **Table A.2** (Taiwan/Korea price indices by group, p. 15 onward).
- **Use:** Phase 2 (commodity grouping), Phase 3 (Table 1 cross-check), real values if needed (A.2).

---

## 8. `ricardo_data-2026.08.tar.gz`: RICardo (Dedinger & Girard), GitHub `medialab/ricardo_data`, tag 2026.08 (added 2026-12-02)
- SHA-256 `4a36c72d2ad9ee3bf7d23d85b0f109256fb332a3f8541d5ff41d6a292873fdc1`. 688,002 rows, 1787–1938; one CSV per source plus lookup tables. License ODbL 1.0 (credit; share-alike for published adapted databases). The README's citation is for 2017.12 (doi 10.5281/zenodo.1119592); no DOI found for 2026.08.
- **Units:** value = flow × unit in original currency; pounds = value ÷ `rate_to_pounds` (rate is currency per pound).
- **Japan:** Annual Returns (yen) for most years 1900–28 and 1932; Gowa-Hicks 1922–23, 1929–31, 1933+; League totals from 1926. Matches yearbook Table 138 totals for 1926–30 within 1 thousand yen.
- **Quirks:** 1917 exports total misprinted; Gowa-Hicks 1936 import total misprinted; Gowa-Hicks Japan imports include Korea/Taiwan 1929–34 and mis-scaled after; Statistical Abstract totals seem to include colonies; wrong rates for HK$ 1933 and lei 1923; Kwantung sometimes filed as "Dalian"; combined partners ("Japan & Formosa"); world totals under the separate partner "World Federico Tena".
- **Use:** scripts 02–04. Decisions 17–32.

## Project planning documents
My original proposal and the project brief are not part of this repository. The proposal's network years (1913/1924/1928/1932/1936) were replaced by 1913/1923/1928/1933 (decision 6).

## Gaps (from the brief, still open)
1. Kwantung–Japan trade exists only for 1926–30 (yearbook Table 138, Japan proper section). It's a stretch goal.
*(Updated 2026-12-02: gap 1 is largely covered by RICardo; gap 2 no longer matters, as COW rates are not used.)*
2. There are no COW exchange-rate files. The proposed fallback is an implied rate = Japan yen totals (official) ÷ COW USD totals. **Needs my sign-off.**
