"""Insider purchase paper watch: a forward log of opportunistic insider purchases (owner's decision, 27 Dec 2026: "yes,
follow them on paper ... not necessarily in stage 2, but on the NYSE or in the S&P 500").

Why only a log: in insider_study.py the rule fixed before the run (3+ insiders, stocks never in the S&P 500) failed at
60 and 126 sessions; opportunistic purchases in stocks ever in the S&P 500 were above their baseline in both halves
(+1.64% vs +0.84% at 60 sessions, +2.87% vs +1.72% at 126, t 4.1 / 4.0), but that group was found after the run.
Days after 27 Dec 2026 are data no study has seen. Paper only: never an order, no rule in InvestorAce reads this.

Every weekday after the close, Form 4 filings of the last LOOKBACK days (EDGAR daily form index) by companies that are
ever in the S&P 500 or listed on the NYSE are read. An entry is, exactly as in insider_study.py:
  an open-market purchase (code P, acquired) by an officer or director, $25,000 or more in one Form 4, by an insider
  who did NOT buy in the same calendar month in each of the three previous years ("opportunistic"; purchase history
  from the SEC Form 4 data sets, kept in insider-paper/history.json, plus the purchases this watch reads); the first
  such entry per company per 90 days
Since 28 Dec 2026 (owner's decision, not tested in advance) purchases of preferred stock, notes, bonds and warrants are
left out, unlike in insider_study.py, where they are 0.4-1.7% of the purchases: they say nothing about the common stock.
Entry at the open after the filing day. Outcomes as they mature: excess vs the S&P 500 at 60, 126, 252, 504, 756 and
1008 sessions, and the stage on the filing day (recorded, not a filter).
Fixed now, judged once 30 entries of stocks ever in the S&P 500 have 60 sessions: mean 60-session excess > 0 with
t >= 2.0 across entry-week means. 126 sessions is reported beside it.
"""
import json
import math
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et
import insider_study as ins
import pead_paper_watch as pw

ROOT = Path(__file__).resolve().parent
DIR = ROOT / 'insider-paper'
LOG = DIR / 'log.json'
HISTORY = DIR / 'history.json'
README = DIR / 'README.md'
ARCHIVE = 'https://www.sec.gov/Archives/{}'
LOOKBACK = 7
HORIZONS = (60, 126, 252, 504, 756, 1008)
JUDGE, MIN_MATURE, T_PASS = 60, 30, 2.0
NYSE_JUDGE = 252                     # sessions: the NYSE verdict (1 year)
HISTORY_YEARS = 4
LINE = re.compile(r'^4\s+.+?\s+(\d{1,10})\s+(\d{8})\s+(edgar/\S+\.txt)')
NOT_COMMON = re.compile(r'\b(?:preferred|preference|pfd|notes?|bonds?|debentures?|warrants?)\b', re.I)


def form4_paths(day, text=pw._text):
    """{path: cik} of Form 4 filings in the EDGAR daily index of `day` (each filing is listed under every filer)."""
    url = pw.INDEX_URL.format(y=day.year, q=(day.month - 1) // 3 + 1, d=day.strftime('%Y%m%d'))
    try:
        body = text(url)
    except Exception:                                      # noqa: BLE001 - weekends and holidays have no index
        return {}
    out = {}
    for m in map(LINE.match, body.splitlines()):
        if m:
            out.setdefault(m.group(3), set()).add(int(m.group(1)))
    return out


def _flag(node, tag):
    v = node.findtext(tag)
    return str(v).strip().lower() in ('1', 'true')


def parse_form4(body):
    """(issuer cik, [(owner cik, value, transaction date)]) for officer/director open-market purchases in one filing."""
    m = re.search(r'<ownershipDocument>.*?</ownershipDocument>', body, re.S)
    if not m:
        return None, []
    doc = ET.fromstring(m.group(0))
    if (doc.findtext('documentType') or '').strip() != '4':
        return None, []
    issuer = int((doc.findtext('issuer/issuerCik') or '0').strip() or 0)
    owners = []
    for o in doc.findall('reportingOwner'):
        rel = o.find('reportingOwnerRelationship')
        if rel is not None and (_flag(rel, 'isDirector') or _flag(rel, 'isOfficer')):
            owners.append(int((o.findtext('reportingOwnerId/rptOwnerCik') or '0').strip() or 0))
    value, day, sold, bought = 0.0, None, 0.0, 0.0
    for t in doc.findall('nonDerivativeTable/nonDerivativeTransaction'):
        if NOT_COMMON.search(t.findtext('securityTitle/value') or ''):      # BHM, 22 Dec 2026: preferred stock
            continue
        code = (t.findtext('transactionCoding/transactionCode') or '').strip()
        try:
            sh = float(t.findtext('transactionAmounts/transactionShares/value'))
        except (TypeError, ValueError):
            continue
        if code == 'S':                                  # open-market sale in the same filing
            sold += max(sh, 0.0)
            continue
        if code != 'P' or (t.findtext('transactionAmounts/transactionAcquiredDisposedCode/value') or '').strip() != 'A':
            continue
        try:
            px = float(t.findtext('transactionAmounts/transactionPricePerShare/value'))
        except (TypeError, ValueError):
            continue
        if sh > 0 and px > 0:
            value += sh * px
            bought = bought + sh if day else sh
            d = (t.findtext('transactionDate/value') or '').strip()[:10]
            day = min(day, d) if day else d
    if value <= 0:
        return issuer, []
    if sold:                                             # a sale and buy-back (CRH, 17 Dec 2026) is not a net purchase
        net = bought - sold
        if net <= 0:
            return issuer, []
        value *= net / bought
    return issuer, [(o, value, day) for o in owners if o]


def routine(history, owner, month):
    """True if the owner bought in this calendar month in each of the three previous years."""
    y, m = int(month[:4]), int(month[5:7])
    have = set(history.get(str(owner), []))
    return all(f'{y - k}-{m:02d}' in have for k in (1, 2, 3))


def refresh_history(hist, today, get=ins._bytes, sleep=time.sleep):
    """Add every quarter of the SEC data sets not read yet, from HISTORY_YEARS back; prune older months."""
    done = set(hist.get('quarters', []))
    owners = hist.setdefault('owners', {})
    for y in range(today.year - HISTORY_YEARS, today.year + 1):
        for q in range(1, 5):
            key = f'{y}q{q}'
            if key in done or pd.Timestamp(y, 3 * q, 1) + pd.offsets.MonthEnd(0) >= pd.Timestamp(today):
                continue
            try:
                p = ins.parse_quarter(get(ins.URL.format(y, q)))
            except Exception as e:                         # noqa: BLE001 - not published yet: tried again tomorrow
                print(f'insider data {key}: {e}', file=sys.stderr)
                continue
            when = p['tdate'].fillna(p['filed'])
            for o, d in zip(p['owner'], when):
                owners.setdefault(str(int(o)), []).append(f'{d.year}-{d.month:02d}')
            done.add(key)
            sleep(0.5)
    floor = f'{today.year - HISTORY_YEARS}-01'
    hist['owners'] = {o: sorted({m for m in ms if m >= floor}) for o, ms in owners.items()}
    hist['owners'] = {o: ms for o, ms in hist['owners'].items() if ms}
    hist['quarters'] = sorted(done)
    return hist


def dump_history(hist):
    """One owner per line, so a day's additions are a small diff in git."""
    rows = [f'  {json.dumps(o)}: {json.dumps(ms)}' for o, ms in sorted(hist.get('owners', {}).items())]
    return ('{\n  "quarters": ' + json.dumps(hist.get('quarters', [])) + ',\n  "owners": {\n'
            + ',\n'.join('  ' + r for r in rows) + '\n  }\n}\n')


def weekly_stage(close):
    """Weinstein stage from completed weekly closes: 40-week SMA, slope vs 4 weeks earlier (the card method).

    The week of the last bar counts as completed only if that bar is a Friday. Returns (stage, close, sma40, week)."""
    wk = close.resample('W-FRI').last().dropna()
    if len(close) and close.index[-1].weekday() != 4:
        wk = wk[wk.index < close.index[-1]]
    if len(wk) < 44:
        return None
    sma, sma4 = wk.iloc[-40:].mean(), wk.iloc[-44:-4].mean()
    px = wk.iloc[-1]
    rising = sma > sma4
    stage = (2 if rising else 1) if px > sma else (3 if rising else 4)
    return int(stage), float(px), float(sma), str(wk.index[-1].date())


def update(entry, f, idx):
    f = f.dropna(subset=['Open', 'Close'])
    ws = weekly_stage(f['Close'])
    if ws:
        entry['weekly_stage'] = dict(zip(('stage', 'close', 'sma40', 'week'), ws))
    dates = f.index
    i = int(dates.searchsorted(pd.Timestamp(entry['filed'])))
    if i + 1 >= len(dates):
        return entry
    o, c = f['Open'].to_numpy(float), f['Close'].to_numpy(float)
    ix = idx.reindex(dates)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    n, e = len(c), i + 1

    def excess(j):
        return float((c[j] / o[e] - 1) - (ic[j] / io[e] - 1))
    entry['entry_date'], entry['entry_open'] = str(dates[e].date()), float(o[e])
    if 'stage' not in entry and i >= 220:
        st = et.stage_of(c)[i]
        entry['stage'] = None if np.isnan(st) else int(st)
    entry['latest'] = {'date': str(dates[-1].date()), 'close': float(c[-1]), 'excess': excess(n - 1)}
    out = entry.setdefault('outcomes', {})
    for h in HORIZONS:
        if i + h < n:
            out[str(h)] = excess(i + h)
    return entry


def verdict(entries, h=JUDGE, group='sp'):
    rows = [e for e in entries if group in e['groups'] and str(h) in e.get('outcomes', {})]
    res = {'matured': len(rows), 'needed': MIN_MATURE, 'horizon': h}
    if not rows:
        return res
    x = pd.Series([e['outcomes'][str(h)] for e in rows], index=pd.DatetimeIndex([e['entry_date'] for e in rows]))
    res['mean'] = float(x.mean())
    w = x.groupby(x.index.to_period('W')).mean()
    if len(w) > 2 and w.std(ddof=1) > 0:
        res['t'] = float(w.mean() / (w.std(ddof=1) / math.sqrt(len(w))))
    if len(rows) >= MIN_MATURE:
        res['passes'] = bool(res['mean'] > 0 and res.get('t', 0) >= T_PASS)
    return res


def _nyse_line(log):
    v, i = log.get('verdict_nyse', {}), log.get('verdict_nyse_60', {})
    return (f'NYSE verdict (1 year vs the S&P 500, mean > 0 and t ≥ {T_PASS}): {v.get("matured", 0)} of '
            f'{v.get("needed", MIN_MATURE)} matured'
            + (f'; mean {v["mean"] * 100:+.2f}%' if 'mean' in v else '') + (f', t {v["t"]:.1f}' if 't' in v else '')
            + (f' — **{"passes" if v["passes"] else "does not pass"}**' if 'passes' in v else '')
            + f'. For information, NYSE at 60 sessions: {i.get("matured", 0)} matured'
            + (f', mean {i["mean"] * 100:+.2f}%' if 'mean' in i else '') + '.')


def readme(log):
    v = log['verdict']
    lines = ['# InvestorAce™ — insider purchase paper watch', '',
             'Forward log of opportunistic insider purchases ($25k+ open-market buys by officers and directors who do '
             'not buy in the same month every year) at companies ever in the S&P 500 or listed on the NYSE '
             '(insider_paper_watch.py). Paper only, never an order. Excess = return minus the S&P 500 from the entry '
             'open.', '',
             f'Updated {log["updated"]}. Entries: {len(log["entries"])}. S&P 500 entries with 60 sessions: '
             f'{v["matured"]} of {v["needed"]} needed for the verdict'
             + (f'; mean {v["mean"] * 100:+.2f}%' if 'mean' in v else '') + (f', t {v["t"]:.1f}' if 't' in v else '')
             + (f' — **{"passes" if v["passes"] else "does not pass"}**' if 'passes' in v else '') + '.', '',
             _nyse_line(log), '',
             '| Stock | Groups | Filed | Insiders | Value | Stage | Entry | Latest excess | 60 d | 126 d | 1 y | 3 y |',
             '|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|']
    for e in sorted(log['entries'], key=lambda e: e['filed'], reverse=True):
        out, lat = e.get('outcomes', {}), e.get('latest', {})

        def cell(k):
            return '' if k not in out else f'{out[k] * 100:+.1f}%'
        lines.append(f'| {e["ticker"]} | {", ".join(e["groups"])} | {e["filed"]} | {len(e["owners"])} | '
                     f'${e["value"] / 1e3:,.0f}k | {e.get("stage") or ""} | {e.get("entry_date", "")} '
                     f'{"" if "entry_open" not in e else format(e["entry_open"], ".2f")} | '
                     f'{"" if not lat else format(lat["excess"] * 100, "+.1f") + "%"} | {cell("60")} | {cell("126")} | '
                     f'{cell("252")} | {cell("756")} |')
    return '\n'.join(lines) + '\n'


def run(today=None, get=et._get, text=pw._text, fetch_prices=pw.prices, members=None, get_bytes=ins._bytes):
    import panic_backtest as pb
    today = today or datetime.now(timezone.utc).date()
    log = json.loads(LOG.read_text()) if LOG.exists() else {'entries': [], 'checked': {}}
    hist = json.loads(HISTORY.read_text()) if HISTORY.exists() else {}
    hist = refresh_history(hist, today, get_bytes)
    data = get(et.TICKERS_URL)['data']
    pairs = et.universe(data)
    ticker_of = {c: t for t, c in pairs}
    nyse = {t for _, _, t, x in data if x == 'NYSE'}
    rows = members if members is not None else pb.fetch_members()
    ever = {pb.yahoo(t) for _, mem in rows for t in mem}

    def groups(t):
        return (['sp'] if t in ever else []) + (['nyse'] if t in nyse else [])
    target = {c for c, t in ticker_of.items() if groups(t)}
    found = []
    for k in range(LOOKBACK, -1, -1):
        day = today - timedelta(days=k)
        if day.weekday() >= 5:
            continue
        for path, ciks in sorted(form4_paths(day, text).items()):
            if path in log['checked'] or not (ciks & target):
                continue
            try:
                issuer, buys = parse_form4(text(ARCHIVE.format(path)))
            except Exception:                              # noqa: BLE001 - read again on the next run
                continue
            time.sleep(1 / et.SEC_RATE)
            log['checked'][path] = day.isoformat()
            for owner, value, tday in buys:
                month = (tday or day.isoformat())[:7]
                hist.setdefault('owners', {}).setdefault(str(owner), [])
                is_routine = routine(hist['owners'], owner, month)
                if month not in hist['owners'][str(owner)]:
                    hist['owners'][str(owner)].append(month)
                if issuer in ticker_of and issuer in target and value >= ins.MIN_VALUE and not is_routine:
                    found.append((ticker_of[issuer], day.isoformat(), owner, value, path))
    for t, filed, owner, value, path in sorted(found, key=lambda x: x[1]):
        same = [e for e in log['entries'] if e['ticker'] == t]
        last = max((e['filed'] for e in same), default=None)
        if last and (pd.Timestamp(filed) - pd.Timestamp(last)).days < ins.GAP_DAYS:
            if last == filed:                              # the same day: one entry, more insiders
                e = next(e for e in same if e['filed'] == filed)
                if owner not in e['owners']:
                    e['owners'].append(owner)
                if path not in e.setdefault('filings', []):   # a joint filing lists the same shares once per owner
                    e['filings'].append(path)
                    e['value'] += value
            continue
        log['entries'].append({'ticker': t, 'groups': groups(t), 'filed': filed, 'owners': [owner], 'value': value,
                               'filings': [path]})
    open_entries = [e for e in log['entries'] if not all(str(h) in e.get('outcomes', {}) for h in HORIZONS)]
    if open_entries:
        start = min(pd.Timestamp(e['filed']) for e in open_entries) - pd.Timedelta(days=420)
        px = fetch_prices({e['ticker'] for e in open_entries} | {'^GSPC'}, str(start.date()))
        idx = px.get('^GSPC')
        for _ in range(3):                                 # yfinance's cache can be locked by its own threads
            if idx is not None and not idx.empty:
                break
            time.sleep(5)
            idx = fetch_prices({'^GSPC'}, str(start.date())).get('^GSPC')
        if idx is None or idx.empty:
            raise SystemExit('no ^GSPC prices from Yahoo')
        for e in open_entries:
            if e['ticker'] in px:
                update(e, px[e['ticker']], idx)
        log['updated'] = str(idx.index[-1].date())
    else:
        log['updated'] = today.isoformat()
    cutoff = (today - timedelta(days=30)).isoformat()
    log['checked'] = {k: v for k, v in log['checked'].items() if v >= cutoff}
    log['verdict'] = verdict(log['entries'])
    log['verdict_126'] = verdict(log['entries'], 126)
    # NYSE (owner, 27 Dec 2026; fixed before any NYSE entry has matured): the backtest's NYSE gap was +1.7% to +4.5%
    # at 1-4 years vs NYSE stocks bought the same month. Judged at 1 year vs the S&P 500, which is stricter: the
    # backtest's NYSE median trailed the index.
    log['verdict_nyse'] = verdict(log['entries'], NYSE_JUDGE, 'nyse')
    log['verdict_nyse_60'] = verdict(log['entries'], JUDGE, 'nyse')
    DIR.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(log, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    HISTORY.write_text(dump_history(hist), encoding='utf-8')
    README.write_text(readme(log), encoding='utf-8')
    return log


def main():
    log = run()
    print(readme(log))


if __name__ == '__main__':
    main()
