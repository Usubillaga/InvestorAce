#!/usr/bin/env python3
"""Weekly macro lights: three observation-only signals from the rates watch backtest (PR 446).

Asked by the owner on 23 Dec 2026 ("construye el vigilante semanal con los tres semaforos en la pagina principal").
Each light is a monitoring rule, never an order and never an input to the InvestorAce score:

  inflation  US CPI YoY >= 3%                         -> red. Backtest 2001-2026: S&P 500 6m +1.2% on vs +5.6% off;
                                                           held in both halves (research/rates-watch-backtest-2026-12-23.md)
  5y rise    5-year Treasury up >= 0.75 pp in 3 months -> red. Out of sample 6m -1.1% on vs +4.5% off (17 months)
  breadth    share of OECD leading indicators (US, China, Germany, Japan, UK) up over 3 months:
             >= 60% green, <= 40% red, else amber.     2001-2026: 6m +6.1% vs +2.3%, but REVERSED 1985-2000

Two more lights added on the owner's request (23 Dec 2026, "Füge ISM und Zinskurve als Ampeln zur Startseite hinzu").
They are NOT TESTED as signals ("nicht getestet / manuelle Entscheidung"); the backtest found no stable edge, and they
do not count towards the overall reading:
  business   OECD business confidence for the US (BCICP, built from the ISM manufacturing survey) < 99.3 -> red.
             99.3 matches "ISM < 50" in 94% of months 1985-2026 (threshold set on that same sample). ISM > 50 in the
             backtest, 6m S&P 500: 1985-2000 +6.6% vs +6.9%; 2001-2026 +3.9% vs +5.0%.
  curve      10-year minus 3-month Treasury < 0 (inverted) -> red. 6m: 1976-2000 +0.5% vs +6.6%; 2001-2026 +8.3% vs
             +3.4% (reversed).

Sources: Fed H.15 data download (3m, 5y, 10y, daily), FRED CPIAUCSL (CPI index), OECD SDMX API (CLIs, amplitude adjusted).
A source that fails falls back to the dated snapshot in data/, and the light says so. Output: macro-lights/latest.json
and one line per run in macro-lights/log.jsonl.

Usage: python macro_lights.py [--offline] [--out macro-lights]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
H15 = ('https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series=bf17364827e38702b42a58cf8eaa3f78'
       '&lastobs=110&from=&to=&filetype=csv&label=include&layout=seriescolumn&type=package')
FRED = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL&cosd={start}'
OECD = ('https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,/{areas}.M.LI...AA...H'
        '?startPeriod={start}&dimensionAtObservation=AllDimensions&format=csvfilewithlabels')
AREAS = {'USA': 'us', 'CHN': 'cn', 'DEU': 'de', 'JPN': 'jp', 'GBR': 'gb'}
UA = 'InvestorAce macro lights/1.0'
BCI = ('https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,/USA.M.BCICP......'
       '?startPeriod={start}&dimensionAtObservation=AllDimensions&format=csvfilewithlabels')
INFLATION_LIMIT, RISE_LIMIT, GREEN, RED = 3.0, 0.75, 0.6, 0.4
BCI_LIMIT = 99.3          # OECD US business confidence equivalent of ISM 50 (94% agreement 1985-2026, in-sample)
TESTED = ('inflation', 'five_year', 'breadth')    # only these count towards the overall reading


def download(url, limit=4_000_000, tries=3):
    """GET with a size cap; an empty body (seen once from the Fed data download) is retried."""
    for _ in range(tries):
        with urlopen(Request(url, headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=30) as response:
            body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError('oversized source')
        if body:
            return body.decode('utf-8-sig')
    raise ValueError('empty source')


# ---------- parsers (pure, tested offline) ----------

def parse_h15(body):
    """[(date, 5y)] from the H.15 package CSV; 'ND' (no data) days are skipped."""
    rows = list(csv.reader(io.StringIO(body)))
    head = next(r for r in rows if r and r[0].startswith('Time Period'))
    col = head.index('RIFLGFCY05_N.B')
    out = []
    for r in rows[rows.index(head) + 1:]:
        if len(r) > col and r[col] not in ('', 'ND'):
            out.append((r[0], float(r[col])))
    return out


def parse_h15_curve(body):
    """[(date, 3m, 10y)] from the H.15 package CSV; days without both values are skipped."""
    rows = list(csv.reader(io.StringIO(body)))
    head = next(r for r in rows if r and r[0].startswith('Time Period'))
    a, b = head.index('RIFLGFCM03_N.B'), head.index('RIFLGFCY10_N.B')
    return [(r[0], float(r[a]), float(r[b])) for r in rows[rows.index(head) + 1:]
            if len(r) > max(a, b) and r[a] not in ('', 'ND') and r[b] not in ('', 'ND')]


def curve(series):
    """10y minus 3m on the latest day; red when inverted."""
    if not series:
        return None
    day, y3m, y10 = series[-1]
    spread = round(y10 - y3m, 2)
    return dict(state='red' if spread < 0 else 'green', value=spread, y3m=y3m, y10=y10, as_of=day)


def parse_bci(body):
    """[(month, value)] of the OECD US business confidence index (one series expected)."""
    return sorted((r['TIME_PERIOD'][:7], float(r['OBS_VALUE'])) for r in csv.DictReader(io.StringIO(body))
                  if r.get('REF_AREA') == 'USA' and r.get('MEASURE') == 'BCICP' and r.get('OBS_VALUE'))


def business(series):
    """Latest OECD US business confidence and its 3-month change; red below the ISM-50 equivalent."""
    if len(series) < 4:
        return None
    month, value = series[-1]
    return dict(state='red' if value < BCI_LIMIT else 'green', value=round(value, 2),
                change_3m=round(value - series[-4][1], 2), as_of=month)


def parse_fred(body):
    """[(month, index)] from a FRED graph CSV."""
    rows = list(csv.reader(io.StringIO(body)))
    out = []
    for r in rows[1:]:
        if len(r) >= 2 and r[1] not in ('', '.'):
            out.append((r[0][:7], float(r[1])))
    return out


def parse_oecd(body):
    """{country: [(month, value)]} from the OECD SDMX csvfilewithlabels output."""
    rows = csv.DictReader(io.StringIO(body))
    out = {}
    for r in rows:
        area, period, value = r.get('REF_AREA'), r.get('TIME_PERIOD'), r.get('OBS_VALUE')
        if area in AREAS and period and value not in (None, ''):
            out.setdefault(AREAS[area], []).append((period[:7], float(value)))
    return {k: sorted(v) for k, v in out.items()}


# ---------- lights (pure) ----------

def five_year(series):
    """Latest 5y vs the last value at least 91 days earlier."""
    if not series:
        return None
    last_day, last = series[-1]
    cut = (date.fromisoformat(last_day) - timedelta(days=91)).isoformat()
    past = [s for s in series if s[0] <= cut]
    if not past:
        return None
    rise = round(last - past[-1][1], 2)
    return dict(state='red' if rise >= RISE_LIMIT else 'green', value=last, change_3m=rise,
                as_of=last_day, compared_with=past[-1][0])


def inflation(cpi):
    """CPI YoY from a monthly index; 6-month change of the YoY rate for context."""
    idx = dict(cpi)
    months = sorted(idx)

    def yoy(m):
        y, mo = int(m[:4]), int(m[5:7])
        prev = f'{y - 1}-{mo:02d}'
        return round((idx[m] / idx[prev] - 1) * 100, 1) if prev in idx else None
    if not months or yoy(months[-1]) is None:
        return None
    last = months[-1]
    k = int(months[-1][:4]) * 12 + int(months[-1][5:7]) - 1 - 6
    six = f'{k // 12}-{k % 12 + 1:02d}'          # the calendar month six months back (FRED can skip a month)
    six = six if six in idx else None
    now = yoy(last)
    before = yoy(six) if six else None
    return dict(state='red' if now >= INFLATION_LIMIT else 'green', value=now, as_of=last,
                change_6m=None if before is None else round(now - before, 1))


def breadth(clis):
    """Share of countries whose CLI rose over the last three months (needs >= 4 countries)."""
    ups, detail = [], {}
    for k, s in sorted(clis.items()):
        if len(s) >= 4:
            d = round(s[-1][1] - s[-4][1], 2)
            ups.append(d > 0)
            detail[k] = dict(change_3m=d, as_of=s[-1][0])
    if len(ups) < 4:
        return None
    share = sum(ups) / len(ups)
    state = 'green' if share >= GREEN else 'red' if share <= RED else 'amber'
    return dict(state=state, value=round(share, 2), countries=detail,
                as_of=max(v['as_of'] for v in detail.values()))


# ---------- sources with dated fallbacks ----------

def snapshot_cpi():
    rows = [ln for ln in (ROOT / 'data' / 'us-macro-monthly.csv').read_text().splitlines() if not ln.startswith('#')]
    yoy = [(r['month'], float(r['cpi_yoy'])) for r in csv.DictReader(rows) if r['cpi_yoy']]
    m, v = yoy[-1]
    k = int(m[:4]) * 12 + int(m[5:7]) - 1 - 6
    six = dict(yoy).get(f'{k // 12}-{k % 12 + 1:02d}')
    return dict(state='red' if v >= INFLATION_LIMIT else 'green', value=v, as_of=m,
                change_6m=None if six is None else round(v - six, 1))


def snapshot_curve():
    rows = [ln for ln in (ROOT / 'data' / 'h15-monthly.csv').read_text().splitlines() if not ln.startswith('#')]
    last = [r for r in csv.DictReader(rows) if r['y3m'] and r['y10']][-1]
    return curve([(last['date'], float(last['y3m']), float(last['y10']))])


def snapshot_clis():
    rows = [ln for ln in (ROOT / 'data' / 'oecd-breadth-monthly.csv').read_text().splitlines() if not ln.startswith('#')]
    out = {}
    for r in csv.DictReader(rows):
        for k in ('cn', 'de', 'jp', 'gb'):
            if r[f'{k}_cli']:
                out.setdefault(k, []).append((r['month'], float(r[f'{k}_cli'])))
    rows = [ln for ln in (ROOT / 'data' / 'global-proxies-monthly.csv').read_text().splitlines() if not ln.startswith('#')]
    out['us'] = [(r['month'], float(r['us_cli'])) for r in csv.DictReader(rows) if r['us_cli']]
    return out


def gather(offline=False, today=None):
    today = today or date.today()
    lights, errors = {}, []

    def attempt(name, live, fallback, source, snap):
        if not offline:
            try:
                got = live()
                if got:
                    lights[name] = dict(got, source=source)
                    return
                errors.append(f'{name}: empty')
            except Exception as exc:  # noqa: BLE001 - any source failure falls back to the snapshot
                errors.append(f'{name}: {type(exc).__name__}')
        got = fallback()
        lights[name] = dict(got, source=snap, fallback=True) if got else dict(state='unknown', source=snap)

    h15 = {}

    def h15_body():
        if 'body' not in h15:
            h15['body'] = download(H15)
        return h15['body']
    attempt('five_year', lambda: five_year(parse_h15(h15_body())),
            lambda: None, 'Fed H.15 (RIFLGFCY05_N.B)', 'no snapshot')
    attempt('curve', lambda: curve(parse_h15_curve(h15_body())), snapshot_curve,
            'Fed H.15 (10y RIFLGFCY10_N.B − 3m RIFLGFCM03_N.B)', 'repo snapshot data/h15-monthly.csv')

    def cpi_live():
        start = (today - timedelta(days=800)).isoformat()   # 6m-ago YoY needs ~19 months
        key = os.getenv('FRED_API_KEY')
        if key:
            q = urlencode(dict(series_id='CPIAUCSL', api_key=key, file_type='json', observation_start=start))
            obs = json.loads(download('https://api.stlouisfed.org/fred/series/observations?' + q))['observations']
            return inflation([(o['date'][:7], float(o['value'])) for o in obs if o['value'] != '.'])
        return inflation(parse_fred(download(FRED.format(start=start))))
    attempt('inflation', cpi_live, snapshot_cpi, 'FRED CPIAUCSL', 'repo snapshot data/us-macro-monthly.csv')

    def cli_live():
        start = f'{today.year - 1}-{today.month:02d}'
        return breadth(parse_oecd(download(OECD.format(areas='+'.join(AREAS), start=start))))
    attempt('breadth', cli_live, lambda: breadth(snapshot_clis()), 'OECD SDMX DF_CLI',
            'repo snapshot data/oecd-breadth-monthly.csv')
    attempt('business', lambda: business(parse_bci(download(BCI.format(start=f'{today.year - 1}-01')))),
            lambda: None, 'OECD SDMX DF_CLI (BCICP, USA)', 'no snapshot')
    return lights, errors


def summary(lights):
    reds = [k for k, v in lights.items() if k in TESTED and v.get('state') == 'red']
    return 'risk' if len(reds) >= 2 else 'mixed' if reds else 'calm'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--offline', action='store_true', help='use only the dated snapshots in data/')
    ap.add_argument('--out', default=str(ROOT / 'macro-lights'))
    a = ap.parse_args(argv)
    lights, errors = gather(a.offline)
    row = dict(schema='macro-lights-v1', run=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
               overall=summary(lights), lights=lights, errors=errors)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'latest.json').write_text(json.dumps(row, indent=1, ensure_ascii=False) + '\n')
    with (out / 'log.jsonl').open('a') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    for k, v in lights.items():
        print(f"- {k}: {v.get('state')} value={v.get('value')} as_of={v.get('as_of')} source={v.get('source')}"
              + (' (fallback)' if v.get('fallback') else ''))
    print(f"overall: {row['overall']}" + (f"; source errors: {', '.join(errors)}" if errors else ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
