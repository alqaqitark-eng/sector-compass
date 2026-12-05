import unittest
from compass import metrics
from tests.fixtures import row, chart, T0, DAY


class Aggregate(unittest.TestCase):
    def test_weighted_return_and_concentration(self):
        a = metrics.aggregate([row("a", "a", 750, c7=50), row("b", "b", 250, c7=-50)])
        # past caps: 500 + 500 = 1000 -> now 1000 -> 0%
        self.assertAlmostEqual(a["return_7d"], 0.0, places=6)
        self.assertEqual(a["top_token"], "A")
        self.assertAlmostEqual(a["top_token_share"], 75.0)
        self.assertAlmostEqual(a["effective_n"], 1 / (0.75 ** 2 + 0.25 ** 2))
        self.assertAlmostEqual(a["up_7d_pct"], 50.0)

    def test_empty(self):
        a = metrics.aggregate([])
        self.assertEqual(a["tokens"], 0)
        self.assertIsNone(a["top_token"])


class Index(unittest.TestCase):
    def test_late_listing_does_not_jump(self):
        caps = {"a": metrics.to_daily(chart(100, 0.0)["market_caps"]),
                "b": metrics.to_daily(chart(1000, 0.0, start_day=30)["market_caps"])}
        days, idx, total = metrics.chain_index(caps, ["a", "b"])
        self.assertTrue(all(abs(v - 100) < 1e-9 for v in idx))   # flat caps -> flat index, no jump at listing
        self.assertEqual(total[0], 100)
        self.assertEqual(total[-1], 1100)

    def test_growth(self):
        caps = {"a": metrics.to_daily(chart(100, 0.01)["market_caps"])}
        _, idx, _ = metrics.chain_index(caps, ["a"])
        self.assertAlmostEqual(metrics.pct_change(idx, 7), (1.01 ** 7 - 1) * 100, places=6)

    def test_to_daily_keeps_last_value(self):
        d = metrics.to_daily([[T0, 1], [T0 + 3_600_000, 2], [T0 + DAY, 3]])
        self.assertEqual(list(d.values()), [2, 3])


class Rotation(unittest.TestCase):
    def test_quadrants(self):
        self.assertEqual(metrics.quadrant(101, 101), "Leading")
        self.assertEqual(metrics.quadrant(101, 99), "Weakening")
        self.assertEqual(metrics.quadrant(99, 99), "Lagging")
        self.assertEqual(metrics.quadrant(99, 101), "Improving")

    def test_outperformer_leads(self):
        days = [f"d{i:03d}" for i in range(60)]
        bench = [100.0] * 60
        up = [100 * 1.0005 ** (i * i) for i in range(60)]     # accelerating outperformance
        down = [100 * 0.9995 ** (i * i) for i in range(60)]  # accelerating underperformance
        self.assertEqual(metrics.rrg(days, up, days, bench)["quadrant"], "Leading")
        self.assertEqual(metrics.rrg(days, down, days, bench)["quadrant"], "Lagging")

    def test_too_short(self):
        self.assertIsNone(metrics.rrg(["a"], [1], ["a"], [1]))


class Breadth(unittest.TestCase):
    def test_above_sma(self):
        prices = {"up": metrics.to_daily(chart(100, 0.01)["prices"]),
                  "down": metrics.to_daily(chart(100, -0.01)["prices"])}
        pct, n = metrics.breadth_above_sma(prices, ["up", "down", "missing"], 20)
        self.assertEqual((pct, n), (50.0, 2))


class Signal(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(metrics.signal(1, 0.5, -0.5), "pos")
        self.assertEqual(metrics.signal(-1, 0.5, -0.5), "neg")
        self.assertEqual(metrics.signal(0, 0.5, -0.5), "neutral")
        self.assertEqual(metrics.signal(None, 0.5, -0.5), "na")


if __name__ == "__main__":
    unittest.main()
