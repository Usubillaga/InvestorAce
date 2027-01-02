"""InvestorAce™ chart scan: daily candles for chart-scan.html and the record of its patterns (owner, 1 Jan 2027).

The patterns live in chart-scan.js, which the page and this script (through node) share. For every universe member ten
years of daily candles are scanned; each finished signal stands beside 20 random entries of the same stock with the same
side, stop distance, exit and cost (0.1% per round trip). Display only: no label, score or trading rule reads any of it.

`--output public/scan` (deploy.yml, after the site build): one file per stock with its last two years of candles, plus
index.json. Nothing is committed. Sources per stock: the file already online when it holds the last session, Yahoo, the
file online up to 10 days old (dated on the page), and Alpaca last, for US stocks and only with the owner's two secrets
(the owner answers for its terms, 30 Dec 2026). A stock without any of them is listed as missing, never filled.

Without arguments (research-study workflow) it downloads everything from Yahoo and writes backtests/chart-scan.json.
"""
import argparse
import json
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIVE = 'https://usubillaga.github.io/InvestorAce/scan/'
VERSION = 3                     # raise it when a pattern in chart-scan.js changes: files online are then not reused
YEARS, SHOWN, MIN_BARS, COST, STALE_DAYS, BATCH, EVENT_DAYS = 10, 504, 2, .001, 10, 80, 60
CONDITIONS = ('RSI <= 30', 'RSI >= 70', 'stochastic <= 20', 'stochastic >= 80', 'CCI <= -100', 'CCI >= 100', 'MFI <= 20', 'MFI >= 80',
              '2 sd under the 20-day mean', '2 sd over the 20-day mean', 'MACD histogram above 0', 'MACD histogram below 0', 'stage 1', 'stage 2',
              'stage 3', 'stage 4', 'within 5% of 52-week high', '40%+ under 52-week high', 'fall of 3 sigma', 'rise of 3 sigma',
              'volume 2x, up day', 'volume 2x, down day', 'hammer with 2x volume', 'over the Ichimoku cloud',
              'inside the cloud', 'under the cloud', 'Tenkan crosses up', 'Tenkan crosses down', 'breaks over the cloud', 'breaks under the cloud',
              'ADX >= 25, up', 'ADX >= 25, down', 'ADX < 20, no trend')      # order of COND in chart-scan.js
COLUMNS = (('Open', 'o'), ('High', 'h'), ('Low', 'l'), ('Close', 'c'))


def last_session(now):
    """Last weekday whose US session is over (21:20 UTC); a holiday only costs one more download."""
    day = now.date() if (now.hour, now.minute) >= (21, 20) else now.date() - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def bars(frame, last, since=None):
    """Columns of the completed, complete candles of a Yahoo-like frame, or None without at least two.

    A new listing is shown with what it has (owner, 1 Jan 2027); the scan works from 25 candles, its patterns start with the 34th."""
    if frame is None or any(k not in frame for k, _ in COLUMNS) or 'Volume' not in frame:
        return None
    f = frame.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    f = f[(f['Low'] > 0) & (f['High'] >= f['Low']) & (f['Volume'] >= 0)]
    days = [d.date() for d in f.index]
    keep = [i for i, d in enumerate(days) if d <= last and (not since or str(d) >= str(since)[:10])]
    if len(keep) < MIN_BARS:
        return None
    f = f.iloc[keep]
    out = {'t': [int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()) for d in (days[i] for i in keep)]}
    for name, k in COLUMNS:
        out[k] = [float(f'{x:.6g}') for x in f[name]]
    return {**out, 'v': [int(x) for x in f['Volume']]}


def day_of(b):
    return datetime.fromtimestamp(b['t'][-1], timezone.utc).date()


def yahoo(symbols, now, download=None, pause=2.0):
    """{symbol: frame}; stops asking once Yahoo refuses."""
    import yfinance as yf
    out, start = {}, (now - timedelta(days=int(365.25 * YEARS))).date()
    for i in range(0, len(symbols), BATCH):
        part = symbols[i:i + BATCH]
        raw = (download or yf.download)(part, start=str(start), auto_adjust=True, progress=False, threads=True, group_by='ticker')
        for s in part:
            if raw is not None and len(raw) and s in raw.columns.get_level_values(0):
                out[s] = raw[s]
        errors = ' '.join(str(e) for e in getattr(yf.shared, '_ERRORS', {}).values())
        if download is None and ('RateLimit' in errors or 'Too Many Requests' in errors):
            print('Yahoo refuses further requests.')
            break
        if i + BATCH < len(symbols):
            time.sleep(pause)
    return out


def read_live(name):
    req = urllib.request.Request(LIVE + name, headers={'User-Agent': 'InvestorAce research bot'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def online(tickers, read=read_live):
    """{ticker: file} now on the site with this version of the patterns; {} before the first deploy."""
    try:
        index = read('index.json')
        have = {s[0] for s in index['stocks']} if index.get('version') == VERSION else set()
        fits = read('fit.json') if have else {}
    except Exception as exc:
        print(f'No chart files online yet: {type(exc).__name__}')
        return {}

    def one(t):
        try:
            row = read(t + '.json')
            ok = row.get('version') == VERSION and row.get('ticker') == t and row['bars']['t'] and row['record'] and t in fits
            if ok:
                row['record']['fit'] = fits[t]
            return (t, row) if ok else None
        except Exception:
            return None
    with ThreadPoolExecutor(8) as pool:
        return dict(x for x in pool.map(one, [t for t in tickers if t in have]) if x)


def scan(stocks, done=()):
    """(record per stock, pooled record) from the shared patterns in chart-scan.js."""
    given = json.dumps({'cost': COST, 'stocks': stocks, 'done': list(done)})
    run = subprocess.run(['node', str(ROOT / 'chart-scan.js')], input=given, capture_output=True, text=True, check=True, timeout=900)
    out = json.loads(run.stdout)
    return out['rows'], out['pool']


def members():
    import engine

    def name(t, d):
        try:
            card = json.loads((ROOT / 'scorecards' / f'{t}.json').read_text(encoding='utf-8')).get('name')
        except (OSError, ValueError):
            card = None
        return card or d.get('name') or t
    return {t: {'yf': d.get('yf', t), 'name': name(t, d), 'cur': d.get('cur') or 'USD', 'since': d.get('primary_perimeter_since')}
            for t, d in engine.DATA.items()}


def collect(universe, now, live=None, fetch=yahoo, backup=None):
    """({ticker: file}, pooled record, missing tickers)."""
    last, live = last_session(now), live or {}
    files = {t: r for t, r in live.items() if t in universe and day_of(r['bars']) >= last}
    need = [t for t in universe if t not in files]
    frames = fetch(sorted({universe[t]['yf'] for t in need}), now) if need else {}
    fresh = {t: (b, 'Yahoo Finance') for t in need if (b := bars(frames.get(universe[t]['yf']), last, universe[t].get('since')))}
    for t in need:
        if t not in fresh and t in live and (now.date() - day_of(live[t]['bars'])).days <= STALE_DAYS:
            files[t] = live[t]
    left = [t for t in need if t not in fresh and t not in files and universe[t]['cur'] == 'USD']
    if left and backup:
        try:
            frames = backup([universe[t]['yf'] for t in left], now)
        except Exception as exc:
            print(f'Alpaca unavailable: {type(exc).__name__}')
            frames = {}
        fresh.update({t: (b, 'Alpaca') for t in left
                      if (b := bars(frames.get(universe[t]['yf']), last, universe[t].get('since')))})
    rows, pooled = scan({t: b for t, (b, _) in fresh.items()}, [f['record'] for f in files.values()])
    for t, (b, source) in fresh.items():
        files[t] = {'version': VERSION, 'ticker': t, 'name': universe[t]['name'], 'cur': universe[t]['cur'], 'source': source,
                    'record': rows[t], 'bars': {k: v[-SHOWN:] for k, v in b.items()}}
    return files, pooled, sorted(t for t in universe if t not in files)


def index(files, pooled, missing):
    newest = max((day_of(f['bars']) for f in files.values()), default=None)
    return {'version': VERSION, 'date': str(newest) if newest else None, 'years': YEARS, 'cost': COST, 'pool': pooled, 'missing': missing,
            'stocks': [[t, files[t]['name'], str(day_of(files[t]['bars']))] for t in sorted(files)]}


def known(universe, today=None):
    """{ticker: crash risk and the logged events of the last 60 days} from files the paper watches and the risk view keep.

    Shown beside the chart with the result of their own test; they never enter the forecast."""
    import weekly_digest as wd
    load = lambda p: wd._load(ROOT / p)
    risk = wd.risks(load('risk-view/substages.json'), load('backtests/substage.json'))
    since = ((today or datetime.now(timezone.utc).date()) - timedelta(days=EVENT_DAYS)).isoformat()
    sigs = wd.signals(load('pead-paper/log.json'), load('insider-paper/log.json'), since, load('pead-insider/log.json'), load('investor-paper/log.json'))
    out = {t: {'risk': round(r, 3)} for t, (r, _) in risk.items() if t in universe}
    for s in sigs:
        if s['ticker'] in universe:
            rows = out.setdefault(s['ticker'], {}).setdefault('events', [])
            if s['source'] not in [r[0] for r in rows]:                    # newest first: one line per kind
                rows.append([s['source'], s['filed'], s['excess']])
    levels = sorted(x['risk'] for x in out.values() if 'risk' in x)
    return {'stocks': out, 'middle': levels[len(levels) // 2] if levels else None}


def write(folder, files, head):
    folder.mkdir(parents=True, exist_ok=True)
    # the sums of the forecast model serve only the next build: one file of their own, so that the page does not load them
    fits = {t: f['record'].pop('fit') for t, f in files.items() if 'fit' in f['record']}
    (folder / 'fit.json').write_text(json.dumps(fits, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    for t, f in files.items():
        (folder / f'{t}.json').write_text(json.dumps(f, separators=(',', ':'), ensure_ascii=False, allow_nan=False), encoding='utf-8')
    (folder / 'index.json').write_text(json.dumps(head, separators=(',', ':'), ensure_ascii=False, allow_nan=False), encoding='utf-8')


def table(head):
    lines = [f'Chart scan: {len(head["stocks"])} stocks to {head["date"]}, {head["years"]} years, {100 * head["cost"]:.1f}% cost; R per signal',
             'setup      signals  winners  average  random winners  random average  t (by month)']
    show = lambda x, f: '–' if x is None else format(x, f)
    for k, r in head['pool'].items():
        if k == 'fc':
            continue
        lines.append(f'{k:9} {r["n"]:8} {show(r["win"], ".1%"):>8} {show(r["avg"], "+.3f"):>8} {show(r["rwin"], ".1%"):>15} '
                     f'{show(r["ravg"], "+.3f"):>15} {show(r["t"], "+.2f"):>13}')
    if f := head['pool'].get('fc'):
        lines += ['', 'Forecast, next 10 candles: share that rose per reading of the indicators', 'reading        candles   rose  before 2025  since 2025  t against all']
        for i, name in enumerate(('all down', 'rather down', 'mixed', 'rather up', 'all up')):
            old, late = (f['check'][x][i] if f['check'] else None for x in ('old', 'late'))
            lines.append(f'{name:12} {f["n"][i]:9} {show(f["p"][i][4], ".1%"):>6} {show(old, ".1%"):>12} {show(late, ".1%"):>11} {show(f["t"][i], "+.2f"):>14}')
        lines.append(f'all: {show(f["base"][4], ".1%")}')
        if c := f['check']:
            lines.append(f'Ranges set before 2025 held {show(c["c80"], ".1%")} (80%) and {show(c["c50"], ".1%")} (50%) of {c["n"]} later stretches; '
                         f'Brier skill of the indicators later: {show(c["skill"], "+.2%")}')
        if m := f.get('model'):
            lines.append(f'Model (oscillators, stage, 52-week high, 3-sigma moves, heavy volume), learned before 2025; candles {m["n"]}')
            for h, (a, b), ok in zip((1, 5, 10), m['skill'], m['ok']):
                lines.append(f'  {h:2} candles: squared error against the plain share, 2025 {show(a, "+.2%")}, since 2026 {show(b, "+.2%")} -> {"used" if ok else "not used"}')
            lines.append(f'share higher after 10 candles   before 2025 (all {show(m["base"][0], ".1%")})   since 2025 (all {show(m["base"][1], ".1%")})')
            for name, (n, p, n2, p2) in zip(CONDITIONS, m['cn']):
                lines.append(f'  {name:28} {n:8} {show(p, ".1%"):>6}   {n2:8} {show(p2, ".1%"):>6}')
        lines.append('first price against the close before, in ATR: days, closed above that close, closed above the open')
        for name, (n, above, on) in zip(('under -1.5', '-1.5 to -0.75', '-0.75 to -0.25', '-0.25 to 0.25', '0.25 to 0.75', '0.75 to 1.5', 'over 1.5'), f['g']):
            lines.append(f'{name:15} {n:8} {show(above, ".1%"):>7} {show(on, ".1%"):>7}')
    if head['missing']:
        lines.append('Without candles: ' + ', '.join(head['missing']))
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    now, universe = datetime.now(timezone.utc), members()
    if args.output:
        import alpaca_probe
        files, pooled, missing = collect(universe, now, online(universe), backup=alpaca_probe.histories)
    else:
        files, pooled, missing = collect(universe, now)
    if not files:
        raise SystemExit('No candles from any source.')
    head = index(files, pooled, missing)
    if args.output:
        try:
            head['known'] = known(universe)
        except Exception as exc:                                               # an extra; the candles go online without it
            print(f'No logged signals: {type(exc).__name__}: {exc}')
        write(args.output, files, head)
    else:
        out = {**{k: v for k, v in head.items() if k != 'stocks'}, 'stocks': len(files)}
        (ROOT / 'backtests' / 'chart-scan.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
    print(table(head))


if __name__ == '__main__':
    main()
