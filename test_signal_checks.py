import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

import signal_checks as sc

CARD = {'ticker': 'ADBE', 'currency': 'USD', 'price': 192.18, 'tag': 'Q4 FY2026',
        'valuation': {'shares_m': 380, 'condition': 'needs ARR proof',
                      'scenarios': [{'name': 'Bear', 'fcf_bn': 6.5, 'rate': 0.12},
                                    {'name': 'Base', 'fcf_bn': 8.1, 'rate': 0.105},
                                    {'name': 'Bull', 'fcf_bn': 9.5, 'rate': 0.095}]}}
ITEM = {'label': 'Buy', 'price': 208.1,
        'price_thresholds': {'price': 208.1, 'buy': 367.17, 'strong_buy': 185.25}}


def daily(values):
    return pd.Series(values, index=pd.bdate_range('2025-11-03', periods=len(values)))


class SignalChecksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        Path(self.tmp.name, 'ADBE.json').write_text(json.dumps(CARD), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def test_adobe_buy_above_scorecard_zone_is_a_conflict(self):
        c = sc.checks('ADBE', ITEM, None, 'USD', folder=self.tmp.name)
        self.assertEqual(c['zone']['buy'], 162.4)      # same number as the published scorecard
        self.assertTrue(c['conflict'])
        page = sc.html('ADBE', ITEM, None, 'USD', folder=self.tmp.name)
        self.assertIn('Model: Buy ≤ 367.17 · Strong Buy ≤ 185.25', page)
        self.assertIn('Scorecard buy zone: Buy ≤ 162.40', page)
        self.assertIn('data-scorecard-period="Q4 FY2026"', page)
        self.assertIn('disagree', page)

    def test_no_conflict_inside_the_zone_or_for_hold_or_other_currency(self):
        inside = dict(ITEM, price_thresholds=dict(ITEM['price_thresholds'], price=150.0))
        self.assertFalse(sc.checks('ADBE', inside, None, 'USD', folder=self.tmp.name)['conflict'])
        hold = dict(ITEM, label='Hold Positive')
        self.assertFalse(sc.checks('ADBE', hold, None, 'USD', folder=self.tmp.name)['conflict'])
        self.assertIsNone(sc.checks('ADBE', ITEM, None, 'EUR', folder=self.tmp.name)['zone'])
        self.assertIsNone(sc.checks('MSFT', ITEM, None, 'USD', folder=self.tmp.name)['zone'])

    def test_falling_trend_needs_price_below_a_falling_average(self):
        down = sc.falling_trend(daily([400 - i * 0.8 for i in range(280)]))
        self.assertTrue(down['falling'])
        up = sc.falling_trend(daily([100 + i * 0.5 for i in range(280)]))
        self.assertFalse(up['falling'])
        self.assertIsNone(sc.falling_trend(daily([100.0] * 100)))   # under 44 weeks of history

    def test_trap_hint_is_display_only(self):
        trend = sc.falling_trend(daily([400 - i * 0.8 for i in range(280)]))
        before = json.dumps(ITEM, sort_keys=True)
        page = sc.html('ADBE', ITEM, trend, 'USD', folder=self.tmp.name)
        self.assertIn('Falling trend', page)
        self.assertNotIn('no new entry', page)            # without the gate the line stays a hint
        self.assertEqual(json.dumps(ITEM, sort_keys=True), before)   # label and thresholds untouched

    def test_real_scorecards_load(self):
        zone = sc.scorecard_zone('ADBE')
        self.assertEqual((zone['buy'], zone['currency']), (162.4, 'USD'))

    def test_stages_follow_price_and_slope(self):
        self.assertEqual([sc.stage(110, 100, 95), sc.stage(110, 100, 105), sc.stage(90, 100, 95), sc.stage(90, 100, 105)],
                         [2, 1, 3, 4])

    def test_g1_waits_only_for_buys_in_a_falling_trend(self):
        down = {'falling': True, 'stage': 4, 'close': 208.1, 'sma40': 241.38, 'sma40_4w_ago': 246.12, 'week': '2026-12-11'}
        self.assertEqual(sc.gate('Buy', down)['status'], 'WAIT')
        self.assertEqual(sc.gate('Strong Buy', down)['status'], 'WAIT')
        self.assertEqual(sc.gate('Hold Positive', down)['status'], 'OPEN')
        self.assertEqual(sc.gate('Buy', dict(down, falling=False, stage=2))['status'], 'OPEN')
        self.assertEqual(sc.gate('Buy', dict(down, falling=False, stage=1))['status'], 'OPEN')
        topping = dict(down, falling=False, stage=3, close=230.0)
        self.assertEqual(sc.gate('Buy', topping)['status'], 'WAIT')
        page = sc.html('ADBE', dict(ITEM, trend_gate=sc.gate('Buy', topping)), topping, 'USD', folder=self.tmp.name)
        self.assertIn('Topping: below a still-rising 40-week average', page)
        self.assertIn('Stage 3 · topping (weekly)', page)
        self.assertIsNone(sc.gate('Buy', None))

    def test_waiting_buy_ranks_behind_every_open_buy(self):
        import opportunity
        def item(score, label, wait=False):
            r = {'score': score, 'score_lower': score, 'score_upper': score, 'label': label}
            if wait:
                r['trend_gate'] = {'status': 'WAIT'}
            return r
        rows = {'ADBE': item(8.4, 'Buy', wait=True), 'MSFT': item(7.1, 'Buy'), 'KO': item(6.0, 'Hold Positive'),
                'XYZ': item(7.5, 'Strong Buy')}
        order = sorted(rows, key=lambda t: opportunity.rank_order(rows[t], t))
        self.assertEqual(order[:2], ['XYZ', 'MSFT'])
        self.assertEqual(order.index('ADBE'), 2)

    def test_wait_pill_and_stage_line_render(self):
        import opportunity_view
        trend = sc.falling_trend(daily([400 - i * 0.8 for i in range(280)]))
        item = dict(ITEM, trend_gate=sc.gate('Buy', trend))
        self.assertIn('Wait for trend', opportunity_view.signal(item))
        page = sc.html('ADBE', item, trend, 'USD', folder=self.tmp.name)
        self.assertIn('no new entry until the trend turns', page)
        self.assertIn('Stage 4 · declining (weekly)', page)

    def test_usd_price_and_limits_in_euros_at_the_build_rate(self):
        pulse = {'moves': [{'symbol': '^GSPC', 'close': 6000.0, 'date': '2026-12-09'},
                           {'symbol': 'EURUSD=X', 'close': 1.25, 'date': '2026-12-09'}]}
        fx = sc.eurusd_from_pulse(pulse)
        self.assertEqual(fx, {'rate': 1.25, 'date': '2026-12-09'})
        e = sc.eur_line(ITEM, 'USD', fx)
        t = ITEM['price_thresholds']
        self.assertAlmostEqual(e['price'], t['price'] / 1.25)
        self.assertAlmostEqual(e['buy'], t['buy'] / 1.25)
        page = sc.html('ADBE', ITEM, None, 'USD', folder=self.tmp.name, eurusd=fx)
        self.assertIn('In EUR: ' + sc._money(t['price'] / 1.25) + ' €', page)
        self.assertIn('EUR/USD 1.2500 · 2026-12-09', page)

    def test_no_euro_line_without_a_rate_or_for_other_currencies(self):
        fx = {'rate': 1.25, 'date': '2026-12-09'}
        self.assertIsNone(sc.eur_line(ITEM, 'EUR', fx))
        self.assertIsNone(sc.eur_line(ITEM, 'USD', None))
        self.assertIsNone(sc.eurusd_from_pulse({'moves': [{'symbol': 'EURUSD=X', 'close': None}]}))
        self.assertNotIn('In EUR', sc.html('ADBE', ITEM, None, 'USD', folder=self.tmp.name))


if __name__ == '__main__':
    unittest.main()
