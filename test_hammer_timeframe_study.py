import json
import unittest

import numpy as np
import pandas as pd

import hammer_timeframe_study as ht


def frame(n=2600, seed=1):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, n)))
    o = c * (1 + rng.normal(0, 0.004, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.006, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.012, n)))
    v = rng.uniform(0.5e6, 3e6, n)
    idx = pd.bdate_range('2000-01-03', periods=n)
    return pd.DataFrame({'Open': o, 'High': h, 'Low': lo, 'Close': c, 'Volume': v}, index=idx)


class TimeframeTest(unittest.TestCase):
    def test_resample_drops_week_in_progress(self):
        f = frame(13)                                          # Mon 3 Jan 2000 .. Wed 19 Jan 2000
        w = ht.resample(f, 'W-FRI')
        self.assertEqual(list(w.index.strftime('%Y-%m-%d')), ['2000-01-07', '2000-01-14'])
        self.assertEqual(w['Volume'].iloc[0], f['Volume'].iloc[:5].sum())
        self.assertEqual(w['High'].iloc[1], f['High'].iloc[5:10].max())
        self.assertEqual(w['Open'].iloc[1], f['Open'].iloc[5])

    def test_resample_empty_frame(self):
        empty = frame(5).iloc[:0]                               # a ticker whose bars are all dropped (CI, 26 Dec)
        self.assertTrue(ht.resample(empty, 'W-FRI').empty)

    def test_study_runs_all_timeframes(self):
        frames = {f'S{i}': frame(seed=i) for i in range(6)}
        idx = frame(seed=99)
        members = pd.DataFrame(True, index=idx.index, columns=list(frames))
        u = {'sp500': (frames, idx, members, '2001-01-01'), 'ndx': (frames, idx, None, '2001-01-01'),
             'dax': (frames, idx, None, '2001-01-01')}
        r = ht.study(u)
        for k in u:
            for tf in ht.FRAMES:
                self.assertIn('main_vol2', r[k][tf]['variants'])
        self.assertGreater(r['sp500']['week']['baseline']['4']['n'], 0)
        self.assertLess(r['sp500']['month']['baseline']['3']['n'], r['sp500']['week']['baseline']['4']['n'])
        json.dumps(r, allow_nan=False, default=float)
        text = ht.report(r, '2010-01-01')
        self.assertIn('Week candles', text)
        self.assertIn('Confirmed in the Nasdaq-100 and the DAX', text)


if __name__ == '__main__':
    unittest.main()
