import json
import unittest
from pathlib import Path

import followed_analysis_card as f

DATA = json.loads((Path(__file__).resolve().parent / 'earnings' / 'followed-analysis-2026-12-28.json').read_text(encoding='utf-8'))


class CardTest(unittest.TestCase):
    def test_reading(self):
        self.assertEqual(f.reading({'stage': 2, 'fy': 4.1}), 'Estudiar')
        self.assertEqual(f.reading({'stage': 2, 'fy': 4.1, 'offer': 10}), 'Vigilar')
        self.assertEqual(f.reading({'stage': 1, 'fy': None}), 'Vigilar')
        self.assertEqual(f.reading({'stage': 4, 'fy': 12}), 'Esperar')
        self.assertEqual(f.reading({'stage': None, 'fy': 12}), 'Esperar')

    def test_all_stocks_by_weight(self):
        page = f.everything(DATA)
        rows = sorted(DATA['rows'], key=lambda r: -f.top(r))
        at = [page.index(f'>{r["ticker"]}</span>') for r in rows]
        self.assertEqual(at, sorted(at))
        self.assertEqual(len(rows), 28)

    def test_stage_2_card_has_only_stage_2(self):
        page = f.stage2(DATA)
        self.assertEqual(page.count('class="box"'), 9)
        self.assertNotIn('<b>MU</b>', page)


if __name__ == '__main__':
    unittest.main()
