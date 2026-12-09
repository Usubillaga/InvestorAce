import unittest

import numpy as np
import pandas as pd

import pit_growth_backtest as pb


def world(signal_from_quarter, seed=1, n=60):
    """Synthetic panel: each stock has quarterly revenue YoY that drifts; next-13-week return follows
    either the quarter reading or the fiscal-year reading."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range('2010-06-01', '2026-11-30')
    quarters, annual, frames, tickers = {}, {}, {}, {}
    for k in range(n):
        cik, sym = 1000 + k, f'S{k:02d}'
        tickers[cik] = sym
        rev, sh = 1e9, 1e8
        g_path = {}
        for y in range(2009, 2027):
            tot = 0
            for q in (1, 2, 3, 4):
                growth = rng.normal(0.08, 0.15)
                g_path[(y, q)] = growth
                prev = (quarters.get((y - 1, q)) or {}).get(cik, {}).get('rev')
                val = prev * (1 + growth) if prev else rev
                quarters.setdefault((y, q), {})[cik] = dict(rev=val, sh=sh * (1 + rng.normal(0, .01)))
                tot += val
            annual.setdefault(y, {})[cik] = dict(rev=tot, sh=sh)
        # price: weekly drift set by the reading usable at that time
        q_t, fy_t = pb.readings(quarters, annual, cik)
        logp, px = np.log(50.0), []
        for d in days:
            row = pb.at(q_t if signal_from_quarter else fy_t, d, 400)
            mu = 0.0 if row is None or row['g'] is None else row['g'] / 100 * 0.004
            logp += mu + rng.normal(0, 0.01)
            px.append(np.exp(logp))
        c = pd.Series(px, index=days)
        frames[sym] = pd.DataFrame(dict(Open=c, High=c, Low=c, Close=c, Volume=2e6), index=days)
    return frames, quarters, annual, tickers


class PitGrowthTests(unittest.TestCase):
    def test_bands_and_composite(self):
        g, r, d = pb.components(25.0, -3.0)
        self.assertEqual((g, d), (8.5, 8.5))       # 25% < 40% band edge; -3% < -1%
        self.assertEqual(r, 7.5)
        self.assertIsNone(pb.composite(g, None, d))
        self.assertAlmostEqual(pb.composite(g, r, d), (0.10 * 8.5 + 0.03 * 7.5 + 0.02 * 8.5) / 0.15)

    def test_point_in_time_lags(self):
        quarters = {(2020, 1): {1: dict(rev=110)}, (2019, 1): {1: dict(rev=100)}}
        q, fy = pb.readings(quarters, {}, 1)
        self.assertEqual(q.index[0], pd.Timestamp('2020-03-31') + pd.Timedelta(days=50))
        self.assertIsNone(pb.at(q, pd.Timestamp('2020-05-19'), 400))      # one day before usable
        self.assertAlmostEqual(pb.at(q, pd.Timestamp('2020-05-20'), 400)['g'], 10.0)
        self.assertIsNone(pb.at(q, pd.Timestamp('2021-03-01'), pb.STALE_Q_DAYS))   # stale
        self.assertIsNone(fy)

    def test_q4_derived_from_year_minus_three_quarters(self):
        frames = {('Revenues', 'USD', 'CY2020Q1'): 10, ('Revenues', 'USD', 'CY2020Q2'): 20,
                  ('Revenues', 'USD', 'CY2020Q3'): 30, ('Revenues', 'USD', 'CY2020'): 100}
        get = lambda tag, unit, period: ({'data': [dict(cik=7, val=frames[(tag, unit, period)])]}
                                         if (tag, unit, period) in frames else None)
        quarters, annual = pb.collect(get, [2020])
        self.assertEqual(quarters[(2020, 4)][7]['rev'], 40)
        self.assertEqual(annual[2020][7]['rev'], 100)

    def test_rule_finds_a_quarter_edge_and_rejects_a_fiscal_year_edge(self):
        today = pd.Timestamp('2026-12-09')
        r = pb.study(*world(True), today=today)
        self.assertTrue(r['checks']['a'], r['ic_difference'])
        r2 = pb.study(*world(False, seed=2), today=today)
        self.assertFalse(r2['confirmed'])
        self.assertLess(r2['ic_difference']['all']['ic'], 0)
        self.assertIn('NOT CONFIRMED', pb.report(r2))


if __name__ == '__main__':
    unittest.main()
