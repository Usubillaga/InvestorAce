import unittest

import numpy as np
import pandas as pd

import light_ct_backtest as lc


def frame(n=1500, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('2000-01-03', periods=n)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n))), index=idx)
    c.iloc[700:900] *= np.linspace(1, 0.6, 200)               # a bear phase
    c.iloc[900:] *= 0.6
    vol = pd.Series(rng.integers(1_000, 3_000, n), index=idx, dtype=float)
    return pd.DataFrame({'Open': c.shift().fillna(c.iloc[0]), 'High': c * 1.005, 'Low': c * 0.995, 'Close': c,
                         'Volume': vol})


class LightCT(unittest.TestCase):
    def test_signals_and_tiers(self):
        f = frame()
        sig = lc.signals(f['High'], f['Low'], f['Close'])
        self.assertTrue(sig['upx'].any() and sig['dnx'].any())
        self.assertFalse((sig['upx'] & sig['dnx']).any())
        # a bearish HIGH change needs the bearish regime
        self.assertTrue(sig.loc[sig['dnx'] & (sig['dn_tier'] == 'HIGH'), 'bear_regime'].all())
        self.assertTrue(sig['bear_regime'].iloc[850:900].all())

    def test_strategies_and_report(self):
        frames = {s: frame(seed=i) for i, s in enumerate(('SPY', 'QQQ', 'GLD'))}
        cash = pd.Series(0.0001, index=frames['SPY'].index)
        r = lc.study(frames, cash)
        self.assertEqual(r['summary']['trading']['assets'], 3)
        eq = lc.strategies(frames['SPY']['Close'], lc.signals(*[frames['SPY'][k] for k in ('High', 'Low', 'Close')]),
                           cash)
        self.assertAlmostEqual(eq['buy_hold'].iloc[-1], frames['SPY']['Close'].iloc[-1] / frames['SPY']['Close'].iloc[0])
        self.assertIn('Light Change Tendency', lc.report(r))


class Structure(unittest.TestCase):
    def test_pivots_are_known_only_after_n_bars(self):
        x = pd.Series([5., 4, 3, 2, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21], dtype=float)
        last, _ = lc.confirmed_pivots(x, True, n=3)
        self.assertTrue(np.isnan(last.iloc[6]))       # pivot low at 4 is known at 7
        self.assertEqual(last.iloc[7], 1.)

    def test_exits_follow_a_bearish_change(self):
        f = frame(seed=5)
        sig = lc.signals(f['High'], f['Low'], f['Close'])
        trig = sig['dnx'] & sig['dn_tier'].isin(['HIGH', 'MEDIUM'])
        for kind in ('volume', 'support', 'lowerhigh'):
            ex = lc.structure_exits(f['Open'], f['High'], f['Low'], f['Close'], f['Volume'], sig, kind)
            for d in ex[ex].index:
                i = f.index.get_loc(d)
                self.assertTrue(trig.iloc[max(0, i - 4):i + 1].any())


class Candles(unittest.TestCase):
    def test_candle_exits_follow_a_bearish_change(self):
        f = frame(seed=3)
        sig = lc.signals(f['High'], f['Low'], f['Close'])
        trig = sig['dnx'] & sig['dn_tier'].isin(['HIGH', 'MEDIUM'])
        for kind in ('engulf', 'low', 'body', 'any'):
            ex = lc.candle_exits(f['Open'], f['High'], f['Low'], f['Close'], sig, kind)
            for d in ex[ex].index:                       # every exit lies within 3 bars of a trigger
                i = f.index.get_loc(d)
                self.assertTrue(trig.iloc[max(0, i - 2):i + 1].any())
        any_ = lc.candle_exits(f['Open'], f['High'], f['Low'], f['Close'], sig, 'any')
        low = lc.candle_exits(f['Open'], f['High'], f['Low'], f['Close'], sig, 'low')
        self.assertTrue((any_ | low).sum() >= low.sum())

    def test_candle_study_runs(self):
        frames = {s: frame(n=4500, seed=i) for i, s in enumerate(('SPY', 'QQQ'))}
        cash = pd.Series(0.0001, index=frames['SPY'].index)
        r = lc.candle_study(frames, cash)
        self.assertIn('weekly', r['summary'])
        for k in ('volume', 'support', 'lowerhigh'):
            self.assertIn(k, r['summary'])
        self.assertIsNotNone(r['summary']['v40']['median_oos'])


if __name__ == '__main__':
    unittest.main()
