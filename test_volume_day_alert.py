import json
import subprocess
import sys
import unittest
import unittest.mock
from pathlib import Path

import numpy as np
import pandas as pd

import volume_alert_view as vv
import volume_day_alert as va
import volume_day_card as vc
import volume_day_direction_study as dd
import volume_day_study as vd
from codex_heat.native import Panel

ROOT = Path(va.__file__).parent
SESSION = pd.Timestamp('2026-12-28')


def frame(last, vol, n=320, end=SESSION, slope=0.0):
    step = np.random.default_rng(3).normal(slope, 0.01, n)
    step[-1] = last
    c = 50 * np.exp(np.cumsum(step))
    v = np.full(n, 1e6)
    v[-1] = vol * 1e6
    return pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': v}, index=pd.bdate_range(end=end, periods=n))


FRAMES = {'^GSPC': frame(0, 1), 'BUY': frame(.03, 2.5), 'SELL': frame(-.01, 4), 'HOT': frame(.05, 1.2, slope=.004),
          'DIP': frame(-.05, 1.2, slope=-.004), 'DUMP': frame(-.05, 2.5, slope=-.004),
          'CALM': frame(.001, 1), 'OLD': frame(.05, 5, end=pd.Timestamp('2026-12-24'))}


def fetch(batch):
    return pd.concat({t: FRAMES[t] for t in batch if t in FRAMES}, axis=1), False


class AlertTest(unittest.TestCase):
    def scan(self):
        uni = {'BUY': ('spx', 'Buy | Co'), 'SELL': ('nyse', 'Sell'), 'HOT': ('nyse', 'Hot'), 'DIP': ('spx', 'Dip'), 'DUMP': ('spx', 'Dump'), 'CALM': ('spx', 'Calm'),
               'OLD': ('nyse', 'Old')}
        with unittest.mock.patch('time.sleep'):
            asof, rows, median, n = va.scan(uni, SESSION, fetch)
        study, sigma = (json.loads((ROOT / 'backtests' / f).read_text()) for f in ('volume_day.json', 'sigma_move.json'))
        return {'asof': asof, 'rows': rows, 'median_ratio': median, 'stocks': n, 'version': vv.VERSION,
                'evidence': vv.evidence(study, sigma)}

    def test_lists(self):
        d = self.scan()
        q = {k: [r['ticker'] for r in v] for k, v in vv.lists(d['rows']).items()}
        self.assertEqual(q, {('over', 'vol'): [], ('over', 'rest'): ['HOT'], ('under', 'vol'): ['DUMP'], ('under', 'rest'): ['DIP'],
                             ('buy', 'spx'): ['BUY'], ('buy', 'nyse'): [], ('sell', 'spx'): ['DUMP'],
                             ('sell', 'nyse'): ['SELL']})                 # OLD has no bar for the session
        self.assertEqual((d['asof'], d['stocks']), ('2026-12-28', 6))

    def test_too_few_prices_stop_the_alert(self):
        with unittest.mock.patch('time.sleep'), self.assertRaises(SystemExit):
            va.scan({'BUY': ('spx', 'x'), 'NONE1': ('nyse', 'x'), 'NONE2': ('nyse', 'x')}, SESSION, fetch)

    def test_universe(self):
        data = [[1, 'A', 'AAA', 'NYSE'], [2, 'B', 'BBB', 'Nasdaq'], [3, 'C', 'CCC', 'Nasdaq'], [4, 'X ETF', 'XXX', 'NYSE']]
        self.assertEqual({t: g for t, (g, _) in va.universe(data, {'BBB'}).items()}, {'AAA': 'nyse', 'BBB': 'spx'})

    def test_report(self):
        d = self.scan()
        t = vv.markdown(d, link='https://example.com/x')
        es, de, en = t.split('<details>')
        for part, words in ((es, ('28 dic 2026', '**BUY** Buy   Co', 'Ninguna.', '4,0×', 'Lista completa',
                                 '| Sobreventa · volumen de 2× o más | 2–3σ | +0,22\u00a0% | −0,22\u00a0% | no |',
                                 '| Sobrecompra · volumen de 2× o más | 2–3σ | −0,72\u00a0% | −0,96\u00a0% | aviso |')),
                            (de, ('28. Dez. 2026', 'Überkauft · Volumen unter 2× **1**', 'Keine.', '−0,31')),
                            (en, ('Dec 28, 2026', 'Heavy selling', 'None.', '−0.31%', '4.0×'))):
            for x in words:
                self.assertIn(x, part)
        self.assertEqual(t.count('</details>'), 2)
        self.assertNotIn('más de 3×', es.split('Venta fuerte')[-1].split('Qué rindió')[0])   # a heavy fall gets no buying note

    def test_site_build_needs_no_numpy(self):
        code = ('import sys; sys.modules.update(numpy=None, pandas=None); import volume_alert_view, json; '
                'volume_alert_view.panels(json.load(open("volume-alert/latest.json")))')
        subprocess.run([sys.executable, '-c', code], check=True, cwd=Path(va.__file__).parent)

    def test_limits_are_those_of_the_studies(self):
        self.assertEqual((vv.LOW, vv.HIGH, vv.OVERSOLD, vv.OVERBOUGHT, vv.CROWDED),
                         (vd.LOW, vd.HIGH, dd.OVERSOLD, dd.OVERBOUGHT, vc.CROWDED))

    def test_older_file_says_what_it_did_not_record(self):
        d = {k: v for k, v in self.scan().items() if k != 'version'}
        self.assertIn('No se registró en esta sesión.', vv.panels(d)['es'])
        self.assertIn('Sobreventa · volumen menor de 2× **—**', vv.markdown(d))

    def test_orange_tab(self):
        d = self.scan()
        d['rows'][0]['name'] = 'A <b> & Co'
        panels = vv.panels(d)
        self.assertEqual(set(panels), {'en', 'de', 'es'})
        self.assertIn('Sobrecompra', panels['es'])
        self.assertIn('−0.31%', panels['en'])
        self.assertNotIn('<b> & Co', panels['de'])
        page = Panel({}, dict.fromkeys(('en', 'de', 'es'), '')).embed('<html><head></head><body>x</body></html>', 'es',
                                                                    alert_html=panels['es'])
        self.assertLess(page.index('ia-primary-tab"'), page.index('id="ia-alert-tab"'))
        self.assertLess(page.index('id="ia-alert-tab"'), page.index('id="ia-paper-tab"'))
        self.assertIn('id="volume-alert"', page)


if __name__ == '__main__':
    unittest.main()
