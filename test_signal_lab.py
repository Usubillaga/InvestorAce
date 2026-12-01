import json
import unittest

import numpy as np
import pandas as pd

import signal_lab as sl


def frame(n=6000, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('1995-01-02', periods=n)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, n))), index=idx)
    v = pd.Series(rng.integers(1000, 3000, n), index=idx, dtype=float)
    o = c.shift().fillna(c.iloc[0])
    h = pd.concat([o, c], axis=1).max(axis=1) * (1 + rng.uniform(0, 0.01, n))
    l = pd.concat([o, c], axis=1).min(axis=1) * (1 - rng.uniform(0, 0.03, n))
    return pd.DataFrame({'Open': o, 'High': h, 'Low': l, 'Close': c, 'Volume': v})


class SignalLab(unittest.TestCase):
    def test_ichimoku_has_no_lookahead(self):
        f = frame(n=400)
        a = sl.ichimoku(f['High'], f['Low'], f['Close'])[2]
        g = f.copy()
        g.iloc[300:, :] *= 3                                  # change the future only
        b = sl.ichimoku(g['High'], g['Low'], g['Close'])[2]
        self.assertTrue(a.iloc[:301].equals(b.iloc[:301]))

    def test_hammer_confirmation(self):
        idx = pd.bdate_range('2020-01-01', periods=80)
        c = pd.Series(np.linspace(100, 60, 80), index=idx)
        o, h, l = c + 0.2, c + 0.3, c - 0.5
        o.iloc[70], c.iloc[70], h.iloc[70], l.iloc[70] = 62.0, 62.2, 62.25, 58.0          # hammer
        c.iloc[71], o.iloc[71], h.iloc[71], l.iloc[71] = 63.0, 62.0, 63.1, 61.9          # closes above its high
        flags = sl.hammer_confirmed(o, h, l, c)
        self.assertTrue(flags.iloc[71])
        self.assertFalse(flags.iloc[70])

    def test_rsi_bounds_and_signals(self):
        f = frame()
        r = sl.rsi(f['Close'], 14).dropna()
        self.assertTrue(((r >= 0) & (r <= 100)).all())
        sig = sl.signals(f['Close'], f['Volume'], f['Open'], f['High'], f['Low'])
        for k in sl.BATCH2:
            self.assertTrue(sig[k].any(), k)
        self.assertTrue(sig['rsi30'].any())
        self.assertFalse((sig['rsi30_up'] & sig['rsi30_down']).any())
        self.assertTrue((sig['rsi30_vol'] <= sig['rsi30']).all())
        self.assertFalse(sig.loc[~sig['ok'], list(sl.SIGNALS)].any().any())

    def test_study_and_report(self):
        frames = {f'S{i}': frame(seed=i) for i in range(5)}
        r = sl.study(frames)
        self.assertEqual(len(r['assets']), 5)
        self.assertIn('passes', r['test']['rsi30'])
        json.dumps({k: v for k, v in r.items() if k != 'per_asset'}, allow_nan=False, default=lambda o: o.item())
        self.assertIn('Signal lab', sl.report(r))


if __name__ == '__main__':
    unittest.main()
