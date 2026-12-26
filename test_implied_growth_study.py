import unittest

import implied_growth_study as ig


def fact(start, end, val, form='10-K', filed='2026-01-01'):
    return dict(start=start, end=end, val=val, form=form, filed=filed)


def facts(years=range(2017, 2026), ocf=10.0, growth=0.10):
    o, c, s, r = [], [], [], []
    for i, y in enumerate(years):
        k = (1 + growth) ** i
        o.append(fact(f'{y}-01-01', f'{y}-12-31', ocf * k * 1e9))
        c.append(fact(f'{y}-01-01', f'{y}-12-31', 2e9 * k))
        s.append(fact(f'{y}-01-01', f'{y}-12-31', 1e9 * k))
        r.append(fact(f'{y}-01-01', f'{y}-12-31', 40e9 * k))
    # nine months of the next year and of the year before
    o += [fact('2026-01-01', '2026-09-30', 9e9, '10-Q'), fact('2025-01-01', '2025-09-30', 8e9, '10-Q')]
    return {'facts': {'us-gaap': {
        'NetCashProvidedByUsedInOperatingActivities': {'units': {'USD': o}},
        'PaymentsToAcquirePropertyPlantAndEquipment': {'units': {'USD': c}},
        'ShareBasedCompensation': {'units': {'USD': s}},
        'Revenues': {'units': {'USD': r}}},
        'dei': {'EntityCommonStockSharesOutstanding': {'units': {'shares': [
            dict(end='2026-10-20', val=600e6, frame='a'), dict(end='2026-10-20', val=400e6, frame='b'),
            dict(end='2025-10-20', val=999e6, frame='c')]}}}}}


class ImpliedGrowthTest(unittest.TestCase):
    def test_ttm_adds_year_to_date_and_drops_the_prior_year(self):
        end, v = ig.ttm(ig.durations(facts(), ig.TAGS['ocf']))
        self.assertEqual(str(end), '2026-09-30')
        self.assertAlmostEqual(v, 10e9 * 1.1 ** 8 + 1e9, delta=1)

    def test_trends_recover_the_growth_rate(self):
        f = facts()
        g, note = ig.fcf_trend(ig.fcf_years(f))
        self.assertIsNone(note)
        self.assertAlmostEqual(g, 0.10, places=6)
        self.assertAlmostEqual(ig.rev_trend(f), 0.10, places=6)

    def test_share_classes_are_summed_at_the_latest_date(self):
        self.assertEqual(ig.shares_out(facts())[0], 1000e6)

    def test_implied_growth_reprices_and_verdict(self):
        g = ig.implied_growth(500e9, 7e9, 0.085)
        self.assertAlmostEqual(ig.grown_value(7e9, g, 0.085), 500e9, delta=1e3)
        self.assertEqual(ig.verdict(0.05, [0.10, 0.12]), 'below')
        self.assertEqual(ig.verdict(0.13, [0.10, 0.12]), 'within')
        self.assertEqual(ig.verdict(0.20, [0.10, None]), 'above')
        self.assertIsNone(ig.implied_growth(1e9, -1.0, 0.085))

    def test_ten_q_trailing_twelve_months_are_not_fiscal_years(self):
        f = facts()
        f['facts']['us-gaap']['NetCashProvidedByUsedInOperatingActivities']['units']['USD'].append(
            fact('2025-10-01', '2026-09-30', 99e9, '10-Q'))
        self.assertEqual(len(ig.fcf_years(f)), 9)

    def test_revenue_tags_are_merged_across_a_tag_switch(self):
        f = facts()
        rows = f['facts']['us-gaap'].pop('Revenues')['units']['USD']
        f['facts']['us-gaap']['Revenues'] = {'units': {'USD': rows[:4]}}
        f['facts']['us-gaap']['RevenueFromContractWithCustomerExcludingAssessedTax'] = {'units': {'USD': rows[4:]}}
        self.assertAlmostEqual(ig.rev_trend(f), 0.10, places=6)

    def test_report_row(self):
        row = ig.analyse('X', facts(), 300.0, 400e9)
        self.assertIn(row['verdict'], ('below', 'within', 'above'))
        self.assertIn('| X |', ig.report([row, dict(ticker='Y', problem='none')], '2026-12-26', '2026-09-30', '2026-12-24'))


if __name__ == '__main__':
    unittest.main()
