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


if __name__ == '__main__':
    unittest.main()
