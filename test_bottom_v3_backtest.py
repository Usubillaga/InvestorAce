"""Bottom v3 (owner's bottom definition) back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import bottom_v3_backtest as b3


def frame(close, vol, red=None):
    close = np.asarray(close, float)
    idx = pd.date_range('2008-01-04', periods=len(close), freq='W-FRI')
    opens = close.copy()
    for i in (red or []):
        opens[i] = close[i] * 1.1                       # close below the open: a red week
    return pd.DataFrame({'Open': opens, 'High': close * 1.02, 'Low': close * 0.98, 'Close': close,
                         'Volume': np.asarray(vol, float)}, index=idx)


def textbook():
    up = list(np.linspace(50, 100, 130))
    down = list(np.linspace(100, 22, 30))               # -78%
    base = [21, 23, 24, 22, 23, 25, 24, 23, 22, 24, 25, 23, 21.2, 22, 24, 25, 24, 23, 24, 25, 24, 25, 24, 25, 24, 25]
    brk = [28, 30, 32]
    c = up + down + base + brk
    v = [1e6] * len(c)
    climax = len(up) + len(down)                        # the first base week: the low, red and 4x volume
    v[climax] = 4e6
    return c, v, climax


class EventTests(unittest.TestCase):
    def test_textbook_bottom_fires_once_on_the_breakout(self):
        c, v, climax = textbook()
        ev = b3.events(frame(c, v, red=[climax]))
        self.assertEqual(len(ev), 1)
        self.assertEqual(c[ev[0]], 28)

    def test_each_condition_matters(self):
        c, v, climax = textbook()
        calm = [1e6] * len(c)
        self.assertEqual(b3.events(frame(c, calm)), [])                               # no volume spike: no climax
        self.assertEqual(len(b3.events(frame(c, calm), climax=False)), 1)
        green = list(c)
        green[climax] = c[climax - 1] * 1.01                                           # spike on an up week only
        self.assertEqual(b3.events(frame(green, v)), [])
        shallow = list(np.linspace(50, 100, 130)) + list(np.linspace(100, 45, 30)) + [x * 2.1 for x in c[160:]]
        self.assertEqual(b3.events(frame(shallow, v, red=[climax])), [])               # only -55%
        self.assertEqual(len(b3.events(frame(shallow, v, red=[climax]), depth=0.50)), 1)
        single = c[:160] + [21] + [24 + (i % 2) for i in range(25)] + [28, 30, 32]
        self.assertEqual(b3.events(frame(single, v, red=[climax])), [])              # no second low near 21
        self.assertEqual(len(b3.events(frame(single, v, red=[climax]), double=False)), 1)


class LooseBaseTests(unittest.TestCase):
    def test_wide_short_base_fires_only_in_the_loose_variant(self):
        c, v, climax = textbook()
        wide = c[:160] + [21, 26, 29, 24, 21.5, 27, 29, 25, 22, 27, 29, 28, 29] + [31, 33, 35]   # 13 weeks, ~40%
        vv = v[:len(wide)]
        self.assertEqual(b3.events(frame(wide, vv, red=[climax])), [])
        ev = b3.events(frame(wide, vv, red=[climax]), bases=(13, 26), spread=0.50)
        self.assertEqual(len(ev), 1)
        self.assertEqual(wide[ev[0]], 31)


class StudyTests(unittest.TestCase):
    def test_study_and_report(self):
        c, v, climax = textbook()
        rng = np.random.default_rng(5)
        bars = {'BOT': frame(c + list(np.linspace(33, 60, 60)), v + [1e6] * 60, red=[climax])}
        for k in range(5):
            x = 50 * np.exp(np.cumsum(rng.normal(0, 0.03, len(c) + 60)))
            bars[f'R{k}'] = frame(x, rng.uniform(5e5, 2e6, len(x)))
        r = b3.study(bars)
        self.assertEqual(r['variants']['A']['n'], 1)
        self.assertGreater(r['variants']['A']['ex26'], 0)
        self.assertFalse(r['checks']['enough'])
        self.assertIn('NOT CONFIRMED', b3.report(r))
        self.assertIn('Checks (L)', b3.report(r))
        self.assertFalse(r['passes_L'])


if __name__ == '__main__':
    unittest.main()
