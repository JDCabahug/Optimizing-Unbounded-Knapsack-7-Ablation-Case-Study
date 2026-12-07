"""Correctness tests. Run with:  python tests.py

Checks that every exact variant returns the same optimal profit as brute force
(tiny budgets) and as the 2D DP baseline (larger budgets), that every shopping
list is valid, and that pure greedy can be strictly worse (slide 4 example).
"""

import random
import unittest

import core

EXACT = [2, 3, 4, 5, 7, 8]       # variant numbers that must match the optimum


def valid_list(W, costs, profits, res):
    spent = sum(c * k for c, k in zip(costs, res.counts))
    earned = sum(p * k for p, k in zip(profits, res.counts))
    return spent <= W and earned == res.profit and all(k >= 0 for k in res.counts)


def random_instance(rng, max_n, max_cost, max_profit, step=1):
    n = rng.randint(1, max_n)
    costs = [step * rng.randint(1, max_cost) for _ in range(n)]
    profits = [rng.randint(1, max_profit) for _ in range(n)]
    return costs, profits


class SlideExample(unittest.TestCase):
    costs, profits = [6, 5], [8, 6]          # item A, item B from slides 4 and 5

    def test_budget_10(self):
        for num in EXACT + [1]:
            res = core.VARIANTS[num][1](10, self.costs, self.profits)
            self.assertEqual(res.profit, 12, core.VARIANTS[num][0])
            self.assertEqual(res.counts, [0, 2])

    def test_greedy_is_not_exact(self):
        res = core.pure_greedy(10, self.costs, self.profits)
        self.assertEqual(res.profit, 8)      # 1 x A, as on slide 4

    def test_budget_100_uses_bulk_purchase(self):
        for num in EXACT:
            res = core.VARIANTS[num][1](100, self.costs, self.profits)
            self.assertEqual(res.profit, 132, core.VARIANTS[num][0])
        # T = 5 * 7 = 35, k = (100 - 35) // 6 = 10, remainder W' = 40
        self.assertEqual(core.combined(100, self.costs, self.profits).states, 2 * 41)


class SlideNumbers(unittest.TestCase):
    def test_threshold_example(self):
        # best item costs 10, priciest 50: T = 9 * 51 = 459, k = 9954, W' = 460
        costs, profits = [10, 50], [3, 10]   # item 0 is the best ratio (0.30 vs 0.20)
        b = core.best_ratio_index(costs, profits)
        self.assertEqual(core.threshold(costs, b), 459)
        self.assertEqual((100_000 - 459) // 10, 9954)
        self.assertEqual(100_000 - 9954 * 10, 460)

    def test_pruning_example(self):
        # Pack X: P10 -> P3, Pack Y: P5 -> P2. Two Y beat one X.
        self.assertEqual(core.prune_dominated([10, 5], [3, 2]), [1])

    def test_gcd_scaling_keeps_answer(self):
        costs, profits = [5, 10, 15], [2, 5, 7]
        a = core.dp_2d(5000, costs, profits)
        b = core.prune_gcd_1d(5000, costs, profits)
        self.assertEqual(a.profit, b.profit)
        self.assertLess(b.states, a.states)


class AgainstBruteForce(unittest.TestCase):
    def test_tiny_random(self):
        rng = random.Random(1)
        for _ in range(300):
            costs, profits = random_instance(rng, 4, 9, 30)
            W = rng.randint(0, 40)
            ref = core.brute_force(W, costs, profits).profit
            for num in EXACT:
                res = core.VARIANTS[num][1](W, costs, profits)
                self.assertEqual(res.profit, ref, (num, W, costs, profits))
                self.assertTrue(valid_list(W, costs, profits, res))


class AgainstBaseline(unittest.TestCase):
    def _run(self, seed, count, max_n, max_cost, step, max_W):
        rng = random.Random(seed)
        for _ in range(count):
            costs, profits = random_instance(rng, max_n, max_cost, 60, step)
            W = rng.randint(1, max_W)
            ref = core.dp_2d(W, costs, profits).profit
            for num in [3, 4, 5, 7, 8]:
                res = core.VARIANTS[num][1](W, costs, profits)
                self.assertEqual(res.profit, ref, (num, W, costs, profits))
                self.assertTrue(valid_list(W, costs, profits, res))
            greedy = core.pure_greedy(W, costs, profits)
            self.assertLessEqual(greedy.profit, ref)
            self.assertTrue(valid_list(W, costs, profits, greedy))

    def test_random_small_costs(self):
        self._run(seed=2, count=1000, max_n=8, max_cost=40, step=1, max_W=3000)

    def test_random_multiples_of_5(self):
        self._run(seed=3, count=500, max_n=10, max_cost=40, step=5, max_W=5000)

    def test_large_budgets_hit_greedy_path(self):
        self._run(seed=4, count=60, max_n=6, max_cost=12, step=1, max_W=20000)


class EdgeCases(unittest.TestCase):
    def test_zero_budget(self):
        for num in EXACT:
            res = core.VARIANTS[num][1](0, [3, 4], [5, 6])
            self.assertEqual((res.profit, res.counts), (0, [0, 0]))

    def test_nothing_fits(self):
        for num in EXACT:
            self.assertEqual(core.VARIANTS[num][1](2, [3, 4], [5, 6]).profit, 0)

    def test_single_item(self):
        for num in EXACT:
            res = core.VARIANTS[num][1](100, [7], [3])
            self.assertEqual(res.profit, 14 * 3)
            self.assertEqual(res.counts, [14])

    def test_identical_items(self):
        for num in EXACT:
            self.assertEqual(core.VARIANTS[num][1](50, [5, 5], [2, 2]).profit, 20)

    def test_budget_not_multiple_of_gcd(self):
        res = core.combined(5003, [5, 10, 15], [2, 5, 7])
        self.assertEqual(res.profit, core.dp_2d(5003, [5, 10, 15], [2, 5, 7]).profit)

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            core.dp_2d(10, [0], [1])


if __name__ == "__main__":
    unittest.main(verbosity=2)