import json
import math
import unittest
from types import SimpleNamespace

import pandas as pd
import epv


def inputs(**changes):
    values = dict(revenue=[100.] * 3, gross_profit=[50.] * 3, rd=[1.] * 3,
                  sga=[10.] * 3, capex=[2.] * 5, dep_amort=[1.] * 5,
                  tax_rate=.2, net_debt=0., shares=10., wacc=.1)
    values.update(changes)
    return values


def ticker(debt=True, cash=True):
    dates = pd.to_datetime(['2025-12-31', '2024-12-31', '2023-12-31'])
    income = pd.DataFrame([[100.] * 3, [50.] * 3, [1.] * 3, [10.] * 3],
        index=['Total Revenue', 'Gross Profit', 'Research And Development',
               'Selling General And Administration'], columns=dates)
    flow = pd.DataFrame([[-2.] * 3, [1.] * 3],
        index=['Capital Expenditure', 'Depreciation And Amortization'], columns=dates)
    balance = {'Ordinary Shares Number': [10.] * 3}
    if debt:
        balance['Total Debt'] = [0.] * 3
    if cash:
        balance['Cash And Cash Equivalents'] = [0.] * 3
    return SimpleNamespace(income_stmt=income, cashflow=flow,
        balance_sheet=pd.DataFrame.from_dict(balance, orient='index', columns=dates))


class EpvIntegrity(unittest.TestCase):
    def test_missing_net_debt_is_not_zero(self):
        self.assertIsNone(epv.compute(**inputs(net_debt=None)))

    def test_known_zero_and_net_cash_are_valid(self):
        self.assertAlmostEqual(epv.compute(**inputs())['epv_per_share'], 30.2)
        self.assertAlmostEqual(epv.compute(**inputs(net_debt=-10.))['epv_per_share'], 31.2)

    def test_invalid_scalars_do_not_make_a_valuation(self):
        for key in ('shares', 'wacc', 'tax_rate', 'net_debt'):
            for value in (math.inf, -math.inf, math.nan, True):
                with self.subTest(key=key, value=value):
                    self.assertIsNone(epv.compute(**inputs(**{key: value})))
        for value in (0., -10.):
            self.assertIsNone(epv.compute(**inputs(shares=value)))

    def test_income_window_uses_same_years_without_older_outlier(self):
        a = inputs(revenue=[100., 200., 300., 1000.],
                   gross_profit=[50., None, 150., 1000.], rd=[1.] * 4, sga=[10.] * 4)
        b = dict(a, revenue=[100., 200., 300., 100000.],
                 gross_profit=[50., None, 150., 100000.])
        self.assertAlmostEqual(epv.compute(**a)['epv_per_share'], 70.2)
        self.assertAlmostEqual(epv.compute(**a)['epv_per_share'], epv.compute(**b)['epv_per_share'])

    def test_absent_debt_or_cash_stays_unknown(self):
        for debt, cash in ((False, True), (True, False)):
            with self.subTest(debt=debt, cash=cash):
                result = epv.fetch_ticker(ticker(debt, cash))
                self.assertTrue(result is None or result['net_debt'] is None)

    def test_newer_quarter_sets_net_debt_and_shares(self):
        tk = ticker()
        tk.balance_sheet.loc['Total Debt'] = [400.] * 3
        tk.balance_sheet.loc['Cash And Cash Equivalents'] = [300.] * 3
        tk.quarterly_balance_sheet = pd.DataFrame(
            {'Total Debt': [300., 350.], 'Cash And Cash Equivalents': [480., 400.], 'Ordinary Shares Number': [9., 9.5]},
            index=pd.to_datetime(['2026-09-30', '2026-06-30'])).T
        result = epv.fetch_ticker(tk)
        self.assertEqual(result['net_debt'], -180.)
        self.assertEqual(result['shares'], 9.)
        self.assertEqual((result['balance_source'], result['balance_asof']), ('quarterly', '2026-09-30'))

    def test_annual_is_kept_when_the_quarter_is_older_or_incomplete(self):
        tk = ticker()
        tk.quarterly_balance_sheet = pd.DataFrame({'Total Debt': [5.]}, index=pd.to_datetime(['2026-09-30'])).T
        result = epv.fetch_ticker(tk)                                  # quarter lacks cash
        self.assertEqual((result['net_debt'], result['balance_source']), (0., 'annual'))
        tk.quarterly_balance_sheet = pd.DataFrame({'Total Debt': [5.], 'Cash And Cash Equivalents': [1.]},
                                                  index=pd.to_datetime(['2025-09-30'])).T
        self.assertEqual(epv.fetch_ticker(tk)['balance_source'], 'annual')   # quarter older than the annual
        self.assertEqual(epv.fetch_ticker(ticker())['balance_asof'], '2025-12-31')

    def test_nonfinite_statement_cells_are_serializable(self):
        tk = ticker()
        tk.income_stmt.loc['Total Revenue', tk.income_stmt.columns[0]] = math.inf
        json.dumps(epv.fetch_ticker(tk), allow_nan=False)

    def test_assumed_rd_is_disclosed(self):
        tk = ticker()
        tk.income_stmt = tk.income_stmt.drop('Research And Development')
        result = epv.fetch_ticker(tk)
        self.assertEqual(result.get('rd_source'), 'assumed-zero-unavailable')
        self.assertTrue(any('R&D' in x for x in epv.confidence(result)['reasons']))
