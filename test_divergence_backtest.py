"""Divergence Stack Scanner back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import divergence_backtest as dv


def bars(n=900, seed=3):
    rng = np.random.default_rng(seed)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.bdate_range('2007-01-01', periods=n))  # crosses 2010
    spread = c * rng.uniform(0.005, 0.03, n)
    return pd.DataFrame({'Open': c.shift().fillna(c.iloc[0]), 'High': c + spread, 'Low': c - spread, 'Close': c,
                         'Volume': rng.uniform(1e6, 2e6, n)})


class Divergence(unittest.TestCase):
    def test_pivots_need_both_sides(self):
        x = pd.Series([5, 4, 3, 2, 1, 0, 1, 2, 3, 4, 5, 6, 0.5])
        self.assertEqual(list(np.flatnonzero(dv.pivots(x, 5, high=False))), [5])
        self.assertFalse(dv.pivots(x, 5, high=False)[-1])     # the last low has no five bars after it yet

    def test_score_matches_pine(self):
        # stack 3, swing 1 ATR, trend 100, confirmed, distance 1 ATR: 20.4 + 9.68 + 15 + 20 + 7.96 = 73.04
        self.assertEqual(dv.score(3, 1.0, 100., True, 1.0), 73)
        self.assertEqual(dv.score(3, 1.0, 100., False, 1.0), 61)

    def test_no_look_ahead(self):
        f = bars()
        full, _, _ = dv.detect(f)
        cut = 600
        part, _, _ = dv.detect(f.iloc[:cut])
        for name in dv.SIGNALS:
            self.assertTrue((full[name].iloc[:cut].to_numpy() == part[name].to_numpy()).all(), name)
        self.assertTrue(full[list(dv.BULL)].to_numpy().any())

    def test_study_and_report(self):
        frames = {f'X{i}': bars(seed=i) for i in range(4)}
        r = dv.study(frames)
        self.assertEqual(len(r['assets']), 4)
        self.assertIn('Verdict', dv.report(r))
        self.assertIn('trades', r['test']['rsi_bull'])


if __name__ == '__main__':
    unittest.main()
