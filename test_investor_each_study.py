import json
import unittest
from unittest import mock

import numpy as np
import pandas as pd

import investor_buys_study as iv
import investor_copy_study as cs
import investor_each_study as es
import pead_hold_study as ph

NAMES = list(iv.NAMED)[:12]


def fake(skill, seed=1):
    """12 investors, 52 quarters, 4 purchases each; skill(k) is the lasting edge of investor k."""
    rng, rows = np.random.default_rng(seed), []
    for p in pd.date_range('2013-09-30', '2026-06-30', freq='QE'):
        for k, n in enumerate(NAMES):
            for j in range(4):
                x = skill(k) + rng.normal(0, 0.05)
                rows.append({'who': n, 'period': p, 't': f'S{j}', 'named': True, 'new': True, 'a126': x, 'a252': 2 * x})
    return pd.DataFrame(rows)


class EachTest(unittest.TestCase):
    latest = {'period': '2026-09-30', 'buys': {NAMES[0]: [{'t': 'A', 'weight': .1, 'grew': None, 'now': -.1}]}}

    def run_study(self, skill):
        with mock.patch.object(es, 'DRAWS', 100), mock.patch.object(es.luck, '__defaults__', (100, 7)):
            r = es.summarize(fake(skill), self.latest)
        json.dumps(r, allow_nan=False, default=float)
        return r

    def test_lasting_skill_is_found(self):
        r = self.run_study(lambda k: k / 100)
        self.assertTrue(r['persist']['works'])
        self.assertIn(NAMES[11], r['passed'])
        self.assertEqual(r['rows'][0]['who'], NAMES[11])
        self.assertIn('| too few |', es.report(r, 'x'))          # the investors without data

    def test_no_skill_is_not_called_skill(self):
        r = self.run_study(lambda k: 0)
        self.assertFalse(r['persist']['works'])
        self.assertLessEqual(len(r['passed']), 4)
        self.assertLess(r['luck']['mean'], 3)

    def test_fast_t_equals_the_study_t(self):
        q = es.quarterly(fake(lambda k: 0.01), 126)
        s = q[NAMES[0]]
        self.assertAlmostEqual(es.fast_t(q.to_numpy(), 2)[list(q.columns).index(NAMES[0])], ph.nw_t(s.index, s, 2))

    def test_real_events_reach_the_summary(self):
        d = pd.bdate_range('2023-01-02', periods=900)
        f = pd.DataFrame({k: 100.0 for k in ('Open', 'High', 'Low', 'Close')} | {'Volume': 1e6}, index=d)
        q = [pd.Timestamp('2024-03-31'), pd.Timestamp('2024-06-30')]
        t = pd.DataFrame([{'cik': 1067983, 'period': p, 'cusip': 'x', 'value': 100.0 * s, 'shares': float(s), 't': 'A'}
                          for p, s in zip(q, (10, 20))])
        days = pd.Series([pd.Timestamp('2024-05-15'), pd.Timestamp('2024-08-14')],
                         index=pd.MultiIndex.from_tuples([(1067983, p) for p in q], names=['cik', 'period']), name='filed')
        with mock.patch.object(cs, 'AFTER', es.HOLDS):
            r = es.summarize(cs.events(t, days, {'A': f}, f), es.latest_buys(t, {'A': f}, f))
        self.assertEqual(sum(x['purchases'] for x in r['rows']), 1)
        self.assertEqual(r['latest']['buys']['Buffett (Berkshire)'][0]['t'], 'A')
        self.assertIsNone(r['persist'])
        es.report(r, 'x')


if __name__ == '__main__':
    unittest.main()
