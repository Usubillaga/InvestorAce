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
        self.assertIn('EEE, FFF, GGG', html)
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


if __name__ == '__main__':
    unittest.main()
