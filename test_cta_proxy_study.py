import unittest

import numpy as np
import pandas as pd

import cta_proxy_study as cta


def walk(n=6000, seed=3, drift=0.0003):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('1990-01-01', periods=n)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(drift, 0.01, n))), index=idx)


class CtaProxyTest(unittest.TestCase):
    def test_position_signs_and_bounds(self):
        up = pd.Series(100 * np.exp(np.linspace(0, 0.5, 400) + np.random.default_rng(1).normal(0, 0.005, 400)),
                       index=pd.bdate_range('2020-01-01', periods=400))
        f = cta.position(up)
        self.assertGreater(f['pos'].iloc[-1], 0.2)
        down = 10000 / up
        self.assertLess(cta.position(down)['pos'].iloc[-1], -0.2)
        self.assertTrue((f['pos'].dropna().abs() <= 1).all())

    def test_events_are_spaced_and_first_days(self):
        f = cta.position(walk())
        ev = cta.events(f['pos'])
        self.assertTrue(ev)
        self.assertTrue(all(b - a >= cta.GAP for a, b in zip(ev, ev[1:])))
        self.assertTrue(all(i >= cta.MIN_HISTORY for i in ev))

    def test_pivots_and_scenarios(self):
        c = walk(800)
        t = cta.today(c)
        self.assertEqual(t['pivots']['21'], round(float(c.iloc[-22]), 2))
        s = t['scenarios']['21']
        self.assertLess(s['down2'], s['flat'])
        self.assertLess(s['flat'], s['up2'])

    def test_study_and_report(self):
        r = cta.study(walk())
        b = r['backtest']
        self.assertIn('63', b['horizons'])
        self.assertIn('p_b200', b['horizons']['63'])
        self.assertIsInstance(b['passed'], bool)
        txt = cta.report(r)
        self.assertIn('Pass rule', txt)
        self.assertIn('Pivots', txt)


if __name__ == '__main__':
    unittest.main()
