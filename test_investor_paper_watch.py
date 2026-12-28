import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

import investor_buys_study as iv
import investor_paper_watch as w
from test_market_universe import calendar_company

Q = [pd.Timestamp('2026-06-30'), pd.Timestamp('2026-09-30')]


def frame(last=100.0, n=320):
    d = pd.bdate_range(end='2026-12-31', periods=n)
    c = np.full(n, 100.0)
    c[-5:] = last
    return pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=d)


def lists(urls=None):
    """Druckenmiller buys A-F, Tepper A and G, Buffett (not followed) H; everybody keeps Z."""
    rows = []
    for name, buys in ((w.FOLLOW[0], 'ABCDEF'), (w.FOLLOW[1], 'AG'), ('Buffett (Berkshire)', 'H')):
        cik = iv.NAMED[name][0]
        for q, held in ((Q[0], 'Z'), (Q[1], 'Z' + buys)):
            rows += [{'cik': cik, 'period': q, 'cusip': k, 'value': 1e4, 'shares': 100., 't': k} for k in held]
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
        self.assertEqual([e['ticker'] for e in log['baskets'][0]['stocks']], list('AGBCDEF'))
        self.assertEqual(set(log['baskets'][0]['stocks'][0]['who']), set(w.FOLLOW[:2]))
        self.assertEqual(log['baskets'][0]['stocks'][0]['entry_date'], '2026-12-29')
        self.assertEqual(log['baskets'][0]['stocks'][0]['weekly_stage']['stage'], 4)      # flat prices: not above the SMA
        self.assertEqual(log['baskets'][0]['stocks'][0]['price'], 100.0)
        log = self.run_watch('2027-01-04', load=mock.Mock(side_effect=AssertionError('same data set read again')))
        self.assertEqual(len(log['baskets']), 1)
        log = self.run_watch('2027-01-05', url='u2')       # a new file with the same quarter adds nothing
        self.assertEqual(len(log['baskets']), 1)
        self.assertIn('0 of 8 needed', w.README.read_text())
        json.loads(w.LOG.read_text())

    def test_an_increase_in_a_newly_listed_stock_counts(self):
        cik = iv.NAMED[w.FOLLOW[1]][0]
        t = pd.DataFrame([{'cik': cik, 'period': q, 'cusip': 'N', 'value': 100. * n, 'shares': float(n), 't': 'N'}
                          for q, n in zip(Q, (10, 170))])
        f = frame(n=140)                                   # listed in June: no row for the second quarter
        rows = iv.quarter_rows('N', f, frame(), Q)
        self.assertEqual([r['period'] for r in rows], Q[1:])
        e, = w.pick(t, pd.DataFrame(rows))
        self.assertAlmostEqual(e['who'][w.FOLLOW[1]]['grew'], 16)

    def test_fundamentals_are_a_draft_and_gaps_stay_gaps(self):
        class Sec:
            def get_json(self, url):
                if 'submissions' in url:
                    return {'sic': '7372', 'sicDescription': 'Software', 'name': 'A Inc', 'filings': {'recent': {'form': ['10-K']}}}
                return calendar_company()
        stocks = [{'ticker': 'A', 'price': 50.0}, {'ticker': 'NOT-SEC', 'price': 50.0}]
        with mock.patch.object(w.et, '_get', return_value={'data': [[1, 'A Inc', 'A', 'NYSE']]}):
            w.fundamentals(stocks, Sec(), date(2026, 10, 18))
        self.assertEqual(stocks[0]['draft']['basis'], 'TTM')
        self.assertGreater(stocks[0]['draft']['growth_pct'], 0)
        self.assertNotIn('score', stocks[1]['draft'])
        with mock.patch.object(w.et, '_get', return_value={'data': [[1, 'A Inc', 'A', 'NYSE']]}):
            w.fundamentals(stocks, Sec(), date(2028, 10, 18))
        self.assertNotIn('score', stocks[0]['draft'])       # two years old: not today's figures
        json.dumps(stocks, allow_nan=False)

    def test_missing_prices_are_not_a_basket(self):
        with self.assertRaises(SystemExit):
            w.run(date(2026, 12, 28), lambda: ['u0', 'u1'], lists, lambda t, s: {k: frame() for k in t if k in ('^GSPC', 'A')})
        self.assertFalse(w.LOG.exists())

    def test_verdict(self):
        def basket(x):
            return {'stocks': [{'who': {w.FOLLOW[0]: {}}, 'outcomes': {'126': x}}]}
        v = w.verdict([basket(0.05 + i / 100) for i in range(8)])
        self.assertTrue(v['passes'])
        self.assertNotIn('passes', w.verdict([basket(0.05)] * 7))
        self.assertFalse(w.verdict([basket(x) for x in (.1, -.1) * 4])['passes'])

    def test_each_investor_counts_the_same(self):
        d, t = w.FOLLOW[:2]
        b = {'stocks': [{'who': {d: {}}, 'outcomes': {'126': 0.0}}] * 9 + [{'who': {t: {}}, 'outcomes': {'126': 0.1}}]}
        self.assertAlmostEqual(w.verdict([b])['mean'], 0.05)


if __name__ == '__main__':
    unittest.main()
