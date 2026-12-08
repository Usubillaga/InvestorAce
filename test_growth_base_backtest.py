"""Growth + base back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import growth_base_backtest as gb


def payload(values):
    return {'data': [{'cik': c, 'val': v} for c, v in values.items()]}


class GrowthBaseTests(unittest.TestCase):
    def test_collect_derives_q4_from_the_year(self):
        frames = {}
        for q, (rev, eps) in enumerate([(100, 1.0), (110, 1.1), (120, 1.2)], 1):
            frames[('Revenues', 'USD', f'CY2015Q{q}')] = payload({1: rev})
            frames[('EarningsPerShareDiluted', 'USD-per-shares', f'CY2015Q{q}')] = payload({1: eps})
        frames[('Revenues', 'USD', 'CY2015')] = payload({1: 460})
        frames[('EarningsPerShareDiluted', 'USD-per-shares', 'CY2015')] = payload({1: 4.6})
        q = gb.collect(lambda t, u, p: frames.get((t, u, p)), [2015])
        self.assertEqual(q[(2015, 4)][1]['rev'], 130)
        self.assertAlmostEqual(q[(2015, 4)][1]['eps'], 1.3)
        self.assertTrue(q[(2015, 4)][1]['rev_derived'])

    def test_growth_flags_are_point_in_time(self):
        q = {(2014, 1): {1: dict(rev=100, eps=0.10)}, (2014, 2): {1: dict(rev=100, eps=0.03)},
             (2015, 1): {1: dict(rev=120, eps=0.13)}, (2015, 2): {1: dict(rev=120, eps=0.05)}}
        table = gb.growth_table(q, 1)
        idx = pd.DatetimeIndex(['2015-04-30', '2015-05-22', '2015-08-21'])
        orig, strict = gb.growth_flags(table, idx)
        # 30 Apr: Q1 2015 not yet usable (50 days after 31 Mar = 20 May)
        self.assertFalse(orig[0])
        # 22 May: Q1 usable, sales +20%, EPS +30% -> original yes; only one quarter -> strict no
        self.assertTrue(orig[1])
        self.assertFalse(strict[1])
        # 21 Aug: Q2 usable, sales +20% twice, EPS 0.03 -> 0.05 (+67%) passes original, prior EPS < 0.05 fails strict
        self.assertTrue(orig[2])
        self.assertFalse(strict[2])

    def test_strict_needs_two_quarters_and_minimum_prior_eps(self):
        q = {(2014, 1): {1: dict(rev=100, eps=0.20)}, (2014, 2): {1: dict(rev=100, eps=0.20)},
             (2015, 1): {1: dict(rev=120, eps=0.30)}, (2015, 2): {1: dict(rev=118, eps=0.30)}}
        _, strict = gb.growth_flags(gb.growth_table(q, 1), pd.DatetimeIndex(['2015-08-21']))
        self.assertTrue(strict[0])
        q[(2015, 1)][1]['rev'] = 110                                # first quarter only +10%
        _, strict = gb.growth_flags(gb.growth_table(q, 1), pd.DatetimeIndex(['2015-08-21']))
        self.assertFalse(strict[0])

    def test_price_flags_use_only_the_past(self):
        idx = pd.date_range('2015-01-02', periods=80, freq='W-FRI')
        c = pd.Series(np.linspace(20, 40, 80), idx)
        w = pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * 0.99, 'Close': c, 'Volume': 1e7}, index=idx)
        a = gb.price_flags(w)
        b = gb.price_flags(w.iloc[:60])
        for k in ('liquid', 'base', 'loose', 'tight'):
            np.testing.assert_array_equal(a[k][:60], b[k])
        self.assertTrue(a['liquid'][-1])                            # $40 x 10M shares / 5 days >= $20M a day
        self.assertTrue(a['tight'][-1])                             # above a rising 30-week SMA

    def test_study_runs_end_to_end(self):
        rng = np.random.default_rng(1)
        idx = pd.bdate_range('2011-01-03', '2016-12-30')
        frames, tickers, quarters = {}, {}, {}
        for k in range(8):
            close = pd.Series(30 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, len(idx)))), idx)
            frames[f'S{k}'] = pd.DataFrame({'Open': close, 'High': close * 1.01, 'Low': close * 0.99, 'Close': close,
                                            'Volume': 5e6}, index=idx)
            tickers[k] = f'S{k}'
        for y in range(2010, 2017):
            for q in (1, 2, 3, 4):
                quarters[(y, q)] = {k: dict(rev=100 * 1.3 ** (y - 2010), eps=0.5 * 1.3 ** (y - 2010)) for k in range(8)}
        r = gb.study(frames, quarters, tickers, today='2017-01-02')
        self.assertEqual(r['assets'], 8)
        self.assertIn('passes', r['strict'])
        self.assertIn('Verdict', gb.report(r))
        self.assertIn('Post-hoc', gb.report(r))
        self.assertIn(13, r['cross_section']['price'])

    def test_cross_section_removes_the_common_week_return(self):
        idx = pd.DatetimeIndex(pd.date_range('2015-01-02', periods=20, freq='W-FRI'))
        cache = {}
        for k in range(40):
            f = np.full(20, 0.10 + 0.001 * k)                      # every stock earns ~10% in every week
            sig = np.zeros(20, bool)
            if k == 0:
                sig[:] = True                                      # the lowest-return stock signals
            cache[k] = dict(index=idx, liquid=np.ones(20, bool), fwd={hz: f for hz in gb.HORIZONS},
                            sig={v: sig for v in gb.VARIANTS})
        xs = gb.cross_section(cache)
        self.assertLess(xs['strict'][13]['excess'], 0)
        self.assertAlmostEqual(xs['strict'][13]['excess'], -0.0195, places=6)
        self.assertEqual(xs['strict']['by_year'][2015]['n'], 20)


if __name__ == '__main__':
    unittest.main()
