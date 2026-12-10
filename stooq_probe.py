"""Can Stooq serve as a backup price source for Yahoo? (user's request, 10 Dec 2026)

Probe only: no label, score or trading rule reads this. From the Claude container stooq.com reset every connection,
so this runs on GitHub's runners (research-study.yml), where the nightly build runs too.

For one symbol per market InvestorAce lists, it asks Stooq's quote CSV and daily history CSV and records whether a
usable row came back. A market passes when the quote has a positive close dated within 7 days and the history has at
least 200 rows. Stooq becomes a backup only for markets that pass; nothing is switched by this script.
"""
import csv
import io
import json
import os
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'stooq_probe.json'
OUT_MD = ROOT / 'backtests' / 'stooq_probe.md'
QUOTE_URL = 'https://stooq.com/q/l/?s={s}&f=sd2t2ohlcv&h&e=csv'
HISTORY_URL = 'https://stooq.com/q/d/l/?s={s}&i=d'
AGENT = 'InvestorAce research bot'
FRESH_DAYS, MIN_HISTORY = 7, 200
# Yahoo symbol -> Stooq symbol, one per market in the universe (US, DE, UK, NL, FR, ES, CA, HK, JP).
PROBES = {'ADBE': 'adbe.us', 'SAP.DE': 'sap.de', 'HSBA.L': 'hsba.uk', 'WKL.AS': 'wkl.nl', 'MC.PA': 'mc.fr',
          'ITX.MC': 'itx.es', 'SHOP.TO': 'shop.ca', '1211.HK': '1211.hk', '7203.T': '7203.jp'}


def parse_quote(text, today):
    """(ok, detail) from Stooq's quote CSV."""
    rows = list(csv.DictReader(io.StringIO(text or '')))
    if not rows:
        return False, 'empty response'
    row = rows[0]
    close, day = row.get('Close'), row.get('Date')
    try:
        close = float(close)
        day = date.fromisoformat(day)
    except (TypeError, ValueError):
        return False, f"no data ({','.join(f'{k}={v}' for k, v in row.items())[:80]})"
    if close <= 0:
        return False, f'close {close}'
    age = (today - day).days
    if age > FRESH_DAYS:
        return False, f'stale: {day.isoformat()} ({age} days)'
    return True, f'{close} on {day.isoformat()}'


def parse_history(text):
    """(ok, detail) from Stooq's daily history CSV."""
    rows = [r for r in csv.DictReader(io.StringIO(text or '')) if r.get('Close') not in (None, '')]
    if not rows:
        first = (text or '').strip().splitlines()[:1]
        return False, 'empty response' if not first else f'no rows ({first[0][:60]})'
    if len(rows) < MIN_HISTORY:
        return False, f'{len(rows)} rows'
    return True, f"{len(rows)} rows, {rows[0].get('Date')} to {rows[-1].get('Date')}"


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode('utf-8', 'replace'), None
    except Exception as exc:
        return None, f'{type(exc).__name__}: {str(exc)[:80]}'


def probe(get=fetch, today=None):
    today = today or datetime.now(timezone.utc).date()
    out = {}
    for yahoo, stooq in PROBES.items():
        qt, qerr = get(QUOTE_URL.format(s=stooq))
        ht, herr = get(HISTORY_URL.format(s=stooq))
        q_ok, q_detail = (False, qerr) if qerr else parse_quote(qt, today)
        h_ok, h_detail = (False, herr) if herr else parse_history(ht)
        out[yahoo] = dict(stooq=stooq, quote_ok=q_ok, quote=q_detail, history_ok=h_ok, history=h_detail,
                          passes=q_ok and h_ok)
    return dict(schema='stooq-probe-v1', run=today.isoformat(), markets=out,
                passed=[k for k, v in out.items() if v['passes']])


def report(r):
    n, ok = len(r['markets']), len(r['passed'])
    verdict = ('Stooq usable as backup for: ' + ', '.join(r['passed'])) if ok else 'Stooq NOT usable from GitHub runners.'
    lines = ['# Stooq probe', '', f"Run {r['run']}: {ok} of {n} markets pass. **{verdict}**", '',
             '| Yahoo | Stooq | Quote | History | Passes |', '|---|---|---|---|---|']
    for k, v in r['markets'].items():
        lines.append(f"| {k} | {v['stooq']} | {v['quote']} | {v['history']} | {'yes' if v['passes'] else 'no'} |")
    lines += ['', f'A market passes with a positive close at most {FRESH_DAYS} days old and at least {MIN_HISTORY} '
              'daily rows. Probe only; nothing in the model uses Stooq yet.']
    return '\n'.join(lines) + '\n'


def main():
    r = probe()
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
