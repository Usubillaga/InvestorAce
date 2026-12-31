import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import ladder_view as v


def row(**x):
    return {'name': 'A & B', 'cur': 'USD', 'date': '2026-12-29', 'price': 100.0, 'vol': .02, 'drops': [0, .05, .1, .14, .18, .22],
            'levels': [100.0, 95, 90, 86, 82, 78], 'touched': [1, .8, .6, .4, .3, .25], 'days_in_range': 23.0, 'stage': 2, **x}


class LadderViewTest(unittest.TestCase):
    def data(self):
        return {'per_eur': {'USD': 1.25}, 'missing': ['ZZZ'], 'rows': {
            'AAA': row(), 'NEW': row(vol=.05, touched=None, days_in_range=None, stage=None), 'QUI': row(still=True),
            'CZR': row(price=29.9), 'PTC': row(price=120.0)}}

    def test_levels_in_euros_labels_and_offers(self):
        page = v.render(self.data(), {'AAA': {'opportunity': {'label': 'Buy'}}}, 'es')
        self.assertIn('<td>80,00</td><td>76,00</td>', page)
        self.assertIn('A &amp; B', page)
        self.assertIn('data-m="Buy"', page)
        table, rest = page.split('</table>', 1)
        self.assertEqual([t in table for t in ('>AAA<', '>NEW<', '>PTC<', '>CZR<', '>QUI<')], [True, True, True, False, False])
        self.assertIn('$31.00 · Fertitta', rest)
        self.assertIn('posible oferta', rest)
        self.assertIn('ZZZ', rest)

    def test_levels_under_the_models_buy_limit_are_marked(self):
        def page(label, limit):
            return v.render({'per_eur': {'USD': 1.25}, 'rows': {'AAA': row()}}, {'AAA': {'opportunity': {
                'label': label, 'price_thresholds': {'buy': limit}}}}, 'en')
        some = page('Hold Positive', 90.0)                                       # equal to purchase 3
        self.assertIn('<td>76.00</td><td class=g>72.00</td>', some)
        self.assertEqual((some.count('class=g'), 'data-b="3"' in some, '<td>72.00</td><td class="b">3</td>' in some), (4, True, True))
        self.assertEqual(page('Buy', 120.0).count('class=g'), 6)
        deep = page('Sell', 50.0)
        self.assertEqual((deep.count('class=g'), 'data-b="0"' in deep, '>below</td>' in deep), (0, True, True))
        for label, limit in ((None, 120.0), ('Hold Positive', None)):            # nothing is made up
            self.assertEqual((page(label, limit).count('class=g'), 'data-b=""' in page(label, limit)), (0, True))

    def test_three_languages_and_a_notice_without_data(self):
        self.assertEqual({frozenset(t) for t in v.T.values()}, {frozenset(v.T['en'])})
        with tempfile.TemporaryDirectory() as root:
            pages = v.site_pages(root, None)
            self.assertEqual([p for p, _ in pages], ['ladder.html', 'ladder.de.html', 'ladder.es.html'])
            self.assertIn(v.T['de']['empty'], pages[1][1])

    def test_committed_data_renders_without_numpy(self):
        code = ('import sys; sys.modules.update(numpy=None, pandas=None); import ladder_view as v; '
                'assert all(len(p) > 50000 for _, p in v.site_pages(v.ROOT, None))')
        subprocess.run([sys.executable, '-c', code], check=True, cwd=Path(__file__).parent)
        self.assertGreater(len(json.loads((v.ROOT / v.DATA).read_text(encoding='utf-8'))['rows']), 200)


if __name__ == '__main__':
    unittest.main()
