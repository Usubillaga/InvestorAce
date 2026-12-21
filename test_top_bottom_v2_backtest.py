"""Bottom score v2 and crash alarm back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import top_bottom_v2_backtest as v2
from test_top_bottom_score_backtest import frame


class BottomV2Tests(unittest.TestCase):
    def test_held_base_scores_and_fresh_fall_does_not(self):
        c = list(np.linspace(50, 100, 70)) + list(np.linspace(100, 50, 15)) + [52, 56, 55, 58, 57, 60, 59, 61, 56, 58, 57, 60, 59, 62, 61, 63]
        held = v2.bottom_v2(frame(c))
        self.assertTrue(held['V1'].iloc[-1] and held['V3'].iloc[-1] and held['V4'].iloc[-1])
        falling = v2.bottom_v2(frame(list(np.linspace(50, 100, 70)) + list(np.linspace(100, 45, 20))))
        self.assertFalse(falling['V3'].iloc[-1] or falling['V4'].iloc[-1])
        self.assertLess(falling['part'].iloc[-1], held['part'].iloc[-1])


class StudyTests(unittest.TestCase):
    def test_runs_and_reports(self):
        rng = np.random.default_rng(3)
        bars = {f'S{k}': frame(50 * np.exp(np.cumsum(rng.normal(0, 0.02 + 0.002 * k, 500))),
                               rng.uniform(0.5e6, 3e6, 500)) for k in range(24)}
        p = v2.panel(bars)
        self.assertTrue(p['bottom'].between(0, 7).all())
        self.assertTrue(set(p['vb'].dropna()) <= {'L', 'M', 'H'})
        r = v2.study(p)
        self.assertIn('passes_v2', r['bottom_v2'])
        self.assertIn('passes', r['alarm13'])
        text = v2.report(r)
        self.assertIn('crash alarm', text)

    def test_alarm_detects_planted_extra_crashes(self):
        dates = pd.date_range('2006-01-06', periods=1050, freq='W-FRI')
        rows = []
        rng = np.random.default_rng(4)
        for d in dates:
            for k in range(15):
                sig = k < 3
                crash = rng.random() < (0.5 if sig else 0.2)
                rows.append(dict(date=d, top=6 if sig else 1, vb='LMH'[k % 3], worst13=-0.3 if crash else -0.05))
        r = v2.alarm(pd.DataFrame(rows), 'worst13')
        self.assertTrue(r['passes'])
        self.assertGreater(r['mean'], 0.2)


if __name__ == '__main__':
    unittest.main()
