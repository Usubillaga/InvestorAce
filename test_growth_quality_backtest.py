"""Clean, steady growth score back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import growth_quality_backtest as gq


def quarters_for(cik, growth, start=2009, years=6, eps=1.0, op_margin=0.2):
    q = {}
    for y in range(start, start + years):
        for k in (1, 2, 3, 4):
            rev = 100 * (1 + growth) ** (y - start)
            q[(y, k)] = {cik: dict(rev=rev, eps=eps, op=op_margin * rev)}
    return q


class GrowthQualityTests(unittest.TestCase):
    def test_components_point_in_time(self):
        q = quarters_for(1, 0.2)
        rows = gq.quarter_rows(q, 1)
        annual = {2012: dict(ocf=120.0, ni=100.0, shares=10.0), 2013: dict(ocf=150.0, ni=100.0, shares=10.5)}
        x = gq.components(rows, annual, pd.Timestamp('2013-03-01'))
        self.assertAlmostEqual(x['g_med'], 0.2)
        self.assertAlmostEqual(x['g_stab'], 0.0)
        self.assertEqual(x['g_hits'], 8)
        self.assertEqual(x['eps_pos'], 8)
        self.assertAlmostEqual(x['margin'], 0.0)
        self.assertNotIn('cash', x)                                # 2012 not usable before 31 Mar 2013
        self.assertAlmostEqual(x['future_g'], 0.2)

    def test_annual_lag(self):
        rows = gq.quarter_rows(quarters_for(1, 0.2), 1)
        annual = {2012: dict(ocf=120.0, ni=100.0, shares=10.0), 2011: dict(ocf=1.0, ni=100.0, shares=8.0)}
        x = gq.components(rows, annual, pd.Timestamp('2013-03-01'))   # 2012 not usable before 31 Mar 2013
        self.assertAlmostEqual(x['cash'], 0.01)
        x = gq.components(rows, annual, pd.Timestamp('2013-04-15'))
        self.assertAlmostEqual(x['cash'], 1.2)
        self.assertAlmostEqual(x['dilution'], 0.25)
        annual[2012]['ni'] = -5.0
        self.assertEqual(gq.components(rows, annual, pd.Timestamp('2013-04-15'))['cash'], -1.0)

    def test_needs_eight_quarters(self):
        rows = gq.quarter_rows(quarters_for(1, 0.2), 1)
        self.assertIsNone(gq.components(rows, None, pd.Timestamp('2011-03-01')))

    def test_score_direction(self):
        f = pd.DataFrame({'g_med': [0.3, 0.1], 'g_stab': [0.01, 0.2], 'g_hits': [8, 2], 'eps_pos': [8, 3],
                          'cash': [1.2, -1.0], 'dilution': [0.0, 0.1], 'margin': [0.02, -0.03]})
        s = gq.score(f)
        self.assertGreater(s[0], s[1])
        f.loc[1, ['cash', 'dilution', 'margin']] = np.nan            # 4 components: no score
        self.assertTrue(np.isnan(gq.score(f)[1]))

    def test_study_end_to_end(self):
        rng = np.random.default_rng(7)
        idx = pd.bdate_range('2010-06-01', '2018-12-28')
        frames, tickers, quarters = {}, {}, {}
        for k in range(40):
            close = pd.Series(30 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, len(idx)))), idx)
            frames[f'S{k}'] = pd.DataFrame({'Open': close, 'High': close * 1.01, 'Low': close * 0.99, 'Close': close,
                                            'Volume': 5e6}, index=idx)
            tickers[k] = f'S{k}'
            for key, by in quarters_for(k, 0.02 * (k % 10), years=10).items():
                quarters.setdefault(key, {}).update(by)
        annual = {k: {y: dict(ocf=110.0, ni=100.0, shares=10.0) for y in range(2009, 2019)} for k in range(40)}
        r = gq.study(frames, quarters, annual, tickers, today='2019-01-02')
        self.assertEqual(r['stocks'], 40)
        self.assertGreater(r['P1']['ic'], 0.5)                       # steady growers keep growing in the toy data
        self.assertTrue(r['screen'])
        self.assertIn('Verdict', gq.report(r))


if __name__ == '__main__':
    unittest.main()
