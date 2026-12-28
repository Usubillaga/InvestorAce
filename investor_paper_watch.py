"""Famous-investor paper watch: a forward log of the 10 stocks most bought by the 30 investors of investor_buys_study.py
(owner, 28 Dec 2026: yes, with t >= 1.5 as the bar).

Why only a log: with the bar fixed before the study (t >= 2.5) this group failed (+2.8% vs the S&P 500 after 126
sessions, t 1.8; +6.4% after 252, t 2.3). The owner lowered the bar to t >= 1.5 AFTER seeing that, and the 30 names were
picked with hindsight, so only days after 28 Dec 2026 can tell. Paper only: never an order, no rule in InvestorAce
reads this.

Every week: if the SEC has published a new Form 13F data set with a new quarter, the 10 stocks bought by most of the 30
(at least 2 buyers; ties: larger summed share of the lists), less than 10% above the average price of the quarter in
which they bought, NYSE/Nasdaq, $5+, $10M+ a day, become one basket, entered at the next open. Difference from the study:
the data set comes out some weeks after the 47 days the study waits; the first basket (30 Sep 2026) starts on 29 Dec 2026.
Outcomes: excess vs the S&P 500 at 63, 126 and 252 sessions. Fixed now, judged once 8 baskets have 126 sessions: mean
basket excess above zero with t >= 1.5.
"""
import json
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import edge_trio_study as et
import investor_buys_study as iv
import pead_paper_watch as pw

DIR = Path(__file__).resolve().parent / 'investor-paper'
LOG, README = DIR / 'log.json', DIR / 'README.md'
HORIZONS, JUDGE, NEEDED, T_PASS, MAX_GAIN = (63, 126, 252), 126, 8, 1.5, 0.10


def last_sets(n=2):
    """The newest 13F data sets, oldest first (the page lists the newest first)."""
    return iv.links(iv.PAGE_13F, 'form13f')[:n][::-1]


def load(urls):
    ciks = {c for v in iv.NAMED.values() for c in v}
    parts = []
    for u in urls:
        t = iv.lists(iv._get(u))
        parts.append(iv.final_lists(t[t['cik'].isin(ciks)]))
    t = pd.concat(parts, ignore_index=True).drop_duplicates(['cik', 'period', 'cusip'], keep='last')
    ftd = {}
    for u in iv.links(iv.PAGE_FTD, 'cnsfails'):
        m = re.search(r'cnsfails(\d{4})(\d{2})([ab])', u)
        if m:
            ftd[''.join(m.groups())] = u
    data = et._get(et.TICKERS_URL)['data']
    t['t'] = t['cusip'].map(iv.cusip_map((iv._get(ftd[k]) for k in sorted(ftd)[-8:]), data))
    return t


def pick(t, prices):
    """The basket of the newest quarter: [{ticker, buyers, who, avg, gain}]."""
    b = iv.purchases(t, prices)
    b = b[(b['period'] == t['period'].max()) & b['who'].isin(iv.NAMED)]
    g = iv.most(b).merge(prices[prices['liquid']], on=['period', 't'])
    g = g[g['now'] <= MAX_GAIN].head(iv.TOP)
    return [{'ticker': r.t, 'buyers': int(r.buyers), 'who': sorted(b.loc[b['t'] == r.t, 'who']), 'avg': float(r.avg),
             'gain': float(r.now)} for r in g.itertuples()]


def update(e, picked, f, idx):
    f = f.dropna(subset=['Open', 'Close'])
    ix = idx.reindex(f.index)
    i = int(f.index.searchsorted(pd.Timestamp(picked), 'right'))          # first session after the pick
    if i >= len(f):
        return
    o, io_ = float(f['Open'].iloc[i]), float(ix['Open'].iloc[i])

    def ex(j):
        return float(f['Close'].iloc[j] / o - ix['Close'].iloc[j] / io_)
    e['entry_date'], e['entry_open'] = str(f.index[i].date()), o
    e['latest'] = {'date': str(f.index[-1].date()), 'close': float(f['Close'].iloc[-1]), 'excess': ex(-1)}
    for h in HORIZONS:
        if i + h - 1 < len(f):
            e.setdefault('outcomes', {})[str(h)] = ex(i + h - 1)


def verdict(baskets, h=JUDGE):
    x = []
    for b in baskets:
        v = [e['outcomes'][str(h)] for e in b['stocks'] if str(h) in e.get('outcomes', {})]
        if v and len(v) >= len(b['stocks']) / 2:
            x.append(sum(v) / len(v))
    r = {'matured': len(x), 'needed': NEEDED}
    if x:
        r['mean'] = sum(x) / len(x)
    if len(x) > 2:
        sd = pd.Series(x).std(ddof=1)
        r['t'] = float(r['mean'] / (sd / math.sqrt(len(x)))) if sd > 0 else None
    if len(x) >= NEEDED:
        r['passes'] = bool(r['mean'] > 0 and (r.get('t') or 0) >= T_PASS)
    return r


def readme(log):
    v = log['verdict']
    L = ['# InvestorAce™ — famous-investor paper watch', '',
         'The 10 stocks most bought by 30 well-known investors (Form 13F), less than 10% above their average price of the '
         'quarter (investor_paper_watch.py). Paper only, never an order. Excess = return minus the S&P 500 from the entry open.',
         '', f'Updated {log["updated"]}. Baskets with {JUDGE} sessions: {v["matured"]} of {v["needed"]} needed (mean > 0, '
         f't ≥ {T_PASS}, the owner\'s bar of 28 Dec 2026)'
         + (f'; mean {v["mean"] * 100:+.1f}%' if 'mean' in v else '')
         + (f' — **{"passes" if v["passes"] else "does not pass"}**' if 'passes' in v else '') + '.', '']
    for b in reversed(log['baskets']):
        L += [f'## Lists of {b["period"]}, picked {b["picked"]}', '',
              '| Stock | Buyers | Who | Quarter average | Gain at the pick | Entry | Latest excess | 63 d | 126 d | 252 d |',
              '|---|---:|---|---:|---:|---|---:|---:|---:|---:|']
        for e in b['stocks']:
            o = e.get('outcomes', {})
            cells = [f'{o[str(h)] * 100:+.1f}%' if str(h) in o else '' for h in HORIZONS]
            entry = f'{e["entry_date"]} {e["entry_open"]:.2f}' if 'entry_date' in e else 'next open'
            lat = f'{e["latest"]["excess"] * 100:+.1f}%' if 'latest' in e else ''
            L.append(f'| {e["ticker"]} | {e["buyers"]} | {", ".join(e["who"])} | {e["avg"]:.2f} | {e["gain"] * 100:+.1f}% | '
                     f'{entry} | {lat} | {" | ".join(cells)} |')
        L.append('')
    return '\n'.join(L)


def index_prices(fetch, start):
    for _ in range(3):                                     # yfinance's cache can be locked by its own threads
        idx = fetch({'^GSPC'}, start).get('^GSPC')
        if idx is not None and not idx.empty:
            return idx
        time.sleep(5)
    raise SystemExit('no ^GSPC prices from Yahoo')


def run(today=None, sets=last_sets, load_lists=load, fetch=pw.prices):
    today = today or datetime.now(timezone.utc).date()
    log = json.loads(LOG.read_text()) if LOG.exists() else {'baskets': [], 'dataset': None}
    urls = sets()
    if urls[-1] != log['dataset']:
        t = load_lists(urls)
        periods = sorted(p for p in t['period'].unique() if pd.Timestamp(p).is_quarter_end)[-2:]
        t = t[t['period'].isin(periods)]
        if str(pd.Timestamp(periods[-1]).date()) not in [b['period'] for b in log['baskets']]:
            start = str((pd.Timestamp(periods[0]) - pd.Timedelta(days=300)).date())
            idx = index_prices(fetch, start)
            px = fetch(set(t['t'].dropna()), start)
            rows = [r for k, f in px.items() for r in iv.quarter_rows(k, f, idx, [pd.Timestamp(p) for p in periods])]
            stocks = pick(t, pd.DataFrame(rows))
            if len(stocks) < 5:                            # a failed download must not become a basket
                raise SystemExit(f'only {len(stocks)} stocks picked: prices or ticker map incomplete')
            log['baskets'].append({'period': str(pd.Timestamp(periods[-1]).date()), 'picked': today.isoformat(),
                                   'stocks': stocks})
        log['dataset'] = urls[-1]
    open_ = [b for b in log['baskets'] if not all(str(HORIZONS[-1]) in e.get('outcomes', {}) for e in b['stocks'])]
    log['updated'] = today.isoformat()
    if open_:
        start = str((min(pd.Timestamp(b['picked']) for b in open_) - pd.Timedelta(days=30)).date())
        idx = index_prices(fetch, start)
        px = fetch({e['ticker'] for b in open_ for e in b['stocks']}, start)
        for b in open_:
            for e in b['stocks']:
                if e['ticker'] in px:
                    update(e, b['picked'], px[e['ticker']], idx)
        log['updated'] = str(idx.index[-1].date())
    log['verdict'] = verdict(log['baskets'])
    DIR.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(log, indent=1) + '\n', encoding='utf-8')
    README.write_text(readme(log), encoding='utf-8')
    return log


if __name__ == '__main__':
    print(readme(run()))
