import unittest

import numpy as np
import pandas as pd

import substage_backtest as sb


def weeks(values):
    return pd.Series(values, index=pd.date_range('2000-01-07', periods=len(values), freq='W-FRI'), dtype=float)


class SubstageTest(unittest.TestCase):
    def test_needs_the_sma_and_its_slope(self):
        s = sb.substages(weeks(np.linspace(10, 12, 50)))
        self.assertTrue(s.iloc[:43].isna().all())
        self.assertEqual(s.iloc[43], '2e')

    def test_steady_rise_turns_late_after_eight_weeks(self):
        s = sb.substages(weeks(np.linspace(10, 12, 60)))
        self.assertEqual(s.iloc[43 + 7], '2e')
        self.assertEqual(s.iloc[43 + 8], '2l')

    def test_extended_stage_two_is_late_at_once(self):
        c = list(np.full(44, 10.0)) + [10.0 + i for i in range(1, 6)]
        s = sb.substages(weeks(c))
        self.assertEqual(s.iloc[-1], '2l')

    def test_stage_four_after_a_drop(self):
        c = list(np.linspace(20, 10, 60))
        self.assertEqual(sb.substages(weeks(c)).iloc[-1], '4l')

    def test_spearman_of_a_perfect_order(self):
        self.assertAlmostEqual(sb.spearman([3, 2, 1], [0.3, 0.2, 0.1]), 1.0)

    def test_study_runs_on_a_toy_panel(self):
        rng = np.random.default_rng(1)
        weeklies = {f'S{i}': weeks(np.exp(np.cumsum(rng.normal(0.002, 0.04, 1000))) * 10) for i in range(12)}
        r = sb.study(sb.panel(weeklies))
        self.assertEqual(r['assets'], 12)
        self.assertIn('passes', r)
        self.assertIn('2 early', sb.report(r))


if __name__ == '__main__':
    unittest.main()
