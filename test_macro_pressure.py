import json
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D

from macro_pressure import evaluate, read_csv, next_sessions, read_fred_table


class PressureTest(unittest.TestCase):
    def setUp(self):
        self.days = [date(2026, 12, 14) + timedelta(days=n) for n in (0,1,2,3,4,7,8,9,10)]
        self.days = self.days + [date(2026, 12, 28)]
        self.series = tuple(dict(zip(self.days, map(D, values))) for values in (
            ['1.2']*5+['1.18','1.18','1.2','1.2','1.2'],
            ['2']*5+['2.15','2.15','2','2','2'],
            ['3']*5+['3.25','3.25','3','3','3'],
        ))

    def check(self, i, prior=None):
        d = self.days[i]
        now = datetime(d.year,d.month,d.day,22,tzinfo=timezone.utc)
        observed = tuple({k:v for k,v in x.items() if k <= d} for x in self.series)
        return evaluate(*observed, now, prior)

    def test_calendar_excludes_target_and_h15_closures(self):
        self.assertEqual(next_sessions(date(2026,12,23), 3),
                         [date(2026,12,24),date(2026,12,28),date(2026,12,29)])
        self.assertEqual(next_sessions(date(2026,11,25), 1), [date(2026,11,27)])

    def test_two_different_joint_sessions_confirm_and_dedup(self):
        a = self.check(5)
        self.assertIsNone(a['last_event'])
        self.assertEqual(self.check(5,a), a)
        b = self.check(6,a)
        self.assertEqual(b['last_event'], {'kind':'pressure','date':'2026-12-22'})
        self.assertEqual(self.check(6,b), b)

    def test_relief_only_after_pressure_and_two_dates(self):
        p = self.check(6)
        d1 = self.check(7,p)
        self.assertEqual(d1['state'], 'pressure')
        self.assertEqual(self.check(8,d1)['last_event'], {'kind':'relief','date':'2026-12-24'})

    def test_missing_inside_confirmation_window_fails_closed(self):
        p = self.check(6)
        del self.series[2][self.days[5]]
        self.assertEqual(self.check(6,p)['status'], 'unavailable')
        self.assertEqual(self.check(6,p)['last_event'], p['last_event'])

    def test_history_cannot_trigger_on_initialization(self):
        self.assertIsNone(self.check(8)['last_event'])

    def test_stale_data_is_unavailable_not_neutral(self):
        p=self.check(6)
        series=tuple({k:v for k,v in x.items() if k <= self.days[6]} for x in self.series)
        self.assertEqual(evaluate(*series, datetime(2026,12,29,22,tzinfo=timezone.utc), p)['status'],'unavailable')

    def test_result_contains_no_source_values(self):
        p=self.check(6)
        self.assertEqual(set(p), {'schema','status','as_of','valid_until','state','last_event'})
        self.assertNotIn('3.25', json.dumps(p))

    def test_official_table_checks_series_and_keeps_recent_observations(self):
        html = ('<table><tr><th>Series ID</th><td>DFII10</td></tr></table>'
                '<table><tr><td>2025-01-02</td><td>3.1</td></tr>'
                '<tr><td>2026-12-22</td><td>2.1</td></tr></table>')
        self.assertEqual(read_fred_table(html,'DFII10','2026-12-01'),
                         {date(2026,12,22):D('2.1')})
        with self.assertRaises(ValueError):
            read_fred_table(html,'BAMLH0A0HYM2','2026-12-01')

    def test_parser_refuses_conflicting_dupes_and_checks_headers(self):
        with self.assertRaises(ValueError):
            read_csv('observation_date,DFII10\n2026-12-22,2.1\n2026-12-22,2.2\n', ('observation_date','DATE'),'DFII10')
        with self.assertRaises(ValueError):
            read_csv('observation_date,WTF\n2026-12-22,2.1\n', ('observation_date','DATE'),'DFII10')


if __name__ == '__main__':
    unittest.main()
