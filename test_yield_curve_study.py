import unittest

import yield_curve_study as y


class YieldCurveStudyTest(unittest.TestCase):
    def test_episodes_need_a_calm_gap(self):
        s = {'2000-01': 0.1, '2000-02': -0.1, '2000-03': -0.2, '2000-04': 0.1, '2000-05': -0.1,
             '2000-06': 0.2, '2000-07': 0.2, '2000-08': 0.2, '2000-09': -0.3}
        self.assertEqual(y.episodes(s), ['2000-02', '2000-09'])

    def test_forward_skips_incomplete_windows_and_the_forming_month(self):
        months = [f'{2000 + i // 12}-{i % 12 + 1:02d}' for i in range(19)]
        closes = {m: 100.0 for m in months}
        closes[months[5]] = 80.0
        ret, dd = y.forward(months, closes, 0)
        self.assertAlmostEqual(ret, 0.0)
        self.assertIsNone(dd)  # 18 months ahead reaches the last, still-forming bar
        self.assertEqual(y.forward(months, closes, 10), (None, None))

    def test_report_on_real_data_keeps_the_research_status(self):
        text = y.report(y.study(y.load_yields(), y.load_spx()))
        self.assertIn('nicht getestet', text)
        self.assertIn('10y−5y (macro.py today)', text)


if __name__ == '__main__':
    unittest.main()
