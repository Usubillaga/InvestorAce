import unittest
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import volume_day_signals as vs


def frame(n=400, heavy=5, up=True):
    idx = pd.bdate_range(end='2026-12-24', periods=n)
    c = np.full(n, 50.0) + np.arange(n) * 0.01
    v = np.full(n, 1e6)
    i = n - 1 - heavy
    c[i:] += 2 if up else -2
    v[i] = 2.4e6
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) + .1, 'Low': np.minimum(o, c) - .1, 'Close': c, 'Volume': v},
                        index=idx)


class SignalsTest(unittest.TestCase):
    def test_unfinished_session_left_out(self):
        self.assertEqual(str(vs.last_complete(datetime(2026, 12, 28, 20, 30, tzinfo=timezone.utc))), '2026-12-27')
        self.assertEqual(str(vs.last_complete(datetime(2026, 12, 28, 21, 30, tzinfo=timezone.utc))), '2026-12-28')

    def test_row(self):
        for up in (True, False):
            f, idx = frame(up=up), frame(heavy=500 - 200)
            rows, ratios = vs.signals('X', f, idx, set(idx.index[-10:]))
            self.assertEqual(len(rows), 1)
            r = rows[0]
            self.assertEqual((r['side'], r['held'], len(ratios)), ('up' if up else 'down', 5, 10))
            self.assertAlmostEqual(r['ratio'], 2.4)
            self.assertAlmostEqual(r['since'], f['Close'].iloc[-1] / f['Open'].iloc[-5] - 1)

    def test_signal_of_the_last_session_has_no_return_yet(self):
        idx = frame()
        rows, _ = vs.signals('X', frame(heavy=0), idx, set(idx.index[-10:]))
        self.assertIsNone(rows[0]['since'])

    def test_illiquid(self):
        idx = frame()
        f = frame()
        f['Volume'] /= 1000
        self.assertEqual(vs.signals('X', f, idx, set(idx.index[-10:])), ([], {}))


if __name__ == '__main__':
    unittest.main()
