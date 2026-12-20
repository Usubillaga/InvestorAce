import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import risk_view as rv


def weeks(values):
    return pd.Series(values, index=pd.date_range('2023-01-06', periods=len(values), freq='W-FRI'), dtype=float)


BACKTEST = {'test13': {'subs': {
    '2e': {'crash': 0.097, 'excess': -0.009, 'share': 0.14}, '2l': {'crash': 0.109, 'excess': 0.008, 'share': 0.43},
    '3e': {'crash': 0.138, 'excess': 0.002, 'share': 0.1}, '1e': {'crash': 0.149, 'excess': -0.016, 'share': 0.07},
    '4e': {'crash': 0.16, 'excess': -0.005, 'share': 0.11}, '3l': {'crash': 0.168, 'excess': -0.012, 'share': 0.008},
    '1l': {'crash': 0.188, 'excess': 0.008, 'share': 0.005}, '4l': {'crash': 0.222, 'excess': -0.004, 'share': 0.14}}}}


class CurrentTest(unittest.TestCase):
    def test_too_short(self):
        self.assertIsNone(rv.current(weeks(np.linspace(10, 12, 30))))

    def test_counts_weeks_in_the_stage_across_early_and_late(self):
        code, n, capped = rv.current(weeks(np.linspace(10, 12, 60)))
        self.assertEqual((code, n, capped), ('2l', 17, True))

    def test_new_stage_after_a_drop(self):
        c = list(np.linspace(10, 12, 60)) + [8.0, 7.5, 7.0]
        code, n, capped = rv.current(weeks(c))
        self.assertEqual(code[0], '4')
        self.assertFalse(capped)
        self.assertLessEqual(n, 3)


class RenderTest(unittest.TestCase):
    def test_orders_groups_by_crash_rate_and_rows_by_score(self):
        data = {'week': '2026-12-18', 'missing': ['ANT'],
                'rows': {'AAA': {'code': '4l', 'weeks': 20, 'capped': False},
                         'BBB': {'code': '2e', 'weeks': 3, 'capped': False},
                         'CCC': {'code': '2e', 'weeks': 5, 'capped': False},
                         'D<D': {'code': '2e', 'weeks': 6, 'capped': True}}}
        record = {'BBB': {'opportunity': {'label': 'Hold Positive', 'score': 6.1}},
                  'CCC': {'opportunity': {'label': 'Buy', 'score': 7.4}}}
        page = rv.render(data, BACKTEST, record)
        self.assertLess(page.index('Fase 2 inicial'), page.index('Fase 4 final'))
        self.assertLess(page.index('CCC'), page.index('BBB'))
        self.assertLess(page.index('BBB'), page.index('D&lt;D'))
        self.assertIn('≥6 sem', page)
        self.assertIn('pocos datos', page)
        self.assertIn('Sin datos suficientes: ANT', page)
        self.assertIn('no por rentabilidad', page)

    def test_notice_without_data(self):
        self.assertIn('Sin datos todavía', rv.render(None, BACKTEST, {}))

    def test_site_pages_reads_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'risk-view').mkdir()
            (root / 'backtests').mkdir()
            (root / 'risk-view' / 'substages.json').write_text(json.dumps(
                {'week': '2026-12-18', 'rows': {'AAA': {'code': '3e', 'weeks': 2, 'capped': False}}}))
            (root / 'backtests' / 'substage.json').write_text(json.dumps(BACKTEST))
            [(path, page)] = rv.site_pages(root, {'record': {}})
            self.assertEqual(str(path), 'riesgo-desplome.html')
            self.assertIn('AAA', page)


if __name__ == '__main__':
    unittest.main()
