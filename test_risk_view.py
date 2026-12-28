import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import risk_view as rv


def weeks(values):
    return pd.Series(values, index=pd.date_range('2023-01-06', periods=len(values), freq='W-FRI'), dtype=float)


GRID = {s: {b: {'obs': 500, 'crash': c} for b, c in (('L', 0.05), ('M', 0.1), ('H', 0.3))}
        for s in ('2e', '2l', '3e', '1e', '4e', '3l', '1l', '4l')}
BACKTEST = {'vol_passes': True, 'rule': {'min_cell': 200}, 'risk': {'grid': GRID}, 'test13': {'subs': {
    '2e': {'crash': 0.097, 'excess': -0.009, 'share': 0.14}, '2l': {'crash': 0.109, 'excess': 0.008, 'share': 0.43},
    '3e': {'crash': 0.138, 'excess': 0.002, 'share': 0.1}, '1e': {'crash': 0.149, 'excess': -0.016, 'share': 0.07},
    '4e': {'crash': 0.16, 'excess': -0.005, 'share': 0.11}, '3l': {'crash': 0.168, 'excess': -0.012, 'share': 0.008},
    '1l': {'crash': 0.188, 'excess': 0.008, 'share': 0.005}, '4l': {'crash': 0.222, 'excess': -0.004, 'share': 0.14}}}}


class CurrentTest(unittest.TestCase):
    def test_too_short(self):
        self.assertIsNone(rv.current(weeks(np.linspace(10, 12, 30))))

    def test_counts_weeks_in_the_stage_across_early_and_late(self):
        now = rv.current(weeks(np.linspace(10, 12, 60)))
        self.assertEqual((now['code'], now['weeks'], now['capped'], now['bounce']), ('2l', 17, True, False))
        self.assertIsNotNone(now['vol'])

    def test_new_stage_needs_two_closes(self):
        c = list(np.linspace(10, 12, 60)) + [8.0]
        self.assertEqual(rv.current(weeks(c))['code'][0], '2')
        now = rv.current(weeks(c + [7.5]))
        self.assertEqual((now['code'], now['weeks'], now['capped']), ('4e', 2, False))


class RenderTest(unittest.TestCase):
    def test_orders_groups_by_crash_rate_and_rows_by_score(self):
        data = {'week': '2026-12-18', 'missing': ['ANT'],
                'rows': {'AAA': {'code': '4l', 'weeks': 20, 'capped': False, 'bounce': True, 'vb': 'H'},
                         'BBB': {'code': '2e', 'weeks': 3, 'capped': False, 'vb': 'L'},
                         'CCC': {'code': '2e', 'weeks': 5, 'capped': False, 'vb': 'L'},
                         'D<D': {'code': '2e', 'weeks': 6, 'capped': True, 'vb': 'H'}}}
        record = {'BBB': {'opportunity': {'label': 'Hold Positive', 'score': 6.1}},
                  'CCC': {'opportunity': {'label': 'Buy', 'score': 7.4}}}
        page = rv.render(data, BACKTEST, record, 'es')
        self.assertLess(page.index('Fase 2 inicial'), page.index('Fase 4 final'))
        self.assertLess(page.index('CCC'), page.index('BBB'))
        self.assertLess(page.index('BBB'), page.index('D&lt;D'))
        self.assertIn('≥6 sem', page)
        self.assertIn('20 sem ↑', page)
        self.assertIn('30 %', page)
        self.assertNotIn('Fase 3 inicial', page)                       # groups without stocks are left out
        self.assertIn('Sin datos suficientes: ANT', page)
        self.assertIn('no por rentabilidad', page)

    def test_english_and_german_editions(self):
        data = {'week': '2026-12-18', 'missing': ['ANT'],
                'rows': {'AAA': {'code': '4l', 'weeks': 20, 'capped': False, 'bounce': True, 'vb': 'H'},
                         'BBB': {'code': '2e', 'weeks': 3, 'capped': False, 'vb': 'L'}}}
        en = rv.render(data, BACKTEST, {})
        self.assertIn('lang="en"', en)
        self.assertLess(en.index('Stage 2 early'), en.index('Stage 4 late'))
        self.assertIn('20 wk ↑', en)
        self.assertIn('Not enough data: ANT', en)
        de = rv.render(data, BACKTEST, {}, 'de')
        self.assertIn('lang="de"', de)
        self.assertLess(de.index('Phase 2 früh'), de.index('Phase 4 spät'))
        self.assertIn('kein Label', de)
        self.assertIn('Zu wenig Daten: ANT', de)
        for page in (en, de):
            self.assertIn('href="crash-risk.es.html"', page)
            self.assertNotIn('Desplomes', page)

    def test_stock_risk_falls_back_to_the_stage_rate(self):
        row = {'code': '2e', 'vb': 'H'}
        self.assertEqual(rv.stock_risk(row, BACKTEST), (0.3, 'cell'))
        self.assertEqual(rv.stock_risk(row, dict(BACKTEST, vol_passes=False)), (0.097, 'stage'))
        thin = dict(BACKTEST, risk={'grid': {'2e': {'H': {'obs': 50, 'crash': 0.3}}}})
        self.assertEqual(rv.stock_risk(row, thin), (0.097, 'stage'))

    def test_notice_without_data(self):
        self.assertIn('Sin datos todavía', rv.render(None, BACKTEST, {}, 'es'))
        self.assertIn('No data yet', rv.render(None, BACKTEST, {}))
        self.assertIn('Noch keine Daten', rv.render(None, BACKTEST, {}, 'de'))

    def test_site_pages_reads_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'risk-view').mkdir()
            (root / 'backtests').mkdir()
            (root / 'risk-view' / 'substages.json').write_text(json.dumps(
                {'week': '2026-12-18', 'rows': {'AAA': {'code': '3e', 'weeks': 2, 'capped': False}}}))
            (root / 'backtests' / 'substage.json').write_text(json.dumps(BACKTEST))
            pages = rv.site_pages(root, {'record': {}})
            self.assertEqual([str(p) for p, _ in pages], ['crash-risk.html', 'crash-risk.de.html', 'crash-risk.es.html'])
            self.assertTrue(all('AAA' in page for _, page in pages))


class MatrixTest(unittest.TestCase):
    def test_ranks_cells_and_marks_thin_ones(self):
        subs = {s: dict(crash=0.1 + i / 100) for i, s in enumerate(rv.NAME)}
        combos = {s + b: dict(obs=500, crash=0.05 if b == 'L' else 0.3) for s in rv.NAME for b in 'LMH'}
        combos['4lH']['obs'] = 50
        page = rv.matrix(lang='es', backtest=dict(test13=dict(subs=subs), combos=combos, rule=dict(min_cell=200),
                                     cutoffs=dict(low_mid=0.3, mid_high=0.5), combo_test=dict(passes=True, rho=0.9)))
        self.assertIn('#1', page)
        self.assertIn('pocos datos (50)', page)
        self.assertIn('baja hasta ~30 %', page)
        self.assertIn('estable', page)

    def test_today_cutoffs(self):
        rows = {'A': dict(vol=0.02, vb='L'), 'B': dict(vol=0.04, vb='M'), 'C': dict(vol=0.09, vb='H'), 'D': {}}
        lo, hi = rv.today_cutoffs(rows)
        self.assertAlmostEqual(lo, 0.02 * 52 ** 0.5)
        self.assertAlmostEqual(hi, 0.04 * 52 ** 0.5)
        self.assertIsNone(rv.today_cutoffs({'A': dict(vol=0.02, vb='L')}))

    def test_sideways_heading_has_no_stage_number(self):
        self.assertEqual(rv.heading('5e'), 'Sideways early')
        self.assertEqual(rv.heading('5l', 'es'), 'Lateral final')
        self.assertEqual(rv.heading('3e', 'de'), 'Phase 3 früh')

    def test_zones_box_lists_bases_and_tops_by_volume(self):
        rows = {'AAA': dict(code='1e', ad='A'), 'BBB': dict(code='3l', ad='D'), 'CCC': dict(code='2e', ad='D'),
                'DDD': dict(code='3e', ad='N')}
        bt = dict(ad=dict(spread=0.031, spread_t=2.4), ad_passes=True)
        box = rv.zones_box(rows, bt, 'es')
        self.assertIn('Base + acumulación</b> (1): AAA', box)
        self.assertIn('Techo + distribución</b> (1): BBB', box)
        self.assertIn('Techo + acumulación</b> (0): ninguna', box)
        self.assertNotIn('CCC', box)
        self.assertIn('+3.1 puntos, t 2.4', box)
        self.assertEqual(rv.zones_box({'AAA': dict(code='1e')}, bt), '')

    def test_stock_risk_adds_the_ad_difference_only_when_it_passed(self):
        row = {'code': '2e', 'vb': 'H', 'ad': 'D'}
        bt = dict(BACKTEST, ad=dict(lift={'D': 0.05, 'A': -0.04}), ad_passes=True)
        rate, source = rv.stock_risk(row, bt)
        self.assertAlmostEqual(rate, 0.35)
        self.assertEqual(source, 'cell+ad')
        self.assertEqual(rv.stock_risk(row, dict(bt, ad_passes=False)), (0.3, 'cell'))

    def test_empty_without_combos(self):
        self.assertEqual(rv.matrix({}), '')


ALARM = {'alarm13': {'mean': 0.0671, 't': 1.989, 'halves': [0.079, 0.051],
                     'terciles': {'L': {'sig': 0.06, 'rest': 0.067}, 'M': {'sig': 0.158, 'rest': 0.148},
                                  'H': {'sig': 0.35, 'rest': 0.296}}},
         'alarm26': {'mean': 0.062, 't': 1.4}}


def ohlcv(close):
    close = np.asarray(close, float)
    idx = pd.date_range('2024-01-05', periods=len(close), freq='W-FRI')
    return pd.DataFrame({'Open': close, 'High': close * 1.02, 'Low': close * 0.98, 'Close': close,
                         'Volume': np.full(len(close), 1e6)}, index=idx)


class TopAlarmTest(unittest.TestCase):
    def test_top_alarm_scores_a_stalled_parabolic_run(self):
        top, hits = rv.top_alarm(ohlcv(list(np.full(60, 50.0)) + list(np.linspace(50, 160, 25))
                                       + list(np.linspace(158, 135, 8))))
        self.assertGreaterEqual(top, 4)
        self.assertIn('T1', hits)
        self.assertEqual(rv.top_alarm(ohlcv(np.full(30, 10.0))), (None, []))

    def test_alarm_box_lists_alarms_with_the_owner_note(self):
        rows = {'HOT': {'code': '3e', 'top': 6, 'top_hits': ['T1', 'T2'], 'vb': 'H', 'vol': 0.08},
                'CALM': {'code': '2l', 'top': 2, 'vb': 'L', 'vol': 0.03}}
        box = rv.alarm_box(rows, ALARM, 'es')
        self.assertIn('HOT', box)
        self.assertNotIn('CALM', box)
        self.assertIn('35 %', box)
        self.assertIn('manuelle Entscheidung', box)
        self.assertIn('1.99', box)
        self.assertIn('estudio prospectivo', box)
        self.assertEqual(rv.alarm_box(rows, None), '')
        self.assertIn('No stock has the alarm', rv.alarm_box({'X': {'top': 1}}, ALARM))
        page = rv.render({'week': '2026-12-18', 'rows': rows}, BACKTEST, {}, 'de', ALARM)
        self.assertIn('Top-Alarm', page)

    def test_log_is_prospective_and_written_once_per_week(self):
        out = {'week': '2026-12-25', 'rows': {'HOT': {'top': 5, 'top_hits': ['T1'], 'vb': 'H'},
                                              'CALM': {'top': 1, 'vb': 'L'}}}
        closes = {'HOT': weeks([10, 11, 12.5]), 'CALM': weeks([5, 5, 5])}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'risk-view' / 'log.jsonl'
            self.assertEqual(rv.log_alarms(path, out, closes), 1)
            self.assertEqual(rv.log_alarms(path, out, closes), 0)           # same week: not twice
            line = json.loads(path.read_text().splitlines()[0])
            self.assertEqual((line['ticker'], line['close'], line['top']), ('HOT', 12.5, 5))
            self.assertEqual(rv.log_alarms(path, dict(out, week='2027-01-01'), closes), 1)
            self.assertEqual(len(path.read_text().splitlines()), 2)

    def test_snapshot_keeps_top_scores(self):
        closes = weeks(list(np.linspace(10, 20, 60)))
        out = rv.snapshot({'A': closes, 'B': closes * 2, 'C': closes * 3}, tops={'A': (5, ['T1']), 'B': (None, [])})
        self.assertEqual(out['rows']['A']['top'], 5)
        self.assertNotIn('top', out['rows']['B'])


PULLBACK = {'base': {'up': {'hit': 0.595, 'crash': 0.136}, 'all': {'hit': 0.559, 'crash': 0.206}},
            'variants': {'TB': {'n': 112481, 'ctl26': -0.0072, 't26': -4.1, 'hit': 0.608, 'crash': 0.112}}}


class TrendBaseTest(unittest.TestCase):
    def test_monthly_trend_uses_completed_months(self):
        up, d = rv.monthly_trend(weeks(list(np.linspace(10, 30, 100))))
        self.assertTrue(up)
        self.assertGreater(d, 0)
        down, _ = rv.monthly_trend(weeks(list(np.linspace(30, 10, 100))))
        self.assertFalse(down)
        self.assertEqual(rv.monthly_trend(weeks([10.0] * 20)), (None, None))

    def test_at_trend_base_needs_trend_band_and_buy_label(self):
        rec = {'A': {'opportunity': {'label': 'Buy', 'score': 7.1}}, 'H': {'opportunity': {'label': 'Hold Positive'}},
               'S': {'opportunity': 'withdrawn'}}
        self.assertTrue(rv.at_trend_base({'t': 'A', 'mup': True, 'm10': 0.05}, rec))
        self.assertFalse(rv.at_trend_base({'t': 'A', 'mup': True, 'm10': 0.15}, rec))      # too far above
        self.assertFalse(rv.at_trend_base({'t': 'A', 'mup': True, 'm10': -0.01}, rec))     # below the average
        self.assertFalse(rv.at_trend_base({'t': 'A', 'mup': False, 'm10': 0.05}, rec))
        self.assertFalse(rv.at_trend_base({'t': 'H', 'mup': True, 'm10': 0.05}, rec))      # no Buy forecast
        self.assertFalse(rv.at_trend_base({'t': 'S', 'mup': True, 'm10': 0.05}, rec))

    def test_base_box_and_log(self):
        rows = {'A': {'code': '2l', 'mup': True, 'm10': 0.04}, 'B': {'code': '2e', 'mup': True, 'm10': 0.3}}
        rec = {'A': {'opportunity': {'label': 'Buy', 'score': 7.1}}, 'B': {'opportunity': {'label': 'Buy'}}}
        box = rv.base_box(rows, rec, PULLBACK, 'es')
        self.assertIn('A</td>', box)
        self.assertNotIn('B</td>', box)
        self.assertIn('+4.0 %', box)
        self.assertIn('manuelle Entscheidung', box)
        self.assertIn('60.8 %', box)
        self.assertIn('11.2 %', box)
        self.assertIn('112481', box)
        self.assertIn('t -4.1', box)
        self.assertEqual(rv.base_box({'X': {'code': '2l'}}, rec, PULLBACK), '')
        self.assertIn('No Buy-rated stock', rv.base_box({'X': {'mup': False, 'm10': 0.0}}, rec, PULLBACK))
        out = {'week': '2026-12-25', 'rows': rows}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'base.jsonl'
            self.assertEqual(rv.log_bases(path, out, {'A': weeks([9, 10]), 'B': weeks([5, 6])}, rec), 1)
            self.assertEqual(rv.log_bases(path, out, {'A': weeks([9, 10])}, rec), 0)
            line = json.loads(path.read_text().splitlines()[0])
            self.assertEqual((line['ticker'], line['label'], line['close']), ('A', 'Buy', 10.0))
        page = rv.render({'week': '2026-12-18', 'rows': rows}, BACKTEST, rec, 'de', ALARM, PULLBACK)
        self.assertIn('Basis des Monats-Aufwärtstrends', page)


if __name__ == '__main__':
    unittest.main()


class FarHighTest(unittest.TestCase):
    def test_nearness_uses_highs_and_needs_a_year(self):
        c = weeks(list(np.linspace(10, 20, 60)) + [15.0])
        self.assertAlmostEqual(rv.nearness(c, c * 1.0), round(15 / 20, 4))
        self.assertIsNone(rv.nearness(weeks([10.0] * 20)))

    def test_mark_far_flags_the_lowest_tenth(self):
        rows = {f'S{i}': {'near': 0.5 + i / 40} for i in range(20)}
        rv.mark_far(rows)
        self.assertEqual(sorted(k for k, r in rows.items() if r['far']), ['S0', 'S1'])

    def test_far_adds_the_measured_lift_only_when_the_test_passed(self):
        far = {'passes': True, 'test': {'classes': {'F': {'lift': 0.054}}}}
        row = {'code': '2e', 'vb': 'H', 'far': True}
        rate, source = rv.stock_risk(row, dict(BACKTEST, far_high=far))
        self.assertAlmostEqual(rate, 0.354)
        self.assertEqual(source, 'cell+far')
        self.assertEqual(rv.stock_risk(row, dict(BACKTEST, far_high=dict(far, passes=False))), (0.3, 'cell'))
        self.assertEqual(rv.stock_risk(dict(row, far=False), dict(BACKTEST, far_high=far)), (0.3, 'cell'))
