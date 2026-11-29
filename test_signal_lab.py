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
    return pd.DataFrame({'Close': c, 'Volume': v})


class SignalLab(unittest.TestCase):
    def test_rsi_bounds_and_signals(self):
        f = frame()
        r = sl.rsi(f['Close'], 14).dropna()
        self.assertTrue(((r >= 0) & (r <= 100)).all())
        sig = sl.signals(f['Close'], f['Volume'])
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
