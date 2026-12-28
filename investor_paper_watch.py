"""Followed-investor rule and its paper watch: purchases by Druckenmiller, Tepper and Hohn, and by nobody else
(owner's decision, 28 Dec 2026: "in the model's rule follow only Druckenmiller, Tepper and Hohn, who passed").

Why these three: in investor_each_study.py they are the 3 of 21 investors with enough quarters that beat the S&P 500
after 126 and 252 sessions with t >= 1.5 (owner's bar) in both halves. Why it is still on paper: they were chosen AFTER
seeing that result, luck alone gives 1 of 21 on average and up to 4 in 95% of draws, and in the same study the best before
2020 were not better afterwards (rank correlation -0.11). Only days after 28 Dec 2026 can tell. The rule marks stocks
(this log and weekly_digest.py); it changes no score, label or weight and is never an order.

Rule, as in the study: every new position or increase of 10%+ in shares, at least 0.5% of the investor's list, NYSE/Nasdaq,
$5+, $10M+ a day. Every week: a new SEC Form 13F data set with a new quarter becomes one basket, entered at the next
open. Difference from the study: the data set comes out weeks after the filing day the study enters on; the first basket
(30 Sep 2026) starts on 29 Dec 2026. Outcomes: excess vs the S&P 500 at 63, 126 and 252 sessions; a basket is the mean of
the investors' means. Fixed now, judged once 8 baskets have 126 sessions: mean above zero with t >= 1.5.

It replaces the basket of the 10 stocks most bought by 30 famous investors, picked earlier on 28 Dec 2026 and dropped the
same day, before its entry, so no result was discarded.
"""
import json
import math
import os
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

import edge_trio_study as et
import insider_paper_watch as ip
import investor_buys_study as iv
import market_universe as mu
import pead_paper_watch as pw

DIR = Path(__file__).resolve().parent / 'investor-paper'
LOG, README = DIR / 'log.json', DIR / 'README.md'
FOLLOW = ('Druckenmiller (Duquesne)', 'Tepper (Appaloosa)', 'Hohn (TCI)')
HORIZONS, JUDGE, NEEDED, T_PASS = (63, 126, 252), 126, 8, 1.5


def last_sets(n=2):
    """The newest 13F data sets, oldest first (the page lists the newest first)."""
    return iv.links(iv.PAGE_13F, 'form13f')[:n][::-1]


def load(urls):
    ciks = {c for n in FOLLOW for c in iv.NAMED[n]}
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


def with_new_listings(t, prices):
    """Prices plus, for a stock too young to have a row in the quarter before (SpaceX, listed June 2026), the price in the
    list itself; without it an increase in such a stock cannot be measured and was left out."""
    before = t[(t['period'] < t['period'].max()) & (t['shares'] > 0)].dropna(subset=['t'])
    g = before.assign(close=before['value'] / before['shares']).groupby(['t', 'period'], as_index=False)['close'].median()
    have = set(zip(prices['t'], prices['period']))
    g = g[[k not in have for k in zip(g['t'], g['period'])]].assign(liquid=False)
    return pd.concat([prices, g], ignore_index=True)


def pick(t, prices):
    """The purchases of the newest quarter: [{ticker, who: {investor: {weight, grew}}, avg, gain}]."""
    b = iv.purchases(t, with_new_listings(t, prices))
    b = b[(b['period'] == t['period'].max()) & b['who'].isin(FOLLOW)]
    px = prices[prices['liquid'] & (prices['period'] == t['period'].max())].set_index('t')
    out = []
    for k, g in b[b['t'].isin(px.index)].groupby('t'):
        out.append({'ticker': k, 'who': {r.who: {'weight': float(r.weight), 'grew': None if math.isinf(r.grew) else
                                                 float(r.grew - 1)} for r in g.itertuples()},
                    'avg': float(px.at[k, 'avg']), 'gain': float(px.at[k, 'now'])})
    return sorted(out, key=lambda e: (-len(e['who']), -sum(x['weight'] for x in e['who'].values())))


def update(e, picked, f, idx):
    f = f.dropna(subset=['Open', 'Close'])
    if len(f):
        ws = ip.weekly_stage(f['Close'])                   # None with less than 44 weeks of prices
        e['weekly_stage'] = dict(zip(('stage', 'close', 'sma40', 'week'), ws)) if ws else None
        e['price'], e['price_date'] = float(f['Close'].iloc[-1]), str(f.index[-1].date())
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


def fundamentals(stocks, sec, today):
    """Adds `draft` to every stock: twelve-month figures from its SEC filings and the mechanical eight-category score of
    market_universe.py. A screening draft, not the InvestorAce score; missing figures stay missing."""
    rows = et._get(et.TICKERS_URL)['data']
    ciks = {str(t): int(c) for c, _, t, _ in rows if t}
    for e in stocks:
        cik = ciks.get(e['ticker'])
        info = (mu.parse_submission(sec.get_json(mu.submissions_url(cik))) or {}) if cik else {}
        facts = sec.get_json(mu.companyfacts_url(cik)) if cik else None
        m = mu.company_metrics(facts, today) if facts else None
        e['draft'] = {'name': info.get('name'), 'industry': info.get('sic_description'), 'form': info.get('annual_form')}
        if not m or not e.get('price') or (today - date.fromisoformat(m['period_end'])).days > 400:
            continue                                       # foreign filers: the last XBRL year can be long past (Agnico: 2009)
        m['sic'] = info.get('sic')
        if info.get('annual_form') in ('20-F', '40-F'):
            m['flags'] = m['flags'] + ['FOREIGN_FILER']
        s = mu.score_metrics(m, e['price'])
        x = s['metrics']
        e['draft'].update({k: x[k] for k in ('growth_pct', 'operating_margin_pct', 'fcf_margin_pct', 'fcf_yield_pct', 'nd_ebitda',
                                             'share_change_pct', 'market_cap', 'raw_market_cap', 'raw_fcf_yield_pct')})
        e['draft'].update(basis=m['basis'], period_end=m['period_end'], revenue=m['revenue'], net_income=m['net_income'],
                          fcf=m['fcf'], sbc=m['stock_based_compensation'], score=s['score'], coverage=s['coverage_weight'],
                          bounds=s['score_bounds'], financial=mu.is_financial(info.get('sic')), flags=s['flags'])


def verdict(baskets, h=JUDGE):
    x = []
    for b in baskets:
        done = [e for e in b['stocks'] if str(h) in e.get('outcomes', {})]
        if done and len(done) >= len(b['stocks']) / 2:
            v = [[e['outcomes'][str(h)] for e in done if w in e['who']] for w in FOLLOW]
            v = [sum(k) / len(k) for k in v if k]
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


def who_text(who):
    return ', '.join(f'{w.split(" (")[0]} ({"new" if x["grew"] is None else format(x["grew"] * 100, "+.0f") + "%"}, '
                     f'{x["weight"] * 100:.1f}%)' for w, x in who.items())


def readme(log):
    v = log['verdict']
    L = ['# InvestorAce™ — followed-investor paper watch', '',
         'Purchases by Druckenmiller, Tepper and Hohn only (Form 13F; owner\'s decision of 28 Dec 2026, after '
         'backtests/investor_each.md). Marks stocks; changes no score or label; paper only, never an order '
         '(investor_paper_watch.py). Excess = return minus the S&P 500 from the entry open.',
         '', f'Updated {log["updated"]}. Baskets with {JUDGE} sessions: {v["matured"]} of {v["needed"]} needed (mean > 0, '
         f't ≥ {T_PASS}, the owner\'s bar of 28 Dec 2026)'
         + (f'; mean {v["mean"] * 100:+.1f}%' if 'mean' in v else '')
         + (f' — **{"passes" if v["passes"] else "does not pass"}**' if 'passes' in v else '') + '.', '']
    for b in reversed(log['baskets']):
        L += [f'## Lists of {b["period"]}, picked {b["picked"]}', '',
              '| Stock | Who (purchase, share of the list) | Stage | Quarter average | Gain at the pick | Entry | Latest excess | 63 d | 126 d | 252 d |',
              '|---|---|---:|---:|---:|---|---:|---:|---:|---:|']
        for e in b['stocks']:
            o = e.get('outcomes', {})
            cells = [f'{o[str(h)] * 100:+.1f}%' if str(h) in o else '' for h in HORIZONS]
            entry = f'{e["entry_date"]} {e["entry_open"]:.2f}' if 'entry_date' in e else 'next open'
            lat = f'{e["latest"]["excess"] * 100:+.1f}%' if 'latest' in e else ''
            L.append(f'| {e["ticker"]} | {who_text(e["who"])} | {(e.get("weekly_stage") or {}).get("stage", "")} | {e["avg"]:.2f} | {e["gain"] * 100:+.1f}% | '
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


def run(today=None, sets=last_sets, load_lists=load, fetch=pw.prices, sec=None):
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
        start = str((min(pd.Timestamp(b['picked']) for b in open_) - pd.Timedelta(days=330)).date())     # 44 weeks for the stage
        idx = index_prices(fetch, start)
        px = fetch({e['ticker'] for b in open_ for e in b['stocks']}, start)
        for b in open_:
            for e in b['stocks']:
                if e['ticker'] in px:
                    update(e, b['picked'], px[e['ticker']], idx)
        log['updated'] = str(idx.index[-1].date())
        if sec:
            fundamentals(open_[-1]['stocks'], sec, today)
    log['verdict'] = verdict(log['baskets'])
    DIR.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(log, indent=1) + '\n', encoding='utf-8')
    README.write_text(readme(log), encoding='utf-8')
    return log


if __name__ == '__main__':
    agent = os.environ.get('SEC_USER_AGENT')
    print(readme(run(sec=mu.SecClient(agent) if agent else None)))
