"""InvestorAce™ study: should purchases by the followed investors add points to the score? (owner, 28 Dec 2026: "sí,
prueba si deben sumar puntos en la nota").

The question is not whether their purchases did well but whether they say something the score does not say already.
Score: the eight categories and fixed weights of the model as market_universe.score_metrics computes them, from the SEC
filings published by each day (companyfacts, filed <= day) and the price of that day; the price per share actually paid
then comes from the 13F lists (value / shares), so later splits do not disturb the market value. It is the mechanical
draft of the model: no hand-reviewed inputs, no macro category, a flat 8% rate. With 85%+ of the weights covered the
known part is scaled to 10; otherwise the stock is left out. No banks, insurers, REITs.

Rules, fixed before the run:
  stocks    every US stock one of the 30 investors of investor_buys_study.py ever bought, in every quarter with a score
  day       47 days after the quarter, when all lists are public; excess vs the S&P 500 from the next open, 126 and 252
            sessions
  model     each quarter: excess = a + b x score + c x bought; c = what a purchase adds at the same score; Newey-West t
            on the quarterly c; at least 100 stocks and 3 purchases in a quarter
  three     bought = by Druckenmiller, Tepper or Hohn. They were chosen on these same years, so c is too high by
            construction: necessary, not sufficient
  blind     (decides) bought = by whoever of the 30 had PASSED by then: purchases whose 126 sessions were over (3 quarters
            earlier or more), 8+ quarters, mean above zero, t >= 1.5. Nobody is chosen with later knowledge
  passes    c above zero with t >= 1.5 (owner's bar) at 126 AND 252 sessions, positive in the first and second half
            of its quarters, 16+ quarters - for `three` AND for `blind`
  points    0.5 or 1.0, only if it passes: the larger one whose lifted stocks (bought, score below 7, 7 or more with the
            points) did at least as well after 126 sessions as the stocks the score calls Buy by itself (20+ lifted)
Limits: the 30 names were picked with hindsight, `blind` included; companies that no longer trade are missing.
Research only: nothing in the model changes with this file.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_volume_study as hv
import investor_buys_study as iv
import investor_paper_watch as ipw
import market_universe as mu
import pead_hold_study as ph

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'investor_points.json'
OUT_MD = ROOT / 'backtests' / 'investor_points.md'
HOLDS, T_PASS, MIN_STOCKS, MIN_BOUGHT, MIN_Q, COVER = (126, 252), 1.5, 100, 3, 16, 0.85
POINTS, BUY, MIN_LIFTED, STALE = (0.5, 1.0), 7.0, 20, 220
GROUPS = {'three': 'Druckenmiller, Tepper, Hohn (chosen with hindsight)', 'blind': 'Whoever had passed by then (decides)',
          'rest': 'The other 27 investors (information)'}


# ---------- score of the day ----------

def score_company(job):
    """[(ticker, period, score)] for one company; job = ticker, sic, annual form, companyfacts text, [(period, day, price)]."""
    t, sic, form, text, days = job
    facts, out = json.loads(text), []
    for period, day, price in days:
        day = date.fromisoformat(day)
        try:
            m = mu.company_metrics(facts, day)
        except (KeyError, ValueError, TypeError, ZeroDivisionError):
            continue
        if not m or (day - date.fromisoformat(m['period_end'])).days > STALE:
            continue
        m['sic'] = sic
        if form in ('20-F', '40-F'):
            m['flags'] = m['flags'] + ['FOREIGN_FILER']
        s = mu.score_metrics(m, price)
        if s['coverage_weight'] >= COVER - 1e-9:
            out.append((t, period, s['selection_score'] / s['coverage_weight']))
    return out


def scores(sec, ciks, days):
    """Scores of all stocks; the SEC is read one file at a time, the arithmetic runs on all processors."""
    out, stats = [], {'financial': 0, 'no_facts': 0, 'failed': 0}
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        open_ = set()
        for i, t in enumerate(sorted(days), 1):
            info = mu.parse_submission(sec.get_json(mu.submissions_url(ciks[t]))) or {}
            if mu.is_financial(info.get('sic')):
                stats['financial'] += 1
                continue
            text = sec.get_text(mu.companyfacts_url(ciks[t]))
            if not text:
                stats['no_facts'] += 1
                continue
            open_.add(pool.submit(score_company, (t, info.get('sic'), info.get('annual_form'), text, days[t])))
            while len(open_) > 12:
                done, open_ = wait(open_, return_when=FIRST_COMPLETED)
                for f in done:
                    out += f.result()
            if i % 100 == 0:
                print(f'{i}/{len(days)} companies read', file=sys.stderr, flush=True)
        for f in open_:
            out += f.result()
    return pd.DataFrame(out, columns=['t', 'period', 'score']), {**stats, 'failed': sec.failures}


def paid(lists, prices):
    """Unadjusted price on the entry day: median value / shares of the quarter's lists, moved on with the adjusted closes."""
    p = lists.dropna(subset=['t']).assign(p=lambda x: x['value'] / x['shares'])
    n = p.groupby(['t', 'period'])['p'].median().rename('p').reset_index()
    x = prices.merge(n, on=['t', 'period'])
    return x.assign(price=x['p'] * (1 + x['gain']) * x['avg'] / x['close']).drop(columns='p')


# ---------- who bought ----------

def blind_followed(b):
    """{quarter: investors who had passed by then}; b has who, period, d126."""
    q = b.dropna(subset=['d126']).groupby(['who', 'period'])['d126'].mean()
    out = {}
    for p in sorted(b['period'].unique()):
        known, ok = pd.Timestamp(p) - pd.offsets.QuarterEnd(3), []
        for w in q.index.get_level_values(0).unique():
            x = q[w]
            x = x[x.index <= known]
            if len(x) >= 8 and x.mean() > 0 and (ph.nw_t(x.index, x, 2) or 0) >= T_PASS:
                ok.append(w)
        out[pd.Timestamp(p)] = ok
    return out


def flags(panel, b, followed):
    """Adds one column per group: bought in that quarter by that group."""
    def mark(rows):
        keys = set(zip(rows['t'], rows['period']))
        return [k in keys for k in zip(panel['t'], panel['period'])]
    sel = b[[w in followed.get(pd.Timestamp(p), ()) for w, p in zip(b['who'], b['period'])]]
    three = b['who'].isin(ipw.FOLLOW)
    return panel.assign(three=mark(b[three]), blind=mark(sel), rest=mark(b[~three]))


# ---------- the test ----------

def quarterly(panel, group, h):
    """One regression per quarter: slope of the score and what a purchase adds."""
    rows = []
    for p, x in panel.dropna(subset=[f'd{h}']).groupby('period'):
        z = x[group].to_numpy(float)
        if len(x) < MIN_STOCKS or z.sum() < MIN_BOUGHT:
            continue
        A = np.column_stack([np.ones(len(x)), x['score'] - x['score'].mean(), z])
        k = np.linalg.lstsq(A, x[f'd{h}'].to_numpy(float), rcond=None)[0]
        rows.append((p, k[1], k[2], z.sum(), x[f'd{h}'][x[group]].mean()))
    return pd.DataFrame(rows, columns=['period', 'slope', 'adds', 'n', 'mean']).set_index('period')


def leg(s, lag):
    if len(s) < 2:
        return {'quarters': len(s), 'mean': None, 'first': None, 'second': None, 't': None, 'ok': False}
    k = len(s) // 2
    r = {'quarters': len(s), 'mean': float(s.mean()), 'first': float(s.iloc[:k].mean()), 'second': float(s.iloc[k:].mean()),
         't': ph.nw_t(s.index, s, lag)}
    r['ok'] = bool(len(s) >= MIN_Q and r['first'] > 0 and r['second'] > 0 and (r['t'] or 0) >= T_PASS)
    return r


def lifted(panel, group, pts, h=126):
    x = panel.dropna(subset=[f'd{h}'])
    up = x[x[group] & (x['score'] < BUY) & (x['score'] + pts >= BUY)]
    buys = x[(x['score'] >= BUY)].groupby('period')[f'd{h}'].mean()
    gap = (up[f'd{h}'] - up['period'].map(buys)).dropna()
    return {'n': int(len(gap)), 'mean': float(up[f'd{h}'].mean()) if len(up) else None,
            'gap': float(gap.mean()) if len(gap) else None}


def summarize(panel, followed, coverage):
    r = {'coverage': coverage, 'groups': {}, 'score': {}}
    for g in GROUPS:
        r['groups'][g] = {}
        for h in HOLDS:
            q = quarterly(panel, g, h)
            r['groups'][g][f'd{h}'] = {**leg(q['adds'], h // 63), 'bought': int(q['n'].sum()),
                                       'raw': float(q['mean'].mean()) if len(q) else None}
        r['groups'][g]['lifted'] = {str(p): lifted(panel, g, p) for p in POINTS}
    for h in HOLDS:
        x = panel.dropna(subset=[f'd{h}'])
        slope = pd.Series({p: np.polyfit(y['score'], y[f'd{h}'], 1)[0] for p, y in x.groupby('period') if len(y) >= MIN_STOCKS},
                          dtype=float)
        r['score'][f'd{h}'] = leg(slope, h // 63)
    r['who_blind'] = pd.Series([w for v in followed.values() for w in v], dtype=object).value_counts().to_dict()
    good = {g: all(r['groups'][g][f'd{h}']['ok'] for h in HOLDS) for g in ('three', 'blind')}
    r['passes'] = {**good, 'both': all(good.values())}
    fit = [p for p in POINTS if (x := r['groups']['three']['lifted'][str(p)])['n'] >= MIN_LIFTED and x['gap'] >= 0]
    r['points'] = max(fit) if r['passes']['both'] and fit else 0
    return r


def report(r, asof):
    def p(x):
        return '—' if x is None else f'{x * 100:+.1f}%'

    def t(x):
        return '—' if x is None else f'{x:.1f}'
    c, v = r['coverage'], r['passes']
    L = [f'# InvestorAce™ — should their purchases add points to the score? ({asof})', '',
         f'{c["rows"]:,} scores of {c["stocks"]:,} US stocks over {c["quarters"]} quarters, rebuilt from the SEC filings of each '
         'day (the mechanical eight-category draft of the model). Excess vs the S&P 500 from the open 47 days after the quarter. '
         'Rules fixed before the run, with the owner\'s bar t >= 1.5. Research only.', '',
         f'**Points for a purchase: {r["points"] if r["points"] else "none"}.** The three investors chosen with hindsight: '
         f'{"pass" if v["three"] else "do not pass"}; chosen without later knowledge: {"pass" if v["blind"] else "does not pass"}.', '',
         '## What a purchase adds at the same score', '',
         '| Bought by | Sessions | Purchases | Quarters | Excess of the purchases | Adds at the same score | First half | '
         'Second half | t | Passes |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for g, name in GROUPS.items():
        for h in HOLDS:
            x = r['groups'][g][f'd{h}']
            L.append(f'| {name} | {h} | {x["bought"]:,} | {x["quarters"]} | {p(x["raw"])} | {p(x["mean"])} | {p(x["first"])} | '
                     f'{p(x["second"])} | {t(x["t"])} | {"yes" if x["ok"] else "no"} |')
    L += ['', '## The score itself: excess per point of score', '', '| Sessions | Quarters | Per point | First half | Second half | t |',
          '|---:|---:|---:|---:|---:|---:|']
    for h in HOLDS:
        x = r['score'][f'd{h}']
        L.append(f'| {h} | {x["quarters"]} | {p(x["mean"])} | {p(x["first"])} | {p(x["second"])} | {t(x["t"])} |')
    L += ['', '## Stocks the points would lift to Buy (score 7), 126 sessions', '',
          '| Bought by | Points | Lifted | Excess | Minus the Buys of the score itself |', '|---|---:|---:|---:|---:|']
    for g, name in GROUPS.items():
        for k, x in r['groups'][g]['lifted'].items():
            L.append(f'| {name} | {k} | {x["n"]} | {p(x["mean"])} | {p(x["gap"])} |')
    L += ['', 'Followed without later knowledge (quarters): '
          + (', '.join(f'{w} {n}' for w, n in r['who_blind'].items()) or 'nobody') + '.', '',
          f'Left out: {c["financial"]} banks, insurers and REITs, {c["no_facts"]} companies without XBRL data; '
          f'{c["failed"]} failed SEC requests.']
    return '\n'.join(L) + '\n'


def main():
    t, data = iv.load()
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    named = {c for v in iv.NAMED.values() for c in v}
    want = sorted(t.loc[t['cik'].isin(named), 't'].dropna().unique())
    frames = {}
    for i in range(0, len(want), hv.CHUNK):
        frames.update(hv.download(want[i:i + hv.CHUNK]))
        print(f'{min(i + hv.CHUNK, len(want))}/{len(want)} tickers', file=sys.stderr, flush=True)
    t = t[t['t'].isin(frames)]
    periods = [pd.Timestamp(p) for p in sorted(t['period'].unique()) if pd.Timestamp(p).is_quarter_end]
    prices = pd.DataFrame([r for k, f in frames.items() for r in iv.quarter_rows(k, f, idx, periods)])
    full = t[t['cik'].isin(named) & t['period'].isin(periods)]
    b = iv.purchases(full, prices)
    b = b.merge(prices.loc[prices['liquid'], ['t', 'period', 'd126', 'd252']], on=['t', 'period'])
    print(f'{len(b)} purchases of {b["t"].nunique()} stocks', file=sys.stderr, flush=True)
    px = paid(t, prices[prices['liquid'] & prices['t'].isin(b['t'])])
    px = px[(px['price'] > 0) & np.isfinite(px['price'])]
    days = {k: [(r.period, str(iv.entry_day(r.period).date()), float(r.price)) for r in g.itertuples()]
            for k, g in px.groupby('t')}
    ciks = {str(tk): int(c) for c, _, tk, _ in data if tk}
    s, stats = scores(mu.SecClient(os.environ.get('SEC_USER_AGENT')), ciks, {k: v for k, v in days.items() if k in ciks})
    panel = px.merge(s, on=['t', 'period'])
    followed = blind_followed(b)
    panel = flags(panel, b, followed)
    r = summarize(panel, followed, {'rows': len(panel), 'stocks': int(panel['t'].nunique()),
                                    'quarters': int(panel['period'].nunique()), **stats})
    r['asof'] = str(idx.index[-1].date())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r, r['asof']), encoding='utf-8')
    print(report(r, r['asof']))


if __name__ == '__main__':
    main()
