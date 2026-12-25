import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import volume_spike_watch as vs


def frame(n=120, spike=True, seed=1):
    idx = pd.date_range('2025-01-03', periods=n, freq='W-FRI')
    c = np.linspace(50, 80, n) + np.random.default_rng(seed).normal(0, 0.3, n)
    c[-1] = c[-2] * 1.03
    v = np.full(n, 1000.0)
    if spike:
        v[-1] = 4000.0
    return pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * 0.99, 'Close': c, 'Volume': v}, index=idx)


class VolumeSpikeWatchTest(unittest.TestCase):
    def test_spike_on_last_week(self):
        week, found = vs.hits({'AAA': frame(), 'BBB': frame(spike=False, seed=2)})
        self.assertEqual(week, frame().index[-1].date().isoformat())
        self.assertIn(('AAA', 'SPIKE'), [(e['ticker'], e['variant']) for e in found])
        self.assertNotIn('BBB', [e['ticker'] for e in found if e['variant'] == 'SPIKE'])

    def test_spacing(self):
        log = [dict(ticker='AAA', variant='SPIKE', week='2026-10-02')]
        found = [dict(ticker='AAA', variant='SPIKE', week='2026-12-18'),
                 dict(ticker='AAA', variant='V2', week='2026-12-18')]
        self.assertEqual([e['variant'] for e in vs.new_entries(found, log)], ['V2'])
        log = [dict(ticker='AAA', variant='SPIKE', week='2026-01-02')]
        self.assertEqual(len(vs.new_entries(found[:1], log)), 1)

    def test_mature_and_verdict(self):
        w = frame(n=60)['Close']
        bench = pd.Series(100.0, index=w.index)
        log = [dict(ticker='AAA', variant='SPIKE', week=w.index[5].date().isoformat()),
               dict(ticker='AAA', variant='SPIKE', week=w.index[50].date().isoformat())]
        vs.mature(log, {'AAA': w}, bench)
        self.assertAlmostEqual(log[0]['excess26'], round(w.iloc[31] / w.iloc[5] - 1, 4), places=4)
        self.assertIsNone(log[1].get('excess26'))
        v = vs.verdict(log)
        self.assertEqual((v['matured'], v['open'], v['status']), (1, 1, 'collecting'))
        self.assertIn('RSP', vs.summary('2026-12-18', [], v)['de'])

    def test_tags(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'x.json').write_text(json.dumps({'index': 'Test 400', 'events': [
                {'ticker': 'AAA', 'action': 'add', 'announced': '2026-12-04', 'effective': None},
                {'ticker': 'AAA', 'action': 'remove', 'announced': '2026-01-04', 'effective': '2026-01-20'}]}))
            hit = {'hits': {'hits': [{'_source': {'form': '8-K', 'file_date': '2026-12-14'}},
                                     {'_source': {'form': '8-K', 'file_date': '2026-12-14'}}]}}
            log = [dict(ticker='AAA', variant='SPIKE', week='2026-12-18'),
                   dict(ticker='BBB', variant='SPIKE', week='2026-12-18'),
                   dict(ticker='CCC', variant='SPIKE', week='2026-12-18')]
            calls = []

            def get(url):
                calls.append(url)
                if 'ciks=0000000003' in url:
                    raise OSError('500')
                return hit if 'ciks=0000000001' in url else {'hits': {'hits': []}}
            vs.tag(log, {'AAA': 1, 'BBB': 2, 'CCC': 3}, get, '2026-12-19', folder=d)
        self.assertIn('startdt=2026-11-20&enddt=2026-12-19', calls[0])
        self.assertEqual(log[0]['events'], [dict(kind='merger', form='8-K', filed='2026-12-14'),
                                            dict(kind='index', index='Test 400', action='add',
                                                 announced='2026-12-04', effective=None)])
        self.assertEqual((log[1]['events'], log[1]['sec_checked']), ([], True))
        self.assertFalse(log[2]['sec_checked'])
        vs.tag(log, {}, get, '2027-03-30', folder=d)
        self.assertFalse(log[2]['sec_checked'])
        log[0]['excess26'], log[1]['excess26'] = 0.10, -0.02
        for e in log[:2]:
            e['crash13'] = False
        v = vs.verdict(log)
        self.assertEqual((v['tagged'], v['untagged_matured'], v['untagged_mean_excess26']), (1, 1, -0.02))


if __name__ == '__main__':
    unittest.main()
