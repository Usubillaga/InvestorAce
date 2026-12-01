import unittest

import pandas as pd

import entry_time_study as et


def minute_bars(days=('2026-11-23', '2026-11-24')):
    frames = []
    for d in days:
        idx = pd.date_range(f'{d} 08:00', f'{d} 16:59', freq='min', tz=et.NY)
        frames.append(pd.Series(range(len(idx)), index=idx, dtype=float) + 100)
    return pd.concat(frames)


class EntryTime(unittest.TestCase):
    def test_daily(self):
        idx = pd.bdate_range('2026-11-02', periods=10)
        bars = pd.DataFrame({'Open': 100., 'Close': 101.}, index=idx)
        r = et.daily_study(bars)
        self.assertAlmostEqual(r['all']['mean'], 0.01)
        self.assertEqual(r['monday']['n'], 2)
        self.assertAlmostEqual(r['overnight']['mean'], 100 / 101 - 1)

    def test_intraday_and_premarket(self):
        s = minute_bars()
        r = et.intraday_study(s, 10 * 60)
        self.assertEqual(r['all']['n'], 2)
        self.assertAlmostEqual(r['all']['mean'], (100 + 479) / (100 + 120) - 1)       # 15:59 bar vs 10:00 bar
        p = et.premarket_study(s)
        self.assertAlmostEqual(p['all']['mean'], (100 + 479) / (100 + 89) - 1)        # 09:29 bar
        self.assertEqual(p['monday']['n'], 1)

    def test_study_and_report(self):
        idx = pd.bdate_range('2000-01-03', periods=30)
        cols = pd.MultiIndex.from_product([['Open', 'Close'], list(et.SYMBOLS)])
        daily = pd.DataFrame(100., index=idx, columns=cols)
        daily.loc[:, ('Close', 'SPY')] = 100.5
        s = minute_bars()
        intraday = pd.DataFrame({sym: s for sym in et.SYMBOLS})
        r = et.study(daily, intraday, intraday, intraday)
        self.assertAlmostEqual(r['symbols']['SPY']['open_to_close']['all']['mean'], 0.005)
        md = et.report(r)
        self.assertIn('Premarket', md)
        self.assertIn('10:00', md)


if __name__ == '__main__':
    unittest.main()
