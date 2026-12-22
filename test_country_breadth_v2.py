import unittest

import numpy as np
import pandas as pd

import country_breadth_v2 as v2
from test_country_breadth_study import panel


class CountryBreadthV2Test(unittest.TestCase):
    def test_path_worst(self):
        s = pd.Series([10.0, 9.0, 12.0, 8.0, 11.0], index=pd.bdate_range('2001-01-02', periods=5))
        w = v2.path_worst(s, h=2)
        self.assertAlmostEqual(w.iloc[0], -0.1)
        self.assertAlmostEqual(w.iloc[1], 8 / 9 - 1)
        self.assertTrue(np.isnan(w.iloc[-1]))

    def test_draws_respect_gap(self):
        rng = np.random.default_rng(0)
        vals = np.arange(300, dtype=float)
        m = v2.draw_means(np.arange(300), vals, 3, rng, draws=50, gap=42)
        self.assertTrue(np.isfinite(m).all())
        self.assertTrue(np.isnan(v2.draw_means(np.arange(10), vals, 3, rng, draws=5, gap=42)).all())

    def test_study_and_report(self):
        c = panel(2600, k=8, seed=3)
        crash = c.copy()
        crash.iloc[1200:1260] = crash.iloc[1199].to_numpy() * np.linspace(1, 0.7, 60)[:, None]
        crash.iloc[1260:] = crash.iloc[1260:].to_numpy() * 0.7 / (crash.iloc[1260].to_numpy() / crash.iloc[1259].to_numpy())
        orig = v2.DRAWS
        try:
            v2.DRAWS = 20
            r = v2.study(crash, crash.rename(columns=lambda x: x + 'L'))
        finally:
            v2.DRAWS = orig
        self.assertIn('checks', r)
        md = v2.report(r)
        self.assertIn('Checks:', md)
        self.assertIn('scored in the other', md)


if __name__ == '__main__':
    unittest.main()
