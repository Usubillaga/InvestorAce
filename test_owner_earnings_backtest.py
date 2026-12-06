"""Owner earnings back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import owner_earnings_backtest as ob


def payload(values):
    return {'data': [{'cik': c, 'val': v} for c, v in values.items()]}


class OwnerEarningsTests(unittest.TestCase):
    def test_cash_flow_variants(self):
        prior = dict(revenue=1000.0, ppe=500.0)
        row = dict(ocf=300.0, capex=-150.0, revenue=1100.0, dda=120.0, amort=40.0)
        cf = ob.cash_flows(row, prior)
        self.assertEqual(cf['fcf'], 150.0)                       # all capex
        self.assertEqual(cf['owner_dep'], 300.0 - 80.0)          # depreciation = D&A minus intangible amortisation
        self.assertEqual(cf['owner_gw'], 300.0 - 100.0)          # growth capex 0.5 x 100 = 50 -> maintenance 100
        shrink = dict(row, revenue=900.0)
        self.assertEqual(ob.cash_flows(shrink, prior)['owner_gw'], 150.0)   # no growth: all capex is maintenance
        big = dict(row, revenue=2000.0)
        self.assertEqual(ob.cash_flows(big, prior)['owner_gw'], 300.0)      # maintenance never below 0
        self.assertIsNone(ob.cash_flows(dict(row, ocf=None), prior))
        self.assertIsNone(ob.cash_flows(row, None))

    def test_collect_prefers_the_first_tag_and_reads_instants(self):
        frames = {('NetCashProvidedByUsedInOperatingActivities', 'USD', 'CY2015'): payload({1: 10.0}),
                  ('NetCashProvidedByUsedInOperatingActivitiesContinuingOperations', 'USD', 'CY2015'): payload({1: 99.0, 2: 7.0}),
                  ('PropertyPlantAndEquipmentNet', 'USD', 'CY2015Q4I'): payload({1: 5.0}),
                  ('WeightedAverageNumberOfDilutedSharesOutstanding', 'shares', 'CY2015'): payload({1: 3.0})}
        data = ob.collect(lambda t, u, p: frames.get((t, u, p)), [2015])
        self.assertEqual(data[2015][1]['ocf'], 10.0)
        self.assertEqual(data[2015][2]['ocf'], 7.0)
        self.assertEqual(data[2015][1]['ppe'], 5.0)
        self.assertEqual(data[2015][1]['shares'], 3.0)

    def test_raw_price_undoes_later_splits_only(self):
        idx = pd.bdate_range('2020-01-01', periods=5)
        close = pd.Series([10.0] * 5, index=idx)
        splits = pd.Series([0, 0, 4.0, 0, 0], index=idx, dtype=float)
        self.assertEqual(ob.raw_price(close, splits, idx[0]), 40.0)
        self.assertEqual(ob.raw_price(close, splits, idx[3]), 10.0)

    def test_study_finds_a_planted_owner_signal(self):
        rng = np.random.default_rng(0)
        idx = pd.bdate_range('2010-06-01', '2026-11-30')
        fundamentals, prices, tickers = {}, {}, {}
        n = 60
        dep = rng.uniform(50, 250, n)                     # owner earnings 300 - dep drive the returns
        growth = rng.uniform(0, 200, n)                   # growth capex: noise for FCF, unrelated to returns
        for y in range(2008, 2025):
            fundamentals[y] = {c: dict(ocf=300.0, capex=-(dep[c] + growth[c]), dep=dep[c], revenue=3e9, ppe=1e9,
                                       shares=1e7) for c in range(n)}
        owner = (300 - dep - 175) / 75                    # standardised
        for c in range(n):
            # returns rise with owner earnings; the traded price stays flat, so the yield is the planted signal
            adj = 50 * np.exp(np.cumsum(0.08 * owner[c] / 252 + rng.normal(0, 0.01, len(idx))))
            prices[f'S{c}'] = pd.DataFrame({'Close': np.full(len(idx), 50.0), 'Adj Close': adj, 'Stock Splits': 0.0},
                                           index=idx)
            tickers[c] = f'S{c}'
        r = ob.study(fundamentals, prices, tickers)
        self.assertGreater(len(r['years']), 10)
        self.assertGreater(r['summary']['owner_dep']['ic_diff'], 0)
        self.assertTrue(r['summary']['owner_dep']['passes'])
        self.assertIn('Verdict', ob.report(r))


if __name__ == '__main__':
    unittest.main()
