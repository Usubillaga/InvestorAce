import unittest

import numpy as np
import pandas as pd

import bottom_trend_combo_backtest as bc


def bars(n=400, seed=0, drift=0.002):
    rng = np.random.default_rng(seed)
    idx = pd.date_range('1996-01-05', periods=n, freq='W-FRI')
    c = 20 * np.exp(np.cumsum(drift + 0.05 * rng.standard_normal(n)))
    return pd.DataFrame({'Open': c, 'High': c * 1.03, 'Low': c * 0.97, 'Close': c,
                         'Volume': rng.integers(1e5, 1e6, n).astype(float)}, index=idx)


class ComboTest(unittest.TestCase):
    def test_stock_cooldown_and_subsets(self):
        f, ev = bc.stock(bars())
        self.assertIsNotNone(f)
        for key in bc.VARIANTS:
            self.assertTrue(all(b - a >= bc.COOLDOWN for a, b in zip(ev[key], ev[key][1:])))
        c4 = set(f['date'].iloc[ev['C4']]) if ev['C4'] else set()
        self.assertTrue(all(f['up'].iloc[i] for i in ev['C4']))
        self.assertIsInstance(c4, set)

    def test_short_history_skipped(self):
        f, ev = bc.stock(bars(50))
        self.assertIsNone(f)
        self.assertEqual(ev, {})

    def test_control_and_study(self):
        ctl, rows = bc.Control(), []
        for seed in range(6):
            f, ev = bc.stock(bars(seed=seed))
            ctl.add(f)
            for key, idx in ev.items():
                for t in idx:
                    rows.append(dict(variant=key, sym=f's{seed}', date=f['date'].iloc[t],
                                     **{f'fwd{hz}': f[f'fwd{hz}'].iloc[t] for hz in (13, 26, 52)},
                                     worst13=f['worst13'].iloc[t]))
        r = bc.study(rows, ctl)
        self.assertGreater(r['base']['all']['weeks'], r['base']['up']['weeks'])
        self.assertIn('passes', r)
        self.assertIn('NOT CONFIRMED' if not r['passes'] else 'PASSES', bc.report(r))
        self.assertIn('Checks (TB)', bc.report(r))
        self.assertEqual(set(r['judged']), {'C4', 'TB'})

    def test_m10_distance_uses_completed_months(self):
        b = bars(200)
        d = bc.m10_distance(b['Close'])
        self.assertTrue(d.iloc[:30].isna().all())


if __name__ == '__main__':
    unittest.main()
