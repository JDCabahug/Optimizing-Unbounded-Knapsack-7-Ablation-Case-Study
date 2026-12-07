"""Unbounded knapsack variants for the sari-sari restocking case study.

Every variant has the same signature:

    solve(W, costs, profits) -> Result

    W        daily budget in whole pesos
    costs    wholesale cost of each pack (whole pesos, > 0)
    profits  tingi profit of each pack (whole pesos, >= 0)

Result.counts[i] is how many packs of ORIGINAL item i to buy, so the shopping
list can always be checked: sum(counts[i] * costs[i]) <= W and
sum(counts[i] * profits[i]) == Result.profit.

Result.states is the number of DP cells the variant computed (0 if it does
not use DP), so variants can be compared on work done, not only on time.
"""

from array import array
from dataclasses import dataclass
from functools import reduce
from math import gcd


@dataclass
class Result:
    profit: int
    counts: list
    states: int = 0


# ---------------------------------------------------------------------------
# Shared building blocks
# ---------------------------------------------------------------------------

def validate(W, costs, profits):
    if len(costs) != len(profits) or len(costs) == 0:
        raise ValueError("costs and profits must be non-empty and the same length")
    if W < 0 or any(c <= 0 for c in costs) or any(p < 0 for p in profits):
        raise ValueError("budget must be >= 0, costs > 0, profits >= 0 (whole pesos)")


def prune_dominated(costs, profits):
    """Return indices of items that are not dominated. O(n^2).

    Item j is dominated if some other item i with cost[i] <= cost[j] satisfies
    floor(cost[j] / cost[i]) * profit[i] >= profit[j]: buying copies of i with
    the same money is never worse. Of two identical items, the first is kept.
    """
    keep = []
    n = len(costs)
    for j in range(n):
        dominated = False
        for i in range(n):
            if i == j or costs[i] > costs[j]:
                continue
            if (costs[j] // costs[i]) * profits[i] >= profits[j]:
                if costs[i] == costs[j] and profits[i] == profits[j] and i > j:
                    continue
                dominated = True
                break
        if not dominated:
            keep.append(j)
    return keep


def best_ratio_index(costs, profits):
    """Index of the best profit-per-peso item (integer compare, ties -> cheaper)."""
    b = 0
    for i in range(1, len(costs)):
        left = profits[i] * costs[b]
        right = profits[b] * costs[i]
        if left > right or (left == right and costs[i] < costs[b]):
            b = i
    return b


def threshold(costs, b):
    """T = (w_b - 1) * (w_max + 1). Above T, buying best item b in bulk is safe."""
    return (costs[b] - 1) * (max(costs) + 1)


def _check(W, costs, profits, counts):
    spent = sum(c * k for c, k in zip(costs, counts))
    earned = sum(p * k for p, k in zip(profits, counts))
    assert spent <= W, "shopping list overspends the budget"
    return earned


# ---------------------------------------------------------------------------
# Variant 1: brute force (tiny budgets only, correctness reference)
# ---------------------------------------------------------------------------

def brute_force(W, costs, profits):
    validate(W, costs, profits)
    n = len(costs)
    best = [0, [0] * n]
    cur = [0] * n

    def rec(i, left, earned):
        if i == n:
            if earned > best[0]:
                best[0], best[1] = earned, cur[:]
            return
        k = 0
        while k * costs[i] <= left:
            cur[i] = k
            rec(i + 1, left - k * costs[i], earned + k * profits[i])
            k += 1
        cur[i] = 0

    rec(0, W, 0)
    return Result(best[0], best[1], 0)


# ---------------------------------------------------------------------------
# Variant 2: standard 2D DP (the baseline)
# ---------------------------------------------------------------------------

def _dp_2d_core(W, w, v):
    n = len(w)
    dp = [[0] * (W + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        wi, vi = w[i - 1], v[i - 1]
        prev, row = dp[i - 1], dp[i]
        for j in range(W + 1):
            best = prev[j]                      # skip item i
            if j >= wi:
                c = row[j - wi] + vi            # buy one more of item i
                if c > best:
                    best = c
            row[j] = best
    counts = [0] * n
    i, j = n, W
    while i > 0:
        if dp[i][j] == dp[i - 1][j]:
            i -= 1
        else:
            counts[i - 1] += 1
            j -= w[i - 1]
    return dp[n][W], counts


def dp_2d(W, costs, profits):
    validate(W, costs, profits)
    profit, counts = _dp_2d_core(W, costs, profits)
    return Result(profit, counts, len(costs) * (W + 1))


# ---------------------------------------------------------------------------
# Variant 4: 2D DP + greedy pre-allocation
# ---------------------------------------------------------------------------

def dp_2d_greedy(W, costs, profits):
    validate(W, costs, profits)
    b = best_ratio_index(costs, profits)
    T = threshold(costs, b)
    k, Wp = 0, W
    if W > T:
        k = (W - T) // costs[b]
        Wp = W - k * costs[b]
    profit, counts = _dp_2d_core(Wp, costs, profits)
    counts[b] += k
    return Result(profit + k * profits[b], counts, len(costs) * (Wp + 1))


# ---------------------------------------------------------------------------
# Variants 3, 5, 7: 1D DP pipeline with switchable layers
# ---------------------------------------------------------------------------

def _dp_1d(Wp, w, v, store):
    """One-row DP. dp[j] = best profit with at most j pesos.
    choice[j] = item that last improved dp[j] (-1 = none), used to rebuild the list.

    store = "list"  : plain Python lists (variants 3 and 5)
            "typed" : array('q') / array('i'), raw C integers (variant 7)
            "dict"  : hashmaps keyed by budget; a missing key means 0 profit / no choice
                      (variant 8)
    """
    if store == "dict":
        dp, choice = {}, {}
        get = dp.get
        for i in range(len(w)):
            wi, vi = w[i], v[i]
            for j in range(wi, Wp + 1):
                c = get(j - wi, 0) + vi
                if c > get(j, 0):
                    dp[j] = c
                    choice[j] = i
        return dp, choice
    if store == "typed":
        dp = array("q", bytes(8 * (Wp + 1)))
        choice = array("i", [-1]) * (Wp + 1)
    else:
        dp = [0] * (Wp + 1)
        choice = [-1] * (Wp + 1)
    for i in range(len(w)):
        wi, vi = w[i], v[i]
        for j in range(wi, Wp + 1):
            c = dp[j - wi] + vi
            if c > dp[j]:
                dp[j] = c
                choice[j] = i
    return dp, choice


def solve_1d(W, costs, profits, *, prune=False, scale=False, greedy=False, store="list"):
    validate(W, costs, profits)
    idx = prune_dominated(costs, profits) if prune else list(range(len(costs)))
    w = [costs[i] for i in idx]
    v = [profits[i] for i in idx]

    g = reduce(gcd, w) if scale else 1
    w = [c // g for c in w]
    Ws = W // g                       # pesos below g can never be spent

    k, b, Wp = 0, -1, Ws
    if greedy:
        b = best_ratio_index(w, v)
        T = threshold(w, b)
        if Ws > T:
            k = (Ws - T) // w[b]
            Wp = Ws - k * w[b]

    dp, choice = _dp_1d(Wp, w, v, store)
    if store == "dict":                      # hashmaps: a missing key means "nothing"
        best_at = lambda j: dp.get(j, 0)
        pick_at = lambda j: choice.get(j, -1)
    else:
        best_at = lambda j: dp[j]
        pick_at = lambda j: choice[j]

    x = [0] * len(w)
    if greedy:
        x[b] += k
    j = Wp
    while j > 0 and pick_at(j) != -1:
        item = pick_at(j)
        x[item] += 1
        j -= w[item]

    counts = [0] * len(costs)
    for pos, original in enumerate(idx):
        counts[original] = x[pos]
    profit = (k * v[b] if greedy else 0) + best_at(Wp)
    return Result(int(profit), counts, len(w) * (Wp + 1))


def dp_1d(W, costs, profits):
    """Variant 3: 1D DP + choice array, nothing else."""
    return solve_1d(W, costs, profits)


def prune_gcd_1d(W, costs, profits):
    """Variant 5: pruning + GCD scaling + 1D DP."""
    return solve_1d(W, costs, profits, prune=True, scale=True)


def combined(W, costs, profits):
    """Variant 7: all five layers (pruning, GCD, greedy, 1D DP, typed arrays)."""
    return solve_1d(W, costs, profits, prune=True, scale=True, greedy=True, store="typed")


def combined_hashmap(W, costs, profits):
    """Variant 8: same as variant 7, but the DP and choice tables are hashmaps (dicts)."""
    return solve_1d(W, costs, profits, prune=True, scale=True, greedy=True, store="dict")


# ---------------------------------------------------------------------------
# Variant 6: pure greedy (fast, not always exact)
# ---------------------------------------------------------------------------

def pure_greedy(W, costs, profits):
    validate(W, costs, profits)
    order = sorted(range(len(costs)), key=lambda i: profits[i] / costs[i], reverse=True)
    counts = [0] * len(costs)
    left, profit = W, 0
    for i in order:
        k = left // costs[i]
        counts[i] = k
        left -= k * costs[i]
        profit += k * profits[i]
    return Result(profit, counts, 0)


VARIANTS = {
    1: ("Brute force (tiny W)", brute_force),
    2: ("2D DP", dp_2d),
    3: ("1D DP + choice array", dp_1d),
    4: ("2D DP + greedy", dp_2d_greedy),
    5: ("Pruning + GCD + 1D DP", prune_gcd_1d),
    6: ("Pure greedy", pure_greedy),
    7: ("All combined", combined),
    8: ("All combined (hashmap)", combined_hashmap),
}