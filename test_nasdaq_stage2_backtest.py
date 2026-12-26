import unittest

import numpy as np
import pandas as pd

import nasdaq_stage2_backtest as ns


def frame(values, start='2020-01-01'):
    idx = pd.bdate_range(start, periods=len(values))
    return pd.DataFrame({'X': values}, index=idx)


class NasdaqStage2Test(unittest.TestCase):
    def test_stage2_needs_price_above_rising_average(self):
        up = frame(np.linspace(100, 200, 300))
        self.assertTrue(ns.stage2_flags(up, up.index[-1])['X'])
        down = frame(np.linspace(200, 100, 300))
        self.assertFalse(ns.stage2_flags(down, down.index[-1])['X'])
        short = frame(np.linspace(100, 120, 100))
        self.assertFalse(ns.stage2_flags(short, short.index[-1])['X'])

    def test_targets_filter_and_newcomer_weight(self):
        close = pd.DataFrame({'A': [1.0] * 200, 'B': [1.0] * 200, 'C': [1.0] * 200},
                             index=pd.bdate_range('2020-01-01', periods=200))
        d = close.index[-1]
        snap = {'A': 50.0, 'B': 30.0, 'C': 20.0}
        st = {'A': True, 'B': False, 'C': True}
        self.assertAlmostEqual(sum(ns.targets('B', d, snap, None, close, st).values()), 1.0)
        c = ns.targets('C', d, snap, None, close, st)
        self.assertEqual(set(c), {'A', 'C'})
        self.assertAlmostEqual(sum(c.values()), 0.7)
        dd = ns.targets('D', d, snap, None, close, st)
        self.assertAlmostEqual(dd['A'], 50 / 70)
        e = ns.targets('E', d, snap, {'A': 1, 'B': 1}, close, st)   # C is a newcomer
        self.assertAlmostEqual(e['C'], 40 / 90)

    def test_verdict_rule(self):
        res = {'B': dict(cagr=0.20, ratio=0.5), 'C': dict(cagr=0.195, ratio=0.6), 'D': dict(cagr=0.15, ratio=0.9)}
        self.assertEqual(ns.verdict(res), dict(passed=True, variants=['C']))

    def test_weights_file_has_twenty_names_per_quarter(self):
        snaps = ns.load_snapshots()
        self.assertGreaterEqual(len(snaps), 29)
        self.assertTrue(all(len(s) == 20 for s in snaps.values()))


if __name__ == '__main__':
    unittest.main()


class DriftTest(unittest.TestCase):
    def test_weights_follow_prices_since_the_list_date(self):
        idx = pd.bdate_range('2020-01-01', periods=5)
        close = pd.DataFrame({'A': [10, 10, 10, 10, 20.0], 'B': [10.0] * 5}, index=idx)
        w = ns.targets('B', idx[-1], {'A': 50.0, 'B': 50.0}, None, close, {}, snap_day=idx[0])
        self.assertAlmostEqual(w['A'], 2 / 3)
        self.assertAlmostEqual(w['B'], 1 / 3)
