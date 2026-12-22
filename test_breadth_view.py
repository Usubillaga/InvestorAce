import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import breadth_view as bv
import risk_view as rv
from test_country_breadth_study import panel

STUDY = {'usd': {'n': 17, 'mean': 0.073, 'd10_mean': 0.037, 'p_d10': 0.015, 'worst_10': 0.24,
                 'halves': {'2013-now': {'mean': 0.05, 'd10_mean': 0.064}}},
         'local': {'mean': 0.053, 'd10_mean': 0.031, 'p_d10': 0.059}}


def falling(n=600, k=6):
    c = panel(n, k)
    c.iloc[-40:] = c.iloc[-41].to_numpy() * np.linspace(1, 0.7, 40)[:, None]
    return c


class BreadthViewTest(unittest.TestCase):
    def test_compute_and_crossing(self):
        c = falling()
        b = bv.compute(c, c.rename(columns=lambda x: x + 'L'))
        self.assertEqual(b['usd'], 1.0)
        self.assertEqual(b['n_usd'], 6)
        self.assertLessEqual(len(b['series']), bv.KEEP)
        self.assertTrue(b['crossed_usd'])
        self.assertTrue(bv.recent(b)['usd'] or b['crossed_usd'][-1] < b['date'])

    def test_log_once_per_date(self):
        b = {'date': '2026-12-18', 'usd': 0.9, 'local': 0.1, 'n_usd': 41, 'n_local': 30,
             'crossed_usd': ['2026-12-16'], 'crossed_local': []}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'b.jsonl'
            self.assertEqual(bv.log(p, b), 1)
            self.assertEqual(bv.log(p, b), 0)
            line = json.loads(p.read_text().splitlines()[0])
            self.assertEqual(line['crossed_usd'], ['2026-12-16'])
        self.assertEqual(bv.log(Path('x'), None), 0)

    def test_box_texts_and_chart(self):
        b = {'date': '2026-12-18', 'usd': 0.9, 'local': -0.03, 'n_usd': 41, 'n_local': 30,
             'series': [['2026-12-17', 0.8, 0.0], ['2026-12-18', 0.9, -0.03]], 'crossed_usd': ['2026-12-18'],
             'crossed_local': []}
        html = bv.box(b, STUDY, 'es')
        self.assertIn('Amplitud global', html)
        self.assertIn('+90 %', html)
        self.assertIn('señal 88 %', html)
        self.assertIn('Cruzó el 88 % el 2026-12-18', html)
        self.assertIn('+7.3 %', html)
        self.assertIn('0.015', html)
        self.assertIn('<svg', html)
        self.assertEqual(bv.box(None, STUDY), '')
        self.assertIn('No 88 % crossing', bv.box(dict(b, crossed_usd=[]), STUDY))

    def test_risk_page_shows_breadth(self):
        rows = {'A': {'code': '2l', 'weeks': 3, 'vol': 0.03, 'vb': 'mid'}}
        backtest = {'test13': {'subs': {'2l': {'crash': 0.1, 'share': 0.2}}}}
        data = {'week': '2026-12-18', 'rows': rows,
                'breadth': {'date': '2026-12-18', 'usd': 0.5, 'local': 0.1, 'n_usd': 41, 'n_local': 30,
                            'series': [], 'crossed_usd': [], 'crossed_local': []}}
        page = rv.render(data, backtest, {}, 'de', None, None, STUDY)
        self.assertIn('Globale Marktbreite', page)
        self.assertNotIn('global-breadth', rv.render(dict(data, breadth=None), backtest, {}, 'de'))


if __name__ == '__main__':
    unittest.main()
