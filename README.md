# Unbounded Knapsack for Sari-Sari Restocking: code

Python 3.8+ (standard library only). The 500 MB cap uses `resource` on Linux and macOS, and a Windows job object on Windows.

| File | What it does |
| --- | --- |
| `core.py` | The 8 variants (7 from slide 12, plus the hashmap variant), plus shared helpers (pruning, ratio, threshold T) |
| `data.py` | Loads your price CSV, or makes seeded synthetic items for testing |
| `tests.py` | Correctness tests against brute force and the 2D DP |
| `bench.py` | Runs the ablation study and writes `results.csv` |
| `runner.py` | Child process used by `bench.py` (do not run by hand) |
| `items_template.csv` | Format of the price list: `name,wholesale_cost,tingi_profit` in whole pesos |

## Run

    python tests.py
    python bench.py --items 30 --budgets 2000 5000 100000 1000000
    python bench.py --data items.csv --items 10 30 100 --budgets 2000 10000 100000 1000000 --repeats 5

`bench.py` runs every measurement in its own process with a 500 MB address-space cap and a timeout.
A run that exceeds the cap is recorded as `OOM`, and one that exceeds the timeout as `TIMEOUT`.
Time (`time.perf_counter`) and peak memory (`tracemalloc`) are measured in separate runs.

## Variants (`core.VARIANTS`)

1. Brute force (tiny budgets only)
2. 2D DP (baseline)
3. 1D DP + choice array
4. 2D DP + greedy pre-allocation
5. Pruning + GCD scaling + 1D DP
6. Pure greedy (not always exact)
7. All combined: pruning, GCD, greedy, 1D DP, typed arrays (`array('q')`)
8. All combined with hashmaps: same as 7, but the DP and choice tables are Python dicts

## Before reporting results

- Replace the synthetic items with your real Davao City price list (`--data`).
- The 500 MB cap uses `RLIMIT_AS`, which limits address space, not resident memory. Say so in the report.
- `peak KB` is Python memory seen by `tracemalloc`, not the whole process.