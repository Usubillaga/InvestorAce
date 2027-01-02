import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import extended_hours as x

NY = ZoneInfo('America/New_York')


def bar(day, clock, c, o=None, h=None, low=None):
    o = c if o is None else o
    return (datetime.fromisoformat(f'{day}T{clock}').replace(tzinfo=NY), o, h or max(o, c), low or min(o, c), c)


MONDAY = [bar('2027-01-04', '08:00', 101), bar('2027-01-04', '09:30', 100, 99, 103, 98), bar('2027-01-04', '15:55', 102)]


class ExtendedHoursTest(unittest.TestCase):
    def test_after_hours_is_measured_against_the_same_day(self):
        r = x.reading(MONDAY + [bar('2027-01-04', '16:00', 103, 102), bar('2027-01-04', '18:00', 105, h=400)])
        self.assertEqual((r['phase'], r['day'], r['o'], r['h'], r['l'], r['c']), ('post', '2027-01-04', 102, 105, 102, 105))      # the print at 400 is ignored
        self.assertEqual(r['ref'], {'day': '2027-01-04', 'o': 99, 'h': 103, 'l': 98, 'c': 102})

    def test_premarket_is_measured_against_the_session_before(self):
        rows = MONDAY + [bar('2027-01-04', '17:00', 104), bar('2027-01-05', '04:05', 106), bar('2027-01-05', '08:00', 107)]
        r = x.reading(rows)
        self.assertEqual((r['phase'], r['day'], r['c'], r['ref']['day'], r['ref']['c']), ('pre', '2027-01-05', 107, '2027-01-04', 102))
        late = x.reading(rows + [bar('2027-01-05', '10:00', 120)])                     # a run GitHub started after the open
        self.assertEqual((late['phase'], late['c'], late['ref']['day']), ('pre', 107, '2027-01-04'))

    def test_early_close_and_unusable_rows(self):
        r = x.reading([bar('2027-11-26', '12:55', 100), bar('2027-11-26', '13:30', 101)])
        self.assertEqual((r['phase'], r['ref']['c']), ('post', 100))
        self.assertIsNone(x.reading([]))
        self.assertIsNone(x.reading([bar('2027-01-05', '08:00', 100)]))                  # nothing to measure against
        self.assertIsNone(x.reading(MONDAY[1:]))
        self.assertIsNone(x.reading(MONDAY + [bar('2027-01-05', '08:00', 10)]))         # split or wrong print
        self.assertIsNone(x.reading(MONDAY[1:] + [bar('2027-01-04', '17:00', float('nan'))]))

    def test_collect_reads_a_yahoo_frame_and_leaves_silent_stocks_out(self):
        rows = MONDAY + [bar('2027-01-04', '17:00', 104)]
        index = pd.DatetimeIndex([r[0] for r in rows]).tz_convert('UTC')
        one = pd.DataFrame([r[1:] for r in rows], columns=['Open', 'High', 'Low', 'Close'], index=index)
        frame = pd.concat({'AAA': one, 'BBB': one * np.nan}, axis=1)
        got = x.collect({'A': 'AAA', 'B': 'BBB'}, lambda *a, **k: frame)
        self.assertEqual((list(got), got['A']['c'], got['A']['phase']), (['A'], 104, 'post'))

    def test_alpaca_fills_only_what_yahoo_left_out(self):
        bars = [dict(t='2027-01-04T20:55:00Z', o=100, h=101, l=99, c=100), dict(t='2027-01-04T22:00:00Z', o=101, h=102, l=101, c=102)]
        asked = []

        def get(params):
            asked.append(params)
            return {'bars': {'BRK.B': bars}}
        got = x.alpaca(['BRK-B'], datetime(2027, 1, 5, tzinfo=NY), get)
        self.assertEqual((asked[0]['symbols'], asked[0]['timeframe'], asked[0]['feed']), ('BRK.B', '5Min', 'sip'))
        self.assertEqual((got['BRK-B']['phase'], got['BRK-B']['c'], got['BRK-B']['ref']['c'], got['BRK-B']['src']), ('post', 102, 100, 'Alpaca'))
        wanted = []

        def backup(symbols):
            wanted.extend(symbols)
            return got

        def broken(symbols):
            raise OSError
        yahoo = {'A': {'phase': 'post', 'day': '2027-01-04', 'c': 5}}
        both = {'A': 'AAA', 'BRK-B': 'BRK-B'}
        self.assertEqual(x.with_backup(both, lambda s: dict(yahoo), backup), {**yahoo, **got})
        self.assertEqual(wanted, ['BRK-B'])
        self.assertEqual(x.with_backup(both, broken, backup), got)
        self.assertEqual(x.with_backup(both, lambda s: dict(yahoo), broken), yahoo)
        self.assertNotIn('102', x.compare(both, yahoo, got))

    def test_only_the_scheduled_workflow_replaces_the_price_branch(self):
        root = Path(x.__file__).parent
        text = (root / '.github/workflows/extended-hours.yml').read_text(encoding='utf-8')
        self.assertIn("if: github.event_name != 'push' && github.ref_name == github.event.repository.default_branch", text)
        self.assertEqual(text.count('git push'), 1)
        self.assertIn('live-prices\n', text.split('git push')[1])
        self.assertTrue(all('.' not in s for s in x.listings().values()))


if __name__ == '__main__':
    unittest.main()
