"""InvestorAce™ study: do small investors copy the famous ones? (owner, 28 Dec 2026: "es el efecto especulativo ...
cuando ellos compran es como una señal para comprar de los retailers").

If a famous name's purchase is itself a signal that others follow, the stock should move when the list becomes PUBLIC,
and more than the same kind of purchase by a manager nobody follows. Data, purchases and tickers as in
investor_buys_study.py (Form 13F data sets from mid-2013; new positions or +10% shares, at least 0.5% of the list).

Rules, fixed before the run:
  event     a purchase by one of the 30 famous managers; day 0 = the day the first full list of the quarter was filed
  control   the same for focused managers who are not famous (5-40 stocks, $1bn+), stocks bought by a famous one left out
  stock     NYSE/Nasdaq, close >= $5, 20-day dollar volume >= $10M on day 0
  before    excess vs the S&P 500 over the 10 sessions to the close of day 0
  react     from the close of day 0 to the close 5 sessions later (nobody can buy at that first price: many lists are
            filed after the close)
  after     from the open after day 0, for 5, 20, 63 and 126 sessions (what a follower can earn)
  volume    log of (volume of the next session / average of the 20 sessions to day 0)
  averages  one equal-weight mean per quarter; Newey-West t on the quarterly means
The copy effect SHOWS when react is above zero with t >= 1.5, positive before and from 2020, and above the control with
t >= 1.5. It PAYS when the same holds for `after` at 20 sessions. t >= 1.5 is the owner's bar of 28 Dec 2026 (2.5
before), set after the results of investor_buys_study.py were known. Everything else is information.
Limits: the 30 names were picked with hindsight; companies that no longer trade are missing; purchases already known
from 13D/13G or Form 4 filings or the press are not separated; day of filing, not the hour. Research only.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import hammer_volume_study as hv
import investor_buys_study as iv
import pead_hold_study as ph

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'investor_copy.json'
OUT_MD = ROOT / 'backtests' / 'investor_copy.md'
T_PASS, SPLIT, AFTER = 1.5, iv.SPLIT, (5, 20, 63, 126)
COLS = {'before': '10 sessions before', 'react': 'Close of day 0 to 5 sessions later (decides)',
        'a5': 'From the next open, 5 sessions', 'a20': 'From the next open, 20 sessions (decides)',
        'a63': 'From the next open, 63 sessions', 'a126': 'From the next open, 126 sessions', 'vol': 'Volume of the next session'}


def filed_days(t):
    """{(cik, period): day the first full list was filed}."""
    full = t[t['AMENDMENTTYPE'].fillna('') != 'NEW HOLDINGS']
    return full.groupby(['cik', 'period'])['filed'].min()


def window(f, idx, day):
    """Everything around the publication day for one stock, or None."""
    i = int(f.index.searchsorted(pd.Timestamp(day), 'right')) - 1
    if i < 20 or i + 1 >= len(f) or (pd.Timestamp(day) - f.index[i]).days > 5:
        return None
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    io_, ic = idx['Open'].to_numpy(float), idx['Close'].to_numpy(float)
    if c[i] < et.MIN_PRICE or (c[i - 19:i + 1] * v[i - 19:i + 1]).mean() < iv.MIN_DOLLAR:
        return None

    def ex(p, a, q, b):
        return float(np.clip(p / a - q / b, -1, 3))
    r = {'before': ex(c[i], c[i - 10], ic[i], ic[i - 10])}
    r['react'] = ex(c[i + 5], c[i], ic[i + 5], ic[i]) if i + 5 < len(c) else np.nan
    for h in AFTER:
        r[f'a{h}'] = ex(c[i + h], o[i + 1], ic[i + h], io_[i + 1]) if i + h < len(c) else np.nan
    m = v[i - 19:i + 1].mean()
    r['vol'] = float(np.log(v[i + 1] / m)) if v[i + 1] > 0 and m > 0 else np.nan
    return r


def leg(s, lag):
    """Mean of quarterly values with t and both halves."""
    s = s.dropna()
    a, b = s[s.index < SPLIT], s[s.index >= SPLIT]
    r = {'quarters': int(len(s)), 'mean': float(s.mean()) if len(s) else None,
         'early': float(a.mean()) if len(a) else None, 'late': float(b.mean()) if len(b) else None,
         't': ph.nw_t(s.index, s, lag) if len(s) else None}
    r['enough'] = min(len(a), len(b)) >= iv.MIN_Q
    return r


def ok(r):
    return bool(r['enough'] and r['t'] is not None and r['t'] >= T_PASS and r['early'] > 0 and r['late'] > 0)


def summarize(ev, coverage):
    """ev: who, period, t, named, new and the columns of window()."""
    named, ctrl = ev[ev['named']], ev[~ev['named']]
    ctrl = ctrl.merge(named[['period', 't']].drop_duplicates(), on=['period', 't'], how='left', indicator=True)
    ctrl = ctrl[ctrl['_merge'] == 'left_only']
    groups = {'30 famous investors': named, 'Focused managers nobody follows (control)': ctrl,
              'Famous, new positions only': named[named['new']], **{n: named[named['who'] == n] for n in iv.THREE}}
    out = {'coverage': coverage, 'groups': {}, 'gap': {}}

    def quarterly(x, k):
        return x.dropna(subset=[k]).drop_duplicates(['who', 'period', 't']).groupby('period')[k].mean()
    for g, x in groups.items():
        out['groups'][g] = {k: {**leg(quarterly(x, k), 2 if k == 'a126' else 1), 'n': int(x[k].notna().sum()),
                                'median': float(x[k].median()) if x[k].notna().any() else None} for k in COLS}
    for k in COLS:
        out['gap'][k] = leg((quarterly(named, k) - quarterly(ctrl, k)), 2 if k == 'a126' else 1)
    f = out['groups']['30 famous investors']

    def verdict(k):
        if not (f[k]['enough'] and out['gap'][k]['enough']):
            return 'too few'
        return 'yes' if ok(f[k]) and (out['gap'][k]['mean'] or 0) > 0 and (out['gap'][k]['t'] or 0) >= T_PASS else 'no'
    out['verdict'] = {'shows': verdict('react'), 'pays': verdict('a20')}
    return out


def _c(x, k):
    return '—' if x is None else f'{(np.exp(x) - 1) * 100:+.0f}%' if k == 'vol' else f'{x * 100:+.2f}%'


def report(r, asof):
    c, v = r['coverage'], r['verdict']
    L = [f'# InvestorAce™ — do others copy the famous investors? ({asof})', '',
         f'{c["events"]:,} purchases by {c["named"]} famous managers and {c["control"]:,} by focused managers nobody follows, '
         f'{c["quarters"]} quarters from 2013. Excess vs the S&P 500 around the day the list was filed. Volume: next session '
         'vs the 20 sessions before (geometric mean). Rules fixed before the run, with the owner\'s bar t >= 1.5; '
         'the 30 names were picked with hindsight. Research only.', '',
         f'**The copy effect shows at publication: {v["shows"]}. It pays from the next open (20 sessions): {v["pays"]}.**', '']
    for g, t in [*r['groups'].items(), ('Famous minus control', r['gap'])]:
        L += [f'## {g}', '', '| Window | Purchases | Quarters | Mean | Median | Before 2020 | From 2020 | t |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
        for k, name in COLS.items():
            x = t[k]
            L.append(f'| {name} | {format(x["n"], ",") if "n" in x else ""} | {x["quarters"]} | {_c(x["mean"], k)} | '
                     f'{_c(x.get("median"), k)} | {_c(x["early"], k)} | {_c(x["late"], k)} | '
                     f'{"—" if x["t"] is None else format(x["t"], ".1f")} |')
        L.append('')
    return '\n'.join(L)


def load():
    lists, days = [], []
    urls = iv.links(iv.PAGE_13F, 'form13f')
    for i, u in enumerate(urls, 1):
        t = iv.lists(iv._get(u))
        days.append(filed_days(t))
        lists.append(iv.final_lists(t))
        print(f'13F data {i}/{len(urls)}', file=sys.stderr, flush=True)
    t = pd.concat(lists, ignore_index=True).drop_duplicates(['cik', 'period', 'cusip'], keep='last')
    days = pd.concat(days).groupby(level=[0, 1]).min()
    ftd = {}
    for u in iv.links(iv.PAGE_FTD, 'cnsfails'):
        m = re.search(r'cnsfails(\d{4})(\d{2})([ab])', u)
        if m and int(m[1]) >= 2013:
            ftd[m[1] + m[2] + m[3]] = u
    keys = sorted(ftd)
    keep = [k for i, k in enumerate(keys) if i >= len(keys) - 8 or (k[4:6] in ('03', '06', '09', '12') and k[6] == 'a')]
    data = et._get(et.TICKERS_URL)['data']
    t['t'] = t['cusip'].map(iv.cusip_map((iv._get(ftd[k]) for k in keep), data))
    return t, days


def events(t, days, frames, idx):
    periods = sorted(p for p in t['period'].unique() if pd.Timestamp(p).is_quarter_end)
    t = t[t['period'].isin(periods)]
    prices = pd.DataFrame([r for k, f in frames.items() for r in iv.quarter_rows(k, f, idx, [pd.Timestamp(p) for p in periods])])
    b = iv.purchases(t, prices)
    b = b[b['who'].isin(iv.NAMED) | b['focused']]
    name = {c: n for n, v in iv.NAMED.items() for c in v}
    d = days.rename('day').reset_index()
    d['who'] = d['cik'].map(name).fillna(d['cik'].astype(int).astype(str))
    b = b.merge(d.groupby(['who', 'period'], as_index=False)['day'].min(), on=['who', 'period'])
    rows = []
    for k, g in b.groupby('t'):
        f = ct.clean(frames[k])
        ix = idx.reindex(f.index)
        got = {pd.Timestamp(day): window(f, ix, day) for day in g['day'].unique()}
        rows += [{'who': r.who, 'period': r.period, 't': k, 'named': r.who in iv.NAMED, 'new': bool(np.isinf(r.grew)),
                  **got[pd.Timestamp(r.day)]} for r in g.itertuples() if got[pd.Timestamp(r.day)]]
    return pd.DataFrame(rows)


def main():
    t, days = load()
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    tickers, frames = sorted(t['t'].dropna().unique()), {}
    for i in range(0, len(tickers), hv.CHUNK):
        frames.update(hv.download(tickers[i:i + hv.CHUNK]))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers', file=sys.stderr, flush=True)
    ev = events(t, days, frames, idx)
    cov = {'events': int(ev['named'].sum()), 'control': int((~ev['named']).sum()), 'quarters': int(ev['period'].nunique()),
           'named': int(ev.loc[ev['named'], 'who'].nunique())}
    r = summarize(ev, cov)
    r['asof'] = str(idx.index[-1].date())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r, r['asof']), encoding='utf-8')
    print(report(r, r['asof']))


if __name__ == '__main__':
    main()
