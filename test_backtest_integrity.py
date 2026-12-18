"""Offline regression cases for the research reports, independent of price vendors."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import hammer_backtest as hb
import panic_growth_backtest as pg
import weinstein_backtest as wb


class PeriodTests(unittest.TestCase):
    def setUp(self):
        dates = pd.date_range(end='2009-12-25', periods=104, freq='W-FRI').append(
            pd.date_range('2010-01-01', periods=80, freq='W-FRI'))
        x = 100. + np.arange(len(dates))
        self.w = pd.DataFrame(dict(Close=x, Open=x-.5, Low=x-2, High=x+.2, Volume=1e6), index=dates)
        self.ind = wb.indicators(self.w, pd.Series(100., index=dates))
        self.ind['up'] = np.arange(len(dates)) % 2 == 0
        self.sig = self.ind.primary.to_numpy()
        self.bounds = ('1900-01-01', '2010-01-01')

    def test_future_shock_cannot_change_training_edges(self):
        c = self.w.Close.copy()
        changed = c.copy()
        changed.iloc[104:] *= 1.10
        for module in (hb, wb):
            with self.subTest(module=module.__name__):
                expected = module.edges(c.iloc[:104], self.sig[:104], self.ind.iloc[:104], *self.bounds)
                self.assertEqual(module.edges(changed, self.sig, self.ind, *self.bounds), expected)
                self.assertEqual(module.edges(c, self.sig, self.ind, *self.bounds), expected)

    def test_no_entry_at_or_after_cutoff(self):
        sig = np.arange(len(self.w)) == 103
        self.assertEqual(wb.run_trades(self.w, self.ind, sig, *self.bounds), [])
        self.assertEqual(hb.trades(self.w, sig, None, *self.bounds, hb.EXITS['pine']), [])

    def test_open_marks_stop_before_cutoff_and_cost_one_side(self):
        sig = np.arange(len(self.w)) == 101
        expected = 203 / 201.5 * .999 - 1
        trade = wb.run_trades(self.w, self.ind, sig, *self.bounds)[0]
        self.assertTrue(trade[2])
        self.assertEqual(trade[4], 103)
        self.assertAlmostEqual(trade[0], expected)
        hammer = hb.trades(self.w, sig, None, *self.bounds, hb.EXITS['pine'])[0]
        self.assertTrue(hammer[3])
        self.assertAlmostEqual(hammer[0], expected)
        self.assertAlmostEqual(hammer[2], expected)
        self.assertEqual(hb.trades(self.w, sig, None, *self.bounds, hb.EXITS['time20']), [])

    def test_hammer_same_cashflows_equal_net_returns(self):
        sig = np.arange(len(self.w)) == 65
        trade = hb.trades(self.w, sig, None, *self.bounds, hb.EXITS['time20'])[0]
        self.assertAlmostEqual(trade[0], trade[2])

    def test_hold_has_no_pre_start_gain_and_charges_actual_sides(self):
        w = self.w.copy()
        w['Open'] = 100.
        lo = w.index[80]
        trades = [(0., 103, True, 80, 183)]
        baseline = wb.equity_vs_hold(w, trades, lo)
        w.iloc[79, w.columns.get_loc('Open')] = 80.
        changed = wb.equity_vs_hold(w, trades, lo)
        self.assertEqual(baseline, changed)
        self.assertLess(changed[2], 0)
        self.assertAlmostEqual(changed[3], -.001)
        self.assertAlmostEqual(changed[0], changed[2])
        w.iloc[-1, w.columns.get_loc('Open')] = 120.
        closed = wb.equity_vs_hold(w, [(0., 103, False, 80, 183)], lo)
        years = (w.index[-1]-lo).days / 365.2425
        self.assertAlmostEqual((1+closed[0])**years, 1.2*.999**2)
        self.assertAlmostEqual((1+closed[2])**years, 1.2*.999)

    def test_real_week_open_instead_of_friday_label(self):
        dates = pd.bdate_range('2009-12-28', periods=560)
        f = pd.DataFrame(dict(Open=100., Close=100., High=101., Low=99., Volume=5000), index=dates)
        f.iloc[0, 0] = 50.
        w = wb.weekly(f, today='2015-01-01')
        self.assertLess(wb.equity_vs_hold(w, [], '2010-01-01')[2], 0)


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.idx = pd.bdate_range('2020-03-02', periods=67)
        self.symbols = [f'S{i}' for i in range(30)]
        self.adj = pd.DataFrame(100., index=self.idx, columns=self.symbols)
        self.adj.iloc[3:, 0] = 120.
        self.heat = pd.Series(91., index=self.idx)
        self.heat.iloc[:2] = [15., 28.]
        self.volume = self.adj * 10000

    def event(self):
        data = dict(close=self.adj.copy(), adj=self.adj, volume=self.volume,
                    sma=self.adj*0, relvol=self.adj*0)
        scores = pd.DataFrame({'score': np.arange(30, 0, -1)}, index=self.symbols)
        with patch.object(pg, 'scored', return_value=scores):
            return pg.event(self.idx[0], data, self.heat, pd.Series(100., index=self.idx), {}, {})

    def test_failed_entry_stays_cash_at_original_weight(self):
        self.adj.iloc[1, 0] = np.nan
        event = self.event()
        for row in (event['exits']['euphoria'], event['horizons']['63']):
            self.assertAlmostEqual(row['TOP'], 5/6*(.999**2-1))
            self.assertEqual(row['TOP_cash'], 1)
            self.assertAlmostEqual(row['ALL'], 29/30*(.999**2-1))

    def test_zero_volume_is_not_an_execution(self):
        self.volume.iloc[1, 0] = 0
        self.assertEqual(self.event()['exits']['euphoria']['TOP_cash'], 1)

    def test_missing_exit_cannot_improve_summary_by_disappearing(self):
        complete = self.event()
        self.adj.iloc[3:, 0] = np.nan
        bad = self.event()
        for row in (bad['exits']['euphoria'], bad['horizons']['63']):
            self.assertIsNone(row['TOP'])
            self.assertIsNone(row['ALL'])
            self.assertEqual(row['ALL_unresolved'], 1)
        s = pg.summarize([complete, complete, bad])
        self.assertIsNone(s['helps'])
        self.assertIsNone(s['exits']['euphoria']['TOP'])
        self.assertIsNone(s['horizons']['63']['ALL'])

    def test_open_mark_does_not_pay_sale(self):
        self.heat[:] = 15.
        self.assertAlmostEqual(self.event()['exits']['euphoria']['TOP'], (1.2+5)/6*.999-1)

    def test_stress_and_actual_side_count(self):
        self.adj.iloc[1, 0] = np.nan
        event = self.event()
        self.assertAlmostEqual(event['exits']['euphoria']['TOP_stress'], 5/6*(.997**2-1))
        self.heat[:] = 15.
        self.assertAlmostEqual(self.event()['horizons']['63']['TOP_stress'], 5/6*(.997**2-1))
        self.assertAlmostEqual(self.event()['exits']['euphoria']['TOP_stress'], -5/6*.003)

    def test_membership_reranks_then_and_end_lists_separately(self):
        from test_panic_growth_backtest import market
        frames, quarters, annual, tickers, spx, vix, _ = market()
        rows = [(pd.Timestamp('2014-12-01'), list(frames)[:35] + ['LOST']),
                (pd.Timestamp('2017-12-03'), list(frames))]
        study = pg.study(frames, quarters, annual, tickers, spx, vix, rows)
        x = study['historical_sp500'][0]
        self.assertEqual(study['control_asof'], '2017-12-03')
        self.assertEqual(x['members'], 36)
        self.assertEqual(x['missing_symbols'], ['LOST'])
        self.assertEqual(x['event']['names'], {'TOP': 7, 'ALL': 35})
        self.assertEqual(x['end_members_control']['names']['ALL'], 40)
        self.assertNotIn('S39', x['event']['top'])
        self.assertIn('End-list', pg.report(study))


class ConversionTests(unittest.TestCase):
    def test_iridium_cash_and_successor_only_for_existing_positions(self):
        dates = pd.bdate_range('2026-12-15', periods=4)
        prices = pd.DataFrame({'IRDM': [40., 50., np.nan, np.nan],
                               'RKLB': [50., 60., 70., 80.]}, index=dates)
        adj = prices.copy()
        adj['IRDM'] *= .9
        volume = prices * 1e5
        data = dict(close=prices, adj=adj, volume=volume)
        self.assertIsNone(pg.conversion_return(data, 'IRDM', 0, 1, False, .001))
        self.assertIsNone(pg.conversion_return(data, 'IRDM', 2, 3, False, .001))
        # One entry fee, 27 cash + 0.4 * 70 marked. No sale.
        self.assertAlmostEqual(pg.conversion_return(data, 'IRDM', 0, 2, False, .001),
                               .999*(27 + .4*70)/40 - 1)
        # Only the RKLB stock leg incurs a sale fee.
        self.assertAlmostEqual(pg.conversion_return(data, 'IRDM', 0, 3, True, .001),
                               .999*(27 + .4*80*.999)/40 - 1)
        prices.iloc[3, 1] = np.nan
        self.assertIsNone(pg.conversion_return(data, 'IRDM', 0, 3, True, .001))


if __name__ == '__main__':
    unittest.main()
