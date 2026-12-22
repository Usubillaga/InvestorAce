import unittest

import numpy as np
import pandas as pd

import country_breadth_study as cb


def panel(n=1500, k=6, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('2000-01-03', periods=n)
    common = rng.standard_normal(n) * 0.012
    cols = {}
    for j, t in enumerate(['SPY'] + [f'C{j}' for j in range(k - 1)]):
        cols[t] = 100 * np.exp(np.cumsum(common + rng.standard_normal(n) * 0.006 + 0.0002))
    return pd.DataFrame(cols, index=idx)


class CountryBreadthTest(unittest.TestCase):
    def test_breadth_range_and_sign(self):
        c = panel()
        net, n = cb.breadth(c)
        self.assertTrue(net.dropna().between(-1, 1).all())
        self.assertTrue(net.iloc[:199].isna().all())
        falling = c.copy()
        falling.iloc[-60:] = falling.iloc[-61].to_numpy() * np.linspace(1, 0.6, 60)[:, None]
        net2, _ = cb.breadth(falling)
        self.assertEqual(net2.iloc[-1], 1.0)

    def test_signals_cross_and_gap(self):
        idx = pd.bdate_range('2001-01-02', periods=200)
        vals = np.zeros(200)
        vals[10:15] = 0.9
        vals[20:25] = 0.9      # within the gap: no second signal
        vals[100:105] = 0.95
        s = cb.signals(pd.Series(vals, index=idx), 0.88)
        self.assertEqual(s, [10, 100])

    def test_study_and_report(self):
        r = cb.study(panel(2500))
        self.assertIn('judged', r)
        self.assertEqual(set(r['shown']), {str(x) for x in cb.SHOWN})
        md = cb.report(r)
        self.assertIn('Checks:', md)
        self.assertIn('Other thresholds', md)

    def test_global_index_starts_at_one(self):
        g = cb.global_index(panel(300))
        self.assertAlmostEqual(g.iloc[0], 1.0)


if __name__ == '__main__':
    unittest.main()
