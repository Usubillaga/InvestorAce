"""InvestorAce™ study: do the purchases with a high weight in the investor's list do better than the light ones? (owner,
28 Dec 2026: "prueba si las compras con más peso rinden más").

Purchases, weights, prices and entry as in investor_buys_study.py: new positions or +10% shares, at least 0.5% of the 13F
list, entry at the open 47 days after the quarter, excess vs the S&P 500 after 126 and 252 sessions.

Rules, fixed before the run:
  within    (decides) in every quarter the purchases of ONE investor are split at the middle by weight; heavy half minus
            light half (an odd one in the middle is left out, 2+ purchases needed), mean over the investors, one number a
            quarter. So the question is not which investor concentrates more, but whether his own large bets are his better ones
  groups    three = Druckenmiller, Tepper, Hohn (the follow rule); rest = the other 27, a check on other data
  passes    for `three` at 126 AND 252 sessions: difference above zero with Newey-West t >= 1.5 (owner's bar), positive in
            both halves of its quarters, 16+ quarters, the heavy half itself above the index; and for `rest` the difference
            is above zero at both. Otherwise weight stays information and changes nothing
  shuffles  the weights are dealt out again at random within each investor and quarter; share of draws below the result
  tables    (information) fixed bands of weight, only the largest purchase of each investor, and the weight ADDED by the
            purchase instead of the whole position
Limits: 13F weights leave out cash, bonds, shorts and foreign listings; the three were picked with hindsight, but not by
weight; companies that no longer trade are missing. Research only: nothing in the model changes with this file.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_volume_study as hv
import investor_buys_study as iv
import investor_paper_watch as ipw
import pead_hold_study as ph

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'investor_weight.json'
OUT_MD = ROOT / 'backtests' / 'investor_weight.md'
HOLDS, T_PASS, MIN_Q, DRAWS = (126, 252), 1.5, 16, 1000
BANDS = ((0.005, 0.01), (0.01, 0.03), (0.03, 0.05), (0.05, 0.10), (0.10, 1.01))
GROUPS = {'three': 'Druckenmiller, Tepper, Hohn (decides)', 'rest': 'The other 27 investors (check)'}


def halves(x, h, key='weight', order=None):
    """Quarterly means over the investors: heavy half, light half and their difference."""
    x = x.dropna(subset=[f'd{h}'])
    k = x[key].to_numpy(float) if order is None else order[:len(x)]
    x = x.assign(k=k).sort_values(['who', 'period', 'k'], ascending=[True, True, False], kind='stable')
    g = x.groupby(['who', 'period'])
    i, n = g.cumcount(), g['k'].transform('size')
    x = x.assign(side=np.where(i < n // 2, 'heavy', np.where(i >= n - n // 2, 'light', 'middle')))[n >= 2]
    m = x[x['side'] != 'middle'].groupby(['period', 'who', 'side'])[f'd{h}'].mean().unstack('side')
    if m.empty:
        return pd.DataFrame(columns=['heavy', 'light', 'diff'], index=pd.DatetimeIndex([]), dtype=float)
    return m.assign(diff=m['heavy'] - m['light']).groupby(level='period').mean()


def leg(s, h):
    if len(s) < 2:
        return {'quarters': len(s), 'mean': None, 'first': None, 'second': None, 't': None, 'ok': False}
    k = len(s) // 2
    r = {'quarters': len(s), 'mean': float(s.mean()), 'first': float(s.iloc[:k].mean()), 'second': float(s.iloc[k:].mean()),
         't': ph.nw_t(s.index, s, h // 63)}
    r['ok'] = bool(len(s) >= MIN_Q and r['first'] > 0 and r['second'] > 0 and (r['t'] or 0) >= T_PASS)
    return r


def shuffled(x, h, draws=DRAWS, seed=7):
    """Share of random re-dealings of the weights with a smaller difference than the real one."""
    rng, real = np.random.default_rng(seed), halves(x, h)['diff'].mean()
    null = [halves(x, h, order=rng.random(len(x)))['diff'].mean() for _ in range(draws)]
    return float(np.mean(np.array(null) < real))


def simple(x, h):
    """Mean of quarterly means, median and share above the index for a set of purchases."""
    x = x.dropna(subset=[f'd{h}'])
    if x.empty:
        return {'n': 0, 'mean': None, 'median': None, 'beat': None, 't': None}
    q = x.groupby('period')[f'd{h}'].mean()
    return {'n': int(len(x)), 'mean': float(q.mean()), 'median': float(x[f'd{h}'].median()),
            'beat': float((x[f'd{h}'] > 0).mean()), 't': ph.nw_t(q.index, q, h // 63)}


def summarize(b, draws=DRAWS):
    b = b.assign(added=b['weight'] * np.where(np.isinf(b['grew']), 1, 1 - 1 / b['grew']))
    three = b['who'].isin(ipw.FOLLOW)
    r = {'groups': {}}
    for g, x in (('three', b[three]), ('rest', b[~three])):
        d = {'purchases': int(len(x)), 'median_weight': float(x['weight'].median()) if len(x) else None}
        for h in HOLDS:
            q = halves(x, h)
            d[f'd{h}'] = {**leg(q['diff'], h), 'heavy': float(q['heavy'].mean()) if len(q) else None,
                          'light': float(q['light'].mean()) if len(q) else None, 'shuffles': shuffled(x, h, draws),
                          'added': leg(halves(x, h, 'added')['diff'], h)}
        d['bands'] = [{'low': lo, 'high': hi, **{f'd{h}': simple(x[x['weight'].between(lo, hi, inclusive='left')], h)
                                               for h in HOLDS}} for lo, hi in BANDS]
        top = x.sort_values('weight', ascending=False).drop_duplicates(['who', 'period'])
        d['largest'] = {f'd{h}': simple(top, h) for h in HOLDS}
        d['all'] = {f'd{h}': simple(x, h) for h in HOLDS}
        r['groups'][g] = d
    a, z = r['groups']['three'], r['groups']['rest']
    r['each'] = {w: {f'd{h}': leg(halves(b[b['who'] == w], h)['diff'], h) for h in HOLDS} for w in ipw.FOLLOW}
    r['passes'] = bool(all(a[f'd{h}']['ok'] and a[f'd{h}']['heavy'] > 0 and (z[f'd{h}']['mean'] or 0) > 0 for h in HOLDS))
    return r


def report(r, asof):
    def p(x):
        return '—' if x is None else f'{x * 100:+.1f}%'

    def t(x):
        return '—' if x is None else f'{x:.1f}'

    def share(x):
        return '—' if x is None else f'{x * 100:.0f}%'
    L = [f'# InvestorAce™ — do the heavier purchases do better? ({asof})', '',
         'Purchases from the 13F lists, bought at the open 47 days after the quarter; excess vs the S&P 500. Weight = share of '
         'the investor\'s own list. Rules fixed before the run, with the owner\'s bar t >= 1.5. Research only.', '',
         f'**Heavier purchases of the followed investors do better: {"passes" if r["passes"] else "does not pass"}.**', '',
         '## Heavy half minus light half, within each investor and quarter', '',
         '| Investors | Sessions | Quarters | Heavy half | Light half | Difference | First half | Second half | t | '
         'Better than shuffled weights | By weight added |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for g, name in GROUPS.items():
        for h in HOLDS:
            x = r['groups'][g][f'd{h}']
            L.append(f'| {name} | {h} | {x["quarters"]} | {p(x["heavy"])} | {p(x["light"])} | {p(x["mean"])} | {p(x["first"])} | '
                     f'{p(x["second"])} | {t(x["t"])} | {share(x["shuffles"])} | {p(x["added"]["mean"])} (t {t(x["added"]["t"])}) |')
    L += ['', '| Investor | Difference 126 | t | Quarters | Difference 252 | t |', '|---|---:|---:|---:|---:|---:|']
    for w, x in r['each'].items():
        L.append(f'| {w} | {p(x["d126"]["mean"])} | {t(x["d126"]["t"])} | {x["d126"]["quarters"]} | {p(x["d252"]["mean"])} | '
                 f'{t(x["d252"]["t"])} |')
    for g, name in GROUPS.items():
        d = r['groups'][g]
        L += ['', f'## By weight: {name.split(" (")[0]}', '',
              '| Weight in the list | Purchases | 126 sessions | t | Beat the index | 252 sessions | Median 252 | t | Beat the index |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        rows = [(f'{b["low"] * 100:g}% to {b["high"] * 100:g}%' if b['high'] < 1 else f'{b["low"] * 100:g}% or more', b)
                for b in d['bands']]
        for label, x in [*rows, ('Only the largest purchase of each investor', d['largest']), ('All', d['all'])]:
            a, z = x['d126'], x['d252']
            L.append(f'| {label} | {a["n"]:,} | {p(a["mean"])} | {t(a["t"])} | {share(a["beat"])} | {p(z["mean"])} | '
                     f'{p(z["median"])} | {t(z["t"])} | {share(z["beat"])} |')
    return '\n'.join(L) + '\n'


def main():
    t, _ = iv.load()
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    named = {c for v in iv.NAMED.values() for c in v}
    t = t[t['cik'].isin(named)]
    periods = [pd.Timestamp(p) for p in sorted(t['period'].unique()) if pd.Timestamp(p).is_quarter_end]
    want, rows = sorted(t['t'].dropna().unique()), []
    for i in range(0, len(want), hv.CHUNK):
        for k, f in hv.download(want[i:i + hv.CHUNK]).items():
            rows += iv.quarter_rows(k, f, idx, periods)
        print(f'{min(i + hv.CHUNK, len(want))}/{len(want)} tickers', file=sys.stderr, flush=True)
    prices = pd.DataFrame(rows)
    b = iv.purchases(t[t['period'].isin(periods)], prices)
    b = b.merge(prices.loc[prices['liquid'], ['t', 'period', 'd126', 'd252']], on=['t', 'period'])
    r = summarize(b)
    r['asof'] = str(idx.index[-1].date())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r, r['asof']), encoding='utf-8')
    print(report(r, r['asof']))


if __name__ == '__main__':
    main()
