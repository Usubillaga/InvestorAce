"""The live regime combines market impulses with dated official data; all five regimes are reachable."""
import html
import unittest
from unittest.mock import patch

import i18n
import macro
from engine import economic_line


def series(values, start_year=2023):
    out = []
    for n, v in enumerate(values):
        y, m = divmod(n, 12)
        out.append({'date': f'{start_year + y}-{m + 1:02d}-01', 'value': v})
    return out


def cpi_path(yoy_now, yoy_3m_ago, months=20):
    """Index whose year-on-year rate moves linearly from yoy_3m_ago to yoy_now."""
    base = [100.0 * (1.0025 ** k) for k in range(12)]
    vals = list(base)
    for k in range(12, months):
        step = min(1.0, max(0.0, (k - (months - 4)) / 3))
        yoy = yoy_3m_ago + (yoy_now - yoy_3m_ago) * step if k >= months - 4 else yoy_3m_ago
        vals.append(vals[k - 12] * (1 + yoy / 100))
    return vals


def economy(cpi_now=2.5, cpi_before=2.5, unemployment=None, payroll_step=150):
    unemployment = unemployment or [4.0] * 20
    return {'cpi': series(cpi_path(cpi_now, cpi_before)),
            'unemployment': series(unemployment),
            'payrolls': series([150000 + payroll_step * k for k in range(20)])}


class SignalTests(unittest.TestCase):
    def test_signals_read_dated_levels_trends_and_labour_gap(self):
        u = [4.0] * 16 + [4.2, 4.4, 4.6, 4.8]
        s = macro.economic_signals(economy(3.7, 3.2, unemployment=u, payroll_step=30))
        self.assertAlmostEqual(s['cpi_yoy'], 3.7, places=1)
        self.assertAlmostEqual(s['cpi_yoy_3m_change'], 0.5, places=1)
        self.assertGreater(s['unemployment_gap'], 0.5)
        self.assertEqual(s['payrolls_3m_avg_thousands'], 30.0)
        self.assertTrue(s['cpi_date'].startswith('2024-'))

    def test_short_or_missing_series_are_omitted_not_invented(self):
        self.assertEqual(macro.economic_signals({}), {})
        self.assertEqual(macro.economic_signals({'cpi': series([100, 101])}), {})

    def test_fred_csv_parser_skips_missing_values(self):
        csv_text = 'observation_date,UNRATE\n2026-08-01,4.3\n2026-09-01,.\n2026-10-01,4.2\n'

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self):
                return csv_text.encode()
        with patch('urllib.request.urlopen', return_value=Response()):
            self.assertEqual(macro._fred('UNRATE'), [('2026-08-01', 4.3), ('2026-10-01', 4.2)])

    def test_failed_series_is_absent(self):
        def fetch(series_id):
            if series_id == 'PAYEMS':
                raise OSError('blocked')
            return [('2026-01-01', 1.0)]
        self.assertEqual(sorted(macro.economic_data(fetch, fallback=None, log=lambda *a: None)),
                         ['cpi', 'unemployment'])

    def test_bls_fills_a_series_fred_refuses_and_the_reason_is_logged(self):
        def fred(series_id):
            raise OSError('HTTP Error 403: Forbidden')
        def bls(series_id):
            return [('2026-08-01', 4.3), ('2026-09-01', 4.4)]
        lines = []
        data = macro.economic_data(fred, fallback=bls, log=lines.append)
        self.assertEqual(sorted(data), ['cpi', 'payrolls', 'unemployment'])
        self.assertIn('FRED failed (OSError: HTTP Error 403: Forbidden)', lines[0])
        self.assertIn('unemployment: BLS ok, 2 rows, last 2026-09-01', lines[0])

    def test_bls_json_parser_orders_months_and_skips_annual_rows(self):
        payload = {'status': 'REQUEST_SUCCEEDED', 'Results': {'series': [{'data': [
            {'year': '2026', 'period': 'M09', 'value': '4.4'},
            {'year': '2026', 'period': 'M13', 'value': '4.3'},
            {'year': '2026', 'period': 'M08', 'value': '4.3'}]}]}}

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self):
                import json
                return json.dumps(payload).encode()
        with patch('urllib.request.urlopen', return_value=Response()):
            self.assertEqual(macro._bls('LNS14000000'), [('2026-08-01', 4.3), ('2026-09-01', 4.4)])


class ClassifyTests(unittest.TestCase):
    def reading(self, g, i, **kw):
        return macro.classify(g, i, macro.economic_signals(economy(**kw)))

    def test_all_five_regimes_are_reachable(self):
        weak = [4.0] * 16 + [4.3, 4.6, 4.9, 5.2]
        cases = {
            'GOLDILOCKS': self.reading(8, -10, cpi_now=2.0, cpi_before=2.4),
            'REFLATION': self.reading(8, 5, cpi_now=2.8, cpi_before=2.7),
            'INFLATION': self.reading(8, 15, cpi_now=4.0, cpi_before=3.4),
            'STAGFLATION': self.reading(-4, 15, cpi_now=3.8, cpi_before=3.3, unemployment=weak, payroll_step=10),
            'RECESSION': self.reading(-10, -10, cpi_now=2.0, cpi_before=2.6, unemployment=weak, payroll_step=-50),
        }
        for expected, got in cases.items():
            with self.subTest(expected):
                self.assertEqual(got['regime'], expected)
                self.assertEqual(got['basis'], macro.REGIME_BASIS)

    def test_rising_stocks_do_not_hide_a_weak_labour_market(self):
        weak = [4.0] * 16 + [4.3, 4.6, 4.9, 5.2]
        got = self.reading(3, 10, cpi_now=3.8, cpi_before=3.3, unemployment=weak, payroll_step=0)
        self.assertEqual(macro.quadrant_of(3, 10), 'REFLATION')
        self.assertEqual(got['regime'], 'STAGFLATION')

    def test_without_economic_data_the_market_quadrant_is_kept(self):
        got = macro.classify(3, 10, {})
        self.assertEqual((got['regime'], got['basis']), ('REFLATION', 'MARKET_ONLY'))


class DisplayTests(unittest.TestCase):
    def test_economic_line_is_dated_and_fully_translated(self):
        signals = macro.economic_signals(economy(3.7, 3.2, payroll_step=30))
        r = macro.classify(5, 10, signals)
        M = dict(regime=r['regime'], regime_basis=r['basis'], growth_score=r['growth_score'],
                 inflation_score=r['inflation_score'], economic=signals, market_regime='REFLATION')
        for line in (economic_line(M), economic_line({'regime_basis': 'MARKET_ONLY'}),
                     'Read off market and official economic data, not opinion.'):
            with self.subTest(line=line[:30]):
                for language in ('de', 'es'):
                    _, missing = i18n._translate(html.unescape(line), language)
                    self.assertEqual(missing, '', (language, line))
        self.assertIn(signals['cpi_date'], economic_line(M))



class UnpublishedCpiMonth(unittest.TestCase):
    def test_october_2025_gap_no_longer_drops_cpi(self):
        """30 Nov 2026: October 2026 CPI needs October 2025, which BLS never published; the CPI input vanished."""
        import macro
        rows = [dict(date=f'{y}-{m:02d}-01', value=300 * 1.003 ** (12 * (y - 2024) + m))
                for y in (2024, 2025, 2026) for m in range(1, 13)
                if (y, m) != (2025, 10) and (y, m) <= (2026, 10)]
        sig = macro.economic_signals(dict(cpi=rows))
        self.assertAlmostEqual(sig['cpi_yoy'], 100 * (1.003 ** 12 - 1), places=1)
        self.assertEqual(sig['cpi_bridged_months'], ['2025-10'])
        self.assertEqual(sig['cpi_date'], '2026-10-01')
        gap = [r for r in rows if r['date'] not in ('2025-09-01',)]          # two missing months are not bridged
        self.assertNotIn('cpi_yoy', macro.economic_signals(dict(cpi=gap)))


class CarryForward(unittest.TestCase):
    def test_missing_input_comes_from_the_newest_stored_reading_within_120_days(self):
        import json, tempfile
        from datetime import date
        from pathlib import Path
        import macro
        with tempfile.TemporaryDirectory() as tmp:
            def write(day, economic):
                Path(tmp, f'{day}.json').write_text(json.dumps({'_evidence': {'macro': {'economic': economic}}}))
            write('2026-07-01', {'cpi_yoy': 9.9, 'cpi_yoy_3m_change': 0.0, 'cpi_date': '2026-05-01'})
            write('2026-11-04', {'cpi_yoy': 3.72, 'cpi_yoy_3m_change': 0.25, 'cpi_date': '2026-09-01'})
            write('2026-11-30', {'payrolls_3m_avg_thousands': 137.0, 'payrolls_date': '2026-10-01'})
            today = {'unemployment': 4.1, 'unemployment_gap': 0.0, 'unemployment_date': '2026-10-01'}
            out = macro.carry_forward(today, tmp, date(2026, 12, 1))
            self.assertEqual(out['cpi_yoy'], 3.72)                              # newest, not the July one
            self.assertEqual(out['payrolls_3m_avg_thousands'], 137.0)
            self.assertEqual(out['unemployment'], 4.1)                          # today's value is kept
            self.assertEqual(out['carried'], {'cpi': '2026-09-01', 'payrolls': '2026-10-01'})
            stale = macro.carry_forward({}, tmp, date(2027, 6, 1))
            self.assertNotIn('cpi_yoy', stale)                                   # older than 120 days: not used
            self.assertNotIn('carried', macro.carry_forward(dict(cpi_yoy=3., unemployment=4., payrolls_3m_avg_thousands=1.), tmp))


class SeriesRetry(unittest.TestCase):
    """29 Dec 2026: Yahoo returned nothing once, and all 279 companies were published without a label."""

    def read(self, failures):
        import pandas as pd
        asked = []

        class Ticker:
            def __init__(self, symbol):
                self.symbol = symbol

            def history(self, **_):
                asked.append(self.symbol)
                if asked.count(self.symbol) <= failures.get(self.symbol, 0):
                    raise OSError('blocked')
                return pd.DataFrame({'Close': [1.0, 2.0]})

        with (patch.object(macro, 'yf') as yf, patch.object(macro.time, 'sleep') as sleep, patch('builtins.print')):
            yf.Ticker = Ticker
            return macro._closes(), asked, [c.args[0] for c in sleep.call_args_list]

    def test_only_missing_series_are_asked_again(self):
        closes, asked, pauses = self.read({'SPY': 1, '^TNX': 2})
        self.assertEqual(set(closes), set(macro.SERIES))
        self.assertEqual((asked.count('SPY'), asked.count('^TNX'), asked.count('CL=F')), (2, 3, 1))
        self.assertEqual(pauses, [15, 60])

    def test_complete_answer_needs_no_pause_and_a_dead_source_ends(self):
        self.assertEqual(self.read({})[2], [])
        self.assertEqual(self.read(dict.fromkeys(macro.SERIES, 9))[0], {})


class CarriedSeries(unittest.TestCase):
    """29 Dec 2026: Yahoo refused every retry twice; the regime then comes from the stored closes, dated."""

    def carry(self, builds, closes, today):
        import json, tempfile
        from datetime import date
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp, patch('builtins.print'):
            Path(tmp, 'runs').mkdir()
            for stamp, block in builds.items():
                Path(tmp, 'runs', f'{stamp}T000000-x.json').write_text(json.dumps({'_evidence': {'macro': block}}))
            return macro.carry_series(closes, tmp, date(*today))

    @staticmethod
    def build(last, close, symbols=('SPY', '^VIX')):
        return {'ok': True, 'input_series': {s: [{'date': f'{last}T00:00:00-05:00', 'close': close}] for s in symbols}}

    def test_newest_good_build_fills_only_what_is_missing(self):
        builds = {'20261226': self.build('2026-12-24', 1., ('SPY', 'HG=F')),
                  '20261228': self.build('2026-12-28', 2.), '20261229': {'ok': False, 'note': 'no market data'}}
        out, carried = self.carry(builds, {'HG=F': 'live'}, (2026, 12, 29))
        self.assertEqual(carried, {'SPY': '2026-12-28'})
        self.assertEqual((out['SPY'].iloc[-1], out['HG=F']), (2., 'live'))
        self.assertEqual(out['SPY'].index[-1].date().isoformat(), '2026-12-28')
        self.assertNotIn('^VIX', out)                       # a reading of the moment is never carried

    def test_series_downloaded_at_the_start_of_the_build_are_not_asked_for_again(self):
        early = dict.fromkeys(macro.SERIES[1:], 'early')
        with patch.object(macro, '_closes', return_value={}) as again, \
                patch.object(macro, 'carry_series', return_value=({}, {})) as carry:
            macro.read_macro(early)
            again.assert_called_once_with(['SPY'])
            carry.assert_called_once_with(early)
            macro.read_macro(dict(early, SPY='early'))
            again.assert_called_once()

    def test_old_closes_are_not_used_even_from_a_new_build(self):
        # A build that itself carried its series keeps the original date, so carrying cannot chain past the limit.
        builds = {'20261229': self.build('2026-12-24', 1.)}
        self.assertEqual(self.carry(builds, {}, (2026, 12, 29))[1], {'SPY': '2026-12-24'})
        self.assertEqual(self.carry(builds, {}, (2026, 12, 30)), ({}, {}))


if __name__ == '__main__':
    unittest.main()


class MissingMonthTests(unittest.TestCase):
    def test_a_month_bls_never_published_does_not_shift_year_over_year(self):
        months = [f'{y}-{m:02d}-01' for y in (2024, 2025, 2026) for m in range(1, 13)][:33]   # to 2026-09
        months = [d for d in months if d != '2025-10-01']                                   # shutdown gap
        cpi = [{'date': d, 'value': 100 * 1.003 ** i} for i, d in enumerate(months)]
        cpi = [dict(r, value=100 * 1.003 ** (int(r['date'][:4]) * 12 + int(r['date'][5:7]))) for r in cpi]
        signals = macro.economic_signals({'cpi': cpi})
        self.assertAlmostEqual(signals['cpi_yoy'], 100 * (1.003 ** 12 - 1), places=2)
        unemployment = [{'date': d, 'value': 4.2} for d in months]
        self.assertEqual(macro.economic_signals({'unemployment': unemployment})['unemployment_gap'], 0.0)
