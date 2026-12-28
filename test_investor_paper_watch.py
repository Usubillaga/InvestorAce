import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

import investor_paper_watch as w

Q = [pd.Timestamp('2026-06-30'), pd.Timestamp('2026-09-30')]


def frame(last=100.0, n=320):
    d = pd.bdate_range(end='2026-12-31', periods=n)
    c = np.full(n, 100.0)
    c[-5:] = last
    return pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=d)


def lists(urls=None):
    """Two famous managers buy A-F; F has run away since; only one buys G."""
    rows = []
    for cik, extra in ((1067983, []), (1656456, ['G'])):
        rows.append({'cik': cik, 'period': Q[0], 'cusip': 'Z', 'value': 1e4, 'shares': 100., 't': 'Z'})
        rows += [{'cik': cik, 'period': Q[1], 'cusip': k, 'value': 1e4, 'shares': 100., 't': k} for k in ['A', 'B', 'C', 'D', 'E', 'F'] + extra]
    return pd.DataFrame(rows)


def fetch(tickers, start):
    return {t: frame(120.0 if t == 'F' else 100.0) for t in tickers}


class WatchTest(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        for k, v in (('DIR', d), ('LOG', d / 'log.json'), ('README', d / 'README.md')):
            p = mock.patch.object(w, k, v)
            p.start()
            self.addCleanup(p.stop)

    def run_watch(self, today, url='u1', load=lists):
        return w.run(date.fromisoformat(today), lambda: ['u0', url], load, fetch)

    def test_picks_once_and_enters_at_the_next_open(self):
        log = self.run_watch('2026-12-28')
        self.assertEqual([e['ticker'] for e in log['baskets'][0]['stocks']], list('ABCDE'))
        self.assertEqual(log['baskets'][0]['stocks'][0]['entry_date'], '2026-12-29')
        log = self.run_watch('2027-01-04', load=mock.Mock(side_effect=AssertionError('same data set read again')))
        self.assertEqual(len(log['baskets']), 1)
        log = self.run_watch('2027-01-05', url='u2')       # a new file with the same quarter adds nothing
        self.assertEqual(len(log['baskets']), 1)
        self.assertIn('0 of 8 needed', w.README.read_text())
        json.loads(w.LOG.read_text())

    def test_missing_prices_are_not_a_basket(self):
        with self.assertRaises(SystemExit):
            w.run(date(2026, 12, 28), lambda: ['u0', 'u1'], lists, lambda t, s: {k: frame() for k in t if k in ('^GSPC', 'A')})
        self.assertFalse(w.LOG.exists())

    def test_verdict(self):
        def basket(x):
            return {'stocks': [{'outcomes': {'126': x}}]}
        v = w.verdict([basket(0.05 + i / 100) for i in range(8)])
        self.assertTrue(v['passes'])
        self.assertNotIn('passes', w.verdict([basket(0.05)] * 7))
        self.assertFalse(w.verdict([basket(x) for x in (.1, -.1) * 4])['passes'])


if __name__ == '__main__':
    unittest.main()
