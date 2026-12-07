"""Item data for the experiments.

Real runs should use your own Davao City price list in a CSV file with this
header (whole pesos):

    name,wholesale_cost,tingi_profit

`load_csv` returns (names, costs, profits). `synthetic` generates a seeded
stand-in instance so the code can be tested before the real data is ready.
Synthetic numbers are NOT Davao prices and must not be reported as such.
"""

import csv
import random


def load_csv(path, n=None):
    names, costs, profits = [], [], []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            names.append(row["name"])
            costs.append(int(row["wholesale_cost"]))
            profits.append(int(row["tingi_profit"]))
    if n is not None:
        if n > len(names):
            raise ValueError(f"{path} has {len(names)} items but n={n} was requested")
        names, costs, profits = names[:n], costs[:n], profits[:n]
    return names, costs, profits


def synthetic(n, seed=0):
    """Pack costs in multiples of 5 (P20 to P400), tingi profit 10% to 35% of cost."""
    rng = random.Random(seed)
    names = [f"item{i + 1}" for i in range(n)]
    costs = [5 * rng.randint(4, 80) for _ in range(n)]
    profits = [max(1, round(c * rng.uniform(0.10, 0.35))) for c in costs]
    return names, costs, profits
