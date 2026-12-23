import unittest

import numpy as np

import rates_watch_backtest as rw


def toy(n=60):
    m = [f'{2000 + i // 12}-{i % 12 + 1:02d}' for i in range(n)]
    c = np.linspace(100, 160, n)
    c[30:36] = c[29] * np.linspace(0.8, 0.7, 6)         # a crash right after month 29
    y10 = np.full(n, 4.0)
    y10[27:30] = [4.5, 5.0, 5.2]                         # fast rise to >= 5 by month 29
    nan = np.full(n, np.nan)
    return dict(m=m, c=c, y10=y10, y5=y10 - 0.2, y2=y10 - 0.5, y3m=nan)


class RatesWatchTest(unittest.TestCase):
    def test_alarm_no_lookahead_and_switch(self):
        d = toy()
        sig = rw.rules(d)['A level>=5 & 3m rise>=0.75 (proposal)']
        self.assertTrue(sig[29] and not sig[26])
        r = rw.stats(d, sig, d['m'][0], d['m'][-1])
        self.assertLess(r['on6'], r['off6'])
        # the switch sits in bills in month 30 (first crash month), so it loses less than buy and hold
        self.assertGreater(r['mdd'], r['mdd_bh'])

    def test_chg(self):
        self.assertTrue(np.isnan(rw.chg(np.arange(5.0), 3)[2]))
        self.assertEqual(rw.chg(np.arange(5.0), 3)[4], 3.0)


if __name__ == '__main__':
    unittest.main()


class MacroLagTest(unittest.TestCase):
    def test_one_month_lag_and_sahm(self):
        import tempfile
        from pathlib import Path
        rows = ['month,cpi_yoy,unemployment'] + [f'2000-{m:02d},{m},4' for m in range(1, 13)] + \
               ['2001-01,13,5', '2001-02,14,5', '2001-03,,5']
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, 'm.csv')
            p.write_text('\n'.join(rows))
            months = [f'2000-{m:02d}' for m in range(1, 13)] + ['2001-01', '2001-02', '2001-03', '2001-04']
            out = rw.macro(months, p)
        self.assertTrue(np.isnan(out['cpi'][0]))          # Jan 2000 value only known at end of Feb
        self.assertEqual(out['cpi'][1], 1)
        self.assertEqual(out['cpi'][15], 14)              # Mar 2001 CPI missing -> last known (Feb)
        self.assertAlmostEqual(out['sahm'][15], 1.0)      # unemployment 4 -> 5 for three known months


class BreadthTest(unittest.TestCase):
    def test_breadth_bounds_and_lags(self):
        d = rw.frame()
        br, ism = rw.breadth(d)
        m = d['m']
        ok = ~np.isnan(br)
        self.assertTrue(((br[ok] >= 0) & (br[ok] <= 1)).all())
        # CLIs from 1985-01: with a 2-month lag and a 3-month change the first value is 1985-06
        self.assertTrue(np.isnan(br[m.index('1985-05')]))
        self.assertFalse(np.isnan(br[m.index('1985-06')]))
        self.assertEqual(ism[m.index('2026-11')], 55.5)     # Oct 2026 ISM known at end of Nov (one-month lag)
