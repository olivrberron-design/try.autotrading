"""Offline tests for lab4.fx helpers (no network)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lab4 import fx  # noqa: E402


class FxHelpersTest(unittest.TestCase):
    def test_blown_account_stays_at_zero(self):
        c = fx.blown_floor([("d1", 1.0), ("d2", -0.2), ("d3", 0.5)])
        self.assertEqual([e for _, e in c], [1.0, 0.0, 0.0])

    def test_rebalanced_portfolio_is_mean_daily_return(self):
        a = [("1", 1.0), ("2", 1.1), ("3", 1.21)]
        b = [("1", 1.0), ("2", 0.9), ("3", 0.9)]
        p = fx.combine_rebalanced([a, b])
        self.assertAlmostEqual(p[0][1], 1.0)            # (+10% - 10%) / 2
        self.assertAlmostEqual(p[1][1], 1.05)           # (+10% + 0%) / 2

    def test_short_weights_profit_when_price_falls(self):
        dates = ["d0", "d1", "d2", "d3"]
        opens = {"X": [100.0, 100.0, 90.0, 90.0]}
        curve = fx.simulate_weights(dates, opens, lambda k: {"X": -1.0}, {"X": 0.0}, "d0", "d9")
        self.assertAlmostEqual(curve[0][1], 1.10)       # short from 100 to 90 = +10%

    def test_gross_cap_and_wipeout(self):
        dates = ["d0", "d1", "d2", "d3"]
        opens = {"X": [100.0, 100.0, 50.0, 50.0]}
        curve = fx.simulate_weights(dates, opens, lambda k: {"X": 5.0}, {"X": 0.0}, "d0", "d9", gross_cap=3.0)
        self.assertEqual(curve[-1][1], 0.0)             # 3x long through a -50% move wipes out

    def test_pair_classes(self):
        self.assertEqual(fx.pair_class("EURUSD"), "major")
        self.assertEqual(fx.pair_class("EURHUF"), "cee")
        self.assertEqual(fx.pair_class("USDTRY"), "em")
        self.assertTrue(fx.is_g10("EURJPY"))
        self.assertFalse(fx.is_g10("USDHUF"))


if __name__ == "__main__":
    unittest.main()
