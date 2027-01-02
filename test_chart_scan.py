import json
import math
import random
import re
import subprocess
import tempfile
import unittest
import unittest.mock
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

import chart_scan_data as c
import chart_scan_view as v

ROOT = Path(__file__).resolve().parent
NOW = datetime(2026, 12, 31, 23, 30, tzinfo=timezone.utc)


def frame(end='2026-12-31', n=900, seed=1):
    rng, price, rows = random.Random(seed), 100.0, []
    for i in range(n):
        o = price
        price *= math.exp(rng.gauss(0, .02) + .012 * math.sin(i / 9))
        rows.append((o, max(o, price) * (1 + abs(rng.gauss(0, .006))), min(o, price) * (1 - abs(rng.gauss(0, .006))), price, 1e6 * math.exp(rng.gauss(0, .6))))
    return pd.DataFrame(rows, columns=['Open', 'High', 'Low', 'Close', 'Volume'], index=pd.bdate_range(end=end, periods=n))


def member(yf, cur='USD'):
    return {'yf': yf, 'name': yf, 'cur': cur, 'since': None}


class ChartScanDataTest(unittest.TestCase):
    def test_last_completed_session_and_running_candle(self):
        self.assertEqual(c.last_session(NOW), date(2026, 12, 31))
        self.assertEqual(c.last_session(datetime(2026, 12, 31, 15, tzinfo=timezone.utc)), date(2026, 12, 30))
        self.assertEqual(c.last_session(datetime(2027, 1, 3, 12, tzinfo=timezone.utc)), date(2027, 1, 1))
        b = c.bars(frame(), date(2026, 12, 30))
        self.assertEqual(c.day_of(b), date(2026, 12, 30))
        f = frame()
        f.iloc[-1, 3] = float('nan')
        self.assertEqual(c.day_of(c.bars(f, date(2026, 12, 31))), date(2026, 12, 30))         # nothing filled in
        self.assertIsNone(c.bars(frame(n=1), date(2026, 12, 31)))
        files, pooled, missing = c.collect({'IPO': member('IPO')}, NOW, fetch=lambda s, now: {'IPO': frame(n=29)})      # a new listing
        self.assertEqual((len(files['IPO']['bars']['t']), pooled['all']['n'], pooled['all']['t'], missing), (29, 0, None, []))
        self.assertIsNone(c.bars(None, date(2026, 12, 31)))
        self.assertEqual(c.bars(frame(), date(2026, 12, 31), since='2026-01-05')['t'][0], int(datetime(2026, 1, 5, tzinfo=timezone.utc).timestamp()))

    def test_signals_never_use_later_candles(self):
        d = c.bars(frame(), date(2026, 12, 31))
        code = ("const S=require('./chart-scan.js'),d=JSON.parse(require('fs').readFileSync(0));d.day=d.t;const k=(x,n)=>x.sig.filter(s=>s.i<n)"
                ".map(s=>[s.typ,s.side,s.i,s.stop.toFixed(6)].join()).join(' ');const a=S.run(d);let n=0;for(const q of[300,500,700]){const e={};"
                "for(const x in d)e[x]=d[x].slice(0,q);if(k(S.run(e),q)!==k(a,q))throw Error('later candles used');n++}"
                "console.log(a.sig.length,n,a.sig.every(s=>s.why!=='stop'||s.r<=-1+1e-9))")
        out = subprocess.run(['node', '-e', code], input=json.dumps(d), capture_output=True, text=True, check=True, cwd=ROOT).stdout.split()
        self.assertGreater(int(out[0]), 10)
        self.assertEqual(out[1:], ['3', 'true'])

    def test_new_listing_is_scanned_with_what_it_has(self):
        code = ("const S=require('./chart-scan.js'),f=JSON.parse(require('fs').readFileSync(0)),o=[];for(const n of[S.MIN,S.FROM+1,60,S.YOUNG-1,S.YOUNG]){"
                "const d={};for(const x in f)d[x]=f[x].slice(-n);d.day=d.t;const r=S.run(d),g=S.guess(d,r.I);S.looks(d,r.I,0,n-1);S.stats(d,r,.001);"
                "o.push([S.votes(r.I,d.c,n-1).length,Number.isFinite(g.s)&&Math.abs(g.s)<=1,g.q==null,r.sig.every(s=>s.i>=S.FROM)])}console.log(JSON.stringify(o))")
        for seed in range(5):
            d = c.bars(frame(seed=seed), date(2026, 12, 31))
            out = json.loads(subprocess.run(['node', '-e', code], input=json.dumps(d), capture_output=True, text=True, check=True, cwd=ROOT).stdout)
            self.assertEqual(out, [[8, True, True, True], [8, True, True, True], [10, True, True, True], [10, True, True, True], [10, True, False, True]])

    def test_forecast_shares_ranges_and_no_later_candles(self):
        stocks = {f'S{i}': c.bars(frame(seed=i), date(2026, 12, 31)) for i in range(4)}
        rows, pooled = c.scan(stocks)
        f = pooled['fc']
        self.assertEqual(c.scan({}, rows.values())[1]['fc'], f)                        # the same from stored records
        for q in f['q']:
            self.assertEqual(q, sorted(q))
        for down, up in f['side']:
            self.assertLess(down, 0)
            self.assertGreater(up, 0)
        self.assertEqual(sum(f['n']), 4 * (900 - 24 - 10) - 4 * 10)                    # windows across the split belong to neither part
        self.assertAlmostEqual(sum(n * p[4] for n, p in zip(f['n'], f['p']) if n) / sum(f['n']), f['base'][4])
        self.assertLess(abs(f['check']['c80'] - .8), .1)
        self.assertTrue(.3 < f['g'][3][1] < .7)                                        # the test series has no gaps
        m = f['model']
        self.assertEqual((len(m['cn']), [len(b) for b in m['b']]), (len(c.CONDITIONS) + 1, [48] * 3))
        self.assertEqual(m['ok'], [all(x is not None and x > 0 for x in s) for s in m['skill']])
        self.assertIn('Brier', c.table({'stocks': [], 'date': '', 'years': 5, 'cost': .001, 'pool': pooled, 'missing': []}))
        code = ("const S=require('./chart-scan.js'),{d,P}=JSON.parse(require('fs').readFileSync(0));d.day=d.t;const e={};for(const k in d)e[k]=d[k].slice(0,500);"
                "const a=S.ahead(e,S.ind(e),P),b={...e,I:0},I=S.ind(d),J={};for(const k in I)J[k]=I[k].slice(0,500);const z=S.ahead(b,J,P),g=S.gap(e,S.ind(e),P,e.c[499]);"
                "console.log(JSON.stringify([JSON.stringify(a)==JSON.stringify(z),a.q[4][0]<a.side[4][0]&&a.side[4][0]<e.c[499]&&e.c[499]<a.side[4][1]&&a.side[4][1]<a.q[4][4],a.p>0&&a.p<1,Math.abs(g.z)<1e-9,S.ahead({...e,intra:true},S.ind(e),P)]))")
        out = subprocess.run(['node', '-e', code], input=json.dumps({'d': stocks['S1'], 'P': f}), capture_output=True, text=True, check=True, cwd=ROOT).stdout
        self.assertEqual(json.loads(out), [True, True, True, True, None])

    def test_logged_signals_name_only_kinds_the_page_explains(self):
        out = c.known(c.members(), date(2026, 12, 31))
        self.assertTrue(all(0 <= x['risk'] <= 1 for x in out['stocks'].values() if 'risk' in x))
        self.assertLessEqual({e[0] for x in out['stocks'].values() for e in x.get('events', [])}, set(v.T['en']['ev']))
        self.assertEqual(out, json.loads(json.dumps(out, allow_nan=False)))

    def test_sources_in_order(self):
        universe = {'NEW': member('NEW'), 'OLD': member('OLD'), 'ALP': member('ALP'), 'EUR': member('EUR.DE', 'EUR'), 'NOW': member('NOW')}
        first, _, _ = c.collect({'NOW': member('NOW')}, NOW, fetch=lambda s, now: {'NOW': frame()})
        old, _, _ = c.collect({'OLD': member('OLD')}, NOW - timedelta(days=6), fetch=lambda s, now: {'OLD': frame('2026-12-24')})
        asked, backup = [], []

        def fetch(symbols, now):
            asked.extend(symbols)
            return {'NEW': frame(seed=2)}

        def alpaca(symbols, now):
            backup.extend(symbols)
            return {'ALP': frame(seed=3)}
        files, pooled, missing = c.collect(universe, NOW, {**first, **old}, fetch, alpaca)
        self.assertEqual(asked, ['ALP', 'EUR.DE', 'NEW', 'OLD'])                       # NOW is online with the last session
        self.assertEqual((backup, missing), (['ALP'], ['EUR']))                        # never for a listing in euros
        self.assertEqual({t: f['source'] for t, f in files.items()}, {'NOW': 'Yahoo Finance', 'NEW': 'Yahoo Finance', 'OLD': 'Yahoo Finance', 'ALP': 'Alpaca'})
        self.assertEqual(pooled['all']['n'], sum(f['record']['all'][0] for f in files.values()))
        self.assertEqual(len(files['NEW']['bars']['t']), c.SHOWN)
        _, _, gone = c.collect({'OLD': member('OLD')}, NOW + timedelta(days=9), old, lambda s, now: {})
        self.assertEqual(gone, ['OLD'])                                                # too old to show
        with tempfile.TemporaryDirectory() as tmp:
            head = c.index(files, pooled, missing)
            c.write(Path(tmp) / 'scan', files, head)
            read = lambda name: json.loads((Path(tmp) / 'scan' / name).read_text(encoding='utf-8'))
            again = c.online(universe, read)
            self.assertEqual(set(again), {'NOW', 'NEW', 'OLD', 'ALP'})
            self.assertNotIn('fit', read('NEW.json')['record'])
            self.assertEqual(c.scan({}, [again[t]['record'] for t in files])[1]['fc']['model']['cn'], pooled['fc']['model']['cn'])
            self.assertIn('EUR', c.table(head))
            with unittest.mock.patch.object(c, 'VERSION', 99):
                self.assertEqual(c.online(universe, read), {})

        def offline(name):
            raise OSError
        self.assertEqual(c.online(universe, offline), {})


class ChartScanPageTest(unittest.TestCase):
    def shape(self, x):
        if isinstance(x, dict):
            return {k: self.shape(y) for k, y in x.items()}
        return [self.shape(y) for y in x] if isinstance(x, list) else sorted(re.findall(r'\{\w+\}', x))

    def test_three_languages_with_the_same_fields(self):
        self.assertEqual(self.shape(v.T['de']), self.shape(v.T['en']))
        self.assertEqual(self.shape(v.T['es']), self.shape(v.T['en']))
        pages = dict(v.site_pages())
        self.assertEqual(list(pages), ['chart-scan.html', 'chart-scan.de.html', 'chart-scan.es.html'])
        for page in pages.values():
            self.assertNotRegex(page, r'__[A-Z]+__|/\*(ENGINE|TEXT)\*/')
            self.assertEqual(re.findall(r'https://[\w./-]+', page), ['https://raw.githubusercontent.com/Usubillaga/InvestorAce/live-prices/extended.json'])
        self.assertIn('href="index.de.html"', pages['chart-scan.de.html'])

    def test_scripts_parse_and_every_text_exists(self):
        page = v.render('de')
        for script in re.findall(r'<script>(.*?)</script>', page, re.S):
            subprocess.run(['node', '--check', '-'], input=script, text=True, check=True, capture_output=True)
        used = set(re.findall(r'\bT\.(\w+)', (ROOT / 'chart-scan-page.html').read_text(encoding='utf-8')))
        self.assertEqual(used - set(v.T['en']), set())

    def test_every_workflow_that_publishes_the_site_adds_the_candles_and_is_never_blocked_by_them(self):
        publishers = []
        for path in sorted((ROOT / '.github/workflows').glob('*.yml')):
            text = path.read_text(encoding='utf-8')
            if 'upload-pages-artifact@' not in text.split('jobs:', 1)[1]:
                continue
            publishers.append(path.name)                 # each publication replaces the whole site
            with self.subTest(path.name):
                jobs = text.split('jobs:', 1)[1]
                build, scan, upload = (jobs.index(x) for x in ('--output public', 'python chart_scan_data.py --output public/scan', 'upload-pages-artifact@'))
                self.assertTrue(build < scan < upload)
                self.assertIn('continue-on-error: true', jobs[build:scan])
        self.assertEqual(publishers, ['deploy.yml', 'research-pages.yml'])


if __name__ == '__main__':
    unittest.main()
