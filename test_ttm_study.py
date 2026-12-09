import unittest

import pandas as pd

import ttm_study as s


def frame(row, values):
    cols = pd.to_datetime(list(values))
    return pd.DataFrame([list(values.values())], index=[row], columns=cols)


class TtmStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.bundle = s.latest_bundle()

    def test_lulu_quarter_inputs_and_comparison(self):
        row = self.bundle['_evidence']['inputs']['LULU']
        income = frame('Total Revenue', {'2026-11-01': 2343394e3, '2026-08-02': 2500e6, '2026-05-03': 2400e6,
                                         '2026-02-01': 3600e6, '2025-11-02': 2565920e3})
        balance = frame('Ordinary Shares Number', {'2026-11-01': 104.0e6, '2025-11-02': 112.4e6})
        quarter, why = s.quarter_inputs(row, (income, balance))
        self.assertIsNone(why)
        self.assertAlmostEqual(quarter['quarter_revenue_growth_pct'], -8.672, places=3)
        self.assertEqual(quarter['growth_quarters'], ['2026-11-01', '2025-11-02'])
        res = s.compare('LULU', row, self.bundle['LULU']['opportunity'], quarter)
        self.assertEqual(res['official']['label'], res['build_label'])
        self.assertEqual(set(res['variants']), {'G', 'D', 'G+D'})
        self.assertEqual(res['variants']['G']['changes']['g'][1], quarter['quarter_revenue_growth_pct'])
        self.assertNotIn('shares', res['variants']['G+D']['changes'])      # no issuer share classes here
        summary = s.summarize({'LULU': res}, {})
        self.assertEqual(summary['G+D']['compared'], 1)
        self.assertIn('LULU', s.report(s.ROOT / 'x.json', {'LULU': res}, {'VIS': 'no quarterly data'}, summary))

    def test_other_window_is_skipped_not_compared(self):
        row = self.bundle['_evidence']['inputs']['LULU']
        income = frame('Total Revenue', {'2027-01-31': 3.0e9, '2026-02-01': 3.6e9})
        quarter, why = s.quarter_inputs(row, (income, None))
        self.assertIsNone(quarter)
        self.assertIn('not the build period', why)
        self.assertIsNone(s.year_ago(pd.to_datetime(['2026-08-02']), pd.Timestamp('2026-11-01')))

    def test_symbol_from_source_urls(self):
        self.assertEqual(s.symbol(self.bundle['_evidence']['inputs']['VIS']), 'VIS.MC')


if __name__ == '__main__':
    unittest.main()
