"""InvestorAce™ study: insider purchases that were under water when reported (owner, 28 Dec 2026: "mira si las compras de
los directivos que al reportar estaban en negativo, cuando se volvieron positivas, cuantos directivos perdieron").

Rules, fixed before the run:
  purchase  officers' and directors' open-market purchases of $25,000+ (Form 4), filed 0-7 days after the trade;
            stock with close >= $5 and 20-day dollar volume >= $1M on the purchase day
  cost      the close of the purchase day (dividends and splits adjusted; the price actually paid is not used)
  negative  the last close up to the filing day is below the cost
Description (one purchase per insider and stock in 30 days), beside ordinary days (one in ten, two sessions' wait):
  back      sessions from the filing day until the first close at or above the cost; share back within 20-756 sessions
  lost      share still below the cost 252 and 756 sessions after the purchase; also per insider, value-weighted
Trades (one purchase per stock in 30 days), entry at the first open after the filing day:
  neg / pos under water or not when reported; deep = at least 5% under water; back = first bought at the open after the
            stock closes at or above the insider's cost again (negative ones, within 126 sessions)
  edge      excess vs the S&P 500 minus ordinary days of the same group and month that also fell / did not fall over
            two sessions (deep and back: minus all ordinary days); every excess is capped at +/-100%
Passes ("neg" decides, the rest is information), per group (S&P 500 members on the day / other NYSE and Nasdaq):
  at 60 AND 126 sessions the edge is above zero with Newey-West t >= 2.5 and positive in 2006-2015 and 2016-now, AND the
  plain mean excess vs the S&P 500 is above zero; at least 200 events in each half.
Limits: companies that no longer trade are missing, so losses are undercounted; no costs. Research only: no rule in
InvestorAce reads this.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import hammer_volume_study as hv
import insider_delay_study as dl
import insider_study as ins
import pead_hold_study as ph
import pead_insider_members_study as pm

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'insider_loss.json'
OUT_MD = ROOT / 'backtests' / 'insider_loss.md'
START, SPLIT, EVERY, THIN = ins.START, ins.SPLIT, 10, 30
HOLDS, JUDGE = (20, 60, 126, 252), (60, 126)
BACK, FATE, FAR, WAIT, REENTRY, DEEP = (20, 60, 126, 252, 756), (252, 756), 756, 2, 126, -0.05
MIN_HALF, T_PASS = 200, 2.5
GROUPS = dl.GROUPS
TRADES = {'neg': 'Under water when reported (decides)', 'pos': 'Not under water', 'deep': '5%+ under water',
          'back': 'Bought once back at the insider\'s cost'}


def timely(p):
    p = p[p['value'] >= ins.MIN_VALUE].dropna(subset=['filed', 'tdate'])
    late = (p['filed'] - p['tdate']).dt.days
    return p[(late >= 0) & (late <= dl.MAX_DELAY)].sort_values(['filed', 'tdate'])


def fate(c, day, rep):
    """Per purchase session `day` reported at session `rep`: gain when reported, sessions until back, later returns."""
    n = len(c)
    out = {'gain': c[rep] / c[day] - 1}
    pad = np.concatenate([c, np.full(FAR + 1, np.nan)])
    w = np.lib.stride_tricks.sliding_window_view(pad, FAR + 1)
    hit = np.empty((len(day),), float)
    for a in range(0, len(day), 2000):                      # in blocks, to keep memory small
        with np.errstate(invalid='ignore'):
            up = w[rep[a:a + 2000]] >= c[day[a:a + 2000], None]
        up[:, 0] = False
        hit[a:a + 2000] = np.where(up.any(axis=1), up.argmax(axis=1), np.inf)
    out['back'] = hit
    out['left'] = n - 1 - rep
    for h in FATE:
        out[f'r{h}'] = np.where(day + h < n, c[np.minimum(day + h, n - 1)] / c[day] - 1, np.nan)
    return pd.DataFrame(out)


def trade(o, c, io, ic, e):
    """{hold: excess vs the index} for entries at the open of sessions `e`."""
    n, out = len(c), {}
    for h in HOLDS:
        z = np.minimum(e + h - 1, n - 1)
        s = np.minimum(e, n - 1)
        out[f'd{h}'] = np.where(e + h - 1 < n, dl.excess(c[z], o[s], ic[z], io[s]), np.nan)
    return out


def scan(t, f, idx, member, buys):
    """(purchases, trades, ordinary days) of one stock as tables; None when it has too little history."""
    f = ct.clean(f)
    if len(f) < 300:
        return None
    ix = idx.reindex(f.index)
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    n = len(c)
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        ok = np.asarray(f.index >= START) & (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
    grp = np.where(member(f.index), 'member', 'other')
    month = np.asarray(f.index.year * 12 + f.index.month - 1)

    def table(day, rep):
        x = fate(c, day, rep).assign(grp=grp[day], m=month[day], date=f.index[day])
        return x.assign(**trade(o, c, io, ic, rep + 1))
    pick = np.flatnonzero(ok)
    pick = pick[(pick % EVERY == sum(map(ord, t)) % EVERY) & (pick + WAIT < n)]
    base = table(pick, pick + WAIT) if len(pick) else None
    if buys is None or not len(buys):
        return None, None, base
    day = f.index.searchsorted(buys['tdate'])
    rep = f.index.searchsorted(buys['filed'], 'right') - 1
    good = (day < n) & (rep >= day)
    good &= np.asarray(f.index)[np.minimum(day, n - 1)] == buys['tdate'].to_numpy()
    good &= ok[np.minimum(day, n - 1)]
    b, day, rep = buys[good], day[good], rep[good]
    if not len(b):
        return None, None, base
    x = table(day, rep).assign(t=t, owner=b['owner'].to_numpy(), value=b['value'].to_numpy(),
                               filed=b['filed'].to_numpy())
    keep = [i for _, g in x.groupby('owner') for i in thin(g)]
    tr = x.loc[thin(x)].copy()
    first = np.where((tr['gain'] < 0) & (tr['back'] <= REENTRY), rep[tr.index] + tr['back'], np.nan)
    again = tr[np.isfinite(first)].copy()
    if len(again):
        e = first[np.isfinite(first)].astype(int) + 1
        for k, val in trade(o, c, io, ic, e).items():
            again[k] = val
        s = np.minimum(e, n - 1)
        again['m'], again['date'] = month[s], f.index[s]
        again['kind'] = 'back'
    return x.loc[sorted(keep)], pd.concat([tr.assign(kind='first'), again]), base


def thin(g):
    out, last = [], None
    for i, d in zip(g.index, g['filed']):
        if last is None or (d - last).days >= THIN:
            out.append(i)
            last = d
    return out


# ---------- summary ----------

def describe(x):
    """How many were under water, when they came back, how many lost."""
    out = {'n': int(len(x)), 'neg_share': float((x['gain'] < 0).mean()) if len(x) else None, 'sides': {}}
    for side, y in (('neg', x[x['gain'] < 0]), ('pos', x[x['gain'] >= 0])):
        full = y[y['left'] >= FAR]
        r = {'n': int(len(y)), 'full': int(len(full)), 'back': {}, 'lost': {}}
        if side == 'neg':
            for h in BACK:
                r['back'][h] = float((full['back'] <= h).mean()) if len(full) else None
            b = full['back']
            r['median_back'] = float(b.median()) if len(b) and np.isfinite(b.median()) else None
        for h in FATE:
            z = y[f'r{h}'].dropna()
            r['lost'][h] = {'n': int(len(z)), 'share': float((z < 0).mean()) if len(z) else None,
                            'median': float(z.median()) if len(z) else None}
        out['sides'][side] = r
    return out


def per_insider(x):
    out = {}
    for h in FATE:
        y = x.dropna(subset=[f'r{h}'])
        g = (y['value'] * y[f'r{h}']).groupby(y['owner']).sum()
        out[h] = {'insiders': int(len(g)), 'lost': float((g < 0).mean()) if len(g) else None}
    return out


def ordinary(b):
    """Monthly means of ordinary days: all, after a fall and after no fall."""
    cols = [f'd{h}' for h in HOLDS]
    return {k: b[m].groupby(['grp', 'm'])[cols].mean() for k, m in
            (('all', b['gain'].notna()), ('neg', b['gain'] < 0), ('pos', b['gain'] >= 0))}


def leg(q, base, h):
    key = pd.MultiIndex.from_frame(q[['grp', 'm']])
    x = q.assign(e=q[f'd{h}'] - base[f'd{h}'].reindex(key).to_numpy()).dropna(subset=['e'])
    a, b = x[x['date'] < SPLIT], x[x['date'] >= SPLIT]
    r = {'n': int(len(x)), 'n_halves': [int(len(a)), int(len(b))],
         't': ph.nw_t(x['date'], x['e'], math.ceil(h / 21)) if len(x) else None}
    for name, y in (('edge', x), ('early', a), ('late', b)):
        r[name] = float(y['e'].mean()) if len(y) else None
    r['raw'], r['median'] = (float(x[f'd{h}'].mean()), float(x[f'd{h}'].median())) if len(x) else (None, None)
    r['enough'] = min(r['n_halves']) >= MIN_HALF
    r['passes'] = bool(r['enough'] and r['t'] is not None and r['t'] >= T_PASS and r['early'] > 0 and r['late'] > 0
                       and r['raw'] > 0)
    return r


def summarize(buys, trades, base, coverage):
    means = ordinary(base)
    first, back = trades[trades['kind'] == 'first'], trades[trades['kind'] == 'back']
    sets = {'neg': (first[first['gain'] < 0], 'neg'), 'pos': (first[first['gain'] >= 0], 'pos'),
            'deep': (first[first['gain'] <= DEEP], 'all'), 'back': (back, 'all')}
    out = {'coverage': coverage, 'describe': {}, 'ordinary': {}, 'trades': {}, 'verdict': {},
           'insiders': per_insider(buys)}
    for g in GROUPS:
        out['describe'][g] = describe(buys[buys['grp'] == g])
        out['ordinary'][g] = describe(base[base['grp'] == g])
        for k, (q, b) in sets.items():
            out['trades'][f'{k}|{g}'] = {f'd{h}': leg(q[q['grp'] == g], means[b], h) for h in HOLDS}
        t = [out['trades'][f'neg|{g}'][f'd{h}'] for h in JUDGE]
        out['verdict'][g] = ('passes' if all(x['passes'] for x in t) else
                             'does not pass' if all(x['enough'] for x in t) else 'too few')
    return out


def _p(x, d=1, sign=True):
    return '—' if x is None else f'{x * 100:{"+" if sign else ""}.{d}f}%'


def report(r, meta):
    c = r['coverage']
    L = [f'# InvestorAce™ — insider purchases that were under water when reported ({meta["asof"]})', '',
         f'{c["used"]:,} purchases of $25,000+ by {c["owners"]:,} officers and directors since Apr 2006 in {c["stocks"]:,} '
         f'stocks. Another {c["no_price"]:,} of {c["timely"]:,} timely purchases were at companies that no longer trade '
         'on the NYSE or Nasdaq (or have no prices): their losses are missing. Cost = close of the purchase day, with '
         'dividends. Rules fixed before the run; research only.', '',
         '**Verdict, buying those under water: ' + '; '.join(f'{GROUPS[g]}: {v}' for g, v in r['verdict'].items())
         + '.**', '']
    for g in GROUPS:
        a, b = r['describe'][g], r['ordinary'][g]
        L += [f'## {GROUPS[g]}', '', '| | Insider purchases | Ordinary days |', '|---|---:|---:|',
              f'| Under water when reported | {_p(a["neg_share"], sign=False)} of {a["n"]:,} | '
              f'{_p(b["neg_share"], sign=False)} |']
        x, y = a['sides']['neg'], b['sides']['neg']
        for h in BACK:
            L.append(f'| Of those, back at cost within {h} sessions | {_p(x["back"][h], sign=False)} | '
                     f'{_p(y["back"][h], sign=False)} |')
        L.append(f'| Median sessions until back | {x["median_back"] or "—"} | {y["median_back"] or "—"} |')
        for side, name in (('neg', 'Under water when reported'), ('pos', 'Not under water')):
            for h in FATE:
                p, q = a['sides'][side]['lost'][h], b['sides'][side]['lost'][h]
                L.append(f'| {name}: at a loss after {h} sessions (median return) | {_p(p["share"], sign=False)} '
                         f'({_p(p["median"])}) | {_p(q["share"], sign=False)} ({_p(q["median"])}) |')
        L += ['', '| Trade | Sessions | Events | Excess (mean) | Median | Edge | 2006–15 | 2016– | t | Passes |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for k, name in TRADES.items():
            for h in HOLDS:
                z = r['trades'][f'{k}|{g}'][f'd{h}']
                ok = 'yes' if z['passes'] else 'no' if z['enough'] else 'too few'
                L.append(f'| {name} | {h} | {z["n"]:,} | {_p(z["raw"])} | {_p(z["median"])} | {_p(z["edge"])} | '
                         f'{_p(z["early"])} | {_p(z["late"])} | {"—" if z["t"] is None else format(z["t"], ".1f")} | '
                         f'{ok if k == "neg" and h in JUDGE else f"({ok})"} |')
        L.append('')
    L += ['## Insiders who lost', '', '| After | Insiders | At a loss on all their purchases together |',
          '|---|---:|---:|']
    L += [f'| {h} sessions | {v["insiders"]:,} | {_p(v["lost"], sign=False)} |' for h, v in r['insiders'].items()]
    return '\n'.join(L) + '\n'


def main():
    import panic_backtest as pb
    dates, flags = pm.membership([(d, {pb.yahoo(t) for t in m}) for d, m in pb.fetch_members()])
    never = np.zeros(len(dates), bool)
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    p = timely(ins.load())
    by_cik = {int(c): g for c, g in p.groupby('cik')}
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    cik_of, tickers, priced = dict(pairs), [t for t, _ in pairs], set()
    parts = [[], [], []]
    for i in range(0, len(tickers), hv.CHUNK):
        for t, f in hv.download(tickers[i:i + hv.CHUNK]).items():
            r = scan(t, f, idx, lambda d, x=flags.get(t, never): pm.is_member(d, dates, x), by_cik.get(cik_of[t]))
            if r:
                priced.add(cik_of[t])
                for k, x in enumerate(r):
                    if x is not None and len(x):
                        num = x.select_dtypes('float64').columns
                        parts[k].append(x.astype({n: 'float32' for n in num}))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers', file=sys.stderr, flush=True)
    buys, trades, base = (pd.concat(x, ignore_index=True) for x in parts)
    cov = {'used': int(len(buys)), 'owners': int(buys['owner'].nunique()), 'stocks': int(buys['t'].nunique()),
           'timely': int(len(p)), 'no_price': int((~p['cik'].isin(priced)).sum())}
    result = summarize(buys, trades, base, cov)
    meta = {'asof': str(idx.index[-1].date())}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
