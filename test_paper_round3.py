"""Round 3 tab: open-ended accounts rendered in their own orange tab (no network)."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import paper_portfolio as pp
import paper_round3 as r3
from codex_heat.native import Panel
from test_native_panic_tab import Parse


def build(captured, labels, tracked):
    snap = {'_evidence': {'captured_at': captured, 'macro': {'pulse': {'tracked': tracked}}}}
    snap.update({t: {'opportunity': {'label': l}} for t, l in labels.items()})
    return snap


def docs():
    return [json.loads((pp.FOLDER / name).read_text(encoding='utf-8'))
            for name in ('2026-12-09-round3-model-v18.json', '2026-12-09-round3-overlap-v18.json')]


class Round3TabTests(unittest.TestCase):
    def series(self):
        prices = {h['yahoo']: [['2026-12-09', h['signal_price']], ['2026-12-14', h['signal_price'] * 1.1]]
                  for h in docs()[0]['holdings']}
        prices.update({'^GSPC': [['2026-12-09', 7000.], ['2026-12-14', 7070.]],
                       'ADBE': [['2026-12-09', 200.], ['2026-12-11', 190.], ['2026-12-14', 230.]]})
        return pp.merge_series([build('2026-12-10T14:00:00+00:00', {'ADBE': 'Hold Negative'}, {}),
                                build('2026-12-11T14:00:00+00:00', {'ADBE': 'Sell', 'ZTS': 'Buy'}, {}),
                                build('2026-12-14T22:00:00+00:00', {'ADBE': 'Sell', 'ZTS': 'Hold Positive'}, prices)])

    def test_panels_show_sales_current_labels_and_both_accounts(self):
        ds, series = docs(), self.series()
        results = [pp.evaluate(d, series, date(2026, 12, 14)) for d in ds]
        panels = r3.panels(results, ds, series)
        self.assertEqual(set(panels), {'es', 'de', 'en'})
        self.assertIn('Vendida el 2026-12-11 (Sell)', panels['es'])
        self.assertIn('Verkauft am 2026-12-11 (Sell)', panels['de'])
        self.assertIn('Hold Positive', panels['en'])            # ZTS: latest label, still held
        self.assertEqual(panels['en'].count('class="r3-account"'), 2)
        self.assertEqual(r3.panels(results[:0], [], series), {})

    def test_pending_accounts_say_so(self):
        ds = docs()
        results = [pp.evaluate(d, {}, date(2026, 12, 8)) for d in ds]
        self.assertIn('Empieza con el cierre del 2026-12-09', r3.panels(results, ds, {})['es'])

    def test_tab_is_embedded_with_its_own_stylesheet(self):
        ds, series = docs(), self.series()
        results = [pp.evaluate(d, series, date(2026, 12, 14)) for d in ds]
        panels = r3.panels(results, ds, series)
        with tempfile.TemporaryDirectory() as tmp:
            panel = Panel.build(Path(tmp))
            html = panel.embed('<html><head></head><body><main>Report</main></body></html>', 'de',
                               round3_html=panels['de'])
        parsed = Parse()
        parsed.feed(html)
        self.assertEqual(parsed.tabs, ['ia-primary', 'panic-paper', 'paper-round3'])
        self.assertEqual(parsed.tabs, parsed.panels)
        self.assertIn('href="round3.css"', html)
        self.assertIn('Paper-Runde 3', html)
        css = (Path(r3.__file__).parent / 'codex_heat' / 'round3.css').read_text()
        self.assertIn('#ff9f43', css)
        for other in ('paper-tabs.css', 'round2.css'):
            self.assertNotIn('#ff9f43', (Path(r3.__file__).parent / 'codex_heat' / other).read_text())


class TopUpTests(unittest.TestCase):
    """The 5,000 EUR contribution of 2027-01-04 to the model account."""
    universe = {'AAA': dict(yf='AAA', cur='USD'), 'BBB': dict(yf='BBB.AS', cur='EUR'), 'CCC': dict(yf='CCC.TO', cur='CAD'),
                'DDD': dict(yf='DDD', cur='USD')}

    def snap(self, captured, labels, tracked=None):
        s = {'_evidence': {'captured_at': captured, 'macro': {'pulse': {'tracked': tracked or {}}}}}
        s.update({t: {'opportunity': {'label': l, 'score': sc, 'price': 10.}} for t, (l, sc) in labels.items()})
        return s

    def test_rule_reproduces_the_frozen_round3_weights(self):
        snapshot = json.loads(next((pp.ROOT / 'history' / 'runs').glob('20261208T142620*.json')).read_text())
        frozen = docs()[0]['holdings']
        self.assertEqual({h['ticker']: (h['weight_pct'], h['yahoo'], h['currency']) for h in pp.top_up_holdings(snapshot)},
                         {h['ticker']: (h['weight_pct'], h['yahoo'], h['currency']) for h in frozen})

    def test_buys_only_weighted_by_score_and_other_currencies_left_out(self):
        rows = pp.top_up_holdings(self.snap('2027-01-04T14:00:00+00:00', {
            'AAA': ('Strong Buy', 8.5), 'BBB': ('Buy', 7.5), 'CCC': ('Buy', 8.0), 'DDD': ('Hold Positive', 6.9)}),
            self.universe)
        self.assertEqual([(r['ticker'], r['yahoo'], r['weight_pct']) for r in rows],
                         [('AAA', 'AAA', 66.67), ('BBB', 'BBB.AS', 33.33)])

    def test_decision_build_is_the_first_before_the_us_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, captured in (('20270103T150000-a.json', '2027-01-03T15:00:00+00:00'),
                                   ('20270104T220000-b.json', '2027-01-04T22:00:00+00:00'),
                                   ('20270105T140000-c.json', '2027-01-05T14:00:00+00:00')):
                Path(tmp, name).write_text(json.dumps(self.snap(captured, {'AAA': ('Buy', 7.5)})))
            doc = dict(docs()[0])
            top_up, = pp.resolve_top_ups(doc, Path(tmp), universe=self.universe)
            self.assertEqual((top_up['entry_date'], top_up['signal_snapshot_captured'][:16]), ('2027-01-05', '2027-01-05T14:00'))
            pending, = pp.resolve_top_ups(doc, Path(tmp) / 'missing', universe=self.universe)
            self.assertIsNone(pending['holdings'])

    def test_contribution_is_its_own_sleeve_and_adds_to_the_totals(self):
        ds, series = docs(), Round3TabTests.series(self)
        model = ds[0]
        self.assertEqual([(t['date'], t['amount']) for t in model['top_ups']], [('2027-01-04', 5000.0)])
        decision = self.snap('2027-01-04T14:00:00+00:00', {'AAA': ('Buy', 7.5), 'BBB': ('Buy', 7.5)})
        later = self.snap('2027-01-08T22:00:00+00:00', {'AAA': ('Buy', 7.5)},
                          {'AAA': [['2027-01-04', 100.], ['2027-01-08', 110.]], 'BBB.AS': [['2027-01-04', 50.], ['2027-01-08', 50.]],
                           '^GSPC': [['2027-01-04', 7000.], ['2027-01-08', 7000.]]})
        series = pp.merge_series([decision, later])
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, '20270104T140000-a.json').write_text(json.dumps(decision))
            top_ups = pp.resolve_top_ups(model, Path(tmp), universe=self.universe)
        before = pp.evaluate(model, series, date(2026, 12, 20), top_ups)
        self.assertEqual((before['contributed'], before['top_ups'][0]['status']), (30000.0, 'PENDING'))
        r = pp.evaluate(model, series, date(2027, 1, 8), top_ups)
        t = r['top_ups'][0]
        self.assertEqual((t['entry_date'], t['capital'], t['status']), ('2027-01-04', 5000.0, 'RUNNING'))
        self.assertAlmostEqual(t['portfolio_return_pct'], 5.0)          # AAA +10%, BBB 0%, equal weights
        self.assertEqual(t['benchmark_return_pct'], 0.0)
        self.assertEqual(r['contributed'], 35000.0)
        self.assertAlmostEqual(r['value_total'], r['value_now'] + t['value_now'])
        self.assertLessEqual(t['invested'], 5000.0)
        html = r3.panels([r], [model], series)
        self.assertIn('Aporte del 2027-01-04: €5,000', html['es'])
        self.assertIn('Einzahlung vom 2027-01-04', html['de'])
        self.assertIn('Contributed in total', html['en'])


if __name__ == '__main__':
    unittest.main()
