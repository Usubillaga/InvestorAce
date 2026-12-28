"""InvestorAce™ study: the three largest positions of each of the 30 famous investors (owner, 28 Dec 2026: "cojamos solo
las 3 de más peso de los 30 ... analizamos todas").

now      the three largest positions of every investor in the newest 13F list that still trade as a company (funds and
         companies bought up since then are skipped), with price, Weinstein stage and twelve-month SEC figures
history  did holding them pay? Rules, fixed before the run:
  top3     (decides) every quarter the distinct stocks among the three largest positions of each list, equal weight, bought
           at the open 47 days after the quarter; excess vs the S&P 500 after 126 and 252 sessions. Ranks count the whole
           list; a position without prices today is dropped, not replaced
  next     positions 4 to 10 of the same lists, the comparable stocks
  passes   at 126 AND 252 sessions: mean above zero with Newey-West t >= 1.5 (owner's bar), positive in both halves of its
           quarters, 16+ quarters, and better than `next`
  tables   (information) top-3 positions shared by 2+ investors, those above a rising 200-day average at the entry, those of
           Druckenmiller, Tepper and Hohn, and the single largest position
Einhorn files through DME Capital Management since 2024; investor_buys_study.py reads only the old Greenlight number.
Burry's Scion files no list since November 2025: his three largest positions of November 2026 come from the press (PRESS; the
newsletter itself is paid and was not read), carry no weight and are in `now` only, not in the history.
Limits: the 30 names were picked with hindsight and companies that no longer trade are missing: both flatter the result.
Positions, not purchases: many were bought years ago. Research only: nothing in the model changes with this file.
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd

import hammer_volume_study as hv
import insider_paper_watch as ip
import investor_buys_study as iv
import investor_paper_watch as ipw
import investor_weight_study as wt
import market_universe as mu

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'investor_top3.json'
OUT_MD = ROOT / 'backtests' / 'investor_top3.md'
HOLDS, OLD, DME = (126, 252), 1079114, 1489933
PRESS = {'Burry (Scion)': ('MELI', 'TPW.AX', 'JD')}
SETS = {'top3': 'Three largest positions (decides)', 'next': 'Positions 4 to 10', 'largest': 'Only the largest position',
        'shared': 'Top 3 of two or more investors', 'up': 'Top 3 above a rising 200-day average',
        'followed': 'Top 3 of Druckenmiller, Tepper, Hohn'}


def positions(t):
    """who, period, key (ticker or ?cusip), weight and rank within the whole list; share classes of one company together."""
    name = {**{c: n for n, v in iv.NAMED.items() for c in v}, DME: 'Einhorn (Greenlight)'}
    t = t[t['cik'].isin(name)]
    t = t[~((t['cik'] == OLD) & t['period'].isin(t.loc[t['cik'] == DME, 'period'].unique()))]
    t = t.assign(who=t['cik'].map(name), key=t['t'].where(t['t'].notna(), '?' + t['cusip']))
    p = t.groupby(['who', 'period', 'key'], as_index=False)[['value', 'shares']].sum()
    p['weight'] = p['value'] / p.groupby(['who', 'period'])['value'].transform('sum')
    p['rank'] = p.groupby(['who', 'period'])['value'].rank(ascending=False, method='first').astype(int)
    return p


def trend(f, periods):
    """{period: above a rising 200-day average on the day before the entry}."""
    c = f['Close'].dropna()
    m, out = c.rolling(200).mean(), {}
    for p in periods:
        e = int(c.index.searchsorted(iv.entry_day(p), 'right')) - 1
        if e >= 220:
            out[p] = bool(c.iloc[e] > m.iloc[e] > m.iloc[e - 20])
    return out


def baskets(p, prices):
    x = p.rename(columns={'key': 't'}).merge(prices[prices['liquid']], on=['t', 'period'])
    top = x[x['rank'] <= 3]
    n = top.groupby(['period', 't'])['who'].transform('nunique')
    sets = {'top3': top, 'next': x[x['rank'].between(4, 10)], 'largest': x[x['rank'] == 1], 'shared': top[n >= 2],
            'up': top[top['up'].fillna(False).astype(bool)], 'followed': top[top['who'].isin(ipw.FOLLOW)]}
    return {k: v.drop_duplicates(['period', 't']) for k, v in sets.items()}


def summarize(p, prices):
    b, r = baskets(p, prices), {'sets': {}}
    for k, x in b.items():
        r['sets'][k] = {}
        for h in HOLDS:
            v = x.dropna(subset=[f'd{h}'])
            q = v.groupby('period')[f'd{h}'].mean()
            r['sets'][k][f'd{h}'] = {**wt.leg(q, h), 'n': int(len(v)), 'median': float(v[f'd{h}'].median()) if len(v) else None,
                                     'beat': float((v[f'd{h}'] > 0).mean()) if len(v) else None}
    r['edge'] = {}
    for h in HOLDS:
        a, z = (b[k].dropna(subset=[f'd{h}']).groupby('period')[f'd{h}'].mean() for k in ('top3', 'next'))
        r['edge'][f'd{h}'] = wt.leg((a - z).dropna(), h)
    r['passes'] = bool(all(r['sets']['top3'][f'd{h}']['ok'] and (r['edge'][f'd{h}']['mean'] or 0) > 0 for h in HOLDS))
    top = p[p['rank'] <= 3]
    r['priced'] = float(top['key'].isin(prices['t']).mean())
    return r


def newest(p, frames, prices, sec=None, today=None):
    """The three largest positions per investor that still trade, one entry per stock."""
    last = p['period'].max()
    now, before = p[p['period'] == last], p[p['period'] < last]
    before = before[before['period'] == before['period'].max()]
    close = prices.set_index(['t', 'period'])['close']

    def units(r):
        c = close.get((r.key, r.period))
        return r.value / c if c else None
    old, had = {(r.who, r.key): units(r) for r in before.itertuples()}, set(before['who'])
    alive = {k for k, f in frames.items() if len(f) and (frames_end(frames) - f.index[-1]).days <= 7}
    out, skipped = {}, []
    for w, g in now.sort_values('rank').groupby('who'):
        n = 0
        for r in g.itertuples():
            if n == 3:
                break
            if r.key not in alive:
                skipped.append({'who': w, 'key': r.key, 'weight': r.weight})
                continue
            n += 1
            u, o = units(r), old.get((w, r.key))
            e = out.setdefault(r.key, {'ticker': r.key, 'who': {}})
            e['who'][w] = {'weight': r.weight, 'rank': n, 'new': w in had and (w, r.key) not in old,
                           'change': u / o - 1 if u and o else None}
    for w, names in PRESS.items():
        for n, k in enumerate(names, 1):
            if w not in had and k in alive:
                out.setdefault(k, {'ticker': k, 'who': {}})['who'][w] = {'weight': None, 'rank': n, 'new': False,
                                                                         'change': None, 'press': True}
    for e in out.values():
        c = frames[e['ticker']]['Close'].dropna()
        ws = ip.weekly_stage(c)
        q = c[c.index <= last]
        e.update(price=float(c.iloc[-1]), price_date=str(c.index[-1].date()),
                 since=float(c.iloc[-1] / q.iloc[-1] - 1) if len(q) else None, high=float(c.iloc[-1] / c.iloc[-252:].max() - 1),
                 weekly_stage=dict(zip(('stage', 'close', 'sma40', 'week'), ws)) if ws else None)
    stocks = sorted(out.values(), key=lambda e: (-len(e['who']), -max(x['weight'] or 0 for x in e['who'].values())))
    if sec:
        ipw.fundamentals(stocks, sec, today or date.today())
    return {'period': str(pd.Timestamp(last).date()), 'investors': sorted(now['who'].unique()), 'stocks': stocks,
            'missing': [n for n in iv.NAMED if n not in set(now['who'])], 'skipped': skipped}


def frames_end(frames):
    return max(f.index[-1] for f in frames.values() if len(f))


def report(r, asof):
    def p(x, d=1):
        return '—' if x is None else f'{x * 100:+.{d}f}%'

    def t(x):
        return '—' if x is None else f'{x:.1f}'
    now = r['now']
    L = [f'# InvestorAce™ — the three largest positions of the famous investors ({asof})', '',
         'Positions from the 13F lists, held from the open 47 days after the quarter; excess vs the S&P 500, one mean per quarter. '
         'Names picked with hindsight, companies that no longer trade are missing. Rules fixed before the run, with the owner\'s '
         'bar t >= 1.5. Research only.', '',
         f'**Holding the three largest positions: {"passes" if r["passes"] else "does not pass"}.** '
         f'{r["priced"] * 100:.0f}% of these positions have prices today.', '',
         '| Set | Sessions | Positions | Quarters | Excess | First half | Second half | t | Median | Beat the index |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k, name in SETS.items():
        for h in HOLDS:
            x = r['sets'][k][f'd{h}']
            L.append(f'| {name} | {h} | {x["n"]:,} | {x["quarters"]} | {p(x["mean"])} | {p(x["first"])} | {p(x["second"])} | '
                     f'{t(x["t"])} | {p(x["median"])} | {"—" if x["beat"] is None else format(x["beat"] * 100, ".0f") + "%"} |')
    for h in HOLDS:
        x = r['edge'][f'd{h}']
        L.append(f'| Top 3 minus positions 4 to 10 | {h} | | {x["quarters"]} | {p(x["mean"])} | {p(x["first"])} | {p(x["second"])} | '
                 f'{t(x["t"])} | | |')
    L += ['', f'## Lists of {now["period"]}: {len(now["stocks"])} stocks of {len(now["investors"])} investors', '',
          f'No list: {", ".join(now["missing"]) or "nobody"}. Skipped (fund, or no longer trading): '
          + (', '.join(f'{x["key"]} ({x["who"]}, {x["weight"] * 100:.1f}%)' for x in now['skipped']) or 'none') + '.', '',
          '| Stock | Held by (weight) | Price | Since the quarter end | Stage |', '|---|---|---:|---:|---:|']
    for e in now['stocks']:
        who = ', '.join(f'{w} {"press, Nov 2026" if x["weight"] is None else format(x["weight"] * 100, ".1f") + "%"}' for w, x in e['who'].items())
        L.append(f'| {e["ticker"]} | {who} | {e["price"]:.2f} | {p(e["since"])} | {(e["weekly_stage"] or {}).get("stage") or "—"} |')
    return '\n'.join(L) + '\n'


def main():
    t, _ = iv.load()
    t = t[t['period'].map(lambda x: pd.Timestamp(x).is_quarter_end)]
    p = positions(t)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    periods = [pd.Timestamp(x) for x in sorted(p['period'].unique())]
    last = p['period'] == p['period'].max()
    want = sorted(k for k in p.loc[(p['rank'] <= 10) | (last & (p['rank'] <= 15)), 'key'].unique() if not k.startswith('?'))
    want = sorted({*want, *(k for v in PRESS.values() for k in v)})
    frames, rows = {}, []
    for i in range(0, len(want), hv.CHUNK):
        frames.update(hv.download(want[i:i + hv.CHUNK]))
        print(f'{min(i + hv.CHUNK, len(want))}/{len(want)} tickers', file=sys.stderr, flush=True)
    for k, f in frames.items():
        up = trend(f, periods)
        rows += [{**r, 'up': up.get(r['period'])} for r in iv.quarter_rows(k, f, idx, periods)]
    prices = pd.DataFrame(rows)
    r = summarize(p, prices)
    agent = os.environ.get('SEC_USER_AGENT')
    r['now'] = newest(p, frames, prices, mu.SecClient(agent) if agent else None)
    r['asof'] = str(idx.index[-1].date())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r, r['asof']), encoding='utf-8')
    print(report(r, r['asof']))


if __name__ == '__main__':
    main()
