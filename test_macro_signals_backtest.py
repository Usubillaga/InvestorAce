import unittest

import macro_signals_backtest as b


class HelpersTest(unittest.TestCase):
    def test_shift(self):
        self.assertEqual(b.shift('2026-01'), '2025-12')
        self.assertEqual(b.shift('2026-01', 12), '2025-01')
        self.assertEqual(b.shift('2025-12', -1), '2026-01')

    def test_filled_repeats_previous_value(self):
        out = b.filled({'2025-09': 4.4, '2025-11': 4.5}, '2025-08', '2025-12')
        self.assertEqual(out, {'2025-09': 4.4, '2025-10': 4.4, '2025-11': 4.5, '2025-12': 4.5})

    def test_stages(self):
        months = ['2020-%02d' % m for m in range(1, 13)]
        rising = {m: 100 + i for i, m in enumerate(months)}
        self.assertEqual(b.stages(rising, months)['2020-11'], 2)
        dip = dict(rising)
        dip['2020-12'] = 104  # below the average (105.8), which still rises (105.5 before)
        self.assertEqual(b.stages(dip, months)['2020-12'], 3)
        falling = {m: 200 - i for i, m in enumerate(months)}
        self.assertEqual(b.stages(falling, months)['2020-12'], 4)

    def test_sahm(self):
        u = {b.shift('2021-12', k): 4.0 for k in range(16)}
        self.assertFalse(b.sahm(u, '2021-12'))
        for m in ('2021-10', '2021-11', '2021-12'):
            u[m] = 4.6
        self.assertTrue(b.sahm(u, '2021-12'))

    def test_passes_needs_both_periods_and_episodes(self):
        def r(on, off, ep):
            return ({6: (10, on, off, 0, 0)}, ep)
        self.assertTrue(b.passes([r(1, 5, 6), r(-1, 4, 5)]))
        self.assertFalse(b.passes([r(1, 5, 6), r(5, 1, 5)]))
        self.assertFalse(b.passes([r(1, 5, 4), r(-1, 4, 5)]))


class RunTest(unittest.TestCase):
    def test_build_runs_on_repo_data(self):
        spx, months, st, signals = b.build()
        self.assertEqual(months[-1], b.LAST_MONTH)
        self.assertEqual(len(signals), 8)
        for sig in signals.values():
            self.assertTrue(sig)


if __name__ == '__main__':
    unittest.main()
