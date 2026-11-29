import unittest

import numpy as np
import pandas as pd

import oversold_watch as ow


def falling(n=300):
    idx = pd.bdate_range('2025-01-06', periods=n)
    c = np.r_[np.linspace(100, 120, n - 40), np.linspace(120, 70, 40)]
    return pd.Series(c, index=idx)


class OversoldWatch(unittest.TestCase):
    def test_new_signals_reported_once(self):
        c = falling()
        # find a day where the daily RSI crosses below 30
        days = [d for d in c.index[60:] if (ow.read_signals(c[:d]) or {}).get('daily')]
        self.assertTrue(days)
        snap = ow.run({'X': c[:days[0]]})
        self.assertEqual(snap['new'], [])                  # a daily cross alone raises no alarm
        fridays = [d for d in c.index if d.weekday() == 4]
        hit = next(f for f in fridays if (ow.read_signals(c[:f], today=f) or {}).get('weekly'))
        snap = ow.run({'X': c[:hit]}, today=hit)
        self.assertEqual([n['kind'] for n in snap['new']], ['weekly'])
        again = ow.run({'X': c[:hit]}, previous=snap, today=hit)
        self.assertEqual(again['new'], [])
        self.assertIn('Oversold Watch', ow.message(snap))
        self.assertEqual(ow.message(again), '')

    def test_week_in_progress_does_not_count(self):
        c = falling()
        wed = [d for d in c.index if d.weekday() == 2][-1]
        r = ow.read_signals(c[:wed], today=wed)
        weeks = c[:wed].resample('W-FRI').last()
        self.assertLess(pd.Timestamp(r['weekly'][0]) if r['weekly'] else weeks.index[-2], weeks.index[-1])

    def test_weekly_signal_on_friday(self):
        c = falling(400)
        fridays = [d for d in c.index if d.weekday() == 4]
        hits = [f for f in fridays if (ow.read_signals(c[:f], today=f) or {}).get('weekly')]
        self.assertTrue(hits)


if __name__ == '__main__':
    unittest.main()
