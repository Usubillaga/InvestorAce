import unittest

import trend_spx_long_backtest as b


def months(n, start=2000):
    return ['%04d-%02d' % (start + k // 12, k % 12 + 1) for k in range(n)]


class TrendTest(unittest.TestCase):
    def test_sma10_signal(self):
        ms = months(12)
        closes = {m: 100.0 + k for k, m in enumerate(ms)}
        self.assertEqual(b.signal('sma10', closes, {}, 11, ms), 1)
        closes[ms[11]] = 50.0
        self.assertEqual(b.signal('sma10', closes, {}, 11, ms), 0)
        self.assertEqual(b.signal('sma10', closes, {}, 5, ms), 1)  # too little history: hold

    def test_tsmom12_beats_bill(self):
        ms = months(13)
        bill = {m: 6.0 for m in ms}
        closes = {m: 100.0 for m in ms}
        closes[ms[12]] = 105.0  # +5% < about 6.2% of bill interest
        self.assertEqual(b.signal('tsmom12', closes, bill, 12, ms), 0)
        closes[ms[12]] = 110.0
        self.assertEqual(b.signal('tsmom12', closes, bill, 12, ms), 1)

    def test_run_buy_hold_and_cash(self):
        ms = months(25)
        closes = {m: 100.0 * 1.01 ** k for k, m in enumerate(ms)}
        bill = {m: 0.0 for m in ms}
        r = b.run('buy_hold', closes, bill, ms[0], ms[-1])
        self.assertAlmostEqual(r['cagr'], (1.01 ** 12 - 1) * 100, places=6)
        self.assertEqual(r['max_dd'], 0)
        falling = {m: 100.0 * 0.99 ** k for k, m in enumerate(ms)}
        r = b.run('sma10', falling, bill, ms[0], ms[-1])
        self.assertLess(r['invested'], 50)
        self.assertGreater(r['max_dd'], -10)

    def test_runs_on_repo_data(self):
        closes, bill = b.load()
        r = b.run('tsmom12', closes, bill, '1976-07', b.LAST_MONTH)
        self.assertTrue(0 < r['invested'] < 100)
        self.assertEqual(b.current(closes, bill)['month'], b.LAST_MONTH)


if __name__ == '__main__':
    unittest.main()
