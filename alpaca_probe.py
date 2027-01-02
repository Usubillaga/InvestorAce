"""Alpaca: check it as a second price source for US stocks, and serve as the last one (owner, 30 Dec 2026).

`engine.last_resort_price` takes a close from here only when Yahoo and every stored quote have failed, and only if the
owner has set the two secrets. Alpaca's free plan forbids passing its market data on while the website is public; the
owner answers for that and can switch the source off by deleting the secrets.
The check below prints counts and ticker names only and writes no file: never a price.

Reads daily bars (split-adjusted, consolidated tape, older than 16 minutes) for every USD stock of the latest build and
compares each close with the stored Yahoo quote of the same session. Usable when >= 95% of the stocks have a close at most
5 days old and 250 sessions of history, and >= 98% of the compared closes lie within 0.5% of Yahoo's.
Needs the repository secrets ALPACA_KEY_ID and ALPACA_SECRET_KEY (a free paper account); without them it says so and stops.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = 'https://data.alpaca.markets/v2/stocks/bars'
BATCH, DAYS, SESSIONS, FRESH_DAYS, CLOSE_ENOUGH = 100, 400, 250, 5, .005
COVERAGE, AGREEMENT = .95, .98


def request(params, key, secret):
    req = urllib.request.Request(URL + '?' + urllib.parse.urlencode(params), headers={
        'APCA-API-KEY-ID': key, 'APCA-API-SECRET-KEY': secret, 'User-Agent': 'InvestorAce research bot'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def raw_bars(symbols, now, get, adjustment='split', timeframe='1Day', days=DAYS):
    """({symbol: [bar]}, number of requests); class shares are BRK.B at Alpaca, BRK-B at Yahoo."""
    out, calls = {}, 0
    for i in range(0, len(symbols), BATCH):
        params = dict(symbols=','.join(s.replace('-', '.') for s in symbols[i:i + BATCH]), timeframe=timeframe,
                      start=(now - timedelta(days=days)).strftime('%Y-%m-%d'), adjustment=adjustment, feed='sip',
                      end=(now - timedelta(minutes=16)).strftime('%Y-%m-%dT%H:%M:%SZ'), limit=10000)
        while True:
            page = get(params)
            calls += 1
            for s, rows in (page.get('bars') or {}).items():
                out.setdefault(s.replace('.', '-'), []).extend(rows)
            if not page.get('next_page_token'):
                break
            params['page_token'] = page['next_page_token']
    return out, calls


def bars(symbols, now, get):
    """({symbol: [(session, close)]}, number of requests)"""
    raw, calls = raw_bars(symbols, now, get)
    return {s: [(b['t'][:10], float(b['c'])) for b in rows] for s, rows in raw.items()}, calls


def credentials():
    return tuple(os.environ.get(k, '').strip() for k in ('ALPACA_KEY_ID', 'ALPACA_SECRET_KEY'))


def histories(symbols, now, get=None):
    """{symbol: daily OHLC frame adjusted for splits and dividends, like Yahoo's}; {} without the owner's keys."""
    key, secret = credentials()
    if not symbols or not (get or key and secret):
        return {}
    import pandas as pd
    raw, _ = raw_bars(symbols, now, get or (lambda params: request(params, key, secret)), adjustment='all')
    return {s: pd.DataFrame({name: [float(b[k]) for b in rows] for name, k in
                             (('Open', 'o'), ('High', 'h'), ('Low', 'l'), ('Close', 'c'), ('Volume', 'v'))},
                            index=pd.DatetimeIndex(pd.to_datetime([b['t'] for b in rows], utc=True)
                                                   .tz_convert('America/New_York')))
            for s, rows in raw.items() if rows}


def stored_quotes(data):
    """{symbol: (session, price)} of the build's quotes stamped at or after the regular close."""
    out = {}
    for ticker, row in data.items():
        o = row.get('opportunity') if isinstance(row, dict) else None
        if not isinstance(o, dict):
            continue
        seen = o.get('quote_observed_at') or ''
        if o.get('price') and seen[11:13] >= '20':
            out[ticker] = (seen[:10], float(o['price']))
    return out


def judge(symbols, got, quotes, now):
    oldest = (now - timedelta(days=FRESH_DAYS)).strftime('%Y-%m-%d')
    missing = [s for s in symbols if s not in got]
    old = [s for s in symbols if s in got and got[s][-1][0] < oldest]
    short = [s for s in symbols if s in got and len(got[s]) < SESSIONS]
    compared = {s: dict(got[s])[quotes[s][0]] / quotes[s][1] - 1 for s in symbols
                if s in got and s in quotes and quotes[s][0] in dict(got[s])}
    off = [s for s, d in compared.items() if abs(d) > CLOSE_ENOUGH]
    good = len(symbols) - len(set(missing) | set(old) | set(short))
    return dict(symbols=len(symbols), good=good, missing=missing, old=old, short=short, compared=len(compared), off=off,
                usable=bool(symbols and compared and good / len(symbols) >= COVERAGE
                            and 1 - len(off) / len(compared) >= AGREEMENT))


def report(r, calls):
    names = lambda x: ', '.join(x) or 'none'
    return '\n'.join([f'Alpaca {"IS" if r["usable"] else "is NOT"} usable as a second source for US stocks.',
                      f'{r["good"]} of {r["symbols"]} stocks complete, in {calls} requests.',
                      f'Closes within 0.5% of Yahoo: {r["compared"] - len(r["off"])} of {r["compared"]}. Off: {names(r["off"])}.',
                      f'Missing: {names(r["missing"])}.', f'Old: {names(r["old"])}.',
                      f'Under {SESSIONS} sessions (often new listings): {names(r["short"])}.'])


def main():
    key, secret = credentials()
    if not key or not secret:
        sys.exit('The secrets ALPACA_KEY_ID and ALPACA_SECRET_KEY are not set: nothing tested.')
    import engine
    symbols = sorted({d.get('yf', t) for t, d in engine.DATA.items() if d.get('cur') == 'USD'})
    run = json.loads(sorted((ROOT / 'history' / 'runs').glob('*.json'))[-1].read_text(encoding='utf-8'))
    data = next((v for v in run.values() if isinstance(v, dict) and 'KO' in v), run)
    now = datetime.now(timezone.utc)
    try:
        got, calls = bars(symbols, now, lambda params: request(params, key, secret))
    except urllib.error.HTTPError as exc:
        sys.exit(f'Alpaca refused the request: HTTP {exc.code}.')
    print(report(judge(symbols, got, stored_quotes(data), now), calls))


if __name__ == '__main__':
    main()
