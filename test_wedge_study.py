import json
import unittest

import numpy as np
import pandas as pd

import wedge_study as w


def bars(upper, lower, n=40, period=10):
    """Highs and lows that swing between two straight lines, touching both in each half."""
    x = np.arange(n)
    u, d = np.linspace(*upper, n), np.linspace(*lower, n)
    mid = (u + d) / 2 + (u - d) / 2 * np.cos(2 * np.pi * x / period) * .98
    band = .01 * (u - d)
    return np.minimum(mid + band, u), np.maximum(mid - band, d)


def frame(seed=0, n=600, move=0.0):
    """Random walk with a descending triangle in sessions 400-439 and a close below it on 440."""
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, .01, n)))
    c *= 110 / c[399]
    h, l = c * 1.005, c * .995
    h[400:440], l[400:440] = bars((120, 104), (100, 100))
    c[400:440] = (h[400:440] + l[400:440]) / 2
    c[440:] = 97 * np.exp(np.cumsum(rng.normal(move, .002, n - 440)))
    c[440] = 97
    h[440:], l[440:] = c[440:] * 1.004, c[440:] * .996
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({'Open': o, 'High': h, 'Low': l, 'Close': c, 'Volume': np.full(n, 1e6)},
                        index=pd.bdate_range('2011-06-01', periods=n))


class WedgeTest(unittest.TestCase):
    def test_types(self):
        for upper, lower, want in (((120, 90), (100, 85), 1), ((100, 112), (80, 107), 2), ((120, 104), (100, 100), 3),
                                   ((120, 120), (100, 116), 4), ((120, 112), (100, 108), 5), ((120, 100), (100, 80), 0)):
            kind, up, lo = w.lines(*bars(upper, lower), 40)
            self.assertEqual(kind[-1], want, (upper, lower))
            self.assertTrue((kind[:-1] == -1).all())
            self.assertAlmostEqual(up[-1], upper[1] + (upper[1] - upper[0]) / 39, delta=1.2)

    def test_lines_hold_every_bar(self):
        rng = np.random.default_rng(3)
        c = 100 * np.exp(np.cumsum(rng.normal(0, .01, 300)))
        y = np.lib.stride_tricks.sliding_window_view(c, 20)
        x = np.arange(20) - 9.5
        slope, mid = w.edge_line(y, x)
        gap = mid[:, None] + slope[:, None] * x - y
        self.assertGreater(gap.min(), -1e-9)
        self.assertTrue((np.sum(gap < 1e-9, axis=1) >= 2).all())

    def test_visits(self):
        self.assertEqual(list(w.visits(np.array([[1, 1, 0, 1, 0], [0, 0, 0, 0, 1]], bool))), [2, 1])

    def test_only_the_past_is_used(self):
        f = frame()
        h, l = f['High'].to_numpy(), f['Low'].to_numpy()
        whole, part = w.patterns(h, l), w.patterns(h[:450], l[:450])
        for a, b in zip(whole, part):
            np.testing.assert_array_equal(a[:450], b)

    def test_break_entry_and_control(self):
        f = frame()
        cal, days = f.index, w.Days(len(f))
        d = pd.DataFrame(w.scan(f, cal, days), columns=w.COLS)
        x = d[(d['day'] == 440) & (d['kind'] == w.BREAK_DOWN)]
        self.assertEqual(len(x), 1)
        self.assertEqual(x.iloc[0]['type'], 3)
        self.assertAlmostEqual(x.iloc[0]['r20'], f['Close'].iloc[460] / f['Open'].iloc[441] - 1)
        for k in (True, False):
            g = np.sort(d[(d['kind'] != w.FORMED) & ((d['type'] > 0) == k)]['day'].to_numpy())
            self.assertTrue((np.diff(g) >= w.GAP).all())

    def test_false_break(self):
        f = frame(move=.004)                                        # climbs back above the lower line
        d = pd.DataFrame(w.scan(f, f.index, w.Days(len(f))), columns=w.COLS)
        self.assertEqual(d[(d['day'] == 440) & (d['kind'] == w.BREAK_DOWN)].iloc[0]['false'], 1)

    def test_judge_needs_the_textbook_direction(self):
        c = {'n': 9, 't': -2.0, 'edge': -.01, 'early': -.01, 'late': -.01}
        self.assertEqual(w.judge(c, 'down'), {'passes': True, 'usable': False})
        self.assertFalse(w.judge(c, 'up')['passes'])

    def test_summary_and_report(self):
        cal, days, parts = frame().index, w.Days(600), []
        for s in range(8):
            parts.append(w.scan(frame(s), cal, days))
        r = w.summarize(pd.DataFrame(np.vstack(parts), columns=w.COLS), days, cal)
        json.dumps(r, allow_nan=False, default=float)
        self.assertIn('of 6 textbook breaks pass', w.report(r, {'asof': '2013-09-13', 'stocks': 8}))


if __name__ == '__main__':
    unittest.main()
