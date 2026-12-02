"""VIX oscillator study (no network)."""
import unittest

import numpy as np
import pandas as pd

import vix_oscillator_study as vx


class VixOscillator(unittest.TestCase):
    def test_crosses_are_first_days_only(self):
        vix = pd.Series([15.] * 12 + [25., 26., 26., 15., 12., 12., 12.], index=pd.bdate_range('2020-01-01', periods=19))
        osc = vx.oscillator(vix)
        sig = vx.signals(osc)
        self.assertEqual(list(sig.index[sig['spike']]), [vix.index[12]])        # 25 - mean of 10 days = +9
        self.assertTrue(sig['relief'].any())
        self.assertTrue(sig['relief_after_spike'].any())                         # relief within 20 sessions of the spike

    def test_study_runs_and_reports(self):
        idx = pd.bdate_range('1990-01-01', '2026-11-30')
        rng = np.random.default_rng(0)
        vix = pd.Series(np.clip(18 + np.cumsum(rng.normal(0, 1, len(idx))) * 0.1 + rng.normal(0, 2, len(idx)), 9, 80), index=idx)
        spx = pd.Series(300 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, len(idx)))), index=idx)
        r = vx.study(vix, spx)
        self.assertEqual(set(r['signals']), set(vx.SIGNALS))
        self.assertIn('Verdict', vx.report(r))
        self.assertEqual(r['now']['date'], '2026-11-30')


if __name__ == '__main__':
    unittest.main()
