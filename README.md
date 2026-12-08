# Unbounded Knapsack for Sari-Sari Restocking: code

CS 215 case study by Jerry and Axl. We improve the standard 2D dynamic programming solution of the unbounded
knapsack problem so it can run on low-RAM phones, and test each improvement separately with an ablation study.

Python 3.8+. The benchmark uses only the standard library. The results viewer also needs `matplotlib`.

## Files

| File | What it does |
| --- | --- |
| `core.py` | The 8 variants (7 from the proposal, plus the hashmap variant) and shared helpers (pruning, ratio, threshold T) |
| `data.py` | Loads a price CSV, or makes seeded synthetic items for testing |
| `bench.py` | Runs the ablation study and writes `results.csv` |
| `runner.py` | Child process used by `bench.py` (do not run by hand) |
| `tests.py` | Correctness tests against brute force and the 2D DP |
| `items.csv` | The 150 items used in the study: `name,wholesale_cost,tingi_profit` in whole pesos |
| `items_sources.csv` | Where each item's numbers came from: category, DTI price, assumed markup |
| `build_items.py` | Script that built `items.csv` from the DTI price list |
| `items_template.csv` | Empty format example for a different price list |
| `results.csv` | Output of `bench.py` |
| `charts.py` | Draws the charts and tables from a results file and exports a one-file HTML report |
| `app.py` | Results viewer window: Charts, Run benchmark, Live (indicative) |
| `test_charts.py` | Checks that every chart, table and the HTML export build from `results.csv` |

## Run the study

    python tests.py
    python bench.py --data items.csv --items 30 50 100 150 --budgets 2000 5000 10000 50000 100000 200000 300000 500000 1000000

Every measurement runs in its own process with a 500 MB memory cap and a timeout (300 s by default). A run that
goes over the cap is recorded as `OOM`, and one that goes over the timeout as `TIMEOUT`. Time
(`time.perf_counter`, average of `--repeats`, default 3) and peak memory (`tracemalloc`) are measured in
separate runs because `tracemalloc` slows the code down.

`bench.py` writes `results.csv` by default and overwrites it. Use `--out results_final.csv` to keep an older file.
Each row also records the CPU, core count, Python version, OS, memory cap, repeats and items file, so results from
different computers can be told apart. Run the final study on one computer with other programs closed.

## Results viewer

    pip install matplotlib
    python app.py                     # opens results.csv if it is in the folder
    python app.py results_final.csv   # opens a specific file
    python charts.py results.csv      # no window: writes results_report.html

The viewer never times anything itself, so it does not affect the benchmark.

- **Charts**: time, peak memory and DP states against budget, how many times faster and smaller the proposed
  method is than each variant, an ablation chart for one budget, pure greedy against the optimal profit, tables,
  and a list of findings computed from the data. An X marks a variant that ran out of memory or timed out.
- **Run benchmark**: starts `bench.py` as a separate process with the same memory cap and `perf_counter`, then
  stays idle until it ends and loads the new results.
- **Live (indicative)**: a budget slider for quick runs inside the app. States and profit do not depend on the
  computer. Times do, so do not report them.

## Variants (`core.VARIANTS`)

1. Brute force (tiny budgets only, used to check correctness)
2. 2D DP (the baseline)
3. 1D DP + choice array
4. 2D DP + greedy pre-allocation
5. Pruning + GCD scaling + 1D DP
6. Pure greedy (fast, not always exact)
7. All combined: pruning, GCD, greedy, 1D DP, typed arrays (`array('q')`)
8. All combined with hashmaps: same as 7, but the DP and choice tables are Python dicts

## About the data and the measurements

- `items.csv` is built from the DTI suggested retail price bulletin effective 11 May 2026 (Mindanao-applicable
  items). The wholesale cost is the rounded DTI price. The tingi profit is the cost times a markup per category.
  **The markups are our assumptions, not observed store data.** State this in Scope and Limitations.
- The memory cap limits address space on Linux and macOS (`RLIMIT_AS`) and committed memory on Windows (a job
  object). Both are approximations of a phone's RAM limit, not a real device. Say so in the report.
- `peak_kb` is the peak Python memory seen by `tracemalloc`, not the whole process.
- The GCD of all item costs is 1, so GCD scaling has no effect on this data. Report it as such.