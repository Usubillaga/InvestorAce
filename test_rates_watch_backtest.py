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
