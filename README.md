# Empire by Design or by Default? Japan's Trade Turn Toward Its Empire, c. 1900–1937

This project asks how far Japan's trade shift toward its colonial empire (Taiwan, Korea, and later Kwantung and Manchukuo) between about 1900 and 1937 was deliberate imperial policy, and how far it was a reaction to the breakdown of open world trade after 1929. It measures the empire's share of Japan's exports and imports, tests six possible causes against patterns predicted in advance, and runs community detection on the whole world trade network in 1913, 1923, 1928 and 1933.

**Main argument:** The Japanese Empire starting increasing trade with each other through imperial policy prior to the great depression. The great depression intensified this trade and lowered export connections from the united states. However, Japan maintained imports from some outer nations due to reliance on the goods that they provided. 

HIST 280 (Data and History), Denison University. Luke Swiggett.

## Files

- **Notebook:** `notebooks/empire_by_design_or_default.ipynb`, the final report. It reads only saved tables and figures, so it runs in a few seconds.
- **Data:**
  - `data/raw/`: original source files, never edited (see "Where the data came from" below).
  - `data/entered/japan_partner_categories.csv`: hand-made lookup that sorts Japan's trading partners into groups (core empire, British Empire, US, China, Europe, other).
  - `data/processed/`: cleaned tables made by the scripts, for example `empire_share.csv` (empire share of Japan's trade by year) and `network_edges.csv` (world trade network edges).
- **Scripts:** `scripts/01_clean_cow.py` to `scripts/11_slide_figures.py` rebuild everything in `data/processed/` and `outputs/` from the raw files, run in numbered order. Each script's header explains what it does.
- **Outputs:** `outputs/` holds the result tables (CSV) and `outputs/figures/` holds the charts the notebook shows.
- **Documentation:** `docs/data_biography.md` (every data decision, why it was made, and the alternative rejected); `docs/data_inventory.md` (what is in each raw file and its quirks).

## Where the data came from

All raw files are in `data/raw/`:

- **RICardo** (Dedinger & Girard), bilateral trade including colonies, 1787–1938, release 2026.08 from github.com/medialab/ricardo_data (`ricardo_data-2026.08.tar.gz`). License: ODbL 1.0. This is the main source for Japan's trade and the world network.
- **Correlates of War Trade Data Set v4.0** (`COW_Trade_4.0.zip`), from correlatesofwar.org. Used as a secondary comparison.
- **Taiwan:** *Returns of the Trade of Taiwan for Forty Years*, as spreadsheets (`taiwan_001.xlsx`, `taiwan_002.xlsx`, `taiwan_008.xlsx`, `taiwan_009.xlsx`).
- **Korea:** ASHSTAT Asian Historical Statistics, chapter 6.3 (`ashstat_korea_chapter06_6_3.xlsx`).
- **Checks:** *Statistical Yearbook of Imperial Japan*, 1931, Tables 135–139 (`1931_2_06_138.pdf`), and Mizoguchi, "Foreign Trade in Taiwan and Korea under Japanese Rule," *Hitotsubashi Journal of Economics* 14(2), 1974 (`HJeco0140200370.pdf`).

Two large intermediate files are not in the repository because of GitHub's size limit, and **the notebook does not need them**. They are needed only to rerun the scripts. `scripts/01_clean_cow.py` re-extracts the COW CSVs from the zip, and `scripts/02_clean_ricardo.py` rebuilds `data/processed/ricardo_flows_1900_1938_large.csv`.

## How to run it

1. Open `notebooks/empire_by_design_or_default.ipynb` in Jupyter and choose **Kernel → Restart & Run All**. If Jupyter asks for a kernel, choose **Python 3**.
2. Packages: pandas, networkx, matplotlib and openpyxl (all in the course Anaconda environment). Versions are in `requirements.txt`. No extra installs are needed.
3. Keep the folder layout as it is. The notebook finds the project folder by looking for this README and the `scripts/` folder, and reads files relative to it.

Optional, to rebuild everything from the raw files: run the scripts in order from the project folder (`python scripts/01_clean_cow.py`, then `02`, `03`, and so on). Skip `05_build_notebook.py`, which only created the notebook's first draft. `09_network_sensitivity.py` takes about a minute; the rest take seconds.
