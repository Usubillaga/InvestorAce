import unittest

import numpy as np
import pandas as pd

import substage_backtest as sb


def weeks(values):
    return pd.Series(values, index=pd.date_range('2000-01-07', periods=len(values), freq='W-FRI'), dtype=float)


class RawStageTest(unittest.TestCase):
    def test_deep_below_a_rising_sma_is_stage_four(self):
        self.assertEqual(sb.raw_stage(84.0, 100.0, 99.0), 4)          # Sandisk-like: 44% below, SMA still rising

    def test_below_a_rising_sma_within_fifteen_percent_is_stage_three(self):
        self.assertEqual(sb.raw_stage(90.0, 100.0, 99.0), 3)

    def test_above_a_falling_sma_is_a_bounce_in_stage_four(self):
        self.assertEqual(sb.raw_stage(105.0, 100.0, 103.0), 4)

    def test_above_a_flat_sma_is_stage_one(self):
        self.assertEqual(sb.raw_stage(105.0, 100.0, 100.5), 1)

    def test_below_a_flat_sma_is_the_flat_zone(self):
        self.assertEqual(sb.raw_stage(95.0, 100.0, 100.5), 3)
        self.assertEqual(sb.raw_stage(95.0, 100.0, 102.0), 4)        # falling more than 1% in 4 weeks

    def test_above_a_rising_sma_is_stage_two(self):
        self.assertEqual(sb.raw_stage(105.0, 100.0, 99.0), 2)

    def test_missing_inputs(self):
        self.assertIsNone(sb.raw_stage(105.0, float('nan'), 99.0))


class StagesTest(unittest.TestCase):
    def test_needs_the_sma_and_its_slope(self):
        s = sb.substages(weeks(np.linspace(10, 12, 50)))
        self.assertTrue(s.iloc[:43].isna().all())
        self.assertEqual(s.iloc[43], '2e')

    def test_steady_rise_turns_late_after_eight_weeks(self):
        s = sb.substages(weeks(np.linspace(10, 12, 60)))
        self.assertEqual(s.iloc[43 + 7], '2e')
        self.assertEqual(s.iloc[43 + 8], '2l')

    def test_one_week_dip_does_not_change_the_stage(self):
        c = list(np.linspace(10, 12, 60))
        c[55] = 7.0                                                    # one deep weekly close, then back
        st = sb.stages(weeks(c))
        self.assertEqual(st['stage'].iloc[55], 2)
        self.assertEqual(st['stage'].iloc[59], 2)

    def test_two_weeks_confirm_and_the_run_starts_with_the_first(self):
        c = list(np.linspace(10, 12, 60)) + [7.0, 7.0, 7.0]
        st = sb.stages(weeks(c))
        self.assertEqual(st['stage'].iloc[60], 2)
        self.assertEqual(st['stage'].iloc[61], 4)
        self.assertEqual(st['weeks'].iloc[61], 2)
        self.assertEqual(st['weeks'].iloc[62], 3)

    def test_extended_stage_two_is_late_at_once(self):
        c = list(np.full(40, 10.0)) + list(np.linspace(10.1, 10.4, 6)) + [12.0, 13.0, 14.0]
        self.assertEqual(sb.substages(weeks(c)).iloc[-1], '2l')

    def test_bounce_is_flagged(self):
        c = list(np.linspace(20, 10, 60)) + [14.5, 14.6]
        st = sb.stages(weeks(c))
        self.assertEqual(st['stage'].iloc[-1], 4)
        self.assertTrue(st['bounce'].iloc[-1])


class FlatZoneTest(unittest.TestCase):
    """v3: a flat or turning zone is named by the trend before it."""

    def test_flat_after_an_advance_is_a_top(self):
        c = list(np.linspace(10, 20, 70)) + [20.0 * (1 + 0.03 * ((i % 4) - 1.5) / 1.5) for i in range(60)]
        st = sb.stages(weeks(c))
        self.assertEqual(st['stage'].iloc[-1], 3)
        self.assertNotIn(1, set(st['stage'].iloc[70:]))

    def test_flat_after_a_decline_is_a_base(self):
        c = list(np.linspace(20, 10, 70)) + [10.0 * (1 + 0.03 * ((i % 4) - 1.5) / 1.5) for i in range(60)]
        st = sb.stages(weeks(c))
        self.assertEqual(st['stage'].iloc[-1], 1)
        self.assertNotIn(3, set(st['stage'].iloc[70:]))

    def test_flat_without_a_trend_is_sideways(self):
        c = [10.0 + 0.3 * ((i % 6) - 2.5) / 2.5 for i in range(80)]
        st = sb.stages(weeks(c))
        self.assertIn(5, set(st['stage'].dropna()))
        self.assertNotIn(1, set(st['stage'].dropna()))
        self.assertNotIn(3, set(st['stage'].dropna()))

    def test_memory_runs_out(self):
        c = list(np.linspace(10, 20, 60)) + [20.0 * (1 + 0.03 * ((i % 4) - 1.5) / 1.5) for i in range(sb.MEMORY + 60)]
        st = sb.stages(weeks(c))
        self.assertEqual(st['stage'].iloc[-1], 5)


class VolumeTest(unittest.TestCase):
    def test_up_down_ratio_and_labels(self):
        c = weeks([10 + (i % 2) for i in range(30)])                  # alternating up and down weeks
        heavy_up = weeks([3.0 if i % 2 else 1.0 for i in range(30)])  # up weeks carry three times the volume
        self.assertEqual(sb.ad_label(sb.up_down(c, heavy_up).iloc[-1]), 'A')
        heavy_down = weeks([1.0 if i % 2 else 3.0 for i in range(30)])
        self.assertEqual(sb.ad_label(sb.up_down(c, heavy_down).iloc[-1]), 'D')
        self.assertEqual(sb.ad_label(1.0), 'N')
        self.assertIsNone(sb.ad_label(float('nan')))
        self.assertEqual(sb.ad_label(float('inf')), 'A')


class StudyTest(unittest.TestCase):
    def test_terciles(self):
        self.assertEqual(list(sb.terciles([3, 1, 2, None])), ['H', 'L', 'M', None])
        self.assertEqual(list(sb.terciles([1, None])), [None, None])

    def test_spearman_of_a_perfect_order(self):
        self.assertAlmostEqual(sb.spearman([3, 2, 1], [0.3, 0.2, 0.1]), 1.0)

    def test_study_runs_on_a_toy_panel(self):
        rng = np.random.default_rng(1)
        weeklies = {f'S{i}': weeks(np.exp(np.cumsum(rng.normal(0.002, 0.02 + 0.01 * (i % 3), 1000))) * 10)
                    for i in range(12)}
        volumes = {k: weeks(rng.uniform(1e5, 2e5, 1000)) for k in weeklies}
        r = sb.study(sb.panel(weeklies, volumes))
        self.assertEqual(r['assets'], 12)
        self.assertIn('vol_passes', r)
        self.assertIn('H', r['risk']['grid']['4l'])
        self.assertIn('Crash risk', sb.report(r))
        self.assertIn('Safest combination', sb.report(r))
        self.assertLess(r['cutoffs']['low_mid'], r['cutoffs']['mid_high'])
        self.assertEqual(len(r['combos']), 30)
        self.assertGreater(r['ad']['obs'], 0)
        self.assertIn('ad_passes', r)
        self.assertIn('Accumulation and distribution', sb.report(r))
        self.assertIn('No volume data', sb.report(sb.study(sb.panel(weeklies))))

    def test_combo_test_passes_when_the_order_holds(self):
        cells = {f'c{i}': dict(obs=500, crash=i / 100) for i in range(12)}
        t = sb.combo_test(cells, cells)
        self.assertTrue(t['passes'])
        self.assertEqual(t['safe'], ['c0', 'c1', 'c2', 'c3', 'c4'])

    def test_combo_test_fails_when_the_order_flips(self):
        h1 = {f'c{i}': dict(obs=500, crash=i / 100) for i in range(12)}
        h2 = {f'c{i}': dict(obs=500, crash=(11 - i) / 100) for i in range(12)}
        self.assertFalse(sb.combo_test(h1, h2)['passes'])

    def test_combo_test_skips_thin_cells(self):
        h1 = {f'c{i}': dict(obs=500 if i else 10, crash=i / 100) for i in range(12)}
        t = sb.combo_test(h1, h1)
        self.assertEqual(t['cells'], 11)
        self.assertNotIn('c0', t['safe'])


if __name__ == '__main__':
    unittest.main()
