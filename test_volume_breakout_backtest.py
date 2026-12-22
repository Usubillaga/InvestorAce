import unittest

import numpy as np
import pandas as pd

import volume_breakout_backtest as vb


def bars(n=200, breakout_at=150, vol_mult=3.0, seed=2):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('2004-01-02', periods=n, freq='W-FRI')
    c = np.r_[np.linspace(50, 100, 100), 100 + rng.normal(0, 1.5, breakout_at - 100),
              np.linspace(110, 140, n - breakout_at)]
    v = np.full(n, 1000.0)
    v[breakout_at] = 1000 * vol_mult
    w = pd.DataFrame({'Open': c * 0.99, 'High': c * 1.01, 'Low': c * 0.98, 'Close': c, 'Volume': v}, index=idx)
    return w


class VolumeBreakoutTest(unittest.TestCase):
    def test_high_volume_breakout_is_v2_not_low(self):
        e = vb.events(bars(vol_mult=3.0))
        self.assertIn(150, [t for t, _ in e['V2']])
        self.assertNotIn(150, [t for t, _ in e['LOW']])
        self.assertIn(150, [t for t, _ in e['ALL']])

    def test_low_volume_breakout_is_low(self):
        e = vb.events(bars(vol_mult=1.0))
        self.assertIn(150, [t for t, _ in e['LOW']])
        self.assertNotIn(150, [t for t, _ in e['V2']])

    def test_events_spaced(self):
        e = vb.events(bars())
        for evs in e.values():
            ts = [t for t, _ in evs]
            self.assertTrue(all(b - a >= vb.GAP for a, b in zip(ts, ts[1:])))

    def test_study_and_report(self):
        many = {f'S{i}': bars(n=900, breakout_at=700, vol_mult=3.0 if i % 2 else 1.0, seed=i) for i in range(6)}
        for i, w in many.items():
            w.index = pd.date_range('2005-01-07', periods=len(w), freq='W-FRI')
        r = vb.study(many)
        self.assertEqual(r['stocks'], 6)
        self.assertIn('checks', r)
        self.assertIsInstance(r['passes'], bool)
        self.assertIn('Volume and Weinstein', vb.report(r))


if __name__ == '__main__':
    unittest.main()
