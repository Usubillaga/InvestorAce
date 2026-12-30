import json
import unittest

import numpy as np
import pandas as pd

import ladder_study as ls
import ladder_vol_study as lv
from test_ladder_study import flat, frame


class LadderVolTest(unittest.TestCase):
    def test_steps_grow_with_volatility_and_never_reach_zero(self):
        calm, wild = lv.drops('v50', .01), lv.drops('v50', .06)
        self.assertEqual((calm[0], len(calm)), (0, 6))
        self.assertAlmostEqual(calm[1], 1 - np.exp(-.5 * .01 * np.sqrt(21)))
        self.assertAlmostEqual((1 - wild[2]) / (1 - wild[1]), 1 - wild[1])
        self.assertTrue(calm[5] < wild[5] < 1)
        self.assertEqual(lv.drops('fixed', .06), lv.drops('fixed', .01))

    def test_fixed_steps_fill_like_the_first_study(self):
        f = frame()
        o, low, c = (f[k].to_numpy(float) for k in ('Open', 'Low', 'Close'))
        a = lv.fills(lv.drops('fixed', .02), o, low, 290, 541)
        b = ls.fills('ladder', o, low, c, c, c > 0, 290, 541)
        self.assertTrue(len(a) > 1 and np.allclose(a, b))

    def test_summary_report_and_json(self):
        cal, rows, rng = pd.bdate_range('2008-01-01', periods=3500), [], np.random.default_rng(1)
        for k in range(60):
            f = frame(slide=0.011 + 0.0001 * k, start=str(cal[k * 40].date()), after=0.001)
            wave = np.exp(rng.normal(0, .002 + .0003 * k, len(f)))
            f[['Open', 'High', 'Low', 'Close']] = f[['Open', 'High', 'Low', 'Close']].mul(wave, axis=0)
            rows += lv.scan(f'S{k}', f, flat(cal), [])
        r = lv.summarize(pd.DataFrame(rows))
        json.dumps(r, allow_nan=False)
        x = r['crash']['all']['plans']
        self.assertEqual(x['once']['shares'], 60)
        self.assertAlmostEqual(x['v50']['fixed']['all'], x['v50']['fair']['all'] - x['fixed']['fair']['all'])
        self.assertGreaterEqual(r['fallen']['all']['n'], r['crash']['all']['n'])
        self.assertIn('Verdict', lv.report(r, {'asof': '2026-01-01', 'stocks': 60}))


if __name__ == '__main__':
    unittest.main()
