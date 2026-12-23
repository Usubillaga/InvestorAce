import json
import unittest
from datetime import datetime, timezone
from unittest import mock

import macro_lights as ml
import macro_lights_view as view

H15 = '\n'.join([
    '"Series Description","1-month","5-year"',
    '"Unique Identifier: ","H15/H15/RIFLGFCY01_N.B","H15/H15/RIFLGFCY05_N.B"',
    '"Time Period","RIFLGFCY01_N.B","RIFLGFCY05_N.B"',
    '2026-06-01,4.1,4.00', '2026-08-31,4.1,4.10', '2026-09-01,4.1,ND', '2026-12-01,4.0,4.80'])
OECD = '\n'.join(['REF_AREA,Reference area,TIME_PERIOD,OBS_VALUE'] + [
    f'{a},x,2026-0{m},{v}' for a, vals in
    (('USA', (100, 100.1, 100.2, 100.3)), ('CHN', (99, 98.9, 98.8, 98.7)), ('DEU', (100, 100, 100, 100.1)),
     ('JPN', (100, 100.1, 100.1, 100.2)), ('GBR', (101, 100.9, 100.8, 100.7)), ('FRA', (1, 2, 3, 4)))
    for m, v in zip((6, 7, 8, 9), vals)])


class Parsers(unittest.TestCase):
    def test_h15_skips_no_data_days_and_reads_the_5y_column(self):
        s = ml.parse_h15(H15)
        self.assertEqual(s, [('2026-06-01', 4.0), ('2026-08-31', 4.1), ('2026-12-01', 4.8)])

    def test_five_year_compares_with_the_last_day_at_least_91_days_earlier(self):
        r = ml.five_year(ml.parse_h15(H15))
        self.assertEqual(r['compared_with'], '2026-08-31')   # 2026-12-01 minus 91 days = 2026-09-01 (ND)
        self.assertEqual(r['change_3m'], 0.7)
        self.assertEqual(r['state'], 'green')                # 0.70 < 0.75
        r = ml.five_year([('2026-06-01', 4.0), ('2026-09-01', 4.76)])
        self.assertEqual(r['state'], 'red')

    def test_inflation_yoy_and_threshold(self):
        cpi = [(f'2025-{m:02d}', 100.0) for m in range(1, 13)] + [(f'2026-{m:02d}', 102.0 + m * 0.1) for m in range(1, 12)]
        r = ml.inflation(cpi)
        self.assertEqual((r['as_of'], r['value'], r['state']), ('2026-11', 3.1, 'red'))
        self.assertEqual(r['change_6m'], 0.6)                # 3.1% now vs 2.5% in 2026-05
        self.assertIsNone(ml.inflation([('2026-11', 1.0)]))  # no year-earlier month
        gap = [m for m in cpi if m[0] != '2026-10']             # FRED skipped a month: still 2026-05, not 2026-04
        self.assertEqual(ml.inflation(gap)['change_6m'], 0.6)

    def test_oecd_breadth_ignores_other_areas_and_needs_four(self):
        clis = ml.parse_oecd(OECD)
        self.assertEqual(sorted(clis), ['cn', 'de', 'gb', 'jp', 'us'])
        r = ml.breadth(clis)
        self.assertEqual((r['value'], r['state']), (0.6, 'green'))   # us, de, jp up; cn, gb down
        self.assertIsNone(ml.breadth({k: clis[k] for k in ('us', 'cn', 'de')}))
        self.assertEqual(ml.breadth({k: clis[k] for k in ('us', 'cn', 'de', 'gb')})['state'], 'amber')


class Sources(unittest.TestCase):
    def test_failed_sources_fall_back_to_dated_snapshots(self):
        with mock.patch.object(ml, 'download', side_effect=OSError('blocked')):
            lights, errors = ml.gather()
        self.assertEqual(lights['five_year']['state'], 'unknown')
        self.assertTrue(lights['inflation']['fallback'])
        self.assertTrue(lights['breadth']['fallback'])
        self.assertTrue(lights['curve']['fallback'])
        self.assertEqual(lights['business']['state'], 'unknown')
        self.assertEqual(len(errors), 5)

    def test_overall(self):
        self.assertEqual(ml.summary({'inflation': {'state': 'red'}, 'breadth': {'state': 'red'}}), 'risk')
        self.assertEqual(ml.summary({'inflation': {'state': 'red'}, 'breadth': {'state': 'amber'}}), 'mixed')
        self.assertEqual(ml.summary({'inflation': {'state': 'green'}}), 'calm')
        # the untested lights never count towards the overall reading
        self.assertEqual(ml.summary({'business': {'state': 'red'}, 'curve': {'state': 'red'}}), 'calm')

    def test_curve_and_business(self):
        body = '\n'.join(['"Time Period","RIFLGFCM03_N.B","RIFLGFCY05_N.B","RIFLGFCY10_N.B"',
                          '2026-12-18,4.40,4.80,4.90', '2026-12-21,4.45,ND,4.40', '2026-12-22,ND,4.8,4.9'])
        r = ml.curve(ml.parse_h15_curve(body))
        self.assertEqual((r['as_of'], r['value'], r['state']), ('2026-12-21', -0.05, 'red'))
        bci = 'REF_AREA,MEASURE,TIME_PERIOD,OBS_VALUE\n' + '\n'.join(
            f'USA,BCICP,2026-0{m},{v}' for m, v in ((6, 99.8), (7, 99.6), (8, 99.4), (9, 99.2))) + '\nDEU,BCICP,2026-09,90'
        r = ml.business(ml.parse_bci(bci))
        self.assertEqual((r['as_of'], r['value'], r['change_3m'], r['state']), ('2026-09', 99.2, -0.6, 'red'))
        self.assertIsNone(ml.business([('2026-09', 100.0)]))


DATA = {'schema': 'macro-lights-v1', 'run': '2026-12-23T14:04Z', 'overall': 'mixed', 'lights': {
    'inflation': {'state': 'red', 'value': 3.7, 'change_6m': -0.5, 'as_of': '2026-11', 'fallback': True},
    'five_year': {'state': 'green', 'value': 4.86, 'change_3m': 0.03, 'as_of': '2026-12-21'},
    'breadth': {'state': 'green', 'value': 0.8, 'as_of': '2026-09',
                'countries': {'cn': {'change_3m': -1.2}, 'us': {'change_3m': 0.2}, 'de': {'change_3m': 0.3},
                              'jp': {'change_3m': 0.1}, 'gb': {'change_3m': 1.1}}}}}
NOW = datetime(2026, 12, 24, tzinfo=timezone.utc)
NAV = '<main><nav id="investorace-research-nav"><a>x</a></nav><p>rest</p></main>'


class View(unittest.TestCase):
    def test_spanish_card(self):
        html = view.panel('es', DATA, NOW)
        for text in ('Semáforos macro', 'ROJO', '3,7 %', '4,86 %', '4/5 al alza', 'copia guardada', 'Una alarma'):
            self.assertIn(text, html)
        self.assertNotIn('Lectura de hace más', html)

    def test_untested_row_only_when_present(self):
        data = json.loads(json.dumps(DATA))
        self.assertNotIn('nicht getestet', view.panel('de', data, NOW))
        data['lights']['curve'] = {'state': 'green', 'value': 0.57, 'y3m': 4.45, 'y10': 5.02, 'as_of': '2026-12-21'}
        data['lights']['business'] = {'state': 'red', 'value': 99.2, 'change_3m': -0.6, 'as_of': '2026-11'}
        html = view.panel('de', data, NOW)
        self.assertIn('nicht getestet / manuelle Entscheidung', html)
        self.assertIn('+0,57 pt (5,02 % − 4,45 %)', html)
        self.assertIn('99,20 (-0,60 / 3m)', html)
        self.assertIn('Ein Alarm', html)       # the red business light does not change the overall reading

    def test_stale_missing_and_languages(self):
        late = datetime(2027, 1, 10, tzinfo=timezone.utc)
        self.assertIn('older than 10 days', view.panel('en', DATA, late))
        self.assertIn('Noch keine Messung', view.panel('de', {'schema': 'other'}, NOW))
        self.assertIn('GRÜN', view.panel('de', DATA, NOW))
        self.assertIn('Macro lights', view.panel('xx', DATA, NOW))

    def test_embed_after_nav_once(self):
        once = view.embed(NAV, 'en', DATA, NOW)
        self.assertLess(once.index('</nav>'), once.index('id="macro-lights"'))
        self.assertLess(once.index('id="macro-lights"'), once.index('<p>rest'))
        self.assertEqual(view.embed(once, 'en', DATA, NOW), once)
        self.assertEqual(view.embed('<p>no nav</p>', 'en', DATA, NOW), '<p>no nav</p>')


if __name__ == '__main__':
    unittest.main()
