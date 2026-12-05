"""Weinstein Stage 2 breakout back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import weinstein_backtest as wb


def daily(close, start='2000-01-03', vol=1e6):
    idx = pd.bdate_range(start, periods=len(close))
    c = np.asarray(close, float)
    return pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * 0.99, 'Close': c, 'Volume': vol}, index=idx)


class WeinsteinTests(unittest.TestCase):
    def test_weekly_drops_the_unfinished_week(self):
        f = daily(np.arange(1, 11), start='2026-11-23')     # Mon 23 Nov .. Fri 4 Dec
        w = wb.weekly(f, today='2026-12-05')
        self.assertEqual([str(d.date()) for d in w.index], ['2026-11-27', '2026-12-04'])
        self.assertEqual(w['Open'].iloc[0], 1)
        self.assertEqual(w['Close'].iloc[1], 10)
        w = wb.weekly(f, today='2026-12-03')                 # Thursday: the current week is not over
        self.assertEqual(len(w), 1)

    def test_breakout_needs_stage2_upper_quarter_and_rs(self):
        n = 60
        c = np.r_[np.linspace(50, 60, n - 1), 70.0]
        w = pd.DataFrame({'Open': c - 0.5, 'High': c + 0.2, 'Low': c - 1, 'Close': c, 'Volume': 1e6},
                         index=pd.date_range('2015-01-02', periods=n, freq='W-FRI'))
        flat = pd.Series(100.0, index=w.index)
        ind = wb.indicators(w, flat)
        self.assertTrue(ind['primary'].iloc[-1])
        self.assertTrue(ind['stage2'].iloc[-1])
        # a close in the lower part of the week's range is not a signal
        w2 = w.copy()
        w2.iloc[-1, w2.columns.get_loc('High')] = 80
        self.assertFalse(wb.indicators(w2, flat)['primary'].iloc[-1])
        # the same chart against a benchmark that rose faster: RS < 0, only the no-RS variant fires
        fast = pd.Series(np.linspace(10, 100, n) ** 2, index=w.index)
        ind = wb.indicators(w, fast)
        self.assertFalse(ind['primary'].iloc[-1])
        self.assertTrue(ind['no_rs'].iloc[-1])

    def test_signal_does_not_depend_on_later_weeks(self):
        rng = np.random.default_rng(3)
        c = 100 * np.exp(np.cumsum(rng.normal(0.002, 0.03, 300)))
        w = pd.DataFrame({'Open': c, 'High': c * 1.02, 'Low': c * 0.97, 'Close': c, 'Volume': 1e6},
                         index=pd.date_range('2005-01-07', periods=300, freq='W-FRI'))
        b = pd.Series(np.linspace(100, 200, 330), index=pd.date_range('2005-01-07', periods=330, freq='W-FRI'))
        a = wb.indicators(w.iloc[:250], b)['primary'].to_numpy()
        full = wb.indicators(w, b)['primary'].to_numpy()
        self.assertEqual(list(a), list(full[:250]))

    def test_trade_exits_at_next_open_after_close_below_sma(self):
        idx = pd.date_range('2015-01-02', periods=8, freq='W-FRI')
        w = pd.DataFrame({'Open': [10, 10, 11, 12, 13, 9, 8, 8], 'High': 14, 'Low': 7,
                          'Close': [10, 11, 12, 13, 9, 8, 8, 8], 'Volume': 1}, index=idx)
        ind = pd.DataFrame({'sma': [9, 9, 9, 9, 10, 10, 10, 10]}, index=idx)
        sig = np.array([True] + [False] * 7)
        rows = wb.run_trades(w, ind, sig, '1900-01-01', '2100-01-01')
        ret, held, still, a, b = rows[0]
        self.assertEqual((a, b, still), (1, 5, False))     # close 9 < sma 10 in week 4 -> sell at week 5's open (9)
        self.assertAlmostEqual(ret, 9 / 10 * (1 - wb.COST) ** 2 - 1)
        # never below the SMA: still open, marked at the last close
        ind2 = pd.DataFrame({'sma': [1] * 8}, index=idx)
        rows = wb.run_trades(w, ind2, sig, '1900-01-01', '2100-01-01')
        self.assertTrue(rows[0][2])
        # equity: invested exactly from entry open to exit open
        eq = wb.equity_vs_hold(pd.concat([w] * 20).set_axis(pd.date_range('2015-01-02', periods=160, freq='W-FRI')),
                               [(0, 0, False, 1, 5)], '1900-01-01')
        self.assertAlmostEqual(eq[4], 4 / 160)

    def test_study_and_report_run_on_synthetic_assets(self):
        rng = np.random.default_rng(1)
        frames = {}
        for k in range(4):
            c = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, 6000)))
            frames[f'S{k}'] = daily(c, start='1995-01-02')
        frames['NET'] = daily(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.02, 300))), start='2017-01-02')
        bench = daily(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 6200))), start='1995-01-02')
        r = wb.study(frames, bench)
        self.assertEqual(r['assets'], ['S0', 'S1', 'S2', 'S3'])  # NET: fewer than 90 weeks, left out
        md = wb.report(r)
        self.assertIn('Verdict', md)
        self.assertIn('| NET | no data', md)
        self.assertIn('Strategy vs buy-and-hold', md)
        frames['NET'] = daily(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.02, 1500))), start='2017-01-02')
        r = wb.study(frames, bench)
        self.assertIsNotNone(r['screen']['NET'])
        self.assertIn('| NET |', wb.report(r))


if __name__ == '__main__':
    unittest.main()
