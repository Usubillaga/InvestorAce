"""Steady growth + valuation back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import growth_value_backtest as gv
from test_growth_quality_backtest import quarters_for


class GrowthValueTests(unittest.TestCase):
    def test_cash_yield_deducts_sbc_and_waits_for_the_year(self):
        annual = {2012: dict(ocf=120.0, capex=-20.0, sbc=10.0, shares=10.0)}
        self.assertIsNone(gv.cash_yield(annual, pd.Timestamp('2013-03-01'), 50.0))
        self.assertAlmostEqual(gv.cash_yield(annual, pd.Timestamp('2013-04-15'), 50.0), 90.0 / 500.0)
        annual[2012].pop('sbc')                                    # unreported SBC: nothing deducted, not estimated
        self.assertAlmostEqual(gv.cash_yield(annual, pd.Timestamp('2013-04-15'), 50.0), 100.0 / 500.0)
        annual[2012].pop('capex')
        self.assertIsNone(gv.cash_yield(annual, pd.Timestamp('2013-04-15'), 50.0))

    def test_groups(self):
        g = pd.DataFrame({'score': np.linspace(0, 1, 100), 'cy': np.linspace(-0.05, 0.10, 100)})
        m = gv.groups(g)
        self.assertEqual(m['GROWTH'].sum(), 20)
        self.assertTrue(m['VALUE'][-1] and not m['VALUE'][0])
        self.assertEqual(m['COMBO'].sum(), 20)                     # top score and top yield coincide here
        g['cy'] = -0.01                                            # no positive yield: no value names
        self.assertEqual(gv.groups(g)['VALUE'].sum(), 0)

    def test_study_end_to_end(self):
        rng = np.random.default_rng(11)
        idx = pd.bdate_range('2010-06-01', '2018-12-28')
        frames, tickers, quarters, annual = {}, {}, {}, {}
        for k in range(40):
            close = pd.Series(30 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, len(idx)))), idx)
            splits = pd.Series(0.0, idx)
            frames[f'S{k}'] = pd.DataFrame({'Close': close, 'Adj Close': close, 'Volume': 5e6, 'Stock Splits': splits})
            tickers[k] = f'S{k}'
            for key, by in quarters_for(k, 0.02 * (k % 10), years=10).items():
                quarters.setdefault(key, {}).update(by)
            annual[k] = {y: dict(ocf=100.0 + k, ni=90.0, capex=-10.0, sbc=5.0, shares=10.0) for y in range(2009, 2019)}
        r = gv.study(frames, quarters, annual, tickers, today='2019-01-02')
        self.assertEqual(r['stocks'], 40)
        self.assertGreater(r['yield_coverage'], 0.9)
        self.assertIn('checks', r)
        self.assertIn('Verdict', gv.report(r))


if __name__ == '__main__':
    unittest.main()
