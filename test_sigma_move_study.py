import json
import unittest

import numpy as np
import pandas as pd

import sigma_move_study as sm
import volume_day_study as vd


def frame(seed=1, n=500, bounce=0.0):
    """Quiet stock; at 300 a slide ends in a 5-sigma-like fall on heavy volume, the next day rebounds."""
    step = np.random.default_rng(seed).normal(0, 0.01, n)
    step[290:300] = -0.008
    step[300] = -0.026
    step[301] = 0.01
    step[302:312] += bounce
    c = 50 * np.exp(np.cumsum(step))
    o = np.r_[c[0], c[:-1]]
    v = np.full(n, 1e6)
    v[300] = 2.5e6
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c), 'Low': np.minimum(o, c), 'Close': c, 'Volume': v},
                        index=pd.bdate_range('2011-06-01', periods=n))


def run(stocks=6):
    cal, parts = frame().index, []
    days, count = vd.Days(len(cal)), {'days': 0, **{f'{s}|{b}': 0 for s in sm.SIDES for b in sm.BANDS}}
    for s in range(stocks):
        parts.append(sm.scan(frame(seed=s), cal, days, count))
    return pd.DataFrame(np.vstack(parts), columns=sm.COLS), days, count, cal


class SigmaTest(unittest.TestCase):
    def test_zscore_leaves_the_day_itself_out(self):
        c = frame()['Close'].to_numpy()
        r = np.diff(np.log(c))
        self.assertAlmostEqual(sm.zscore(c)[300], r[299] / np.std(r[239:299], ddof=1))
        self.assertTrue(np.isnan(sm.zscore(c)[:61]).all())

    def test_normal_moves_match_the_bell_curve(self):
        c = np.exp(np.cumsum(np.random.default_rng(5).normal(0, 0.01, 200000)))
        z = np.abs(sm.zscore(c))
        self.assertAlmostEqual(np.nanmean((z >= 2) & (z <= 3)) / 2, sm.GAUSS['2-3s'], delta=0.003)

    def test_planted_fall_and_entry(self):
        d, days, count, cal = run()
        x = d[d['day0'] == 300]
        self.assertGreater(len(x), 0)
        self.assertTrue((x['up'] == 0).all() and (x['vol'] == 1).all() and (x['turn'] == 1).all())
        f = frame(seed=0)
        self.assertAlmostEqual(x.iloc[0]['r10'], f['Close'].iloc[311] / f['Open'].iloc[302] - 1)
        self.assertAlmostEqual(x.iloc[0]['a10'], f['Close'].iloc[310] / f['Open'].iloc[301] - 1)

    def test_summary_and_report(self):
        d, days, count, cal = run()
        r = sm.summarize(d, days, count, cal)
        self.assertLessEqual(r['cells']['down|2-3s|rsi_vol']['n'], r['cells']['down|2-3s|rsi']['n'])
        self.assertLessEqual(r['cells']['down|2-3s|rsi']['n'], r['cells']['down|2-3s|move']['n'])
        json.dumps(r, allow_nan=False, default=float)
        self.assertIn('of 4 cells pass', sm.report(r, {'asof': '2013-04-30', 'stocks': 6}))


if __name__ == '__main__':
    unittest.main()
