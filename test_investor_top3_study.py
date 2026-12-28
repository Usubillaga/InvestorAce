import json
import unittest

import numpy as np
import pandas as pd

import investor_buys_study as iv
import investor_top3_study as s

Q = pd.date_range('2014-03-31', periods=40, freq='QE')
A, B = 'Buffett (Berkshire)', 'Hohn (TCI)'


def lists(n=12):
    """Two investors, 12 positions each, falling weights; the first three names are shared."""
    rows = []
    for p in Q:
        for w in (A, B):
            for i in range(n):
                t = f'S{i}' if i < 3 else f'{w[0]}{i}'
                rows.append((iv.NAMED[w][0], p, f'C{t}', t, float(100 - i), 10.0))
    return pd.DataFrame(rows, columns=['cik', 'period', 'cusip', 't', 'value', 'shares'])


def prices(edge, seed=3):
    rng, rows = np.random.default_rng(seed), []
    names = sorted(set(lists()['t']))
    for p in Q:
        for t in names:
            d = edge * t.startswith('S') + rng.normal(0, 0.05)
            rows.append({'t': t, 'period': p, 'close': 10.0, 'liquid': True, 'up': t == 'S0', 'd126': d, 'd252': 2 * d})
    return pd.DataFrame(rows)


def frame(end='2024-03-01', n=300, last=20.0):
    ix = pd.bdate_range(end=end, periods=n)
    return pd.DataFrame({'Open': 10.0, 'Close': np.linspace(10, last, n), 'Volume': 1e7}, index=ix)


class Top3Test(unittest.TestCase):
    def test_an_edge_of_the_largest_passes_and_a_general_one_does_not(self):
        p = s.positions(lists())
        r = s.summarize(p, prices(0.06))
        self.assertTrue(r['passes'])
        self.assertEqual(r['sets']['shared']['d126']['n'], 3 * 40)          # shared stocks count once
        self.assertEqual(r['sets']['up']['d126']['n'], 40)
        x = prices(0)
        x[['d126', 'd252']] += 0.05 - 0.01 * x['t'].str.startswith('S').to_numpy()[:, None]
        self.assertFalse(s.summarize(p, x)['passes'])                       # all famous names do well: no edge of the top 3

    def test_einhorn_is_read_from_dme_without_counting_twice(self):
        t = pd.DataFrame([(s.OLD, Q[0], 'x', 'AAA', 5.0, 1.0), (s.OLD, Q[1], 'x', 'AAA', 5.0, 1.0),
                          (s.DME, Q[1], 'y', 'BBB', 7.0, 1.0)], columns=['cik', 'period', 'cusip', 't', 'value', 'shares'])
        p = s.positions(t)
        self.assertEqual(list(p.sort_values('period')['key']), ['AAA', 'BBB'])
        self.assertEqual(set(p['who']), {'Einhorn (Greenlight)'})

    def test_newest_skips_what_no_longer_trades(self):
        t = lists()
        t.loc[t['cusip'] == 'CS1', 't'] = None                              # a fund: no ticker
        p = s.positions(t)
        frames = {k: frame() for k in p['key'].unique() if not k.startswith('?')}
        frames['JD'] = frame()                                              # Burry: from the press, without a weight
        frames['S2'] = frame(end='2024-01-10')                              # bought up in January
        now = s.newest(p, frames, prices(0))
        by = {e['ticker']: e for e in now['stocks']}
        self.assertEqual(set(by), {'S0', 'B3', 'B4', 'H3', 'H4', 'JD'})
        self.assertEqual(len(by['S0']['who']), 2)
        self.assertAlmostEqual(by['S0']['who'][A]['change'], 0)
        self.assertIsNone(by['JD']['who']['Burry (Scion)']['weight'])
        self.assertEqual({x['key'] for x in now['skipped']}, {'?CS1', 'S2'})
        self.assertIn('Berkowitz (Fairholme)', now['missing'])
        r = {**s.summarize(p, prices(0.06)), 'now': now}
        json.dumps(r, allow_nan=False, default=float)
        self.assertIn('6 stocks of 2 investors', s.report(r, 'x'))

    def test_trend(self):
        up, down = frame(), frame(last=5.0)
        day = pd.Timestamp('2023-12-31')
        self.assertTrue(s.trend(up, [day])[day])
        self.assertFalse(s.trend(down, [day])[day])


if __name__ == '__main__':
    unittest.main()
