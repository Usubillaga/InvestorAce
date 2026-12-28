import json
import unittest

import numpy as np
import pandas as pd

import investor_paper_watch as ipw
import investor_points_study as s
from test_market_universe import calendar_company

COV = {'rows': 1, 'stocks': 1, 'quarters': 1, 'financial': 0, 'no_facts': 0, 'failed': 0}
Q = pd.date_range('2014-03-31', periods=44, freq='QE')


def panel(per_point, edge, seed=3):
    """150 stocks a quarter: excess = per_point x score + edge when bought + noise; 12 bought by Druckenmiller."""
    rng, rows, buys = np.random.default_rng(seed), [], []
    for p in Q:
        score = rng.uniform(3, 9, 150)
        z = np.arange(150) < 12
        x = per_point * (score - 6) + edge * z + rng.normal(0, 0.10, 150)
        rows.append(pd.DataFrame({'t': [f'S{i}' for i in range(150)], 'period': p, 'score': score, 'd126': x, 'd252': 2 * x}))
        buys.append(pd.DataFrame({'who': ipw.FOLLOW[0], 't': [f'S{i}' for i in range(12)], 'period': p, 'd126': x[:12]}))
    return pd.concat(rows, ignore_index=True), pd.concat(buys, ignore_index=True)


def study(per_point, edge):
    x, b = panel(per_point, edge)
    f = s.blind_followed(b)
    r = s.summarize(s.flags(x, b, f), f, COV)
    json.dumps(r, allow_nan=False, default=float)
    return r, f


class PointsTest(unittest.TestCase):
    def test_a_real_extra_edge_earns_points(self):
        r, f = study(0.01, 0.06)
        self.assertTrue(r['passes']['both'])
        self.assertEqual(r['points'], 1.0)
        self.assertAlmostEqual(r['groups']['three']['d126']['mean'], 0.06, delta=0.015)
        self.assertAlmostEqual(r['score']['d126']['mean'], 0.01, delta=0.003)
        self.assertIn('Points for a purchase: 1.0', s.report(r, 'x'))

    def test_what_the_score_already_says_earns_nothing(self):
        x, b = panel(0.03, 0)
        b = x[(x['score'] > 8)].assign(who=ipw.FOLLOW[0])      # buys only what the score likes: good results, no news
        r = s.summarize(s.flags(x, b, s.blind_followed(b)), {}, COV)
        self.assertGreater(r['groups']['three']['d126']['raw'], 0.05)
        self.assertEqual(r['points'], 0)
        s.report(r, 'x')

    def test_blind_group_knows_only_the_past(self):
        _, b = panel(0, 0.06)
        f = s.blind_followed(b)
        first = min(p for p, w in f.items() if w)
        self.assertGreaterEqual(first, Q[7] + pd.offsets.QuarterEnd(3))
        late = b.assign(d126=np.where(b['period'] > Q[20], -1.0, b['d126']))        # later losses change nothing before
        self.assertEqual({p: w for p, w in f.items() if p <= Q[23]},
                         {p: w for p, w in s.blind_followed(late).items() if p <= Q[23]})

    def test_score_uses_only_what_was_filed(self):
        text = json.dumps(calendar_company())
        job = ('A', 7372, '10-K', text, [(Q[0], '2025-03-15', 50.0), (Q[1], '2026-08-20', 50.0), (Q[2], '2024-01-15', 50.0)])
        out = {p: v for _, p, v in s.score_company(job)}
        self.assertNotIn(Q[2], out)                             # nothing filed yet
        self.assertIn(Q[1], out)
        self.assertTrue(0 < out[Q[1]] <= 10)

    def test_price_paid_then_is_not_split_adjusted(self):
        lists = pd.DataFrame([{'t': 'A', 'period': Q[0], 'value': 4000., 'shares': 10.}])
        px = pd.DataFrame([{'t': 'A', 'period': Q[0], 'close': 100., 'avg': 90., 'gain': 110 / 90 - 1}])   # 4:1 split since
        self.assertAlmostEqual(s.paid(lists, px)['price'].iloc[0], 440)

    def test_whole_path_with_a_fake_sec(self):
        class Sec:
            failures = 0

            def get_json(self, url):
                return {'sic': '6021' if '0000000002' in url else '7372', 'filings': {'recent': {'form': ['10-K']}}}

            def get_text(self, url):
                return json.dumps(calendar_company())
        d = [(Q[1], '2026-08-20', 50.0)]
        out, st = s.scores(Sec(), {'A': 1, 'BANK': 2}, {'A': d, 'BANK': d})
        self.assertEqual(list(out['t']), ['A'])
        self.assertEqual(st['financial'], 1)


if __name__ == '__main__':
    unittest.main()
