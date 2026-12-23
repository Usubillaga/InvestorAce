import unittest

import bollinger_squeeze_backtest as b


class SqueezeTest(unittest.TestCase):
    def test_bandwidth_flat_is_zero(self):
        bw = b.bandwidth([100.0] * 25)
        self.assertIsNone(bw[18])
        self.assertEqual(bw[19], 0)

    def test_squeeze_needs_new_low_and_cooldown(self):
        bw = [None] * 19 + [0.10] * 120 + [0.05, 0.04, 0.03] + [0.10] * 30 + [0.01]
        events = b.squeezes(bw)
        self.assertEqual(events[0], 139)
        self.assertNotIn(140, events)  # within the 20-day cooldown
        self.assertIn(len(bw) - 1, events)

    def test_stage(self):
        rising = [float(i) for i in range(1, 260)]
        self.assertEqual(b.stage(rising, 258), 2)
        self.assertIsNone(b.stage(rising, 100))
        falling = rising[::-1]
        self.assertEqual(b.stage(falling, 258), 4)

    def test_summary(self):
        s = b.summary([0.1, -0.1, 0.2])
        self.assertEqual(s['n'], 3)
        self.assertAlmostEqual(s['abs'], 40 / 3)
        self.assertAlmostEqual(s['up'], 200 / 3)

    def test_runs_on_repo_data(self):
        r = b.analyse(b.load('nasdaq100'))
        self.assertGreater(r['events'], 50)
        self.assertEqual(len(r['halves']), 2)


if __name__ == '__main__':
    unittest.main()
