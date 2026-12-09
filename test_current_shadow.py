import copy
import json
import unittest
from pathlib import Path

import current_shadow as cs
import engine
import i18n
import source_review

RUN = Path(__file__).with_name('history') / 'runs' / '20261208T232931640407-6c1c4185a1a944e185e9eb5cc49a3518.json'


def lulu():
    bundle = json.loads(RUN.read_text())
    o = bundle['LULU']['opportunity']
    row = bundle['_evidence']['inputs']['LULU']
    context = dict(regime=o['current_regime'], weights=o['regime_weights'])
    official = engine.opportunity(row, as_of=engine.ASSESSMENT.timestamp(o['as_of']), **context)
    return row, official, context


def register_with(shadow):
    doc = json.loads(Path(__file__).with_name('source_reviews.json').read_text())
    doc['entries']['LULU']['valuation']['current_shadow'] = shadow
    return doc


class CurrentShadowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row, cls.official, cls.context = lulu()
        cls.reviews = source_review.load()

    def compared(self, row=None, official=None):
        return engine.current_comparison('LULU', row or self.row, official or self.official,
                                         self.reviews, **self.context)

    def test_lulu_official_unchanged_and_current_window_side_by_side(self):
        res = self.compared()
        self.assertNotIn('current_shadow', self.official)
        self.assertEqual({k: v for k, v in res.items() if k != 'current_shadow'}, self.official)
        self.assertEqual((self.official['label'], round(self.official['score'], 3)), ('Buy', 7.064))
        s = res['current_shadow']
        self.assertEqual((s['status'], s['label'], round(s['score'], 3)), ('COMPARED', 'Buy', 7.046))
        self.assertFalse(s['differs'])
        self.assertAlmostEqual(self.official['price_thresholds']['buy'], 123.92, places=2)
        self.assertAlmostEqual(s['buy'], 104.47, places=2)
        self.assertEqual([c['key'] for c in s['changes']], ['shares', 'c', 'p', 'fcfy', 'pe', 'g', 'd', 'r'])
        self.assertEqual((s['components']['g'], s['components']['d'], s['components']['r'], s['components']['c']),
                         (2.0, 9.5, 9.0, 6.0))
        self.assertEqual(engine.OPPORTUNITY.rank_order(res, 'LULU'), engine.OPPORTUNITY.rank_order(self.official, 'LULU'))
        self.assertTrue(all(u.startswith('https://www.sec.gov/Archives/') for u in s['sources']))

    def test_economic_shares_rescale_market_value_not_the_cash(self):
        shadow = cs.section(self.reviews['entries']['LULU'])
        adjusted, _ = cs.adjusted_row(self.row, dict(shadow, one_off=[], quarter_revenue_growth_pct=None,
                                                     share_change_pct=None))
        before, after = (r['dynamic_analysis'] for r in (self.row, adjusted))
        f = 107917576 / before['inputs']['shares']
        self.assertAlmostEqual(after['metrics']['market_cap'], before['metrics']['market_cap'] * f, places=0)
        self.assertAlmostEqual(after['metrics']['fcf_yield_pct'], before['metrics']['fcf_yield_pct'] / f)
        self.assertEqual(after['inputs']['fcf'], before['inputs']['fcf'])
        self.assertEqual(self.row['dynamic_analysis']['inputs']['shares'], before['inputs']['shares'])

    def test_newer_period_hides_the_comparison(self):
        row = copy.deepcopy(self.row)
        row['dynamic_analysis']['financial_period'] = '2027-01-31'
        s = self.compared(row=row)['current_shadow']
        self.assertEqual(s['status'], 'STALE')
        self.assertNotIn('score', s)
        html = engine.OPPORTUNITY_VIEW.current_shadow(dict(self.official, current_shadow=s), 'LULU')
        self.assertIn('older financial period', html)
        self.assertNotIn('<table', html)

    def test_no_entry_or_withdrawn_returns_official(self):
        self.assertIs(engine.current_comparison('ZZZZ', self.row, self.official, self.reviews, **self.context),
                      self.official)
        withdrawn = dict(self.official, withdrawn=True)
        self.assertIs(self.compared(official=withdrawn), withdrawn)

    def test_register_validation(self):
        shadow = cs.section(self.reviews['entries']['LULU'])
        for bad in (dict(shadow, checked_at='2027-01-05'),
                    dict(shadow, quarter_revenue_growth_pct=float('nan')),
                    dict(shadow, economic_shares=0),
                    dict(shadow, one_off=shadow['one_off'] * 2),
                    dict(shadow, sources=[])):
            with self.assertRaises(ValueError):
                source_review.load(json.dumps(register_with(bad)))
        doc = register_with(dict(shadow, checked_at='2026-12-09'))
        self.assertIn('current_shadow', source_review.load(json.dumps(doc))['entries']['LULU']['valuation'])
        # the insider check of 21 Nov keeps its own date; only the register cutoff bounds the comparison
        self.assertEqual(doc['entries']['LULU']['as_of'], '2026-11-21')

    def test_panel_shows_both_rows_in_the_evaluation_and_translates(self):
        res = self.compared()
        html = engine.OPPORTUNITY_VIEW.detail('LULU', res)
        panel = engine.OPPORTUNITY_VIEW.current_shadow(res, 'LULU')
        self.assertIn(panel, html)
        self.assertLess(html.index('data-opportunity-field="current-shadow"'), html.index('P/E proxy'))
        self.assertIn('123.92', panel)
        self.assertIn('104.47', panel)
        self.assertIn('id="review-current-LULU-shares"', panel)
        doc = '<html lang="en"><body>' + panel + '</body></html>'
        self.assertEqual(i18n.translation_gaps(doc), [])
        self.assertIn('Kaufen bis', i18n.localize(doc, 'de'))
        self.assertIn('Comprar hasta', i18n.localize(doc, 'es'))
        self.assertEqual(engine.OPPORTUNITY_VIEW.current_shadow(dict(res, withdrawn=True), 'LULU'), '')


if __name__ == '__main__':
    unittest.main()
