"""InvestorAce™ study: how much of the insiders' edge is gone before we can read the Form 4? (owner, 28 Dec 2026:
"Sí, mide la ventaja de los directivos antes de publicarse").

Why: Ozlen and Batumoglu (SSRN 5966834, Dec 2025) report that 70-80% of the insider edge in Russell 2000 stocks is lost
between the purchase and the first day an outsider can act. All our insider studies enter after the filing and none
passed; this measures whether delay is the reason. It is a diagnosis, not a buy signal.

Rules, fixed before the run:
  event     officers' and directors' open-market purchases of $25,000+ (Form 4, insider_study.py), filed 0-7 days
            after the first purchase in the filing; one per stock in 30 days; "big" = $1,000,000+, reported beside it
  stock     close >= $5 and 20-day dollar volume >= $1M on the purchase day
  groups    member = in the S&P 500 on the purchase day (point-in-time lists); other = every other NYSE/Nasdaq stock
  lost      excess vs the S&P 500 from the close of the purchase day to the first open after the filing day
  left      excess from that open to the close 20, 60 and 126 sessions later
  edge      leg minus the same leg, with the same number of sessions, on ordinary days (one in ten) of the same group
            and month; every excess is capped at +/-100%
  share     lost / (lost + left), from the average edges, with a 90% range from resampling whole years; only shown
            when lost + left is positive in at least 90% of the resamples
Verdicts, per group, all $25,000+ purchases:
  lost      real when its edge is above zero with Newey-West t >= 2.5 on monthly means and positive in 2006-2015 and
            in 2016-now
  left      real when the same holds at 60 sessions
  both need 200 events in each half.
Limits: the insider's own price is not used, so a rise during the purchase day is not counted as lost; insiders often
buy after falls, and ordinary days do not correct for the rebound that follows falls; companies that no longer trade
are missing; no costs. Research only: no rule in InvestorAce reads this.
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
import insider_study as ins
import pead_hold_study as ph
import pead_insider_members_study as pm

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'insider_delay.json'
OUT_MD = ROOT / 'backtests' / 'insider_delay.md'
START, SPLIT = ins.START, ins.SPLIT
HOLDS, MAX_K, MAX_DELAY, THIN, EVERY = (20, 60, 126), 8, 7, 30, 10
MIN_HALF, T_PASS, DRAWS = 200, 2.5, 2000
LABELS = {'any': 'Purchases of $25,000+', 'big': 'Purchases of $1,000,000+'}
MIN_VALUE = {'any': ins.MIN_VALUE, 'big': 1e6}
GROUPS = {'member': 'S&P 500 members', 'other': 'Other NYSE and Nasdaq stocks'}


def purchases(p, floor):
    """{cik: [(trade day, filing day)]}, one per THIN days, for purchases of at least `floor` filed in time."""
    p = p[p['value'] >= floor].dropna(subset=['filed', 'tdate'])
    late = (p['filed'] - p['tdate']).dt.days
    p = p[(late >= 0) & (late <= MAX_DELAY)].sort_values(['filed', 'tdate'])
    out = {}
    for cik, g in p.groupby('cik'):
        rows, last = [], None
        for t, f in zip(g['tdate'], g['filed']):
            if last is None or (f - last).days >= THIN:
                rows.append((t, f))
                last = f
        out[int(cik)] = rows
    return out


def excess(num, den, inum, iden):
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.clip(num / den - inum / iden, -1, 1)


def legs(o, c, io, ic, days, ks):
    """(lost, {hold: left}) for purchase sessions `days` with the entry `ks` sessions later; NaN when incomplete."""
    n = len(c)
    e = days + ks
    ok = e < n
    en = np.minimum(e, n - 1)
    lost = np.where(ok, excess(o[en], c[days], io[en], ic[days]), np.nan)
    left = {}
    for h in HOLDS:
        end = e + h - 1
        z = np.minimum(end, n - 1)
        left[h] = np.where(end < n, excess(c[z], o[en], ic[z], io[en]), np.nan)
    return lost, left


def scan(t, f, idx, member, buys):
    """(event rows, baseline monthly sums) for one stock."""
    f = ct.clean(f)
    if len(f) < 300:
        return None
    ix = idx.reindex(f.index)
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        ok = np.asarray(f.index >= START) & (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
    mem = member(f.index)
    month = np.asarray(f.index.year * 12 + f.index.month - 1)
    pick = np.flatnonzero(ok)
    pick = pick[pick % EVERY == sum(map(ord, t)) % EVERY]
    base = []
    if len(pick):
        cols = {f'k{k}': legs(o, c, io, ic, pick, k)[0] for k in range(1, MAX_K + 1)}
        cols.update({f'd{h}': x for h, x in legs(o, c, io, ic, pick, 1)[1].items()})
        b = pd.DataFrame(cols).assign(grp=np.where(mem[pick], 'member', 'other'), m=month[pick])
        base = b.groupby(['grp', 'm']).agg(['sum', 'count'])
    rows = []
    for lab, evs in buys.items():
        for td, fd in evs:
            i = int(f.index.searchsorted(td))
            k = int(f.index.searchsorted(fd, 'right')) - i
            if i >= len(c) or f.index[i] != td or not ok[i] or not 1 <= k <= MAX_K:
                continue
            lost, left = legs(o, c, io, ic, np.array([i]), k)
            rows.append({'lab': lab, 'grp': 'member' if mem[i] else 'other', 't': t, 'date': f.index[i], 'm': month[i],
                         'k': k, 'lost': lost[0], **{f'd{h}': left[h][0] for h in HOLDS}})
    return rows, base


def add_edges(d, base):
    """Subtract the mean of ordinary days of the same group and month (for `lost`, with the same k)."""
    mean = {c: base[(c, 'sum')] / base[(c, 'count')].where(base[(c, 'count')] > 0)
            for c in base.columns.get_level_values(0).unique()}
    key = pd.MultiIndex.from_frame(d[['grp', 'm']])
    out = d.copy()
    look = np.column_stack([mean[f'k{k}'].reindex(key).to_numpy() for k in range(1, MAX_K + 1)])
    out['e_lost'] = d['lost'] - look[np.arange(len(d)), d['k'].to_numpy() - 1]
    for h in HOLDS:
        out[f'e_d{h}'] = d[f'd{h}'] - mean[f'd{h}'].reindex(key).to_numpy()
    return out


def leg(q, col, lag):
    x = q.dropna(subset=[col])
    a, b = x[x['date'] < SPLIT], x[x['date'] >= SPLIT]
    r = {'n': int(len(x)), 'n_halves': [int(len(a)), int(len(b))],
         't': ph.nw_t(x['date'], x[col], lag) if len(x) else None}
    for name, y in (('edge', x), ('early', a), ('late', b)):
        r[name] = float(y[col].mean()) if len(y) else None
    raw = x[col[2:]]
    r['raw'], r['median'] = (float(raw.mean()), float(raw.median())) if len(x) else (None, None)
    r['enough'] = min(r['n_halves']) >= MIN_HALF
    r['real'] = bool(r['enough'] and r['t'] is not None and r['t'] >= T_PASS and r['early'] > 0 and r['late'] > 0)
    return r


def share(q, h, rng):
    """lost / (lost + left) from average edges, with a 90% range over resampled years."""
    x = q.dropna(subset=['e_lost', f'e_d{h}'])
    if len(x) < MIN_HALF:
        return None
    g = x.groupby(x['date'].dt.year)
    s = np.column_stack([g['e_lost'].sum(), g[f'e_d{h}'].sum()])
    lost, left = s.sum(axis=0) / len(x)
    draw = s[rng.integers(0, len(s), (DRAWS, len(s)))].sum(axis=1)
    tot = draw.sum(axis=1)
    r = {'n': int(len(x)), 'lost': float(lost), 'left': float(left), 'clear': bool((tot > 0).mean() >= 0.9)}
    if r['clear'] and lost + left > 0:
        r['share'] = float(lost / (lost + left))
        r['range'] = [float(v) for v in np.quantile((draw[:, 0] / tot)[tot > 0], [0.05, 0.95])]
    return r


def summarize(d, base, coverage):
    d = add_edges(d, base)
    rng = np.random.default_rng(1)
    out = {'coverage': coverage, 'tables': {}, 'shares': {}, 'verdict': {}}
    for lab in LABELS:
        for g in GROUPS:
            q = d[(d['lab'] == lab) & (d['grp'] == g)]
            out['tables'][f'{lab}|{g}'] = {'lost': leg(q, 'e_lost', 1),
                                           **{f'd{h}': leg(q, f'e_d{h}', math.ceil(h / 21)) for h in HOLDS},
                                           'sessions': float(q['k'].median()) if len(q) else None}
            out['shares'][f'{lab}|{g}'] = {f'd{h}': share(q, h, rng) for h in HOLDS}

    def word(x):
        return 'real' if x['real'] else 'not shown' if x['enough'] else 'too few'
    for g in GROUPS:
        t = out['tables'][f'any|{g}']
        out['verdict'][g] = {'lost': word(t['lost']), 'left': word(t['d60'])}
    return out


def _p(x, d=2):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def report(r, meta):
    c = r['coverage']
    L = [f'# InvestorAce™ — insider purchases: what is gone before the Form 4 is public ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; {c["events"]:,} purchases of $25,000+ since Apr '
         '2006, one per stock in 30 days, filed within 7 days. Lost = from the close of the purchase day to the first '
         'open after the filing day. Left = from that open. Edge = excess vs the S&P 500 minus ordinary days of the '
         'same group and month. Rules fixed before the run; research only.', '',
         '**Verdict: ' + '; '.join(f'{GROUPS[g]} — edge before publication: {v["lost"]}, edge left at 60 sessions: '
                                   f'{v["left"]}' for g, v in r['verdict'].items()) + '.**', '']
    names = {'lost': 'Before we can buy (lost)', **{f'd{h}': f'Next {h} sessions (left)' for h in HOLDS}}
    for key, t in r['tables'].items():
        lab, g = key.split('|')
        k = '—' if t['sessions'] is None else f'{t["sessions"]:.0f}'
        L += [f'## {GROUPS[g]} — {LABELS[lab]}', '', f'Median wait from purchase to our entry: {k} sessions.', '',
              '| Leg | Events | Excess (mean) | Median | Edge | 2006–15 | 2016– | t |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
        for n, title in names.items():
            x = t[n]
            L.append(f'| {title} | {x["n"]:,} | {_p(x["raw"])} | {_p(x["median"])} | {_p(x["edge"])} | '
                     f'{_p(x["early"])} | {_p(x["late"])} | {"—" if x["t"] is None else format(x["t"], ".1f")} |')
        L.append('')
        for h in HOLDS:
            s = r['shares'][key][f'd{h}']
            if s is None:
                txt = 'too few events'
            elif 'share' not in s:
                txt = 'not shown: the total edge is not clearly above zero'
            else:
                txt = f'{s["share"] * 100:.0f}% (90% range {s["range"][0] * 100:.0f}% to {s["range"][1] * 100:.0f}%)'
            L.append(f'- Share lost, measured to {h} sessions: {txt}')
        L.append('')
    return '\n'.join(L).rstrip() + '\n'


def main():
    import panic_backtest as pb
    dates, flags = pm.membership([(d, {pb.yahoo(t) for t in m}) for d, m in pb.fetch_members()])
    never = np.zeros(len(dates), bool)
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    p = ins.load()
    buys = {lab: purchases(p, v) for lab, v in MIN_VALUE.items()}
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    cik_of, tickers, rows, base, got = dict(pairs), [t for t, _ in pairs], [], None, 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        parts = [] if base is None else [base]
        for t, f in frames.items():
            r = scan(t, f, idx, lambda d, x=flags.get(t, never): pm.is_member(d, dates, x),
                     {lab: b.get(cik_of[t], []) for lab, b in buys.items()})
            if r:
                rows += r[0]
                parts += [r[1]] if len(r[1]) else []
        if parts:
            base = pd.concat(parts).groupby(level=[0, 1]).sum()
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    d = pd.DataFrame(rows)
    result = summarize(d, base, {'events': int((d['lab'] == 'any').sum())})
    meta = {'asof': str(idx.index[-1].date()), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
