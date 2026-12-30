import json
import unittest

import numpy as np
import pandas as pd

import ladder_study as ls


def frame(n=700, slide=0.012, start='2010-01-04', after=0.0):
    """Rises 250 sessions, then slides to session 330 and moves by `after` a day."""
    step = np.r_[np.full(250, 0.001), np.full(80, -slide), np.full(n - 330, after)]
    c = 100 * np.exp(np.cumsum(step))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c), 'Low': np.minimum(o, c), 'Close': c, 'Volume': np.full(n, 1e6)},
                        index=pd.bdate_range(start, periods=n))


def flat(index):
    return pd.DataFrame({'Open': 100.0, 'High': 100.0, 'Low': 100.0, 'Close': 100.0, 'Volume': 1e6}, index=index)


class LadderTest(unittest.TestCase):
    def test_ladder_fills_at_the_limit_or_a_lower_open_and_expires(self):
        o = np.array([100.0, 98, 90, 100] + [100] * 200)
        low = np.array([99.0, 94, 88, 99] + [99] * 126 + [50] * 74)
        c, sma, up = o.copy(), np.full(204, 1000.0), np.zeros(204, bool)
        got = ls.fills('ladder', o, low, c, sma, up, 0, 203)
        self.assertEqual(got, [(0, 100.0, 10), (1, 95.0, 10), (2, 90.0, 10)])     # -5% at the limit, -10% at the open
        self.assertEqual(ls.fills('wait', o, low, c, sma, up, 0, 203), [])
        self.assertEqual(sum(q for _, _, q in ls.fills('monthly', o, low, c, sma, up, 0, 203)), 60)

    def test_outcome_by_hand(self):
        low, c, spy = np.array([90.0, 80, 110]), np.array([95.0, 85, 120]), np.full(3, 50.0)
        got = {'p0': 100.0, 'fills': [(0, 100.0, 10), (1, 90.0, 10)]}
        ret, worst, held, avg, index = ls.outcome(got, low, c, 0, 2, spy, spy)
        self.assertAlmostEqual(ret, (20 * 120 * 0.999 - 1900 * 1.001) / 6000)
        self.assertAlmostEqual(worst, (20 * 80 - 1900 * 1.001) / 6000)
        self.assertEqual(held, 20)
        self.assertAlmostEqual(avg, -0.05)
        self.assertEqual(index, 0)

    def test_delisted_year_is_kept_and_an_unfinished_year_is_not(self):
        f = frame(n=400)
        self.assertEqual(ls.scan('A', f, flat(f.index), []), [])
        rows = ls.scan('A', f, flat(pd.bdate_range('2010-01-04', periods=600)), [(pd.Timestamp('2009-01-01'), None)])
        self.assertTrue(rows and rows[0]['cut'] and rows[0]['member'])
        self.assertLess(rows[0]['once_ret'], 0)

    def test_summary_report_and_json(self):
        cal, rows = pd.bdate_range('2008-01-01', periods=3500), []
        for k in range(60):
            f = frame(slide=0.011 + 0.0001 * k, start=str(cal[k * 40].date()), after=0.001)
            rows += ls.scan(f'S{k}', f, flat(cal), [])
        r = ls.summarize(pd.DataFrame(rows))
        json.dumps(r, allow_nan=False)
        x = r['all']['plans']
        self.assertAlmostEqual(x['once']['fair'], 0)
        self.assertEqual(x['once']['shares'], 60)
        self.assertLess(x['once']['mean'], x['ladder']['mean'])            # the slide goes on after the signal
        self.assertIn('Verdict', ls.report(r, {'asof': '2026-01-01', 'stocks': 60}))


if __name__ == '__main__':
    unittest.main()
