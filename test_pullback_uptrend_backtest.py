"""Pullback bottom in a monthly uptrend back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import pullback_uptrend_backtest as pu


def frame(close, vol):
    close = np.asarray(close, float)
    idx = pd.date_range('2010-01-01', periods=len(close), freq='W-FRI')
    return pd.DataFrame({'Open': close, 'High': close * 1.01, 'Low': close * 0.99, 'Close': close,
                         'Volume': np.asarray(vol, float)}, index=idx)


def dip():
    up = list(np.linspace(20, 100, 120))             # steep trend: the 10-month average lags well below
    fall = [97, 94, 91, 88, 85]                      # -16%, the last week red on 3x volume
    turn = [86, 87, 86.5, 89]                        # low held 3+ weeks, then the close breaks above the bounce
    c = up + fall + turn + list(np.linspace(90, 120, 30))
    v = [1e6] * len(c)
    v[len(up) + 4] = 3e6
    return c, v, len(up) + len(fall) + len(turn) - 1


class Tests(unittest.TestCase):
    def test_monthly_trend_uses_completed_months(self):
        w = frame(np.linspace(10, 50, 120), np.full(120, 1e6))
        up = pu.monthly_up(w['Close'])
        self.assertFalse(up.iloc[:40].any())         # 10 months + 3 for the slope are not there yet
        self.assertTrue(up.iloc[-1])
        down = pu.monthly_up(frame(np.linspace(50, 10, 120), np.full(120, 1e6))['Close'])
        self.assertFalse(down.any())

    def test_dip_in_uptrend_fires_on_the_trigger(self):
        c, v, trig = dip()
        w = frame(c, v)
        up = pu.monthly_up(w['Close'])
        ev = pu.events(w, up)                                                  # the trigger week, or the first
        self.assertEqual(len(ev), 1)                                           # one once the month is up again
        self.assertTrue(trig <= ev[0] <= trig + 5 and up.iloc[ev[0]])
        calm = [1e6] * len(c)
        self.assertEqual(pu.events(frame(c, calm), up), [])                     # no climax
        self.assertEqual(pu.events(frame(c, calm), up, climax=False), ev)

    def test_trend_filter_blocks_a_downtrend(self):
        c, v, trig = dip()
        w = frame(c, v)
        never = pd.Series(False, index=w.index)
        self.assertEqual(pu.events(w, never), [])
        self.assertEqual(pu.events(w, never, trend=False), [trig])

    def test_study_and_report(self):
        rng = np.random.default_rng(6)
        c, v, _ = dip()
        bars = {'DIP': frame(c, v)}
        for k in range(6):
            x = 50 * np.exp(np.cumsum(rng.normal(0.002, 0.03, len(c))))
            bars[f'R{k}'] = frame(x, rng.uniform(5e5, 2e6, len(c)))
        r = pu.study(bars)
        self.assertEqual(r['variants']['U']['n'], 1)
        self.assertFalse(r['passes'])
        self.assertIn('Checks (U)', pu.report(r))


if __name__ == '__main__':
    unittest.main()
