"""Stock scorecard: valuation arithmetic, label derived from the score, model line from the build."""
import unittest

import stock_scorecard as sc


class ScorecardTests(unittest.TestCase):
    def test_scenarios_zones_and_implied_fcf_match_the_published_cards(self):
        lyb = sc.valuation(sc.load('LYB')['valuation'], 53.07)
        self.assertEqual([round(r['value'], 2) for r in lyb['rows']], [22.28, 51.57, 78.17])
        self.assertEqual((lyb['buy'], lyb['strong_buy']), (41.25, 36.09))
        self.assertAlmostEqual(lyb['implied_fcf_bn'], 1.80, places=2)
        lulu = sc.valuation(sc.load('LULU')['valuation'], 96.06)
        self.assertEqual([round(r['value'], 2) for r in lulu['rows']], [50.19, 92.66, 138.99])
        self.assertEqual((lulu['buy'], lulu['strong_buy']), (74.12, 64.86))   # 92.661 x 0.8 = 74.129, rounded down
        self.assertAlmostEqual(lulu['implied_fcf_bn'], 1.04, places=2)
        with self.assertRaises(ValueError):
            sc.per_share(1, 0, 100)

    def test_euro_listing_uses_the_euro_symbol_everywhere(self):
        html = sc.page(sc.load('WKL'), None)
        self.assertIn('€1.325B', html)                     # Base FCF column, not rounded to 1.32
        self.assertIn('Price implies €1.66B', html)
        self.assertNotIn('$', html)
        wkl = sc.valuation(sc.load('WKL')['valuation'], 93.30)
        self.assertEqual([round(r['value'], 2) for r in wkl['rows']], [63.47, 74.46, 86.91])
        self.assertEqual((wkl['buy'], wkl['strong_buy']), (59.56, 52.12))

    def test_euro_line_converts_computed_zones_and_rounds_down(self):
        v = sc.valuation(sc.load('LULU')['valuation'], 96.06)
        line = sc.euro_line(dict(per_eur=1.08926, asof='Dec 9'), v, 96.06, 'USD')
        self.assertIn('1 € = 1.0893 USD, Dec 9', line)
        self.assertIn('Buy ≤ €68.04', line)            # 74.12 / 1.08926 = 68.047, rounded down
        self.assertIn('Strong Buy ≤ €59.54', line)     # 64.86 / 1.08926 = 59.545
        self.assertIn('Price €88.19', line)
        self.assertEqual(sc.euro_line(dict(per_eur=1.1, asof='x'), v, 96.06, 'EUR'), '')
        self.assertEqual(sc.euro_line(None, v, 96.06, 'USD'), '')
        with self.assertRaises(ValueError):
            sc.euro_line(dict(per_eur=0, asof='x'), v, 96.06, 'USD')

    def test_label_always_follows_the_score(self):
        self.assertIn('HOLD POSITIVE', sc.page(sc.load('LULU'), None))        # 5.5 is Hold Positive, not Negative
        html = sc.page(dict(sc.load('LULU'), score=5.47), None)
        self.assertIn('5.47 / 10', html)                                      # never shown as 5.5
        self.assertIn('HOLD NEGATIVE', html)
        self.assertEqual(sc.score_text(5.3), '5.3')
        self.assertEqual(html.count('class="pill on"'), 1)

    def test_model_line_comes_from_the_build(self):
        built = '2026-12-08T17:45:47+00:00'
        self.assertEqual(sc.model_line(None, built), 'InvestorAce™ Dec 8 build: not listed; no official score.')
        self.assertEqual(sc.model_line(None, built, blocker='valuation cash flow is not positive'),
                         'InvestorAce™ Dec 8 build: scored, no label (valuation cash flow is not positive).')
        sig = dict(label='Buy', score=7.064, review='REVIEW_REQUIRED')
        self.assertEqual(sc.model_line(sig, built), 'InvestorAce™ Dec 8 build: Buy 7.06; review required.')
        self.assertIn('Buy 7.06; review required', sc.page(sc.load('LULU'), sig, built=built))

    def test_spanish_card_translates_labels_and_uses_decimal_comma(self):
        es = sc.load('CHWY', lang='es')
        self.assertEqual(es['lang'], 'es')
        en = sc.load('CHWY')
        for k in ('scenarios', 'shares_m'):
            self.assertEqual(es['valuation'][k], en['valuation'][k])          # same numbers as the English facts
        self.assertEqual((es['price'], es['score'], es['fx_eur']['per_eur']), (en['price'], en['score'], en['fx_eur']['per_eur']))
        html = sc.page(es, None, built='2026-12-09T17:00:00+00:00')
        self.assertIn('4,8 / 10', html)
        self.assertIn('MANTENER NEGATIVO', html)
        self.assertIn('Compra ≤ US$ 7,93', html)
        self.assertIn('Compra fuerte ≤ US$ 6,93', html)
        self.assertIn('US$ 9,91', html)
        self.assertNotIn('HOLD NEGATIVE', html)
        self.assertEqual(sc.num(1234.5, 1, 'es'), '1.234,5')
        self.assertEqual(sc.pct(0.085, 'es'), '8,5%')
        self.assertEqual(sc.model_line(None, '2026-12-09T17:00:00+00:00', 'es'),
                         'Build InvestorAce™ del 9 dic: no incluida; sin nota oficial.')
        self.assertIn('HOLD NEGATIVE', sc.page(sc.load('CHWY'), None))          # English unchanged


class IndexLineTest(unittest.TestCase):
    def test_new_nasdaq_member_gets_a_dated_line(self):
        from stock_scorecard import index_events, index_text
        self.assertEqual(index_text(index_events('GM')), 'NASDAQ-100: joins Dec 21, 2026 (announced Dec 11, 2026)')
        self.assertTrue(index_text(index_events('CRWV')).startswith('NASDAQ-100: leaves'))

    def test_no_event_no_line(self):
        from stock_scorecard import index_events, index_text
        self.assertEqual(index_text(index_events('NVDA')), '')



class NegativeBarTest(unittest.TestCase):
    def test_negative_values_are_drawn_red(self):
        import stock_scorecard as sc
        html = sc._bars({'items': [{'label': 'A', 'value': -2.0, 'text': '−$2B'}, {'label': 'B', 'value': 1.0, 'text': '$1B'}]})
        self.assertIn('class="bar ng"', html)
        self.assertIn('class="bar"', html)

    def test_expectations_card_in_spanish_has_no_english_labels(self):
        f = sc.load('MSFT', lang='es')
        f['lang'] = 'es'
        html = sc.expectations_html(f, 'US$ ', 'es')
        self.assertIn('EL PRECIO PIDE', html)
        self.assertIn('Crece al año', html)
        for word in ('EXPECTATIONS', 'implies', 'Growth/yr', 'In euros'):
            self.assertNotIn(word, html)
        self.assertRegex(html, r'\d,\d%')


if __name__ == '__main__':
    unittest.main()


class StageLineTest(unittest.TestCase):
    def test_every_card_shows_the_stage_or_says_it_is_missing(self):
        card = sc.load('LULU')
        self.assertIn('STAGE — not recorded', sc.page(dict(card, stage=None), None))
        html = sc.page(dict(card, stage={'value': 4, 'asof': 'Dec 11'}), None)
        self.assertIn('STAGE 4  •  below a falling 40-week average (Dec 11)', html)
        self.assertEqual(sc.stage_text({'value': 2}, 'es'), 'FASE 2  •  sobre una media de 40 semanas alcista')


class ExpectationsTest(unittest.TestCase):
    FACTS = dict(ticker='X', exchange='NYSE', currency='USD', tag='T', name='X', headline='h', price=300.0, price_line='p',
                 score=5.0, stage={'value': 2, 'asof': 'Dec 24'}, fx_eur={'per_eur': 1.07, 'asof': 'Dec 24'},
                 results=dict(title='R', rows=[]),
                 valuation=dict(title='V', shares_m=100, condition='c',
                                scenarios=[dict(name='Base', fcf_bn=1.0, rate=0.08)],
                                expectations=dict(rows=[dict(label='No growth', growth=0.0, terminal=0.0),
                                                        dict(label='FCF trend', growth=0.05, trend=True),
                                                        dict(label='Sales trend', growth=0.09, trend=True)])),
                 chart=dict(title='C', subtitle='s', kind='columns', items=[dict(label='a', value=1, text='1')]),
                 watch=dict(title='W', lines=[]), footnote='f', sources='s')

    def test_implied_growth_reprices_the_quote(self):
        g = sc.implied_growth(300.0, 1.0, 0.08, 100)
        self.assertAlmostEqual(sc.grown_value(1.0, g, 0.08, 100), 300.0, places=4)

    def test_zero_growth_zero_terminal_is_the_old_no_growth_value(self):
        self.assertAlmostEqual(sc.grown_value(1.0, 0.0, 0.08, 100, terminal=0.0), sc.per_share(1.0, 0.08, 100) * (1 - 1.08 ** -10)
                               + sc.per_share(1.0, 0.08, 100) * 1.08 ** -10, places=6)

    def test_verdict_bands_and_no_buy_zones_on_the_card(self):
        x = sc.expectations(self.FACTS)
        self.assertEqual(x['verdict'], 'high' if x['implied'] > 0.11 else 'low' if x['implied'] < 0.03 else 'within')
        html = sc.page(self.FACTS, None)
        self.assertIn('EXPECTATIONS', html)
        self.assertNotIn('Strong Buy ≤', html)
        low = dict(self.FACTS, price=60.0)
        self.assertEqual(sc.expectations(low)['verdict'], 'low')
