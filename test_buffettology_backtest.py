"""Buffettology back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import buffettology_backtest as bb


class BuffettologyTests(unittest.TestCase):
    def test_matches_the_spreadsheet_sample(self):
        # Altria sample in the user's sheet (Aug 1999), at its 5% short rate: D31 = 11.7465%, B31 low P/E = 8.5765%
        avg = bb.expected_return(0.3578, 0.69, 15941, 85954.2, 10.3, 21.4, rate=0.05)
        low = bb.expected_return(0.3578, 0.69, 15941, 85954.2, 10.3, 10.3, rate=0.05)
        self.assertAlmostEqual(avg, 0.1174654911936612, places=10)
        # with both P/Es at the low the average equals the low, which is the sheet's B31
        self.assertAlmostEqual(low, 0.08576530457881452, places=10)

    def test_no_answer_where_the_sheet_breaks(self):
        self.assertIsNone(bb.expected_return(0.2, 0.3, -100, 1000, 10, 20))     # negative equity
        self.assertIsNone(bb.expected_return(-0.05, 0.3, 100, 1000, 10, 20))    # losses
        self.assertIsNone(bb.expected_return(0.2, 0.3, 100, 0, 10, 20))
        # payout outside [0, 1] is clipped, not extrapolated
        self.assertEqual(bb.expected_return(0.2, 1.7, 100, 1000, 10, 20), bb.expected_return(0.2, 1.0, 100, 1000, 10, 20))

    def test_inputs_are_point_in_time(self):
        f = {y: {1: dict(ni=10.0 + y - 2010, equity=100.0, div=-4.0)} for y in range(2008, 2020)}
        f[2019][1]['ni'] = 20.0
        x = bb.inputs(f, 1, 2015, {2012: 12.0, 2013: 15.0, 2014: 9.0, 2016: 99.0})
        self.assertAlmostEqual(x['roe'], np.mean([(10.0 + y - 2010) / 100 for y in range(2009, 2016)]))   # 2008 has no starting equity
        self.assertEqual((x['pe_low'], x['pe_high']), (9.0, 15.0))              # 2016 is in the future, excluded
        self.assertAlmostEqual(x['payout'], 4.0 / 15.0)
        self.assertIsNone(bb.inputs(f, 1, 2015, {2014: 9.0, 2013: 15.0}))       # fewer than 3 P/Es
        self.assertIsNone(bb.inputs(f, 1, 2011, {2009: 9.0, 2010: 10.0, 2011: 12.0}))   # fewer than 5 ROE years

    def test_study_ranks_and_scores(self):
        rng = np.random.default_rng(0)
        idx = pd.bdate_range('2010-06-01', '2019-12-31')
        fundamentals, prices, tickers = {}, {}, {}
        for c in range(60):
            tickers[c] = f'S{c}'
            drift = 0.0002 * (c % 7)
            close = pd.Series(100 * np.exp(np.cumsum(drift + rng.normal(0, 0.01, len(idx)))), idx)
            prices[f'S{c}'] = pd.DataFrame({'Close': close, 'Adj Close': close, 'Stock Splits': 0.0})
        for y in range(2008, 2018):
            fundamentals[y] = {c: dict(ni=50.0 + c, equity=400.0 + 5 * c, div=-10.0, ocf=80.0 + c, capex=-20.0,
                                       revenue=3e9, shares=10.0) for c in range(60)}
        r = bb.study(fundamentals, prices, tickers)
        self.assertTrue(r['years'])
        first = min(r['years'])
        self.assertGreaterEqual(first, 2013)                                    # P/E band needs three past rebalances
        for v in bb.VARIANTS:
            self.assertIsNotNone(r['means'][v]['ic'])
        self.assertIn('passes', r['summary']['buffett'])
        self.assertIn('Verdict', bb.report(r))


if __name__ == '__main__':
    unittest.main()
