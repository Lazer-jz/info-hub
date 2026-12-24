# -*- coding: utf-8 -*-
"""确定性指标算法单元测试（纯逻辑，不联网）。"""
import unittest

from backend.analysis import indicators as ind


class TestIndicators(unittest.TestCase):
    def test_sma(self):
        self.assertEqual(ind.sma([1, 2, 3, 4, 5], 3), [None, None, 2.0, 3.0, 4.0])

    def test_ema_converges(self):
        e = ind.ema([1, 1, 1, 1, 1], 3)
        self.assertAlmostEqual(e[-1], 1.0, places=6)

    def test_returns(self):
        self.assertEqual(ind.returns([100, 110, 99]), [None, 0.1, -0.1])

    def test_rsi_bounds_and_shape(self):
        r = ind.rsi([float(i) for i in range(1, 30)], 14)
        self.assertIsNone(r[0])
        self.assertTrue(all(x is None or 0 <= x <= 100 for x in r))

    def test_rsi_all_up_is_100(self):
        r = ind.rsi([float(i) for i in range(1, 20)], 14)
        self.assertEqual(r[-1], 100.0)

    def test_macd_shape(self):
        vals = [float(i) for i in range(1, 50)]
        m, s, h = ind.macd(vals)
        self.assertEqual(len(m), len(vals))
        self.assertEqual(len(s), len(vals))
        self.assertEqual(len(h), len(vals))

    def test_momentum(self):
        self.assertAlmostEqual(ind.momentum([100, 110, 120], 2)[-1], 0.2)

    def test_yoy(self):
        self.assertEqual(ind.yoy(110, 100), 10.0)

    def test_trend_slope_up(self):
        self.assertAlmostEqual(ind.trend_slope([1.0, 2.0, 3.0, 4.0]), 1.0, places=6)

    def test_summarize(self):
        s = ind.summarize([100, 110, 120])
        self.assertEqual(s["latest"], 120.0)
        self.assertEqual(s["change_pct"], 20.0)


if __name__ == "__main__":
    unittest.main()
