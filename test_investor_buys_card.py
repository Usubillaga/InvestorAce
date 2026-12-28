import json
import unittest
from pathlib import Path

import investor_buys_card as c

DATA = Path(__file__).resolve().parent / 'earnings' / 'investor-buys-2026-12-28.json'


class CardTest(unittest.TestCase):
    def test_spanish_numbers(self):
        self.assertEqual(c.es(1746.4), '1.746,40')
        self.assertEqual(c.pct(-0.224), '−22,4%')
        self.assertEqual(c.pct(0.33, 0), '+33%')

    def test_own_company_is_not_judged(self):
        rows = [{'ticker': 'A'}, {'ticker': 'B', 'own': True}]
        self.assertEqual([r['ticker'] for r in c.judged(rows)], ['A'])

    def test_build(self):
        for path in (DATA, DATA.with_name('followed-buys-2026-12-28.json')):
            with self.subTest(path.name):
                self.check(json.loads(path.read_text()))

    def check(self, d):
        page = c.build(d)
        n = sum(len(c.judged(i['buys'])) for i in d['investors'])
        down = sum(c.change(r) <= 0 for i in d['investors'] for r in c.judged(i['buys']))
        self.assertIn(f'{down} de las {n} compras', page)
        self.assertIn('no determinada', page)  # a stock without 44 weeks of history gets no stage


if __name__ == '__main__':
    unittest.main()
