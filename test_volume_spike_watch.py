import unittest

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


if __name__ == '__main__':
    unittest.main()
