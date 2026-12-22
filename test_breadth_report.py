import json
import tempfile
import unittest
from pathlib import Path

import breadth_report as br
from test_breadth_view import STUDY

V1 = {'n': 19, 'judged': {'n': 19, 'horizons': {h: {'mean': 0.05, 'base': 0.02, 'excess': 0.03, 't': 2.93, 'up': 0.79,
                                                     'base_up': 0.70} for h in ('21', '42', '63', '84')}}}
B = {'date': '2026-12-21', 'usd': 0.732, 'local': -0.033, 'n_usd': 41, 'n_local': 30, 'series': [],
     'crossed_usd': [], 'crossed_local': []}


class BreadthReportTest(unittest.TestCase):
    def test_writes_three_languages_once(self):
        with tempfile.TemporaryDirectory() as d:
            paths = br.write(d, B, V1, STUDY)
            self.assertEqual(len(paths), 6)
            self.assertTrue(all(p.stat().st_size > 1000 for p in paths))
            self.assertTrue(paths[1].read_bytes().startswith(b'%PDF'))
            self.assertEqual(br.write(d, B, V1, STUDY), [])
            self.assertEqual(set(br.latest(d)), {'en', 'de', 'es'})
            self.assertEqual(len(br.site_files(d)), 6)
            es = (Path(d) / br.FOLDER / 'global-breadth-2026-12-21-es.html').read_text()
            self.assertIn('+73 %', es)
            self.assertIn('2,93', es)
            self.assertIn('76 puntos', es)
            self.assertIn('sobre todo el dólar', es)

    def test_crossing_and_numbers(self):
        blocks = br.content('de', dict(B, usd=0.9, local=0.85, crossed_usd=['2026-12-20']), V1, STUDY)
        text = json.dumps(blocks, ensure_ascii=False)
        self.assertIn('am 2026-12-20 überschritten (USD)', text)
        self.assertIn('der Dollar erklärt also wenig', text)
        self.assertEqual(br.num(0.0728, 'de'), '+7,3 %')
        self.assertEqual(br.num(None, 'en'), '–')
        self.assertEqual(br.write('.', None, V1, STUDY), [])


if __name__ == '__main__':
    unittest.main()
