"""Paper bot: the 20 largest Nasdaq-100 stocks, only those in stage 2. Paper only, never an order.

Owner's request, 26 Dec 2026: "Hagamos un bot con las 20 mayores del nasdaq en fase 2", both variants side by side
("Los dos en paralelo"). Not tested in advance / manual decision: in nasdaq_stage2_backtest.py neither variant passed
the rule fixed before the run (2004-10 to 2026-12, growth of 1: B top 20 x38.7, C x11.6, D x27.7, QQQ x22.4;
2004-2019 alone: B x8.41, C x3.19, D x5.29). It changes no score, no trading rule and no portfolio.

Books, each 100,000 at the close of INCEPTION's session, replayed from daily closes on every run:
  C   the top 20 by index weight, a name not in stage 2 has its weight in cash (T-bill)
  D   the top 20, only the stage-2 names, sharing 100% by their index weights (cash only if none qualifies)
  B   reference: the top 20 by index weight, no filter
  QQQ reference: the fund
Rules are the backtest's (same functions): stage 2 = close above the 40-week average of completed weekly closes and
that average above its value 4 weeks earlier; index weights move with prices between two lists; rebalance on the
first session of each month and the first session after a new list's date; 0.1% of the money moved; adjusted closes.

Universe: QQQ's 20 largest holdings from its quarterly N-PORT filing at the SEC (research/nasdaq100_top20.json). On
each run the bot looks for a newer filing; a holding whose CUSIP is not in research/qqq_cusips.json is reported as
unmapped (the list is then not added until the map is updated), so a newcomer is never dropped silently.

Usage: python nasdaq_stage2_bot.py [--out stage2-bot] [--no-refresh]
"""
from __future__ import annotations

import argparse
import json
import math
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

import nasdaq_stage2_backtest as ns

ROOT = Path(__file__).resolve().parent
INCEPTION = '2026-12-24'
START_EQUITY = 100_000.0
UA = 'InvestorAce research bot research@example.com'
QQQ_CIK = '0001067839'
CUSIPS = ROOT / 'research' / 'qqq_cusips.json'
BOOKS = {'C': 'Top 20, stage 2 only, rest in cash', 'D': 'Top 20, stage 2 only, renormalised',
         'B': 'Reference: top 20 by index weight', 'A': 'Reference: QQQ'}


def fetch(url, limit=30_000_000):
    with urlopen(Request(url, headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=60) as r:
        body = r.read(limit + 1)
    if len(body) > limit or not body:
        raise ValueError('empty or oversized source')
    return body


def top20_from_nport(xml_bytes, cusips):
    """(rows [[ticker, pct]], unmapped [(name, cusip, pct)]) for the 20 largest equity holdings."""
    root = ET.fromstring(xml_bytes)
    ns_ = {'n': root.tag.split('}')[0][1:]} if root.tag.startswith('{') else {'n': ''}
    q = (lambda p: p.replace('n:', '')) if not ns_['n'] else (lambda p: p)
    rows = []
    for s in root.iter(f"{{{ns_['n']}}}invstOrSec" if ns_['n'] else 'invstOrSec'):
        if (s.findtext(q('n:assetCat'), namespaces=ns_) or '') not in ('EC', 'EP'):
            continue
        rows.append((float(s.findtext(q('n:pctVal'), namespaces=ns_) or 0), s.findtext(q('n:name'), namespaces=ns_) or '',
                     s.findtext(q('n:cusip'), namespaces=ns_) or ''))
    rows.sort(reverse=True)
    mapped, unmapped = {}, []
    for pct, name, cusip in rows[:20]:
        t = cusips.get(cusip)
        if t:
            mapped[t] = mapped.get(t, 0) + pct
        else:
            unmapped.append((name, cusip, round(pct, 4)))
    return [[t, round(p, 4)] for t, p in sorted(mapped.items(), key=lambda kv: -kv[1])], unmapped


def refresh(weights_path=ns.WEIGHTS):
    """Add QQQ's newest quarterly list if the SEC has one we do not hold. Returns a status dict."""
    d = json.loads(weights_path.read_text())
    have = max(d['snapshots'])
    url = (f'https://efts.sec.gov/LATEST/search-index?ciks={QQQ_CIK}&forms=NPORT-P&dateRange=custom'
           f'&startdt={have}&enddt=2100-01-01')
    hits = json.loads(fetch(url))['hits']['hits']
    new = sorted({(h['_source']['period_ending'], h['_id'].split(':')[0]) for h in hits
                  if h['_id'].endswith(':primary_doc.xml') and h['_source'].get('period_ending', '') > have})
    if not new:
        return dict(latest_list=have, added=None, unmapped=[])
    period, acc = new[-1]
    xml = fetch(f"https://www.sec.gov/Archives/edgar/data/{int(QQQ_CIK)}/{acc.replace('-', '')}/primary_doc.xml")
    rows, unmapped = top20_from_nport(xml, json.loads(CUSIPS.read_text()))
    if unmapped:
        return dict(latest_list=have, added=None, unmapped=unmapped, pending=period)
    d['snapshots'][period] = rows
    d['snapshots'] = dict(sorted(d['snapshots'].items()))
    weights_path.write_text(json.dumps(d, indent=1) + '\n')
    return dict(latest_list=period, added=period, unmapped=[])


def replay(close, cash_rate, snaps, start):
    """Daily replay of every book from `start`; returns the books with equity, holdings and the rebalance log."""
    days = close.loc[start:].index
    rets = close.pct_change()
    out = {}
    for v in BOOKS:
        eq, w, last, log, curve = START_EQUITY, {}, None, [], []
        for i, d in enumerate(days):
            cur = [s for s in sorted(snaps) if s < d][-1]
            if i == 0 or d.month != days[i - 1].month or cur != last:
                snap = snaps[cur]
                st = ns.stage2_flags(close[[t for t in snap if t in close.columns]], d) if v != 'A' else {}
                new = ns.targets(v, d, snap, None, close, dict(st), snap_day=cur)
                moved = sum(abs(new.get(k, 0) - w.get(k, 0)) for k in set(w) | set(new))
                eq *= 1 - ns.COST * moved
                if new.keys() != w.keys() or i == 0:
                    log.append(dict(date=str(d.date()), list=str(cur.date()), buy=sorted(set(new) - set(w)),
                                    sell=sorted(set(w) - set(new)), cash=round(1 - sum(new.values()), 4)))
                w, last = new, cur
            curve.append((str(d.date()), round(eq, 2)))
            if i + 1 < len(days):
                nxt = days[i + 1]
                r = sum(wt * (0.0 if math.isnan(rets.at[nxt, k]) else rets.at[nxt, k]) for k, wt in w.items())
                rc = cash_rate.asof(d)
                r += (1 - sum(w.values())) * (0.0 if math.isnan(rc) else rc / 100 * (nxt - d).days / 365)
                eq *= 1 + r
                w = {k: wt * (1 + (0.0 if math.isnan(rets.at[nxt, k]) else rets.at[nxt, k])) / (1 + r) for k, wt in w.items()}
        out[v] = dict(name=BOOKS[v], equity=round(eq, 2), return_pct=round((eq / START_EQUITY - 1) * 100, 2),
                      holdings={k: round(x, 4) for k, x in sorted(w.items(), key=lambda kv: -kv[1])},
                      cash=round(1 - sum(w.values()), 4), changes=log, curve=curve)
    return out


def report(state):
    b = state['books']
    lines = [f"# InvestorAce™ stage-2 bot, Nasdaq-100 top 20 (paper only) - {state['asof']}", '',
             'Not tested in advance / manual decision (owner, 26 Dec 2026). Neither variant passed the backtest rule; '
             'see backtests/nasdaq_stage2.md. No order is ever sent.', '',
             f"Started {state['inception']} with 100,000 per book. Index list: QQQ holdings of {state['list']}.", '',
             '| Book | Value | Since start | Cash |', '|---|---|---|---|']
    for v in BOOKS:
        lines.append(f"| {v} {b[v]['name']} | {b[v]['equity']:,.0f} | {b[v]['return_pct']:+.2f}% | {b[v]['cash']*100:.0f}% |")
    lines += ['', f"In stage 2 now: {', '.join(state['stage2']) or 'none'}.",
              f"Not in stage 2: {', '.join(state['not_stage2']) or 'none'}.", '', 'D holdings (C holds the same names at index weight, the rest in cash):', '']
    lines += [f'- {t} {x*100:.1f}%' for t, x in b['D']['holdings'].items()]
    if state['refresh'].get('unmapped'):
        lines += ['', f"New QQQ list of {state['refresh'].get('pending')} not used yet: unmapped holdings "
                  + ', '.join(f'{n} ({c})' for n, c, _ in state['refresh']['unmapped'])
                  + '. Add their CUSIPs to research/qqq_cusips.json.']
    last = b['D']['changes'][-1] if b['D']['changes'] else None
    if last:
        lines += ['', f"Last change in D ({last['date']}): buy {', '.join(last['buy']) or '-'}; sell {', '.join(last['sell']) or '-'}."]
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='stage2-bot')
    ap.add_argument('--no-refresh', action='store_true')
    a = ap.parse_args(argv)
    status = {'latest_list': None, 'added': None, 'unmapped': []}
    if not a.no_refresh:
        try:
            status = refresh()
        except Exception as e:  # the SEC being down must not stop the books
            status['error'] = f'{type(e).__name__}: {e}'
    import yfinance as yf
    snaps = ns.load_snapshots()
    tickers = sorted({t for s in list(snaps.values())[-3:] for t in s if not t.startswith('X:')}) + ['QQQ']
    adj = yf.download(tickers + ['^IRX'], start='2025-06-01', auto_adjust=False, progress=False, threads=True)['Adj Close']
    close = adj[[t for t in tickers if t in adj.columns]].dropna(subset=['QQQ'])
    cash = adj['^IRX'].ffill()
    ns.BENCH = 'QQQ'
    close = ns.with_proxies(close, {k: v for k, v in snaps.items() if k >= max(snaps) - pd.Timedelta(days=200)})
    start = close.loc[INCEPTION:].index[0]
    books = replay(close, cash, snaps, start)
    d = close.index[-1]
    cur = [s for s in sorted(snaps) if s < d][-1]
    st = ns.stage2_flags(close[[t for t in snaps[cur] if t in close.columns]], d)
    state = dict(asof=str(d.date()), generated=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
                 inception=str(start.date()), list=str(cur.date()), refresh=status,
                 stage2=sorted(t for t, f in st.items() if f), not_stage2=sorted(t for t, f in st.items() if not f),
                 books=books, decision='not tested in advance / manual decision (owner, 26 Dec 2026)')
    out = ROOT / a.out
    out.mkdir(exist_ok=True)
    (out / 'latest.json').write_text(json.dumps(state, indent=1) + '\n')
    (out / 'latest.md').write_text(report(state))
    with open(out / 'log.jsonl', 'a') as f:
        f.write(json.dumps(dict(asof=state['asof'], list=state['list'], stage2=state['stage2'],
                                equity={v: books[v]['equity'] for v in BOOKS})) + '\n')
    print(report(state))


if __name__ == '__main__':
    main()
