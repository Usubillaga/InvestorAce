import json
import unittest

import pandas as pd

import ttm_study as s


def frame(row, values):
    cols = pd.to_datetime(list(values))
    return pd.DataFrame([list(values.values())], index=[row], columns=cols)


class TtmStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The newest build in which LULU has a label. A build without market data has none (29 Dec 2026), and this
        # suite also runs before a new build is published: it must not keep a faulty build online.
        for path in sorted((s.ROOT / 'history' / 'runs').glob('*.json'), reverse=True):
            cls.bundle = json.loads(path.read_text(encoding='utf-8'))
            if cls.bundle['LULU']['opportunity']['label']:
                return
        raise AssertionError('no stored build with a label for LULU')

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


def fact(start, end, val, filed='2026-12-05'):
    return dict(start=start, end=end, val=val, filed=filed, accn='0000000000-26-000001', form='10-Q')


def inst(end, val):
    return dict(end=end, val=val, filed='2026-12-05', accn='0000000000-26-000001', form='10-Q')


class SecFallbackTests(unittest.TestCase):
    def test_tagged_quarter_and_balance_sheet_shares(self):
        from datetime import date
        cf = {'facts': {'us-gaap': {
            'Revenues': {'units': {'USD': [fact('2026-08-03', '2026-11-01', 2343.4e6),
                                           fact('2025-08-04', '2025-11-02', 2565.9e6)]}},
            'CommonStockSharesOutstanding': {'units': {'shares': [inst('2026-11-01', 104e6),
                                                                  inst('2025-11-02', 112.4e6)]}}}}}
        out, why = s.sec_from_facts(cf, '2026-11-01', date(2026, 12, 9))
        self.assertIsNone(why)
        self.assertAlmostEqual(out['quarter_revenue_growth_pct'], 100 * (2343.4 / 2565.9 - 1))
        self.assertAlmostEqual(out['share_change_pct'], 100 * (104 / 112.4 - 1))
        self.assertEqual(out['source'], 'SEC')
        self.assertIn('balance sheet', out['share_change_basis'])

    def test_fourth_quarter_from_year_minus_nine_months_and_cover_shares(self):
        from datetime import date
        cf = {'facts': {'us-gaap': {'Revenues': {'units': {'USD': [
            fact('2025-10-27', '2026-10-25', 400.0), fact('2025-10-27', '2026-07-26', 280.0),
            fact('2024-10-28', '2025-10-26', 300.0), fact('2024-10-28', '2025-07-27', 220.0)]}}},
            'dei': {'EntityCommonStockSharesOutstanding': {'units': {'shares': [
                inst('2026-11-20', 95.0), inst('2025-11-21', 100.0)]}}}}}
        out, why = s.sec_from_facts(cf, '2026-10-25', date(2026, 12, 9))
        self.assertIsNone(why)
        self.assertAlmostEqual(out['quarter_revenue_growth_pct'], 100 * (120 / 80 - 1))
        self.assertIn('minus 9-month', out['growth_basis'])
        self.assertAlmostEqual(out['share_change_pct'], -5.0)
        self.assertIn('cover', out['share_change_basis'])

    def test_only_newer_build_periods_go_to_the_sec(self):
        self.assertTrue(s.newer_than_yahoo('Yahoo quarter 2026-07-31 is not the build period 2026-11-01'))
        self.assertFalse(s.newer_than_yahoo('Yahoo quarter 2026-09-30 is not the build period 2025-12-31'))
