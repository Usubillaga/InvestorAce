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


if __name__ == '__main__':
    unittest.main()
