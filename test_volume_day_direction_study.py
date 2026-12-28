import json
import unittest

import numpy as np
import pandas as pd

import volume_day_direction_study as dd
import volume_day_study as vd
from test_volume_day_study import frame


class DirectionTest(unittest.TestCase):
    def test_first_break(self):
        c = np.array([10, 10.5, 11.5, 8, 8, 8.0])
        h, l = np.full(6, 11.0), np.full(6, 9.0)
        way, when = dd.first_break(h, l, c, wait=3)
        self.assertEqual((way[0], when[0]), (1, 2))              # the later fall does not change the first break
        self.assertEqual((way[2], when[2]), (-1, 1))
        self.assertTrue(np.isnan(way[3:]).all())

    def test_entry_is_after_the_break(self):
        f = frame()
        cal = f.index
        base = np.zeros((2, 3))
        d = pd.DataFrame(dd.scan(f, cal, vd.Days(len(cal)), base), columns=dd.COLS)
        hit = d[d['dir'] != 0].iloc[0]
        b = int(hit['day'])
        self.assertAlmostEqual(hit['r10'], f['Close'].iloc[b + 10] / f['Open'].iloc[b + 1] - 1)
        i = b - int(hit['wait'])
        self.assertEqual(f['Volume'].iloc[i], 2.5e6)
        edge = f['High'].iloc[i] if hit['dir'] == 1 else f['Low'].iloc[i]
        self.assertGreater(hit['dir'] * (f['Close'].iloc[b] - edge), 0)
        self.assertGreater(base.sum(), len(d))

    def test_judge_needs_the_sign_of_the_break(self):
        c = {'n': 9, 't': 2.0, 'early': .004, 'late': .003, 'edge': .0035}
        self.assertEqual(dd.judge(c, 1), {'passes': True, 'usable': True})
        self.assertEqual(dd.judge(c, -1), {'passes': False, 'usable': False})

    def test_report(self):
        cal, base, parts = frame().index, np.zeros((2, 3)), []
        days = vd.Days(len(cal))
        for s in range(8):
            parts.append(dd.scan(frame(seed=s), cal, days, base))
        r = dd.summarize(pd.DataFrame(np.vstack(parts), columns=dd.COLS), days, base, cal)
        x = r['first']['down|2-3x']['all']
        self.assertAlmostEqual(x['up'] + x['down'] + x['none'], 1)
        json.dumps(r, allow_nan=False, default=float)
        self.assertIn('of 4 cells pass', dd.report(r, {'asof': '2014-01-31', 'stocks': 8}))


class TurnTest(unittest.TestCase):
    def test_rsi(self):
        self.assertAlmostEqual(dd.rsi(np.arange(1, 60, dtype=float))[-1], 100)
        self.assertAlmostEqual(dd.rsi(np.arange(60, 1, -1, dtype=float))[-1], 0)
        self.assertTrue(np.isnan(dd.rsi(np.arange(1, 60, dtype=float))[13]))

    def test_oversold_rebound_enters_after_the_next_day(self):
        n = 400
        step = np.random.default_rng(1).normal(0, 0.002, n)
        step[290:301] = -0.03                                    # a fall into a heavy day (300), then a rebound
        step[301] = 0.04
        c = 50 * np.exp(np.cumsum(step))
        v = np.full(n, 1e6)
        v[300] = 2.5e6
        o = np.r_[c[0], c[:-1]]
        f = pd.DataFrame({'Open': o, 'High': np.maximum(o, c), 'Low': np.minimum(o, c), 'Close': c, 'Volume': v},
                         index=pd.bdate_range('2011-06-01', periods=n))
        days, turned, any_ = vd.Days(n), [], {k: np.zeros(4) for k in ('any', 'down', 'up')}
        dd.scan(f, f.index, days, np.zeros((2, 3)), any_, turned)
        d = pd.DataFrame(np.vstack(turned), columns=dd.TURN_COLS).astype(float)
        x = d.iloc[0]
        self.assertEqual((len(d), x['up'], x['turn'], x['day0'], x['day']), (1, 0, 1, 300, 301))
        self.assertAlmostEqual(x['r10'], c[311] / o[302] - 1, places=5)
        self.assertAlmostEqual(x['a1'], c[301] / o[301] - 1, places=5)
        r = dd.summarize_turns(d, days, any_, f.index)
        self.assertEqual(r['after']['down|2-3x|1']['n'], 1)
        json.dumps(r, allow_nan=False, default=float)
        self.assertIn('Verdict', dd.report_turns(r))


if __name__ == '__main__':
    unittest.main()
