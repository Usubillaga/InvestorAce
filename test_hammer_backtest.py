"""Hammer + volume confirmation back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import hammer_backtest as hb


def frame(rows):
    idx = pd.bdate_range('2015-01-01', periods=len(rows))
    return pd.DataFrame(rows, columns=['Open', 'High', 'Low', 'Close', 'Volume'], index=idx)


def base(n=25):
    # quiet days: |body| 0.5, so the 20-day median body is 0.5
    return [(100, 100.8, 99.2, 100.5 if i % 2 else 99.5, 1000) for i in range(n)]


class HammerTests(unittest.TestCase):
    def test_hammer_then_volume_impulse_signals_on_the_impulse_close(self):
        rows = base() + [(100, 100.6, 97, 100.5, 1000),      # hammer: body .5, lower wick 3, upper wick .1
                         (100.4, 100.9, 99.9, 100.2, 900),   # filler (red)
                         (100.5, 102.2, 100.4, 102.0, 1500)]  # impulse: body 1.5 >= 60% of 1.8 and >= 1.5*0.5
        sig, stop, _ = hb.detect(frame(rows))
        self.assertEqual(list(np.flatnonzero(sig)), [len(rows) - 1])
        self.assertEqual(stop[-1], 97)

    def test_no_signal_without_more_volume_or_after_four_sessions(self):
        hammer = (100, 100.6, 97, 100.5, 1000)
        impulse_low_vol = (100.5, 102.2, 100.4, 102.0, 800)
        self.assertFalse(hb.detect(frame(base() + [hammer, impulse_low_vol]))[0].any())
        filler = (100.4, 100.9, 99.9, 100.2, 900)
        late = base() + [hammer] + [filler] * 4 + [(100.5, 102.2, 100.4, 102.0, 1500)]
        self.assertFalse(hb.detect(frame(late))[0].any())

    def test_signal_does_not_depend_on_later_bars(self):
        rows = base() + [(100, 100.6, 97, 100.5, 1000), (100.5, 102.2, 100.4, 102.0, 1500)]
        a = hb.detect(frame(rows))[0]
        b = hb.detect(frame(rows + [(50, 60, 40, 45, 9999)] * 3))[0]
        self.assertEqual(list(a), list(b[:len(a)]))

    def test_exits_stop_target_time_and_open_trade(self):
        rows = base(5) + [(100, 101, 99, 100, 1)] * 3
        f = frame(rows)
        sig = np.zeros(len(rows), bool); sig[4] = True
        stop = np.full(len(rows), 95.0)
        # target hit on the second day after entry
        f.iloc[6, 1] = 131
        r = hb.trades(f, sig, stop, '1900-01-01', '2100-01-01', (0.30, True, None))
        self.assertAlmostEqual(r[0][0], 1.30 * (1 - hb.COST) ** 2 - 1)
        # gap below the stop fills at the open
        f.iloc[6, :3] = [90, 101, 89]
        r = hb.trades(f, sig, stop, '1900-01-01', '2100-01-01', (0.30, True, None))
        self.assertAlmostEqual(r[0][0], 0.90 * (1 - hb.COST) ** 2 - 1)
        # the Pine as is: no stop, still open at the end, marked to the last close
        r = hb.trades(f, sig, stop, '1900-01-01', '2100-01-01', (0.30, False, None))
        self.assertTrue(r[0][3])
        # a time exit that is not reached yet is left out
        self.assertEqual(hb.trades(f, sig, stop, '1900-01-01', '2100-01-01', (None, False, 20)), [])

    def test_study_and_report_run_on_synthetic_assets(self):
        rng = np.random.default_rng(1)
        frames = {}
        for k in range(4):
            c = 100 * np.exp(np.cumsum(rng.normal(0, 0.015, 3000)))
            o = c * (1 + rng.normal(0, 0.005, 3000))
            hi = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.01, 3000)))
            lo = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.012, 3000)))
            f = pd.DataFrame({'Open': o, 'High': hi, 'Low': lo, 'Close': c, 'Volume': rng.integers(1, 9, 3000) * 1e5},
                             index=pd.bdate_range('2000-01-03', periods=3000))
            frames[f'S{k}'] = f
        r = hb.study(frames)
        self.assertEqual(r['assets'], ['S0', 'S1', 'S2', 'S3'])
        self.assertIn('Verdict', hb.report(r))


if __name__ == '__main__':
    unittest.main()
