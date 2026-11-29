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
    return pd.DataFrame({'High': c * 1.005, 'Low': c * 0.995, 'Close': c})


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


if __name__ == '__main__':
    unittest.main()
