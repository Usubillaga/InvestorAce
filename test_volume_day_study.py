import json
import unittest

import numpy as np
import pandas as pd

import volume_day_study as vd


def frame(n=700, seed=1, price=50.0, drift=0.0):
    """Random stock; every 37th day has 2.5x volume and falls (even) or rises (odd); after a down day it adds drift."""
    rng = np.random.default_rng(seed)
    step = rng.normal(0, 0.01, n)
    v = np.full(n, 1e6)
    for j, i in enumerate(range(230, n - 15, 37)):
        step[i] = -0.03 if j % 2 == 0 else 0.03
        v[i] = 2.5e6
        if j % 2 == 0:
            step[i + 2:i + 11] += drift
    c = price * np.exp(np.cumsum(step))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) * 1.001, 'Low': np.minimum(o, c) * 0.999, 'Close': c,
                         'Volume': v}, index=pd.bdate_range('2011-06-01', periods=n))


def run(drift, stocks=12):
    cal = frame().index
    days, parts = vd.Days(len(cal)), []
    for s in range(stocks):
        f = frame(seed=s, drift=drift if s < stocks // 2 else 0.0)
        if s >= stocks // 2:
            f['Volume'] = 1e6                                    # the comparison stocks have no heavy day
        parts.append(vd.scan(f, cal, np.full(len(cal), s % 2 == 0), days))
    d = pd.DataFrame(np.vstack([p for p in parts if p is not None]), columns=vd.COLS)
    return vd.summarize(d, days, cal, split=pd.Timestamp('2013-01-01')), d, cal


class VolumeDayTest(unittest.TestCase):
    def test_sides_entry_and_no_lookahead(self):
        cal = frame().index
        days = vd.Days(len(cal))
        f = frame()
        rows = pd.DataFrame(vd.scan(f, cal, np.zeros(len(cal), bool), days), columns=vd.COLS)
        self.assertEqual(int(rows['day'].iloc[0]), 230)
        self.assertEqual(rows['up'].iloc[0], 0)
        self.assertEqual(rows['up'].iloc[1], 1)
        self.assertAlmostEqual(rows['ratio'].iloc[0], 2.5)
        want = f['Close'].iloc[240] / f['Open'].iloc[231] - 1     # next open to the close 10 sessions later
        self.assertAlmostEqual(rows['r10'].iloc[0], want)
        cut = pd.DataFrame(vd.scan(f.iloc[:300], cal, np.zeros(len(cal), bool), vd.Days(len(cal))), columns=vd.COLS)
        self.assertAlmostEqual(cut['ratio'].iloc[0], rows['ratio'].iloc[0])

    def test_illiquid_left_out(self):
        cal = frame().index
        days = vd.Days(len(cal))
        self.assertIsNone(vd.scan(frame(price=2.0), cal, np.zeros(len(cal), bool), days))
        self.assertEqual(days.n.sum(), 0)

    def test_planted_edge_is_found_on_the_right_side(self):
        r, d, _ = run(drift=0.004)
        c = r['cells']['down|2-3x|all']
        self.assertGreater(c['edge'], 0.01)
        self.assertEqual(c['n'], r['cells']['down|2-3x|member']['n'] + r['cells']['down|2-3x|other']['n'])
        self.assertEqual(r['cells']['down|>3x|all']['n'], 0)

    def test_judge(self):
        ok = {'n': 9, 't': 2.0, 'early': .004, 'late': .003, 'edge': .0035}
        self.assertEqual(vd.judge(ok), {'passes': True, 'usable': True})
        self.assertEqual(vd.judge({**ok, 'edge': .001}), {'passes': True, 'usable': False})
        self.assertEqual(vd.judge({**ok, 'late': -.001})['passes'], False)
        down = {'n': 9, 't': -2.0, 'early': -.004, 'late': -.003, 'edge': -.0035}
        self.assertEqual(vd.judge(down), {'passes': True, 'usable': False})

    def test_nw_t(self):
        x = np.random.default_rng(3).normal(0.1, 1, 4000)
        self.assertAlmostEqual(vd.nw_t(x, lag=0), x.mean() / (x.std() / np.sqrt(4000)), places=6)
        self.assertLess(vd.nw_t(np.repeat(x[:400], 10)), vd.nw_t(np.repeat(x[:400], 10), lag=0))

    def test_report_and_json(self):
        r, _, cal = run(drift=0.0)
        json.dumps(r, allow_nan=False, default=float)
        text = vd.report(r, {'asof': '2014-01-31', 'stocks': 12})
        self.assertIn('Verdict', text)
        self.assertIn('Session by session', text)


if __name__ == '__main__':
    unittest.main()
