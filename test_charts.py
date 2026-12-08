"""Checks for charts.py. Run with:  python test_charts.py   (needs matplotlib; skipped without it)"""

import os
import tempfile
import unittest

try:
    import charts
except ImportError:
    charts = None

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results.csv")


@unittest.skipIf(charts is None, "matplotlib is not installed")
@unittest.skipUnless(os.path.exists(RESULTS), "results.csv not found")
class ChartsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = charts.load_results(RESULTS)

    def test_loads_rows(self):
        self.assertTrue(self.rows)
        self.assertTrue({"variant", "n", "W", "status", "time_ms"} <= set(self.rows[0]))

    def test_every_chart_builds(self):
        n = charts.item_counts(self.rows)[-1]
        W = charts.budgets(self.rows, n)[-1]
        for metric in ("time_ms", "peak_kb", "states"):
            self.assertIsNotNone(charts.fig_vs_W(self.rows, n, metric))
        for metric in ("time_ms", "peak_kb"):
            self.assertIsNotNone(charts.fig_speedup(self.rows, n, metric))
        self.assertIsNotNone(charts.fig_ablation(self.rows, n, W))
        self.assertIsNotNone(charts.fig_gap(self.rows))

    def test_tables_cover_every_budget(self):
        n = charts.item_counts(self.rows)[0]
        for metric in ("time_ms", "peak_kb", "states", "profit"):
            header, body = charts.table_rows(self.rows, n, metric)
            self.assertEqual(len(body), len(charts.budgets(self.rows, n)))
            self.assertTrue(all(len(line) == len(header) for line in body))

    def test_exact_variants_agree_in_findings(self):
        self.assertFalse([f for f in charts.findings(self.rows) if f.startswith("WARNING")])

    def test_html_export(self):
        with tempfile.TemporaryDirectory() as d:
            path = charts.export_html(self.rows, os.path.join(d, "report.html"))
            self.assertGreater(os.path.getsize(path), 10_000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
