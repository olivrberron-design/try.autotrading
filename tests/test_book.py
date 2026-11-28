"""Offline tests for the book-strategy simulator (synthetic data, no network)."""
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lab4 import book_engine as E  # noqa: E402
from lab4 import book_strategies as B  # noqa: E402

H = E.HOUR
FREE = E.Venue("free", taker=0.0, maker=0.0, slip=0.0, allow_short=True, funding=True)


class Scripted:
    """Strategy stub: returns scripted actions at given TF bar indices."""

    def __init__(self, script):
        self.script = script

    def reset(self):
        pass

    def on_bar(self, i, sl):
        return self.script.get(i, [])

    def on_fill(self, sl, od, px, t):
        pass

    def on_exit(self, sl, reason, t):
        pass


def hours(rows):
    """rows: list of (o,h,l,c) per hour starting at t=0."""
    return {k * H: (o, h, l, c, 1.0) for k, (o, h, l, c) in enumerate(rows)}


class EngineTest(unittest.TestCase):
    def run_script(self, rows, script, venue=FREE, funding=None, risk=0.01):
        hr = hours(rows)
        bars = E.resample(hr, 1)
        return E.run(Scripted(script), hr, bars, venue, 0, len(rows) * H, capital=1.0, risk=risk, funding=funding)

    def test_stop_entry_gap_fills_at_open(self):
        rows = [(100, 101, 99, 100), (105, 106, 104, 105), (105, 105, 105, 105)]
        sl, _ = self.run_script(rows, {0: [{"do": "enter", "side": 1, "type": "stop", "price": 102, "stop": 90}]})
        self.assertAlmostEqual(sl.pos.entry, 105.0)

    def test_entry_and_stop_in_same_hour_is_stopped(self):
        rows = [(100, 100, 100, 100), (100, 103, 94, 101), (101, 101, 101, 101)]
        sl, _ = self.run_script(rows, {0: [{"do": "enter", "side": 1, "type": "stop", "price": 102,
                                            "stop": 95, "target": 103}]})
        self.assertEqual(sl.trades[0]["reason"], "stop")   # never the target in the entry hour

    def test_stop_checked_before_target(self):
        rows = [(100, 100, 100, 100), (100, 100, 100, 100), (100, 120, 80, 100)]
        sl, _ = self.run_script(rows, {0: [{"do": "enter", "side": 1, "type": "market", "stop": 90, "target": 110}]})
        self.assertEqual(sl.trades[0]["reason"], "stop")

    def test_risk_sizing_and_leverage_cap(self):
        rows = [(100, 100, 100, 100)] * 3
        sl, _ = self.run_script(rows, {0: [{"do": "enter", "side": 1, "type": "market", "stop": 90}]})
        self.assertAlmostEqual(abs(sl.pos.qty) * 100, 0.1, places=9)   # 1% risk / 10% stop = 10% notional
        sl, _ = self.run_script(rows, {0: [{"do": "enter", "side": 1, "type": "market", "stop": 99.9}]})
        self.assertAlmostEqual(abs(sl.pos.qty) * 100, 1.0, places=9)   # capped at 1x

    def test_funding_long_pays_positive_rate(self):
        rows = [(100, 100, 100, 100)] * 10
        sl, _ = self.run_script(rows, {0: [{"do": "enter", "side": 1, "type": "market", "stop": 90}]},
                                funding={8 * H: 0.001})
        self.assertAlmostEqual(sl.funding_paid, abs(sl.pos.qty) * 100 * 0.001, places=12)

    def test_oco_only_first_order_fills(self):
        rows = [(100, 100, 100, 100), (100, 130, 99, 125), (125, 125, 125, 125)]
        sl, _ = self.run_script(rows, {0: [
            {"do": "enter", "side": 1, "type": "stop", "price": 110, "stop": 50, "qty": 0.001, "oco": True},
            {"do": "enter", "side": 1, "type": "stop", "price": 120, "stop": 50, "qty": 0.001, "oco": True}]})
        self.assertEqual(sl.pos.units, 1)

    def test_spot_ignores_shorts(self):
        rows = [(100, 100, 100, 100)] * 3
        sl, _ = self.run_script(rows, {0: [{"do": "enter", "side": -1, "type": "market", "stop": 110}]}, venue=E.SPOT)
        self.assertEqual(sl.pos.qty, 0)

    def test_costs_round_trip(self):
        v = E.Venue("c", taker=0.001, maker=0.0, slip=0.0, allow_short=True, funding=False)
        rows = [(100, 100, 100, 100)] * 4
        sl, daily = self.run_script(rows, {0: [{"do": "enter", "side": 1, "type": "market", "stop": 90}],
                                           1: [{"do": "exit"}]}, venue=v)
        self.assertAlmostEqual(sl.cash, 1.0 - 2 * 0.001 * 0.1, places=12)


def synthetic_hourly(n=24 * 400, seed=3, corrupt_after=None):
    rng, bad = random.Random(seed), random.Random(77)
    px, out = 100.0, {}
    for k in range(n):
        r = rng.gauss(0, 0.01)
        e = abs(rng.gauss(0, 0.004))
        if corrupt_after is not None and k >= corrupt_after:
            r, e = bad.gauss(0, 0.03), abs(bad.gauss(0, 0.01))
        o, c = px, px * math.exp(r)
        out[k * H] = (o, max(o, c) * (1 + e), min(o, c) * (1 - e), c, 1.0)
        px = c
    return out


class NoLookAheadTest(unittest.TestCase):
    def test_strategies_ignore_future_bars(self):
        class Flat:
            def __init__(self):
                self.pos = E.Position()

            def equity(self, px=None):
                return 1.0
        checked = 0
        for tf in (1, 4, 24):
            cut_bar = 300 if tf == 24 else 1200
            cut_hour = (cut_bar + 1) * tf          # first hour of bar cut_bar+1
            clean = E.resample(synthetic_hourly(), tf)
            dirty = E.resample(synthetic_hourly(corrupt_after=cut_hour), tf)
            c1h, d1h = E.resample(synthetic_hourly(), 1), E.resample(synthetic_hourly(corrupt_after=cut_hour), 1)
            c4h, d4h = E.resample(synthetic_hourly(), 4), E.resample(synthetic_hourly(corrupt_after=cut_hour), 4)
            makers = [lambda b: B.MACross(b, 21, 55), B.RSI50, B.MACD, B.Engulfing,
                      B.CCIDivergence, B.DowFib, B.Turtle]
            for mk in makers:
                a, b = mk(clean), mk(dirty)
                a.reset()
                b.reset()
                for i in range(cut_bar - 80, cut_bar + 1):
                    x, y = a.on_bar(i, Flat()), b.on_bar(i, Flat())
                    self.assertEqual(x, y, f"{mk} tf={tf} i={i}")
                    if any(act.get("do") == "enter" for act in x):
                        checked += 1
            if tf == 1:
                a, b = B.RSI50MTF(c1h, c4h), B.RSI50MTF(d1h, d4h)
                for i in range(cut_bar - 80, cut_bar + 1):
                    self.assertEqual(a.on_bar(i, Flat()), b.on_bar(i, Flat()))
        self.assertGreater(checked, 20, "too few entry signals: the test would be vacuous")


if __name__ == "__main__":
    unittest.main()
