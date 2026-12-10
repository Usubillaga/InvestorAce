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
        self.assertIn('display only, label unchanged', page)
        self.assertEqual(json.dumps(ITEM, sort_keys=True), before)   # label and thresholds untouched

    def test_real_scorecards_load(self):
        zone = sc.scorecard_zone('ADBE')
        self.assertEqual((zone['buy'], zone['currency']), (162.4, 'USD'))


if __name__ == '__main__':
    unittest.main()
