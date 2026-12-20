"""EPV growth-capex back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import epv_capex_backtest as eb


def fund_for(rows_by_year, cik=1):
    return {y: {cik: r} for y, r in rows_by_year.items()}


class EpvCapexTests(unittest.TestCase):
    def test_variants(self):
        rows = {}
        for k, y in enumerate(range(2014, 2020)):
            rows[y] = dict(ebit=100.0, capex=-60.0, dda=40.0, revenue=1000.0 + 100 * k, ppe=500.0)
        ep = eb.earnings_power(fund_for(rows), 1, 2019)
        self.assertAlmostEqual(ep['none'], 75.0)
        self.assertAlmostEqual(ep['now'], 75.0 - 20.0)                     # all capex above D&A deducted
        # growth capex each year = 500 / rev0 x 100 (about 45-50) -> maintenance about 10-15, below D&A
        self.assertGreater(ep['greenwald'], ep['now'])
        self.assertGreater(ep['greenwald'], ep['none'])

    def test_thin_history_is_skipped(self):
        rows = {2019: dict(ebit=100.0, capex=-60.0, dda=40.0, revenue=1000.0, ppe=500.0),
                2018: dict(ebit=90.0, capex=-60.0, dda=40.0, revenue=900.0, ppe=500.0)}
        self.assertIsNone(eb.earnings_power(fund_for(rows), 1, 2019))
        self.assertIsNone(eb.earnings_power({}, 1, 2019))

    def test_collect_reads_instants(self):
        frames = {('OperatingIncomeLoss', 'USD', 'CY2015'): {'data': [{'cik': 1, 'val': 5.0}]},
                  ('LongTermDebtNoncurrent', 'USD', 'CY2015Q4I'): {'data': [{'cik': 1, 'val': 7.0}]},
                  ('CashAndCashEquivalentsAtCarryingValue', 'USD', 'CY2015Q4I'): {'data': [{'cik': 1, 'val': 2.0}]}}
        d = eb.collect(lambda t, u, p: frames.get((t, u, p)), [2015])
        self.assertEqual(d[2015][1], dict(ebit=5.0, debt=7.0, cash=2.0))

    def test_study_finds_a_planted_signal_for_no_deduction(self):
        rng = np.random.default_rng(1)
        idx = pd.bdate_range('2012-06-01', '2026-11-30')
        n = 60
        ebit = rng.uniform(100, 400, n)                  # returns follow EBIT; capex above D&A is pure noise
        extra = rng.uniform(0, 250, n)
        fundamentals = {y: {c: dict(ebit=ebit[c], capex=-(50 + extra[c]), dda=50.0, revenue=3e9, ppe=1e9, shares=1e7)
                            for c in range(n)} for y in range(2006, 2025)}
        prices, tickers = {}, {}
        z = (ebit - 250) / 90
        for c in range(n):
            adj = 50 * np.exp(np.cumsum(0.25 * z[c] / 252 + rng.normal(0, 0.01, len(idx))))
            prices[f'S{c}'] = pd.DataFrame({'Close': np.full(len(idx), 50.0), 'Adj Close': adj, 'Stock Splits': 0.0},
                                           index=idx)
            tickers[c] = f'S{c}'
        r = eb.study(fundamentals, prices, tickers)
        self.assertGreater(len(r['years']), 10)
        self.assertTrue(r['summary']['none']['passes'])
        self.assertIn('Verdict', eb.report(r))


if __name__ == '__main__':
    unittest.main()
