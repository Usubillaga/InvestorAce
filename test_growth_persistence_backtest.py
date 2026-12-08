"""Growth persistence back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import growth_persistence_backtest as gp


def table(rows):
    """growth_table-like frame from [(end, rev_g, eps, eps_prev)]."""
    t = pd.DataFrame([dict(end=pd.Timestamp(e), rev_g=g, eps=a, eps_prev=b) for e, g, a, b in rows])
    t['avail'] = t['end'] + pd.Timedelta(days=50)
    return t.set_index('avail')


class PersistenceTests(unittest.TestCase):
    def test_growth_quarter(self):
        self.assertTrue(gp.growth_quarter(0.2, 1.3, 1.0))
        self.assertFalse(gp.growth_quarter(0.2, 1.1, 1.0))         # EPS +10%
        self.assertFalse(gp.growth_quarter(0.1, 1.3, 1.0))         # sales +10%
        self.assertFalse(gp.growth_quarter(0.2, 0.3, -0.1))        # loss a year earlier

    def test_persistence_uses_only_usable_quarters(self):
        ends = pd.date_range('2013-03-31', periods=8, freq='QE')
        t = table([(e, 0.2, 1.3, 1.0) if k < 6 else (e, 0.0, 1.0, 1.0) for k, e in enumerate(ends)])
        idx = pd.DatetimeIndex([ends[2] + pd.Timedelta(days=60), ends[5] + pd.Timedelta(days=60),
                                ends[7] + pd.Timedelta(days=60), ends[3] + pd.Timedelta(days=10)])
        p = gp.persistence(t, idx)
        self.assertEqual(p[0], -1)                                 # only 3 quarters usable
        self.assertEqual(p[1], 6)                                  # 6 usable, all growth
        self.assertEqual(p[2], 6)                                  # 8 usable, last two not growth
        self.assertEqual(p[3], -1)                                 # Q4 of the 4th not usable yet -> still 3
        self.assertEqual([gp.bucket(x) for x in (6, 4, 2, -1)], ['HIGH', 'MID', 'LOW', None])

    def test_sample_mask_takes_the_last_week_of_the_month(self):
        idx = pd.date_range('2015-01-02', '2015-12-31', freq='W-FRI')
        days = idx[gp.sample_mask(idx)]
        self.assertEqual([d.month for d in days], [2, 5, 8, 11])
        self.assertEqual([str(d.date()) for d in days], ['2015-02-27', '2015-05-29', '2015-08-28', '2015-11-27'])

    def test_methods_on_a_planted_effect(self):
        rng = np.random.default_rng(3)
        dates = pd.date_range('2012-02-24', periods=40, freq='13W')
        rows = []
        for d in dates:
            for k in range(60):
                pers = k % 9
                fwd = 0.02 + 0.01 * (pers - 4) + rng.normal(0, 0.01)
                rows.append(dict(date=d, sym=f'S{k}', fwd=fwd, signal=k % 3 == 0, pers=pers, dv=1e7 * (k + 1)))
        panel = pd.DataFrame(rows)
        panel['excess'] = panel['fwd'] - panel.groupby('date')['fwd'].transform('mean')
        panel['bucket'] = panel['pers'].map(gp.bucket)
        m1 = gp.excess_by_bucket(panel)
        self.assertGreater(m1['HIGH']['excess'], 0)
        self.assertLess(m1['LOW']['excess'], 0)
        self.assertGreater(m1['HIGH']['t'], 2)
        self.assertGreater(gp.rank_ic(panel)['ic'], 0.5)
        m3 = gp.portfolios(panel)
        self.assertGreater(m3['spread']['mean'], 0)
        self.assertGreater(m3['HIGH']['cagr'], m3['LOW']['cagr'])
        la = gp.lookahead(panel, {f'S{k}': k for k in range(60)})
        self.assertIn('often', la)

    def test_study_end_to_end(self):
        rng = np.random.default_rng(5)
        idx = pd.bdate_range('2010-06-01', '2016-12-30')
        frames, tickers, quarters = {}, {}, {}
        for k in range(6):
            close = pd.Series(30 * np.exp(np.cumsum(rng.normal(0.0005, 0.012, len(idx)))), idx)
            frames[f'S{k}'] = pd.DataFrame({'Open': close, 'High': close * 1.01, 'Low': close * 0.99, 'Close': close,
                                            'Volume': 5e6}, index=idx)
            tickers[k] = f'S{k}'
        for y in range(2009, 2017):
            for q in (1, 2, 3, 4):
                quarters[(y, q)] = {k: dict(rev=100 * 1.3 ** (y - 2009), eps=0.5 * 1.3 ** (y - 2009)) for k in range(6)}
        r = gp.study(frames, quarters, tickers, today='2017-01-02')
        self.assertEqual(r['stocks'], 6)
        self.assertIn('checks', r)
        self.assertIn('Verdict', gp.report(r))


if __name__ == '__main__':
    unittest.main()
