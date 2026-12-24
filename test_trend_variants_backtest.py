import unittest

import trend_variants_backtest as b


def days(n, start='2000-01-03'):
    import datetime as dt
    d0 = dt.date.fromisoformat(start)
    out, d = [], d0
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


class VariantsTest(unittest.TestCase):
    def test_averages(self):
        daily = [(d, float(i)) for i, d in enumerate(days(5))]
        a = b.averages(daily, 3)
        self.assertNotIn(daily[1][0], a)
        self.assertEqual(a[daily[2][0]], 1.0)
        self.assertEqual(a[daily[4][0]], 3.0)

    def test_monthly_components_v1_v2(self):
        months = [('2000-%02d-28' % m, 100.0 + m) for m in range(1, 13)] + [('2001-01-28', 50.0)]
        comp = b.monthly_components(months, {})
        last = comp['2001-01-28']
        self.assertFalse(last['sma10'])
        self.assertFalse(last['tsmom12'])
        self.assertFalse(last['V2'])
        self.assertTrue(comp['2000-12-28']['V2'])

    def test_run_half_position(self):
        points = [('2000-%02d-28' % m, 100.0 * 1.01 ** m) for m in range(1, 14)]
        bill = {}
        full = b.run(points, [1.0] * 13, 12, bill, '2000-01', '2001-12')
        half = b.run(points, [0.5] * 13, 12, bill, '2000-01', '2001-12')
        self.assertGreater(full['cagr'], half['cagr'])
        self.assertGreater(half['cagr'], 0)

    def test_weekly_positions_on_a_fall(self):
        # 300 rising sessions, then 150 falling: the 200-day test and later the death cross must leave.
        closes = [100 + i * 0.1 for i in range(300)] + [130 - i * 0.3 for i in range(150)]
        daily = list(zip(days(len(closes)), closes))
        weeks, rows = b.weekly_positions(daily, {})
        self.assertEqual(rows[-1]['above200'], 0.0)
        self.assertEqual(rows[-1]['cross'], 0.0)
        self.assertLessEqual(rows[-1]['V6'], 0.5)
        self.assertEqual(rows[40]['V7'], 1.0)

    def test_runs_on_repo_data(self):
        bill = b.load_bill()
        s = b.status('sp500', bill)
        self.assertIn(s['V6'], (0.0, 0.5, 1.0))
        self.assertIn(s['V7'], (0.0, 0.5, 1.0))


if __name__ == '__main__':
    unittest.main()
