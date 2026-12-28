import json
import unittest

import numpy as np
import pandas as pd

import investor_paper_watch as ipw
import investor_weight_study as s

Q = pd.date_range('2014-03-31', periods=40, freq='QE')


def buys(edge, who=(*ipw.FOLLOW, 'X', 'Y'), n=8, seed=3, level=0.0):
    """n purchases per investor and quarter; the excess rises by `edge` from the lightest to the heaviest."""
    rng, rows = np.random.default_rng(seed), []
    for w in who:
        for p in Q:
            rank = rng.permutation(n)
            d = level + edge * rank / (n - 1) + rng.normal(0, 0.08, n)
            rows.append(pd.DataFrame({'who': w, 'period': p, 't': [f'S{i}' for i in range(n)], 'weight': 0.006 + 0.02 * rank,
                                      'grew': np.inf, 'd126': d, 'd252': 1.5 * d}))
    return pd.concat(rows, ignore_index=True)


class WeightTest(unittest.TestCase):
    def test_a_real_effect_passes(self):
        r = s.summarize(buys(0.10), draws=50)
        self.assertTrue(r['passes'])
        self.assertAlmostEqual(r['groups']['three']['d126']['mean'], 0.10 * 4 / 7, delta=0.015)
        self.assertGreater(r['groups']['three']['d126']['shuffles'], 0.95)
        json.dumps(r, allow_nan=False, default=float)
        self.assertIn('do better: passes', s.report(r, 'x'))

    def test_better_investors_who_concentrate_are_not_an_effect_of_weight(self):
        a = buys(0, who=ipw.FOLLOW[:1], level=0.10)
        b = buys(0, who=[*ipw.FOLLOW[1:], 'X'], seed=4)
        r = s.summarize(pd.concat([a.assign(weight=a['weight'] * 2), b]), draws=20)
        self.assertLess(abs(r['groups']['three']['d126']['mean']), 0.02)

    def test_needs_the_other_investors_and_a_gain_over_the_index(self):
        x = buys(0.10)
        other = x['who'].isin(['X', 'Y'])
        flip = x.assign(d126=np.where(other, -x['d126'], x['d126']), d252=np.where(other, -x['d252'], x['d252']))
        self.assertFalse(s.summarize(flip, draws=5)['passes'])
        self.assertFalse(s.summarize(x.assign(d126=x['d126'] - 0.5, d252=x['d252'] - 0.5), draws=5)['passes'])

    def test_middle_and_single_purchases_are_left_out(self):
        x = pd.DataFrame({'who': ['A'] * 3 + ['B'], 'period': Q[0], 't': list('abcd'), 'weight': [0.3, 0.2, 0.1, 0.9],
                          'd126': [0.05, 9.0, 0.01, 7.0]})
        q = s.halves(x, 126)
        self.assertAlmostEqual(q['diff'].iloc[0], 0.04)
        self.assertAlmostEqual(q['heavy'].iloc[0], 0.05)


if __name__ == '__main__':
    unittest.main()
