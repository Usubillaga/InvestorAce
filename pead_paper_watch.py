"""PEAD paper watch: a forward log of the post-earnings-drift signal in stage 2 (owner's decision, 27 Dec 2026: "yes,
follow the PEAD signals on paper").

Why only a log: in edge_trio_study.py the signal passed only inside stage 2 on stocks never in the S&P 500 (+0.34% vs
-0.15% on stage-2 days over 20 sessions, t 2.5), one of nine tests, hit rate 49%, negative at 60 sessions. Days after
26 Dec 2026 are data no study has seen. Paper only: never an order, no rule in InvestorAce reads this.

Every weekday after the close, for earnings 8-Ks (item 2.02) filed in the last LOOKBACK days by companies in the
studies' universe (NYSE and Nasdaq, SEC ticker file), exactly the study's rule:
  d0      first session on or after the filing day; R = d0 + 1
  signal  close(R) / close(d0 - 1) - 1 minus the S&P 500 over the same sessions >= +5%, volume >= 2x its 20-session
          mean on d0 or R, close >= $5, 20-session dollar volume >= $1M, and stage 2 on R (above a rising SMA 200,
          slope over 20 sessions)
  entry   the open after R ("react"); "confirmed" if the next session still closes >= +5% above the S&P 500 from
          close(d0 - 1), with its own entry at the open after that session (pead_hold_study.py measures both)
Outcomes as they mature: excess vs the S&P 500 at 20, 60, 126 and 252 sessions after R, and at the first close below
the SMA 50 and below the SMA 200.

Fixed now, judged once 30 entries of stocks never in the S&P 500 have 20 sessions: mean 20-session excess > 0 with
t >= 2.0 across entry-week means. The study's stage-2 baseline was -0.15%, so 0 is the stricter bar.
"""
import json
import math
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et

ROOT = Path(__file__).resolve().parent
DIR = ROOT / 'pead-paper'
LOG = DIR / 'log.json'
README = DIR / 'README.md'
INDEX_URL = 'https://www.sec.gov/Archives/edgar/daily-index/{y}/QTR{q}/form.{d}.idx'
LOOKBACK = 14
HORIZONS = (20, 60, 126, 252)
JUDGE, MIN_MATURE, T_PASS = 20, 30, 2.0
LINE = re.compile(r'^(8-K)\s+.+?\s+(\d{1,10})\s+(\d{8})\s+edgar/')


def _text(url):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': et.AGENT, 'Accept-Encoding': 'identity'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode('latin-1')


def eightk_ciks(day, text=_text):
    """CIKs with an 8-K in the EDGAR daily form index of `day` (empty on a day without an index)."""
    url = INDEX_URL.format(y=day.year, q=(day.month - 1) // 3 + 1, d=day.strftime('%Y%m%d'))
    try:
        body = text(url)
    except Exception:                                      # noqa: BLE001 - weekends and holidays have no index
        return set()
    return {int(m.group(2)) for m in map(LINE.match, body.splitlines()) if m}


def earnings_8k(cik, day, get=et._get):
    """True if the company filed an earnings 8-K (item 2.02) on `day` (ISO), from its SEC submissions."""
    sub = get(et.SUBMISSIONS.format(f'CIK{cik:010d}.json'))
    return day in et.earnings_dates(sub.get('filings', {}).get('recent', {}))


def prices(tickers, start):
    """{ticker: daily OHLCV frame} from Yahoo, adjusted, from `start`."""
    import yfinance as yf
    out = {}
    tickers = sorted(set(tickers))
    for i in range(0, len(tickers), 80):
        batch = tickers[i:i + 80]
        raw = yf.download(batch, start=start, auto_adjust=True, progress=False, threads=True, group_by='ticker')
        if raw is None or not len(raw):
            continue
        for t in batch:
            try:
                f = raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw
            except KeyError:
                continue
            f = f[['Open', 'High', 'Low', 'Close', 'Volume']].astype(float).dropna(subset=['Close'])
            if len(f):
                f.index = f.index.tz_localize(None) if f.index.tz is not None else f.index
                out[t] = f
        time.sleep(1)
    return out


def check(f, idx, filing):
    """('pending'|'none'|'signal', details) for one earnings filing day of one stock."""
    f = f.dropna(subset=['Open', 'Close'])
    dates = f.index
    d0 = int(dates.searchsorted(pd.Timestamp(filing)))
    if d0 + 1 >= len(dates):
        return 'pending', {}
    if d0 < 260:
        return 'none', {'why': 'history too short'}
    ic = idx['Close'].reindex(dates).to_numpy(float)
    c, v = f['Close'].to_numpy(float), f['Volume'].to_numpy(float)
    R = d0 + 1
    v20 = pd.Series(v).shift(1).rolling(20, min_periods=20).mean().to_numpy()
    react = (c[R] / c[d0 - 1] - 1) - (ic[R] / ic[d0 - 1] - 1)
    loud = v20[d0] > 0 and max(v[d0], v[R]) >= 2 * v20[d0]
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    stage = et.stage_of(c)[R]
    info = {'react': float(react), 'stage': None if np.isnan(stage) else int(stage),
            'reaction_day': str(dates[R].date()), 'close_before': float(c[d0 - 1]), 'close_r': float(c[R])}
    ok = (np.isfinite(react) and react >= 0.05 and loud and c[R] >= et.MIN_PRICE
          and dollar[R] >= et.MIN_DOLLAR_VOL and stage == 2)
    return ('signal' if ok else 'none'), info


def update(entry, f, idx):
    """Fill in entry prices, the confirmation and every outcome that has matured."""
    f = f.dropna(subset=['Open', 'Close'])
    dates = f.index
    R = int(dates.searchsorted(pd.Timestamp(entry['reaction_day'])))
    if R >= len(dates) or str(dates[R].date()) != entry['reaction_day']:
        return entry
    o, c = f['Open'].to_numpy(float), f['Close'].to_numpy(float)
    ix = idx.reindex(dates)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    d0 = R - 1
    n = len(c)

    def excess(i_entry, j):
        return float((c[j] / o[i_entry] - 1) - (ic[j] / io[i_entry] - 1))
    if R + 1 < n:
        entry['entry_date'], entry['entry_open'] = str(dates[R + 1].date()), float(o[R + 1])
        entry['latest'] = {'date': str(dates[-1].date()), 'close': float(c[-1]), 'excess': excess(R + 1, n - 1)}
        conf = (c[R + 1] / c[d0 - 1] - 1) - (ic[R + 1] / ic[d0 - 1] - 1)
        entry['confirmed'] = bool(conf >= 0.05)
        if entry['confirmed'] and R + 2 < n:
            entry['confirm_entry_date'], entry['confirm_entry_open'] = str(dates[R + 2].date()), float(o[R + 2])
    out = entry.setdefault('outcomes', {})
    for h in HORIZONS:
        if R + h < n and R + 1 < n:
            out[str(h)] = excess(R + 1, R + h)
    s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
    s200 = pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    for name, sma in (('sma50', s50), ('sma200', s200)):
        if name in out or R + 1 >= n:
            continue
        below = np.flatnonzero(c[R + 1:] < sma[R + 1:])
        if len(below):
            j = R + 1 + int(below[0])
            out[name] = {'excess': excess(R + 1, j), 'sessions': j - R, 'date': str(dates[j].date())}
    return entry


def verdict(entries):
    rows = [e for e in entries if e['group'] == 'never' and str(JUDGE) in e.get('outcomes', {})]
    res = {'matured': len(rows), 'needed': MIN_MATURE}
    if not rows:
        return res
    x = pd.Series([e['outcomes'][str(JUDGE)] for e in rows],
                  index=pd.DatetimeIndex([e['entry_date'] for e in rows]))
    res['mean'] = float(x.mean())
    w = x.groupby(x.index.to_period('W')).mean()
    if len(w) > 2 and w.std(ddof=1) > 0:
        res['t'] = float(w.mean() / (w.std(ddof=1) / math.sqrt(len(w))))
    if len(rows) >= MIN_MATURE:
        res['passes'] = bool(res['mean'] > 0 and res.get('t', 0) >= T_PASS)
    return res


def readme(log):
    v = log['verdict']
    lines = ['# InvestorAce™ — PEAD paper watch', '',
             'Forward log of the post-earnings-drift signal in stage 2 (reaction ≥ +5% vs the S&P 500 with 2× volume, '
             'pead_paper_watch.py). Paper only, never an order. Excess = return minus the S&P 500 from the entry open.',
             '', f'Updated {log["updated"]}. Entries: {len(log["entries"])}. Never in the S&P 500 with 20 sessions: '
             f'{v["matured"]} of {v["needed"]} needed for the verdict'
             + (f'; mean {v["mean"] * 100:+.2f}%' if 'mean' in v else '')
             + (f', t {v["t"]:.1f}' if 't' in v else '')
             + (f' — **{"passes" if v["passes"] else "does not pass"}**' if 'passes' in v else '') + '.', '',
             '| Stock | Group | Filed | Reaction | Confirmed | Entry | Latest excess | 20 d | 60 d | < SMA 50 |',
             '|---|---|---|---:|---|---|---:|---:|---:|---:|']
    for e in sorted(log['entries'], key=lambda e: e['filing'], reverse=True):
        out = e.get('outcomes', {})
        lat = e.get('latest', {})

        def cell(k):
            return '' if k not in out else f'{out[k] * 100:+.1f}%'
        s50 = out.get('sma50')
        lines.append(f'| {e["ticker"]} | {e["group"]} | {e["filing"]} | {e["react"] * 100:+.1f}% | '
                     f'{"yes" if e.get("confirmed") else ("no" if "confirmed" in e else "")} | '
                     f'{e.get("entry_date", "")} {"" if "entry_open" not in e else format(e["entry_open"], ".2f")} | '
                     f'{"" if not lat else format(lat["excess"] * 100, "+.1f") + "%"} | {cell("20")} | {cell("60")} | '
                     f'{"" if not s50 else format(s50["excess"] * 100, "+.1f") + "% (" + str(s50["sessions"]) + " d)"} |')
    return '\n'.join(lines) + '\n'


def run(today=None, get=et._get, text=_text, fetch_prices=prices, members=None):
    import panic_backtest as pb
    today = today or datetime.now(timezone.utc).date()
    log = json.loads(LOG.read_text()) if LOG.exists() else {'entries': [], 'checked': {}}
    pairs = et.universe(get(et.TICKERS_URL)['data'])
    ticker_of = {c: t for t, c in pairs}
    rows = members if members is not None else pb.fetch_members()
    ever = {pb.yahoo(t) for _, mem in rows for t in mem}
    pending = []
    for k in range(LOOKBACK, -1, -1):
        day = today - timedelta(days=k)
        if day.weekday() >= 5:
            continue
        iso = day.isoformat()
        for cik in sorted(eightk_ciks(day, text) & set(ticker_of)):
            key = f'{ticker_of[cik]}|{iso}'
            if log['checked'].get(key) in ('none', 'signal', 'no-earnings'):
                continue
            try:
                ok = earnings_8k(cik, iso, get)
            except Exception:                              # noqa: BLE001 - retried on the next run
                continue
            time.sleep(1 / et.SEC_RATE)
            if not ok:
                log['checked'][key] = 'no-earnings'
                continue
            pending.append((ticker_of[cik], iso, key))
    open_entries = [e for e in log['entries'] if not all(str(h) in e.get('outcomes', {}) for h in HORIZONS)]
    need = {t for t, _, _ in pending} | {e['ticker'] for e in open_entries} | {'^GSPC'}
    px = fetch_prices(need, str(today - timedelta(days=420)))
    idx = px.get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo')
    for t, iso, key in pending:
        if t not in px:
            continue
        state, info = check(px[t], idx, iso)
        log['checked'][key] = state
        if state == 'signal':
            log['entries'].append({'ticker': t, 'group': 'ever' if t in ever else 'never', 'filing': iso, **info})
    for e in log['entries']:
        if e['ticker'] in px:
            update(e, px[e['ticker']], idx)
    cutoff = (today - timedelta(days=60)).isoformat()
    log['checked'] = {k: v for k, v in log['checked'].items() if k.split('|')[1] >= cutoff}
    log['updated'] = str(idx.index[-1].date())
    log['verdict'] = verdict(log['entries'])
    DIR.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(log, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    README.write_text(readme(log), encoding='utf-8')
    return log


def main():
    log = run()
    print(readme(log))
    print(f'{sum(1 for v in log["checked"].values() if v == "signal")} signals in the window', file=sys.stderr)


if __name__ == '__main__':
    main()
