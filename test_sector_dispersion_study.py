"""Sector dispersion study (no network)."""
import unittest

import numpy as np
import pandas as pd

import sector_dispersion_study as sd


def market(seed=2, n=3000, burst_at=(1500, 1800, 2100, 2400, 2700)):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('2000-01-03', periods=n)
    common = rng.normal(0.0003, 0.01, n)
    spread = np.full(n, 0.004)
    for b in burst_at:
        spread[b:b + 15] = 0.03                                   # sectors fly apart for three weeks
    ret = common[:, None] + rng.normal(0, 1, (n, 9)) * spread[:, None]
    px = pd.DataFrame(100 * np.exp(np.cumsum(ret, axis=0)), idx, list(sd.SECTORS))
    spy = pd.Series(100 * np.exp(np.cumsum(common)), idx)
    return px, spy


class DispersionTests(unittest.TestCase):
    def test_dispersion_of_identical_sectors_is_zero(self):
        ret = pd.DataFrame(np.tile(np.linspace(-0.01, 0.01, 40)[:, None], (1, 9)))
        self.assertAlmostEqual(float(sd.dispersion(ret).iloc[-1]), 0.0)

    def test_episodes_need_a_gap(self):
        z = pd.Series([0, 2.5, 2.1, 0, 2.2] + [0] * 25 + [3.0])
        self.assertEqual(sd.episodes(z, gap=21), [1, 30])

    def test_bootstrap_detects_a_planted_shift(self):
        rng = np.random.default_rng(0)
        v = rng.normal(0, 1, 5000)
        picks = np.arange(0, 5000, 250)
        v[picks] += 2.0
        obs, base, p = sd.bootstrap_p(v, picks, np.arange(5000), rng, draws=2000)
        self.assertLess(p, 0.01)
        _, _, p0 = sd.bootstrap_p(rng.normal(0, 1, 5000), picks, np.arange(5000), rng, draws=2000)
        self.assertGreater(p0, 0.01)

    def test_study_end_to_end(self):
        px, spy = market()
        r = sd.study(px, spy)
        dates = [e['date'] for e in r['events']]
        self.assertEqual(len(dates), 5)                           # the planted bursts (after the 1260 base)
        self.assertEqual(r['results']['21']['H1']['n'], 5)
        self.assertIsNotNone(r['results']['21']['H3']['p'])
        self.assertIn('Verdict', sd.report(r))
        self.assertEqual(set(r['now']['sectors_21d']), set(sd.SECTORS))


if __name__ == '__main__':
    unittest.main()
