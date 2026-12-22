"""Paper portfolio test: frozen holdings, dated closes, no hindsight."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import market_pulse
import paper_portfolio as pp


def doc():
    return dict(schema='paper-portfolio-v1', name='T', entry_date='2026-11-09', exit_date='2026-11-23',
                holdings=[dict(ticker='A', yahoo='A', label='Buy', score=8.5, weight_pct=75.),
                          dict(ticker='B', yahoo='B', label='Buy', score=7.0, weight_pct=25.)],
                control_basket=dict(holdings=[dict(ticker='C', yahoo='C', weight_pct=100.)]),
                benchmark=dict(name='S&P 500', yahoo='^GSPC'))


def snapshot(tracked):
    return {'_evidence': {'macro': {'pulse': {'tracked': tracked}}}}


class PaperPortfolioTests(unittest.TestCase):
    def series(self):
        return pp.merge_series([
            snapshot({'A': [['2026-11-06', 90.], ['2026-11-09', 100.]], 'B': [['2026-11-09', 50.]],
                      'C': [['2026-11-09', 10.]], '^GSPC': [['2026-11-09', 7000.]]}),
            snapshot({'A': [['2026-11-20', 108.], ['2026-11-23', 110.], ['2026-11-24', 200.]],
                      'B': [['2026-11-23', 45.]], 'C': [['2026-11-23', 12.]], '^GSPC': [['2026-11-23', 7070.]]})])

    def test_weighted_return_uses_entry_and_exit_closes_only(self):
        r = pp.evaluate(doc(), self.series())
        self.assertAlmostEqual(r['portfolio_return_pct'], 0.75 * 10 + 0.25 * -10)
        self.assertAlmostEqual(r['benchmark_return_pct'], 1.0)
        self.assertAlmostEqual(r['control_return_pct'], 20.0)
        self.assertAlmostEqual(r['excess_vs_benchmark_pct'], 4.0)
        self.assertTrue(r['final'])
        self.assertIn('InvestorAce™ Buy portfolio +5.00%', pp.report(r))

    def test_interim_valuation_never_looks_past_its_date(self):
        r = pp.evaluate(doc(), self.series(), as_of=date(2026, 11, 20))
        self.assertFalse(r['final'])
        a = next(h for h in r['holdings'] if h['ticker'] == 'A')
        self.assertEqual((a['exit_close_date'], a['exit_close']), ('2026-11-20', 108.))
        self.assertEqual(next(h for h in r['holdings'] if h['ticker'] == 'B')['status'], 'NO_PRICE')

    def test_separate_account_keeps_its_own_control_name_and_is_never_pooled(self):
        first = dict(doc(), capital=1000., fx={})
        second = dict(doc(), name='T2', capital=1000., fx={})
        third = dict(doc(), name='R3', capital=1000., fx={}, separate_account=True,
                     control_basket=dict(doc()['control_basket'], short_name='Burry top 20'))
        docs = [first, second, third]
        results = [pp.evaluate(d, self.series()) for d in docs]
        self.assertIn('Burry top 20 +20.00%', pp.report(results[2]))
        self.assertIn('earnings-IV basket +20.00%', pp.report(results[0]))
        self.assertAlmostEqual(pp.combine(results, docs)['capital'], 2000.)
        together = [c for c in pp.comparison(results, docs) if c['name'] == 'Together']
        self.assertEqual(len(together), 1)
        self.assertAlmostEqual(together[0]['invested'], results[0]['invested'] + results[1]['invested'])

    def test_open_ended_account_sells_only_after_two_deteriorated_builds(self):
        def build(captured, labels, tracked):
            snap = {'_evidence': {'captured_at': captured, 'macro': {'pulse': {'tracked': tracked}}}}
            snap.update({t: {'opportunity': {'label': l}} for t, l in labels.items()})
            return snap
        prices = {'A': [['2026-12-09', 100.], ['2026-12-10', 101.], ['2026-12-11', 105.], ['2026-12-14', 120.]],
                  'B': [['2026-12-09', 50.], ['2026-12-14', 60.]],
                  '^GSPC': [['2026-12-09', 7000.], ['2026-12-14', 7070.]]}
        snaps = [build('2026-12-09T14:00:00+00:00', {'A': 'Sell', 'B': 'Buy'}, {}),        # before entry: ignored
                 build('2026-12-10T14:00:00+00:00', {'A': 'Hold Negative', 'B': None}, {}),
                 build('2026-12-11T14:00:00+00:00', {'A': 'Sell', 'B': 'Hold Negative'}, {}),   # A: 2nd in a row
                 build('2026-12-12T22:00:00+00:00', {'A': 'Sell', 'B': 'Hold Positive'}, prices)]  # B resets
        series = pp.merge_series(snaps)
        d = dict(doc(), entry_date='2026-12-09', exit_date=None, capital=1000., fx={})
        d['holdings'] = [dict(h, label='Buy') for h in d['holdings']]
        self.assertEqual(pp.rule_exit(series, 'A', '2026-12-09', '2026-12-14')['day'], '2026-12-11')
        self.assertIsNone(pp.rule_exit(series, 'B', '2026-12-09', '2026-12-14'))
        self.assertIsNone(pp.rule_exit(series, 'A', '2026-12-09', '2026-12-10'))     # not yet decided then
        r = pp.evaluate(d, series, date(2026, 12, 14))
        a = next(h for h in r['holdings'] if h['ticker'] == 'A')
        b = next(h for h in r['holdings'] if h['ticker'] == 'B')
        self.assertEqual((a['status'], a['exit_close_date'], a['exit_close']), ('SOLD', '2026-12-11', 105.))
        self.assertEqual((b['status'], b['exit_close_date']), ('PRICED', '2026-12-14'))
        self.assertAlmostEqual(r['portfolio_return_pct'], 0.75 * 5 + 0.25 * 20)
        self.assertFalse(r['final'])
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'x.json').write_text(json.dumps(d))
            self.assertIn('A', pp.tracked_symbols(date(2027, 6, 1), tmp))           # open-ended: still tracked
        self.assertIn('no end date', pp.render([r], [d], now=__import__('datetime').datetime(2026, 12, 14)))

    def test_round3_files_are_frozen_before_entry(self):
        for name in ('2026-12-09-round3-model-v18.json', '2026-12-09-round3-overlap-v18.json',
                     '2026-12-09-round3-technical-v18.json'):
            d = json.loads((pp.FOLDER / name).read_text(encoding='utf-8'))
            self.assertTrue(d['separate_account'])
            self.assertIsNone(d['exit_date'])
            self.assertIn('Hold Negative or Sell', d['exit_rule'])
            self.assertLess(d['signal_snapshot_captured'][:10], d['entry_date'])
            self.assertAlmostEqual(sum(h['weight_pct'] for h in d['holdings']), 100., delta=0.05)
            self.assertTrue(all(h['label'] == 'Buy' and h['signal_price'] <= h['buy_threshold'] for h in d['holdings']))

    def test_user_pick_is_a_separate_sleeve(self):
        d = dict(doc(), discretionary=dict(name='Pick', sleeve_weight_pct=10.,
                                           holdings=[dict(ticker='D', yahoo='D', weight_pct=100.)]))
        series = dict(self.series(), D=[('2026-11-09', 50.), ('2026-11-23', 60.)])
        r = pp.evaluate(d, series)
        self.assertAlmostEqual(r['portfolio_return_pct'], 5.0)   # model result unchanged
        self.assertAlmostEqual(r['discretionary_return_pct'], 20.0)
        self.assertAlmostEqual(r['combined_return_pct'], 0.9 * 5 + 0.1 * 20)
        self.assertIn('combined (90% model + 10% pick) +6.50%', pp.report(r))
        self.assertIsNone(pp.evaluate(d, self.series())['combined_return_pct'])   # unpriced pick: no blend
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'x.json').write_text(json.dumps(d))
            self.assertIn('D', pp.tracked_symbols(date(2026, 11, 8), tmp))

    def test_entry_is_the_first_close_on_or_after_the_entry_date(self):
        # Only Friday's close is known when Monday's build runs before the close: no entry yet.
        early = pp.merge_series([snapshot({'A': [['2026-11-06', 90.]], 'B': [['2026-11-06', 50.]],
                                           'C': [['2026-11-06', 10.]], '^GSPC': [['2026-11-06', 6990.]]})])
        r = pp.evaluate(doc(), early, as_of=date(2026, 11, 9))
        self.assertTrue(all(h['status'] == 'NO_PRICE' for h in r['holdings']))
        self.assertIsNone(r['portfolio_return_pct'])
        a = next(h for h in pp.evaluate(doc(), self.series())['holdings'] if h['ticker'] == 'A')
        self.assertEqual((a['entry_close_date'], a['entry_close']), ('2026-11-09', 100.))

    def test_nothing_is_held_before_the_entry_date(self):
        r = pp.evaluate(doc(), self.series(), as_of=date(2026, 11, 8))
        self.assertEqual(r['status'], 'PENDING')
        self.assertIsNone(r['portfolio_return_pct'])
        self.assertIn('starts with the close of 2026-11-09', pp.report(r))

    def test_page_is_built_from_committed_snapshots(self):
        from datetime import datetime, timezone
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'paper_trades').mkdir()
            Path(tmp, 'paper_trades', 'x.json').write_text(json.dumps(doc()))
            runs = Path(tmp, 'history', 'runs')
            runs.mkdir(parents=True)
            Path(runs, '20261110T230000-a.json').write_text(json.dumps(
                snapshot({'A': [['2026-11-09', 100.], ['2026-11-10', 104.]], '^GSPC': [['2026-11-09', 7000.]]})))
            build = dict(record=snapshot({'A': [['2026-11-11', 106.]]}))
            pages = pp.site_pages(tmp, build, now=datetime(2026, 11, 11, 23, 30, tzinfo=timezone.utc))
            self.assertEqual([str(p) for p, _ in pages], ['paper-test.html'])
            html = pages[0][1]
            self.assertIn('Running: valued to 2026-11-11', html)
            self.assertIn('+6.00%', html)
            self.assertIn('Not priced yet', html)
            Path(tmp, 'paper_trades', 'x.json').unlink()
            self.assertEqual(pp.site_pages(tmp, build), [])

    def test_a_mid_session_build_never_records_a_close(self):
        def snap(captured, rows):
            return {'_evidence': {'captured_at': captured, 'macro': {'pulse': {'tracked': {'A': rows}}}}}
        series = pp.merge_series([
            snap('2026-11-09T15:16:00+00:00', [['2026-11-06', 90.], ['2026-11-09', 237.58]]),   # partial bar
            snap('2026-11-09T23:00:00+00:00', [['2026-11-09', 237.32]]),
            snap('2026-11-10T15:00:00+00:00', [['2026-11-09', 237.32], ['2026-11-10', 250.]])])  # partial bar
        self.assertEqual(dict(series['A']), {'2026-11-06': 90., '2026-11-09': 237.32})
        only_partial = pp.merge_series([snap('2026-11-09T15:16:00+00:00', [['2026-11-09', 237.58]])])
        self.assertEqual(only_partial['A'], [])       # no close yet: the position stays NO_PRICE, not mispriced

    def test_capital_is_split_into_whole_shares_with_cash_left(self):
        d = dict(doc(), capital=10000, fx={},
                 discretionary=dict(name='Pick', sleeve_weight_pct=10.,
                                    holdings=[dict(ticker='D', yahoo='D', weight_pct=100., currency='USD')]))
        d['holdings'][1]['currency'] = 'EUR'
        d['fx'] = {'EUR': 1.5}
        series = dict(self.series(), D=[('2026-11-09', 40.), ('2026-11-23', 50.)])
        r = pp.evaluate(d, series)
        a, b = r['holdings']
        self.assertEqual(a['shares'], 67)               # 9000 * 75% = 6750 / 100 USD
        self.assertEqual(b['shares'], 30)               # 9000 * 25% = 2250 / (50 EUR * 1.5)
        self.assertEqual(r['discretionary'][0]['shares'], 25)    # 1000 / 40
        invested = 67 * 100 + 30 * 50 * 1.5 + 25 * 40
        self.assertAlmostEqual(r['invested'], invested)
        self.assertAlmostEqual(r['cash'], 10000 - invested)
        self.assertAlmostEqual(r['pnl'], 67 * 10 + 30 * -5 * 1.5 + 25 * 10)
        self.assertGreaterEqual(r['cash'], 0)
        self.assertIn('Capital $10,000', pp.report(r))

    def test_both_portfolios_are_shown_together_without_merging_their_results(self):
        from datetime import datetime, timezone
        first = dict(doc(), capital=10000, fx={}, short_name='Test 1')
        second = dict(doc(), capital=5000, fx={}, short_name='Test 2', name='Second',
                      holdings=[dict(ticker='E', yahoo='E', label='Buy', score=8., weight_pct=100., currency='USD')],
                      control_basket=None)
        series = dict(self.series(), E=[('2026-11-09', 20.), ('2026-11-23', 25.)])
        results = [pp.evaluate(first, series), pp.evaluate(second, series)]
        together = pp.combine(results, [first, second])
        self.assertEqual(together['capital'], 15000)
        self.assertEqual({h['portfolio'] for h in together['rows']}, {'Test 1', 'Test 2'})
        self.assertAlmostEqual(together['value_now'], sum(r['value_now'] for r in results))
        self.assertAlmostEqual(together['pnl'], sum(r['pnl'] for r in results))
        self.assertAlmostEqual(results[0]['portfolio_return_pct'], pp.evaluate(first, series)['portfolio_return_pct'])
        self.assertIsNone(pp.combine(results[:1], [first]))
        page = pp.render(results, [first, second], now=datetime(2026, 11, 24, tzinfo=timezone.utc))
        self.assertIn('Both portfolios together', page)
        self.assertEqual(page.count('Control basket'), 1)

    def test_euro_account_sizes_dollar_listings_with_the_fixed_rate_and_compares_both_tests(self):
        from datetime import datetime, timezone
        first = dict(doc(), capital=9000, account_currency='EUR', fx={'USD': .5}, short_name='Test 1')
        second = dict(doc(), capital=1000, account_currency='EUR', fx={'USD': .5}, short_name='Test 2', name='Second',
                      holdings=[dict(ticker='E', yahoo='E', label='Buy', score=8., weight_pct=100., currency='USD')],
                      control_basket=None)
        series = dict(self.series(), E=[('2026-11-09', 20.), ('2026-11-23', 25.)])
        results = [pp.evaluate(first, series), pp.evaluate(second, series)]
        self.assertEqual(results[1]['holdings'][0]['shares'], 100)          # 1000 EUR / (20 USD * 0.5)
        self.assertAlmostEqual(results[1]['pnl'], 100 * 5 * .5)
        cols = pp.comparison(results, [first, second])
        self.assertEqual([c['name'] for c in cols], ['Test 1', 'Test 2', 'Together'])
        self.assertIsNone(cols[1]['control'])
        together = cols[2]
        self.assertAlmostEqual(together['pnl'], results[0]['pnl'] + results[1]['pnl'])
        self.assertAlmostEqual(together['total'], 100 * together['pnl'] / together['invested'])
        page = pp.render(results, [first, second], now=datetime(2026, 11, 24, tzinfo=timezone.utc))
        for text in ('Comparison', 'S&amp;P 500, same dates', 'Together', '€', 'Capital (one account)', 'Weakest'):
            self.assertIn(text, page)
        self.assertNotIn('$', page.split('<body>')[1])

    def test_leftover_cash_buys_more_shares_without_exceeding_the_capital(self):
        d = dict(doc(), capital=1000, fx={})
        d['holdings'] = [dict(ticker='A', yahoo='A', label='Buy', score=8., weight_pct=60., currency='USD'),
                         dict(ticker='B', yahoo='B', label='Buy', score=8., weight_pct=40., currency='USD')]
        series = dict(self.series(), A=[('2026-11-09', 350.), ('2026-11-23', 350.)], B=[('2026-11-09', 30.), ('2026-11-23', 30.)])
        r = pp.evaluate(d, series)
        a, b = r['holdings']
        # Rounding down alone: A 1 share (350) and B 13 (390), 260 idle. A's next share (350) no longer fits;
        # B is still 10 below its 400 target, so the leftover buys one more B share.
        self.assertEqual((a['shares'], b['shares']), (1, 14))
        self.assertAlmostEqual(r['invested'], 350 + 14 * 30)
        self.assertLessEqual(r['invested'], 1000)

    def test_no_negative_zero_and_no_best_list_before_prices_move(self):
        self.assertIn('+€0', pp.signed(-0.3, '€', lambda v: format(v, ',.0f')))
        self.assertIn('−€49', pp.signed(-49.2, '€', lambda v: format(v, ',.0f')))
        flat = dict(doc(), capital=1000, fx={})
        series = {k: [v[0]] if k != '^GSPC' else v for k, v in self.series().items()}
        series['A'] = [('2026-11-09', 100.)]
        series['B'] = [('2026-11-09', 50.)]
        col = pp.comparison([pp.evaluate(flat, series, date(2026, 11, 9))], [flat])[0]
        self.assertEqual(col['best'], [])

    def test_sizing_before_the_entry_close_uses_the_signal_price(self):
        d = dict(doc(), capital=10000, fx={})
        for h, price in zip(d['holdings'], (90., 50.)):
            h['signal_price'] = price
        r = pp.evaluate(d, self.series(), as_of=date(2026, 11, 8))
        self.assertEqual(r['status'], 'PENDING')
        self.assertEqual(r['holdings'][0]['sizing'], 'SIGNAL_PRICE')
        self.assertEqual(r['holdings'][0]['shares'], 83)          # 7500 / 90
        self.assertNotIn('capital', pp.evaluate(doc(), self.series()))

    def test_second_portfolio_has_no_control_and_the_first_stays_untouched(self):
        docs = {d['_file']: d for d in pp.load()}
        first, second = docs['2026-11-09-investorace-v18.json'], docs['2026-11-10-new-buys-v18.json']
        self.assertEqual({h['ticker'] for h in second['holdings']}, {'MU', 'GEN', 'FICO', 'GDDY'})
        self.assertFalse({h['ticker'] for h in first['holdings']} & {h['ticker'] for h in second['holdings']})
        self.assertEqual(len(first['holdings']), 15)
        self.assertAlmostEqual(first['capital'] + second['capital'], 28000, places=2)
        self.assertEqual({first['account_currency'], second['account_currency']}, {'EUR'})
        # The same euros per weight point in both tests (OXY keeps 10% of test 1).
        per_point = lambda d, share: d['capital'] * share / sum(h['score'] - 6.5 for h in d['holdings'])
        self.assertAlmostEqual(per_point(first, .9), per_point(second, 1.), places=1)
        self.assertAlmostEqual(sum(h['weight_pct'] for h in second['holdings']), 100., delta=0.01)
        self.assertNotIn('control_basket', second)

    def test_tracking_window_and_frozen_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'x.json').write_text(json.dumps(doc()))
            self.assertEqual(pp.tracked_symbols(date(2026, 11, 8), tmp), ['A', 'B', 'C', '^GSPC'])
            self.assertEqual(pp.tracked_symbols(date(2026, 12, 15), tmp), [])
        real = pp.load()
        self.assertTrue(real)
        for d in real:
            self.assertAlmostEqual(sum(h['weight_pct'] for h in d['holdings']), 100., delta=0.1)
            # The signal must predate the entry close: before that day, or on it before the US open (13:30 UTC).
            self.assertLess(d['signal_snapshot_captured'], d['entry_date'] + 'T13:30')
            for h in d['holdings']:
                self.assertTrue(h['signal_quote_date'] <= d['entry_date'])
            for pick in (d.get('discretionary') or {}).get('holdings', []):
                self.assertNotIn(pick['ticker'], {h['ticker'] for h in d['holdings']})

    def test_pulse_records_tracked_closes(self):
        import pandas as pd
        idx = pd.to_datetime(['2026-11-06', '2026-11-09'])
        frame = pd.DataFrame({('Close', 'A'): [90., 100.], ('Close', '^GSPC'): [6990., 7000.]}, index=idx)
        pulse = market_pulse.read(download=lambda *a, **k: frame, fear_greed=lambda url: {}, tracked_symbols=['A'])
        self.assertEqual(pulse['tracked']['A'], [['2026-11-06', 90.0], ['2026-11-09', 100.0]])


if __name__ == '__main__':
    unittest.main()
