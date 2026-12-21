"""Top and bottom score back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import top_bottom_score_backtest as tb


def frame(close, vol=None):
    close = np.asarray(close, float)
    idx = pd.date_range('2010-01-01', periods=len(close), freq='W-FRI')
    vol = np.full(len(close), 1e6) if vol is None else np.asarray(vol, float)
    return pd.DataFrame({'Open': close, 'High': close * 1.02, 'Low': close * 0.98, 'Close': close, 'Volume': vol},
                        index=idx)


def crash_and_recover():
    c = list(np.linspace(50, 100, 70)) + list(np.linspace(100, 35, 20)) + list(np.linspace(36, 48, 12))
    v = [1e6] * 88 + [4e6] + [1e6] * 13
    v = [x * (1.5 if i > 90 and c[i] > c[i - 1] else 1) for i, x in enumerate(v)]
    return c, v


class ScoreTests(unittest.TestCase):
    def test_bottom_score_rises_after_a_crash(self):
        c, v = crash_and_recover()
        s = tb.scores(frame(c, v))
        self.assertTrue(s['bottom'].iloc[:60].isna().any())
        self.assertGreaterEqual(s['bottom'].iloc[-1], 4)
        self.assertLessEqual(s['top'].iloc[-1], 2)
        self.assertTrue(s['B1'].iloc[-1] and s['B2'].iloc[-1] and s['B4'].iloc[-1] and s['B6'].iloc[-1])
        self.assertTrue(s['B3'].iloc[89])                              # climax week counts for 3 weeks

    def test_top_score_after_a_parabolic_run_that_stalls(self):
        c = list(np.full(60, 50.0)) + list(np.linspace(50, 160, 25)) + list(np.linspace(158, 135, 8))
        s = tb.scores(frame(c))
        self.assertGreaterEqual(s['top'].iloc[-1], 4)
        self.assertTrue(s['T1'].iloc[-1] and s['T2'].iloc[-1] and s['T4'].iloc[-1])
        self.assertLessEqual(s['bottom'].iloc[-1], 2)

    def test_rsi_bounds(self):
        r = tb.rsi(pd.Series(np.linspace(1, 50, 60)))
        self.assertAlmostEqual(r.iloc[-1], 100.0)


class StudyTests(unittest.TestCase):
    def test_pass_rule_on_planted_signal(self):
        rng = np.random.default_rng(1)
        bars = {}
        for k in range(30):
            c = 50 * np.exp(np.cumsum(rng.normal(0, 0.04, 600)))
            bars[f'S{k}'] = frame(c, rng.uniform(0.5e6, 3e6, 600))
        p = tb.panel(bars)
        self.assertGreater(len(p), 10000)
        r = tb.study(p)
        for key in ('bottom', 'top'):
            self.assertIn('passes', r[key])
            self.assertEqual(set(r[key]['checks']), {'order', 'edge', 'timing'})
        self.assertIn('NOT CONFIRMED', tb.report(r).replace('PASSES', 'NOT CONFIRMED'))
        self.assertEqual(len(tb.latest(dict(list(bars.items())[:2]))), 2)


if __name__ == '__main__':
    unittest.main()
