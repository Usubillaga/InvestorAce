"""Valuation map (no network)."""
import unittest

import valuation_map as vm


def rows():
    return {'AAA': dict(pe=10., growth=0.30, band='BUY', name='A'), 'BBB': dict(pe=40., growth=0.35, band='HOLD NEG'),
            'CCC': dict(pe=9., growth=0.01, band='SELL'), 'DDD': dict(pe=250., growth=-0.30, band=None),
            'EEE': dict(pe=None, growth=0.5), 'FFF': dict(pe=-12., growth=0.2), 'GGG': dict(pe=20., growth=None)}


class Map(unittest.TestCase):
    def test_medians_and_quadrants_use_placed_listings_only(self):
        r = rows()
        mpe, mg = vm.classify(r)
        self.assertEqual(sorted(vm.placed(r)), ['AAA', 'BBB', 'CCC', 'DDD'])
        self.assertAlmostEqual(mpe, 25.)
        self.assertAlmostEqual(mg, 0.155)
        self.assertEqual([r[k]['quadrant'] for k in 'AAA BBB CCC DDD'.split()],
                         ['cheap_growing', 'pricey_growing', 'cheap_slow', 'pricey_slow'])

    def test_page_lists_unplaced_and_outliers(self):
        snap = vm.build(rows())
        html = vm.body(snap, highlight=('AAA',))
        self.assertIn('DDD (250x) (-30%)', html)          # off-scale values stay readable on the edge
        self.assertIn('Not shown (no estimate at all): EEE, GGG', html)
        self.assertIn('\u2620 Loss-making (no P/E to place): FFF', html)
        self.assertIn('>FFF +20%</text>', html)            # drawn in the loss column with its growth
        self.assertIn('the model agrees:</strong> AAA', html)
        self.assertIn('r="6.5"', html)                     # the highlighted holding is drawn larger

    def test_collect_records_errors_and_retries(self):
        calls = []
        def flaky(sym):
            calls.append(sym)
            if len(calls) == 1:
                raise RuntimeError('Too Many Requests')
            return dict(pe=12., growth=0.1)
        out = vm.collect(['X'], fetch=flaky, sleep=lambda s: None)
        self.assertEqual(out['X']['pe'], 12.)
        self.assertEqual(len(calls), 2)

    def test_colour_uses_the_newest_published_score(self):
        import json, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'history').mkdir()
            (Path(tmp) / 'history' / '2026-11-27.json').write_text(json.dumps({'MU': {'score': 4.0}}))
            (Path(tmp) / 'history' / '2026-11-30.json').write_text(json.dumps({'MU': {'score': 8.375}, 'note': 'x'}))
            scores = vm.published_scores(tmp)
        self.assertEqual(scores, {'MU': 8.375})
        self.assertEqual(vm.model_band({}, None, scores['MU']), ('BUY', 8.375))

    def test_complete_flags_losses_and_fills_gaps_with_labelled_fallbacks(self):
        r = {'LOSS': dict(pe=None, eps_fwd=-1.2, growth=0.4),
             'TRAIL': dict(pe=None, eps_fwd=2., trailing_pe=18., growth=None, growth_trailing=0.07),
             'FUND': dict(pe=None, growth=None), 'OK': dict(pe=10., growth=0.1)}
        hold = {'FUND': [], 'QQQ': [('A', 0.6), ('B', 0.3), ('C', 0.1)]}
        quotes = {'A': dict(pe=20., growth=0.2), 'B': dict(pe=40., growth=0.1), 'C': dict(pe=-5., growth=0.5)}
        vm.FUND_PROXY['FUND'] = 'QQQ'
        try:
            vm.complete(r, funds={'FUND'}, holdings=lambda s: hold.get(s, []), fetch=lambda s: quotes[s])
        finally:
            del vm.FUND_PROXY['FUND']
        self.assertTrue(r['LOSS']['loss'])
        self.assertEqual(list(vm.losses(r)), ['LOSS'])
        self.assertEqual((r['TRAIL']['pe'], r['TRAIL']['pe_basis'], r['TRAIL']['growth_period']), (18., 'trailing P/E', 'trailing'))
        self.assertAlmostEqual(r['FUND']['pe'], 0.9 / (0.6 / 20 + 0.3 / 40))      # weighted harmonic mean
        self.assertAlmostEqual(r['FUND']['growth'], (0.6 * 0.2 + 0.3 * 0.1) / 0.9)
        self.assertEqual(r['FUND']['pe_basis'], 'top holdings of QQQ')
        self.assertTrue(vm.estimated(r['FUND']) and vm.estimated(r['TRAIL']) and not vm.estimated(r['OK']))
        self.assertEqual(sorted(r), ['FUND', 'LOSS', 'OK', 'TRAIL'])           # holdings are not added as rows
        vm.classify(r)
        self.assertIn('fill="none"', vm.svg(r, 15., 0.1))                       # fallback values are hollow

    def test_home_box_and_calendar_split(self):
        import json, tempfile
        from pathlib import Path
        import weekly_research
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'valuation-map').mkdir()
            (Path(tmp) / 'valuation-map' / 'latest.json').write_text(json.dumps(vm.build(rows())))
            box = vm.home_box(tmp)
            self.assertIn('<svg', box)
            self.assertIn('href="valuation-map.html"', box)
            self.assertEqual(vm.home_box('/nonexistent'), '')
        html = '<html><body><p>main</p><template id="earnings-calendar-page"><div id="earnings-calendar">LIST</div></template></body></html>'
        main, page = weekly_research.split_earnings_calendar(html)
        self.assertNotIn('LIST', main)
        self.assertIn('LIST', page)
        self.assertEqual(weekly_research.split_earnings_calendar('<p>x</p>'), ('<p>x</p>', None))


if __name__ == '__main__':
    unittest.main()
