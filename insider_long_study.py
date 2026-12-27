"""InvestorAce™ study: insider purchases held 1 to 4 years (owner, 27 Dec 2026: "repeat the insider-buying backtest and
check its effect after 3 to 4 years, e.g. OXY, BSX, companies like that; not necessarily in stage 2, but on the NYSE
or in the S&P 500").

Follows insider_study.py (same SEC Form 4 data sets, same officer/director open-market purchases, same events):
  opp      $25k+ purchase by an insider who did not buy in the same month in each of the 3 previous years (2009 on)
  cluster  3+ different insiders within 30 days
  any      any $25k+ purchase
  big      a purchase of $1M or more (new here, fixed before the run)
each first per company per 90 days, event day = the Form 4 filing day, entry at the next open.
Groups (a stock can be in several): sp = ever in the S&P 500 (point-in-time member file), nyse = listed on the NYSE
today (SEC ticker file), all = every NYSE and Nasdaq stock in the universe. Stage: all, and stage 2 beside it.
Holds: 1, 2, 3 and 4 years (252, 504, 756, 1008 sessions), buy and hold. Excess = stock return minus the S&P 500 from
the entry open to the exit close; also per year. Baseline = 1-in-20 sample of liquid days in the same group and stage,
held alike.

Passes (fixed before the run): opp, group sp, all stages, at 3 AND at 4 years: mean and median excess above the
baseline for events of 2006-2013 and of 2014 on, and a Newey-West t >= 2.0 of the monthly gap to the baseline (event
mean minus baseline mean in the same month; lag = months held). The gap to the baseline, not the excess, is tested:
over 4 years survivors beat the index anyway. Survivors only, no costs. Research only.
"""
import json
import math
import sys

import numpy as np
import pandas as pd

import edge_trio_study as et
import hammer_volume_study as hv
import insider_study as ins
import pead_hold_study as ph
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'insider_long.json'
OUT_MD = ROOT / 'backtests' / 'insider_long.md'
HOLDS = (252, 504, 756, 1008)
HOLD_LABEL = {252: '1 year', 504: '2 years', 756: '3 years', 1008: '4 years'}
LABELS = ('opp', 'cluster', 'any', 'big')
GROUPS = ('sp', 'nyse', 'all')
GROUP_LABEL = {'sp': 'ever in the S&P 500 (decides)', 'nyse': 'listed on the NYSE', 'all': 'all NYSE and Nasdaq'}
BIG = 1_000_000.0
SPLIT = pd.Timestamp('2014-01-01')
JUDGE = (756, 1008)
EVERY = 20                      # baseline 1 day in 20: 4 holds x 3 groups x 2 stages per day
T_PASS = 2.0


def big_events(p):
    """{cik: [(day, 'big')]}: $1M+ purchases, first per company per 90 days."""
    out = {}
    for cik, g in p[p['value'] >= BIG].groupby('cik'):
        out[int(cik)] = [(str(d.date()), 'big') for d in ins._thin(g['filed'].sort_values())]
    return out


def holds(o, c, io, ic, days):
    """{h: (excess, return, index return)} buying at the open after each day, held h sessions."""
    n = len(c)
    days = np.asarray(days, int)
    ent = days + 1
    out = {}
    for h in HOLDS:
        j = days + h
        ok = (ent < n) & (j < n)
        e, jj = np.minimum(ent, n - 1), np.minimum(j, n - 1)
        with np.errstate(invalid='ignore', divide='ignore'):
            r = np.where(ok, c[jj] / o[e] - 1, np.nan)
            ri = np.where(ok, ic[jj] / io[e] - 1, np.nan)
        x = r - ri
        bad = ~np.isfinite(x)
        x[bad], r[bad], ri[bad] = np.nan, np.nan, np.nan
        out[h] = (x, r, ri)
    return out


def scan(t, f, idx, groups, events, ev, base, start=ins.START):
    f = f.dropna(subset=['Open', 'Close'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 300:
        return
    ix = idx.reindex(f.index)
    o, c, v = f['Open'].to_numpy(float), f['Close'].to_numpy(float), f['Volume'].to_numpy(float)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    dates = f.index
    st = et.stage_of(c)
    with np.errstate(invalid='ignore'):
        dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
        liquid = (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
    ok = (dates >= start) & liquid & ~np.isnan(st)

    def put(store, keyf, idxs, res):
        d = dates[idxs].to_numpy('datetime64[D]')
        for s in (2, 'all'):
            m = np.ones(len(idxs), bool) if s == 'all' else st[idxs] == s
            if not m.any():
                continue
            for h, (x, r, ri) in res.items():
                for g in groups:
                    store.add(keyf(g, s, h), d[m], x[m], r[m], ri[m])
    pick = np.flatnonzero(ok)
    pick = pick[pick % EVERY == sum(map(ord, t)) % EVERY]
    if len(pick):
        put(base, lambda g, s, h: (g, s, h), pick, holds(o, c, io, ic, pick))
    if not events:
        return
    d0 = dates.searchsorted(pd.DatetimeIndex([e[0] for e in events]))
    labs = np.array([e[1] for e in events])
    keep = d0 < len(dates)
    d0, labs = d0[keep], labs[keep]
    keep = ok[d0]
    d0, labs = d0[keep], labs[keep]
    for lab in LABELS:
        m = labs == lab
        if m.any():
            put(ev, lambda g, s, h, lab=lab: (lab, g, s, h), d0[m], holds(o, c, io, ic, d0[m]))


def _stats(df, h):
    if not len(df):
        return {'n': 0}
    x, r, ri = (df[k].to_numpy(float) for k in ('x', 'r', 'held'))   # 'held' carries the index return here
    yrs = h / 252
    with np.errstate(invalid='ignore'):
        per_year = np.nanmedian((1 + r) ** (1 / yrs) - (1 + ri) ** (1 / yrs))
    return {'n': int(len(x)), 'mean': float(x.mean()), 'median': float(np.median(x)), 'hit': float((x > 0).mean()),
            'ret': float(r.mean()), 'ret_median': float(np.median(r)), 'per_year_median': float(per_year)}


def gap_t(e, b, h):
    """Newey-West t of the monthly mean of events minus the monthly mean of the baseline."""
    if not len(e) or not len(b):
        return None, None
    me = e.groupby(e['date'].dt.to_period('M'))['x'].mean()
    mb = b.groupby(b['date'].dt.to_period('M'))['x'].mean()
    d = (me - mb).dropna()
    if len(d) < 12:
        return None, (float(d.mean()) if len(d) else None)
    return ph.nw_t(d.index.to_timestamp(), d.to_numpy(), max(1, math.ceil(h / 21))), float(d.mean())


def judge(ev, base, lab, g, s, h):
    e, b = ev.frame((lab, g, s, h)), base.frame((g, s, h))
    res = {}
    for half, me, mb in (('all', None, None), ('early', e['date'] < SPLIT, b['date'] < SPLIT),
                         ('late', e['date'] >= SPLIT, b['date'] >= SPLIT)):
        res[half] = {'sig': _stats(e if me is None else e[me], h), 'base': _stats(b if mb is None else b[mb], h)}
    res['t'], res['gap'] = gap_t(e, b, h)
    ok = res['t'] is not None and res['t'] >= T_PASS
    for half in ('early', 'late'):
        x, bb = res[half]['sig'], res[half]['base']
        ok = ok and bool(x.get('n') and bb.get('n') and x['mean'] > bb['mean'] and x['median'] > bb['median'])
    res['passes'] = bool(ok)
    return res


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}}
    for lab in LABELS:
        for g in GROUPS:
            for s in (2, 'all'):
                out['tables'][f'{lab}|{g}|{s}'] = {str(h): judge(ev, base, lab, g, s, h) for h in HOLDS}
    t = out['tables']['opp|sp|all']
    out['decides'] = all(t[str(h)]['passes'] for h in JUDGE)
    return out


def _p(x, d=1):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — insider purchases held 1 to 4 years (Form 4, SEC) ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; {cov["purchases"]:,} officer and director '
         'open-market purchases. opp = $25k+ by an insider who did not buy in the same month in each of the 3 '
         'previous years; cluster = 3+ insiders within 30 days; any = any $25k+; big = $1M+.'
         'Net of sales in the same filing (a sale and buy-back is dropped); a joint filing counts once. '
         'Entry at the open after '
         'the Form 4 filing day, held 1-4 years. Excess vs the S&P 500; baseline = sampled liquid days in the same '
         'group and stage, held alike; "gap" = events minus baseline in the same month, its t is Newey-West. Survivors '
         'only, no costs. Rules fixed before the run; research only.', '',
         f'**Verdict (opp, ever in the S&P 500, all stages, 3 and 4 years): '
         f'{"passes" if r["decides"] else "does not pass"}.**', '']
    for g in GROUPS:
        for s in ('all', 2):
            L += [f'## {GROUP_LABEL[g]} — {"all stages" if s == "all" else "stage 2"}', '',
                  '| Event | Hold | Events | Excess (mean) | Median | Beat the index | Median per year | Base excess '
                  '| Gap to base | 2006–13 vs base | 2014– vs base | t of gap | Passes |',
                  '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
            for lab in LABELS:
                for h in HOLDS:
                    v = r['tables'][f'{lab}|{g}|{s}'][str(h)]
                    a, b = v['all']['sig'], v['all']['base']
                    if not a.get('n'):
                        continue
                    e = []
                    for half in ('early', 'late'):
                        x, bb = v[half]['sig'], v[half]['base']
                        e.append(_p(x['mean'] - bb['mean']) if x.get('n') and bb.get('n') else '—')
                    t = '—' if v['t'] is None else f'{v["t"]:.1f}'
                    L.append(f'| {lab} | {HOLD_LABEL[h]} | {a["n"]:,} | {_p(a["mean"])} | {_p(a["median"])} | '
                             f'{a["hit"] * 100:.0f}% | {_p(a["per_year_median"])} | {_p(b.get("mean"))} | '
                             f'{_p(v["gap"])} | {e[0]} | {e[1]} | {t} | {"yes" if v["passes"] else "no"} |')
            L.append('')
    if meta.get('examples'):
        L += ['## Examples asked for', '']
        L += [f'- {x}' for x in meta['examples']]
        L.append('')
    return '\n'.join(L)


def examples(by_cik, frames, cik_of, idx, names=('OXY', 'BSX')):
    """Each opp / big event of the named stocks with its 1-4 year excess, for the report."""
    out = []
    for t in names:
        f = frames.get(t)
        cik = cik_of.get(t)
        if f is None or cik is None:
            continue
        f = f.dropna(subset=['Open', 'Close'])
        ix = idx.reindex(f.index)
        evs = [d for d, lab in by_cik.get(cik, []) if lab in ('opp', 'big')]
        for d in sorted(set(evs)):
            i = int(f.index.searchsorted(pd.Timestamp(d)))
            if i >= len(f):
                continue
            res = holds(f['Open'].to_numpy(float), f['Close'].to_numpy(float), ix['Open'].to_numpy(float),
                        ix['Close'].to_numpy(float), [i])
            cells = ', '.join(f'{HOLD_LABEL[h]} {_p(res[h][0][0])}' for h in HOLDS if np.isfinite(res[h][0][0]))
            out.append(f'{t} filed {d}: {cells or "too recent"}')
    return out


def main():
    import panic_backtest as pb
    data = et._get(et.TICKERS_URL)['data']
    pairs = et.universe(data)
    nyse = {t for _, _, t, x in data if x == 'NYSE'}
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    purchases = ins.load()
    by_cik = ins.events(purchases)
    for cik, evs in big_events(purchases).items():
        by_cik.setdefault(cik, []).extend(evs)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base = ph.Store(), ph.Store()
    cik_of = dict(pairs)
    tickers = [t for t, _ in pairs]
    got, keep = 0, {}
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            groups = ['all'] + (['sp'] if t in ever else []) + (['nyse'] if t in nyse else [])
            scan(t, f, idx, groups, by_cik.get(cik_of[t], []), ev, base)
            if t in ('OXY', 'BSX'):
                keep[t] = f
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    result = summarize(ev, base, {'purchases': int(len(purchases))})
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got,
            'examples': examples(by_cik, keep, cik_of, idx)}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
