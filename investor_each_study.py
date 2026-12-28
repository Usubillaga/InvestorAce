"""InvestorAce™ study: the 30 famous investors one by one, and whether past success tells whom to follow (owner,
28 Dec 2026: "Burry, Druckenmiller, etc.", after the tables of Buffett, Tepper and Ackman).

Purchases, tickers and filing days as in investor_copy_study.py (new positions or +10% shares, at least 0.5% of the list).
Rules, fixed before the run:
  hold      from the open after the day the list was filed, 126 and 252 sessions, excess vs the S&P 500
  average   one equal-weight mean per investor and quarter; Newey-West t on the quarterly means
  passes    an investor passes when at 126 AND 252 sessions the mean is above zero with t >= 1.5 (owner's bar) and
            positive before and from 2020, with at least 15 quarters in each half; else "too few" or "no"
  chance    with that many investors tested, some pass by luck: the number expected if none had any edge is taken from
            2,000 redraws in which each quarter's sign is flipped at random for all investors together
  persist   (decides) investors with 15 quarters in each half, ranked by their mean 126-session excess before 2020: the
            rank correlation with their mean from 2020, and the mean from 2020 of the better third minus the worse third.
            Following past winners WORKS when both are above zero and the correlation beats 90% of 2,000 shuffles.
Limits: all 30 were picked with hindsight, so their averages are too high; companies that no longer trade are missing;
lists show neither short positions nor sales within the quarter. Research only: no rule in InvestorAce reads this.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_volume_study as hv
import investor_buys_study as iv
import investor_copy_study as cs

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'investor_each.json'
OUT_MD = ROOT / 'backtests' / 'investor_each.md'
HOLDS, T_PASS, SPLIT, DRAWS = (126, 252), 1.5, iv.SPLIT, 2000


def quarterly(ev, h):
    """{investor: quarterly mean excess}, one column per investor."""
    x = ev.dropna(subset=[f'a{h}']).drop_duplicates(['who', 'period', 't'])
    return x.groupby(['period', 'who'])[f'a{h}'].mean().unstack('who').sort_index()


def lag(h):
    return h // 63


def passes(legs):
    if not all(x['enough'] for x in legs):
        return 'too few'
    return 'yes' if all(cs.ok(x) for x in legs) else 'no'


def fast_t(m, k):
    """Newey-West t of every column of m (quarters x investors, NaN = no purchase), gaps closed as in pead_hold_study."""
    out = np.full(m.shape[1], np.nan)
    for j in range(m.shape[1]):
        v = m[:, j][~np.isnan(m[:, j])]
        n = len(v)
        if n < 6:
            continue
        e = v - v.mean()
        s = (e @ e) / n + sum(2 * (1 - i / (k + 1)) * (e[i:] @ e[:-i]) / n for i in range(1, min(k, n - 1) + 1))
        out[j] = v.mean() / np.sqrt(s / n) if s > 0 else np.nan
    return out


def luck(q, names, draws=DRAWS, seed=7):
    """Mean number of investors that pass, and the 95th percentile, when no one has an edge."""
    rng = np.random.default_rng(seed)
    base = {h: q[h].reindex(columns=names) for h in HOLDS}
    base = {h: b - b.mean() for h, b in base.items()}
    idx = base[HOLDS[0]].index.union(base[HOLDS[1]].index)
    base = {h: b.reindex(idx).to_numpy() for h, b in base.items()}
    early, n = np.asarray(idx < SPLIT), []
    blocks = np.arange(len(idx)) // 4                       # a year at a time: the holding periods overlap
    with np.errstate(all='ignore'):
        for _ in range(draws):
            sign = rng.choice([-1.0, 1.0], blocks[-1] + 1)[blocks][:, None]
            good = np.ones(len(names), bool)
            for h in HOLDS:
                m = base[h] * sign
                good &= (fast_t(m, lag(h)) >= T_PASS) & (np.nanmean(m[early], 0) > 0) & (np.nanmean(m[~early], 0) > 0)
            n.append(good.sum())
    return {'mean': float(np.mean(n)), 'p95': float(np.percentile(n, 95))}


def persist(q, names, draws=DRAWS, seed=7):
    m = q[126].reindex(columns=names)
    a, b = m[m.index < SPLIT].mean(), m[m.index >= SPLIT].mean()
    ra, rb = a.rank().to_numpy(), b.rank().to_numpy()
    rho = float(np.corrcoef(ra, rb)[0, 1])
    rng = np.random.default_rng(seed)
    null = [np.corrcoef(ra, rng.permutation(rb))[0, 1] for _ in range(draws)]
    k = max(1, len(names) // 3)
    order = a.sort_values(ascending=False).index
    top, low = float(b[order[:k]].mean()), float(b[order[-k:]].mean())
    share = float(np.mean(np.array(null) < rho))
    return {'investors': len(names), 'rho': rho, 'beats_shuffles': share, 'top': top, 'low': low, 'third': k,
            'best_before': list(order[:k]), 'works': bool(rho > 0 and top > low and share >= 0.90)}


def summarize(ev, latest):
    ev = ev[ev['named']]
    q = {h: quarterly(ev, h) for h in HOLDS}
    rows = []
    for n in iv.NAMED:
        x = ev[ev['who'] == n]
        legs = {h: cs.leg(q[h][n], lag(h)) if n in q[h] else cs.leg(pd.Series(dtype=float, index=pd.DatetimeIndex([])), 1)
                for h in HOLDS}
        r = {'who': n, 'purchases': int(len(x)), 'last': str(x['period'].max().date()) if len(x) else None,
             'passes': passes(list(legs.values()))}
        for h in HOLDS:
            v = x[f'a{h}'].dropna()
            r[f'd{h}'] = {**legs[h], 'median': float(v.median()) if len(v) else None,
                          'beat': float((v > 0).mean()) if len(v) else None}
        rows.append(r)
    tested = [r['who'] for r in rows if r['passes'] != 'too few']
    rows.sort(key=lambda r: (r['passes'] == 'too few', -(r['d252']['mean'] if r['d252']['mean'] is not None else -9)))
    return {'rows': rows, 'tested': len(tested), 'passed': [r['who'] for r in rows if r['passes'] == 'yes'],
            'luck': luck(q, tested) if tested else None, 'persist': persist(q, tested) if len(tested) >= 6 else None,
            'latest': latest}


def latest_buys(t, frames, idx):
    """The five largest purchases of every investor in the newest quarter."""
    t = t[t['cik'].isin({c for v in iv.NAMED.values() for c in v})]
    periods = [pd.Timestamp(p) for p in sorted(p for p in t['period'].unique() if pd.Timestamp(p).is_quarter_end)[-2:]]
    t = t[t['period'].isin(periods)]
    px = pd.DataFrame([r for k in t['t'].dropna().unique() if k in frames for r in iv.quarter_rows(k, frames[k], idx, periods)])
    b = iv.purchases(t, px)
    b = b[(b['period'] == periods[-1]) & b['who'].isin(iv.NAMED)].merge(px[['t', 'period', 'avg', 'now']], on=['t', 'period'])
    out = {}
    for w, g in b.sort_values('weight', ascending=False).groupby('who'):
        out[w] = [{'t': r.t, 'weight': r.weight, 'grew': None if np.isinf(r.grew) else r.grew - 1, 'now': r.now}
                  for r in g.head(5).itertuples()]
    return {'period': str(periods[-1].date()), 'buys': out}


def report(r, asof):
    def p(x, d=1):
        return '—' if x is None else f'{x * 100:+.{d}f}%'

    def t(x):
        return '—' if x is None else f'{x:.1f}'
    pe, lu = r['persist'], r['luck']
    L = [f'# InvestorAce™ — the 30 famous investors one by one ({asof})', '',
         'Purchases bought at the open after the list was filed; mean excess vs the S&P 500, one mean per quarter. Rules fixed '
         'before the run, with the owner\'s bar t >= 1.5. All 30 were picked with hindsight. Research only.', '']
    if lu:
        L += [f'**{len(r["passed"])} of {r["tested"]} investors with enough quarters pass; by luck alone it would be '
              f'{lu["mean"]:.1f} on average (up to {lu["p95"]:.0f} in 95% of draws).**', '']
    if pe:
        L += [f'**Following past winners {"works" if pe["works"] else "does not work"}:** rank correlation before / from 2020 '
              f'{pe["rho"]:+.2f} (better than {pe["beats_shuffles"] * 100:.0f}% of shuffles); from 2020 the better third '
              f'({", ".join(pe["best_before"])}) made {p(pe["top"])} vs {p(pe["low"])} for the worse third after 126 sessions.', '']
    L += ['| Investor | Purchases | Last list with purchases | 126 sessions | t | 252 sessions | t | Median 252 | Beat the index | '
          'Before 2020 | From 2020 | Passes |', '|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for x in r['rows']:
        a, b = x['d126'], x['d252']
        L.append(f'| {x["who"]} | {x["purchases"]} | {x["last"] or "—"} | {p(a["mean"])} | {t(a["t"])} | {p(b["mean"])} | {t(b["t"])} | '
                 f'{p(b["median"])} | {"—" if b["beat"] is None else format(b["beat"] * 100, ".0f") + "%"} | {p(b["early"])} | '
                 f'{p(b["late"])} | {x["passes"]} |')
    L += ['', f'## Largest purchases in the quarter to {r["latest"]["period"]}', '',
          '| Investor | Stock (purchase, share of the list, price now vs the quarter average) |', '|---|---|']
    for w in iv.NAMED:
        g = r['latest']['buys'].get(w)
        cell = 'none, or no list' if not g else '; '.join(
            f'{x["t"]} ({"new" if x["grew"] is None else p(x["grew"], 0)}, {x["weight"] * 100:.1f}%, {p(x["now"], 0)})' for x in g)
        L.append(f'| {w} | {cell} |')
    return '\n'.join(L) + '\n'


def main():
    t, days = cs.load()
    t = t[t['cik'].isin({c for v in iv.NAMED.values() for c in v})]
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    tickers, frames = sorted(t['t'].dropna().unique()), {}
    for i in range(0, len(tickers), hv.CHUNK):
        frames.update(hv.download(tickers[i:i + hv.CHUNK]))
    cs.AFTER = HOLDS
    ev = cs.events(t, days, frames, idx)
    r = summarize(ev, latest_buys(t, frames, idx))
    r['asof'] = str(idx.index[-1].date())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r, r['asof']), encoding='utf-8')
    print(report(r, r['asof']))


if __name__ == '__main__':
    main()
