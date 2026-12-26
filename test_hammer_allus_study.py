import json
import unittest

import numpy as np
import pandas as pd

import hammer_allus_study as ha


def frame(n=900, seed=1, price=50.0):
    rng = np.random.default_rng(seed)
    c = price * np.exp(np.cumsum(rng.normal(0.0006, 0.01, n)))
    o = c * (1 + rng.normal(0, 0.003, n))
    h = np.maximum(o, c) * 1.004
    lo = np.minimum(o, c) * 0.996
    v = np.full(n, 1e6)
    idx = pd.bdate_range('2005-01-03', periods=n)
    return pd.DataFrame({'Open': o, 'High': h, 'Low': lo, 'Close': c, 'Volume': v}, index=idx)


def plant(f, step=41):
    for i in range(260, len(f) - 70, step):                 # green hammers on 3x volume after a 10-day dip
        c = f['Close'].iloc[i - 10] * 0.985
        f.iloc[i, :4] = [c * 0.995, c * 1.0005, c * 0.97, c]
        f.iloc[i, 4] = 3e6
    return f


class AllUsTest(unittest.TestCase):
    def test_universe_filters(self):
        data = [[1, 'Apple Inc.', 'AAPL', 'Nasdaq'], [1, 'Apple Inc.', 'AAPL-W', 'Nasdaq'],
                [2, 'ProShares Ultra Silver', 'AGQ', 'NYSE'], [3, 'Penny Corp', 'PNY', 'OTC'],
                [4, 'Berkshire', 'BRK-B', 'NYSE'], [5, 'Pref', 'X-PA', 'NYSE'], [6, 'Odd', 'A.B', 'NYSE']]
        self.assertEqual(ha.universe(data), ['AAPL', 'BRK-B'])          # X-PA: a preferred, left out

    def test_acc_mean_exact_median_sampled(self):
        acc = ha.Acc()
        acc.add(('g', 'early', 20), np.arange(1000, dtype=float))
        acc.add(('g', 'early', 20), np.array([np.nan, 5.0]))
        s = acc.stats(('g', 'early', 20))
        self.assertEqual(s['n'], 1001)
        self.assertAlmostEqual(s['mean'], (999 * 1000 / 2 + 5) / 1001)
        self.assertLess(abs(s['median'] - 500), 120)

    def test_scan_summarize_report(self):
        idx = frame(seed=99)
        acc, events = ha.Acc(), {k: [] for k in ha.VARIANTS}
        ha.scan('A', plant(frame(seed=1)), idx, 'never', acc, events, start=pd.Timestamp('2005-06-01'),
                split=pd.Timestamp('2007-01-01'))
        ha.scan('B', plant(frame(seed=2)), idx, 'ever', acc, events, start=pd.Timestamp('2005-06-01'),
                split=pd.Timestamp('2007-01-01'))
        ha.scan('C', plant(frame(seed=3, price=2.0)), idx, 'never', acc, events)   # under $5: left out
        self.assertGreater(len(events['main_vol2']), 0)
        self.assertNotIn('C', {r['ticker'] for r in events['main_vol2']})
        r = ha.summarize(events, acc, split=pd.Timestamp('2007-01-01'))
        self.assertEqual(r['variants']['main_vol2']['all']['n'],
                         r['variants']['main_vol2']['never']['n'] + r['variants']['main_vol2']['ever']['n'])
        json.dumps(r, allow_nan=False, default=float)
        text = ha.report(r, {'asof': '2008-06-01', 'tickers': 3, 'stocks': 3, 'never': 2})
        self.assertIn('Never in the S&P 500', text)
        self.assertIn('Verdict', text)


if __name__ == '__main__':
    unittest.main()
