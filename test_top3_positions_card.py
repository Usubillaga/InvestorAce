import json
import unittest
from pathlib import Path

import top3_positions_card as t

DATA = json.loads((Path(__file__).resolve().parent / 'earnings' / 'top3-positions-2026-12-28.json').read_text(encoding='utf-8'))


class CardTest(unittest.TestCase):
    def test_reading(self):
        self.assertEqual(t.reading({'stage': 2, 'fy': 5}), 'Estudiar')
        self.assertEqual(t.reading({'stage': 2, 'fy': 5, 'commodity': True}), 'Vigilar')
        self.assertEqual(t.reading({'stage': 4, 'fy': 5}), 'Esperar')

    def test_every_stock_once_and_three_per_investor(self):
        page = t.build(DATA)
        for r in DATA['rows']:
            self.assertEqual(page.count(f'<span class="tk">{r["ticker"]}</span>'), 1, r['ticker'])
            self.assertNotEqual(r['text'], 'FALTA')
        n = {}
        for r in DATA['rows']:
            for w in r['who']:
                n[w['who']] = n.get(w['who'], 0) + 1
        self.assertEqual(set(n.values()), {3})
        self.assertEqual(len(n), DATA['investors'])

    def test_press_positions_carry_no_weight(self):
        self.assertIn('(prensa, nov.)', t.holder({'who': 'Burry', 'weight': None, 'press': True}))
        self.assertIn('×28', t.holder({'who': 'Soros', 'weight': 0.064, 'change': 27.3}))


if __name__ == '__main__':
    unittest.main()
