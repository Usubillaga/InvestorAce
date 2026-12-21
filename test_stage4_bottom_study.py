"""Stage 4 -> bottom -> stage 1 -> stage 2 study (no network)."""
import unittest

import numpy as np
import pandas as pd

import stage4_bottom_study as s4


def frame(close, wiggle=0.02):
    close = np.asarray(close, float)
    idx = pd.date_range('2010-01-01', periods=len(close), freq='W-FRI')
    return pd.DataFrame({'Open': close, 'High': close * (1 + wiggle), 'Low': close * (1 - wiggle), 'Close': close,
                         'Volume': np.full(len(close), 1e6)}, index=idx)


def path():
    up = list(np.linspace(50, 100, 60))                    # stage 2
    down = list(np.linspace(100, 40, 20))                  # stage 4, low 40
    bounce = list(np.linspace(41, 52, 6)) + list(np.linspace(51, 41, 6))   # rally 25%, retest near 40
    base = [44, 46, 45, 47, 46, 45, 47, 46] * 5           # flat base
    up2 = list(np.linspace(48, 90, 40))                    # stage 2 again
    return up + down + bounce + base + up2


class StructureTests(unittest.TestCase):
    def test_shapes(self):
        lo = np.array([50, 45, 40, 44, 48, 46, 41, 45, 50, 55], float)
        hi, cl = lo * 1.02, lo * 1.01
        self.assertEqual(s4.structure(hi, lo, cl, 2, 0, len(lo)), 'retest')
        lo = np.array([50, 41, 46, 47, 50, 40, 46, 50, 55, 60], float)          # earlier low within 5%, lower later
        self.assertEqual(s4.structure(lo * 1.02, lo, lo, 5, 0, len(lo)), 'undercut')
        lo = np.array([60, 50, 40, 44, 48, 47, 50, 56, 62, 68], float)          # 15%+ rally, pullback 17% above
        self.assertEqual(s4.structure(lo * 1.02, lo, lo, 2, 0, len(lo)), 'higher')
        lo = np.array([60, 50, 40, 46, 52, 58, 64, 70, 76, 80], float)          # straight up
        self.assertEqual(s4.structure(lo * 1.0, lo, lo, 2, 0, len(lo)), 'v')
        lo = np.array([60, 50, 40, 41, 42, 43, 44, 45, 46, 47], float)
        self.assertEqual(s4.structure(lo, lo, lo, 2, 0, len(lo)), 'rounded')


class CycleTests(unittest.TestCase):
    def test_one_completed_cycle(self):
        rows = s4.cycles(frame(path()))
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertFalse(r['open'])
        self.assertEqual(r['structure'], 'retest')
        self.assertLess(r['depth'], -0.55)
        self.assertGreater(r['weeks_total'], r['weeks_to_low'])
        self.assertTrue(r['had_base'])
        self.assertIsNotNone(r['w8_more'])

    def test_open_cycle_is_kept_but_marked(self):
        rows = s4.cycles(frame(list(np.linspace(50, 100, 60)) + list(np.linspace(100, 30, 30))))
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['open'])
        self.assertIsNone(rows[0]['weeks_total'])
        r = s4.study([dict(rows[0], sym='X')])
        self.assertEqual(r['open'], 1)
        self.assertIn('Stage 4 start to stage 2', s4.report(r))


class PeTests(unittest.TestCase):
    def test_ttm_needs_four_known_consecutive_quarters(self):
        q = {(2012, 1): 1.0, (2012, 2): 1.0, (2012, 3): 1.0, (2012, 4): 2.0}
        self.assertIsNone(s4.ttm_eps(q, pd.Timestamp('2013-01-15')))          # Q4 not known yet
        self.assertEqual(s4.ttm_eps(q, pd.Timestamp('2013-03-15')), 5.0)
        del q[(2012, 2)]
        q[(2011, 4)] = 1.0
        self.assertIsNone(s4.ttm_eps(q, pd.Timestamp('2013-03-15')))          # gap

    def test_split_factor_and_skip(self):
        idx = pd.date_range('2010-01-01', periods=300, freq='W-FRI')
        close = pd.Series(10.0, index=idx)
        splits = pd.Series(np.nan, index=idx)
        splits.iloc[250] = 2.0
        f = s4.split_factor(splits)
        self.assertEqual(f.iloc[0], 2.0)
        self.assertEqual(f.iloc[250], 1.0)
        q = {(y, k): 0.5 for y in range(2009, 2016) for k in (1, 2, 3, 4)}
        p, e = s4.pe(close, f, [idx[250]], q, 10)                              # split > 3 years later: trusted
        self.assertAlmostEqual(p, 20.0 / 2.0)
        p, e = s4.pe(close, f, [idx[250]], q, 200)                             # split within 3 years: skipped
        self.assertIsNone(p)


if __name__ == '__main__':
    unittest.main()
