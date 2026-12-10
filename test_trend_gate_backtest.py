import unittest

import numpy as np
import pandas as pd

import trend_gate_backtest as tg


class TrendGateTest(unittest.TestCase):
    def test_forward_low_is_the_worst_next_close(self):
        adj = pd.Series([100.0, 90.0, 120.0, 70.0, 110.0])
        low = tg.forward_low(adj, horizon=2)
        self.assertAlmostEqual(low[0], -0.10)
        self.assertAlmostEqual(low[1], 70 / 90 - 1)
        self.assertTrue(np.isnan(low[-1]))

    def test_trend_states(self):
        down = pd.Series(np.linspace(200, 100, 60))
        falling, rising = tg.trend_states(down)
        self.assertTrue(bool(falling.iloc[-1]))
        self.assertFalse(bool(rising.iloc[-1]))
        self.assertTrue(pd.isna(falling.iloc[10]))

    def test_book_drawdown_and_cagr(self):
        b = tg.book({1: 0.10, 2: -0.20, 3: 0.05, 4: 0.0})
        self.assertAlmostEqual(b['max_dd'], -0.20)
        self.assertAlmostEqual(b['worst'], -0.20)
        self.assertAlmostEqual(b['cagr'], 1.1 * 0.8 * 1.05 - 1)   # four steps = one year
        self.assertAlmostEqual(tg.book({1: 0.1})['max_dd'], 0.0)

    def test_gate_that_avoids_crashes_passes(self):
        rows = []
        dates = pd.date_range('2012-02-24', periods=56, freq='13W')
        rng = np.random.default_rng(0)
        for d in dates:
            for k in range(10):
                bad = k < 4
                rows.append(dict(date=d, sym=f'S{k}', yld=1.0, G1=not bad, G2=not bad,
                                 low=-0.35 if bad and rng.random() < 0.6 else -0.05,
                                 fwd=-0.08 if bad else 0.03))
        cheap = pd.DataFrame(rows)
        base = tg.book({d: g['fwd'].mean() for d, g in cheap.groupby('date')})
        r = tg.gate_result(cheap, 'G1', base)
        self.assertTrue(r['passes'], r['checks'])

    def test_gate_without_effect_fails(self):
        rows = []
        dates = pd.date_range('2012-02-24', periods=56, freq='13W')
        rng = np.random.default_rng(1)
        for d in dates:
            for k in range(10):
                rows.append(dict(date=d, sym=f'S{k}', yld=1.0, G1=k >= 4, G2=k >= 4,
                                 low=-0.3 if rng.random() < 0.2 else -0.05, fwd=float(rng.normal(0.02, 0.1))))
        cheap = pd.DataFrame(rows)
        base = tg.book({d: g['fwd'].mean() for d, g in cheap.groupby('date')})
        self.assertFalse(tg.gate_result(cheap, 'G1', base)['passes'])

    def test_stage_of_and_table(self):
        close = pd.Series(np.r_[np.linspace(100, 200, 50), np.linspace(200, 150, 10)])
        self.assertEqual(tg.stage_of(close, 49), 2)
        self.assertEqual(tg.stage_of(close, 59), 3)
        cheap = pd.DataFrame([dict(date=1, stage=2, low=-0.05, fwd=0.05), dict(date=1, stage=4, low=-0.3, fwd=-0.05)])
        t = tg.stage_table(cheap)
        self.assertAlmostEqual(t[2]['excess'], 0.05)
        self.assertEqual(t[4]['crash'], 1.0)
        self.assertEqual((t[1]['share'], t[1]['dates']), (0.0, 0))

    def test_report_renders(self):
        self.assertIn('No data', tg.report({'stocks': 0}))


if __name__ == '__main__':
    unittest.main()
