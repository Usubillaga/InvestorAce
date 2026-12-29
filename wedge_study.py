"""InvestorAce™ study: wedges and triangles on daily bars, which way they break and what follows (owner, 29 Dec 2026:
"backtest wedges", after a look at SanDisk's chart).

Universe, liquidity, comparison stocks, halves and t-value are those of volume_day_study.py (NYSE and Nasdaq companies of
today plus former S&P 500 members with Yahoo prices; close >= $5, 20-day dollar volume >= $1M; signals from 2000).

Fixed before the run:
  lines      a window of 40 sessions, or of 20 when the 40 show no pattern. Upper line = the straight line that lies above
             every high and is lowest at the middle of the window (it rests on one high in each half); lower line likewise
  touches    separate visits to within 10% of the starting width of a line: at least 2 per line and 5 together
  pattern    the gap between the lines shrinks by 40% or more and was at least 5% of the price at the start. A line is
             flat when it moves less than 20% of the starting width over the window
               falling wedge         both lines fall       textbook: breaks up
               rising wedge          both lines rise       textbook: breaks down
               descending triangle   upper falls, lower flat   textbook: breaks down
               ascending triangle    upper flat, lower rises   textbook: breaks up
               symmetrical triangle  upper falls, lower rises  textbook: either way, then goes on
  no pattern lines with touches that do not close in (40 sessions): the same break without a wedge, as a control
  break      first close beyond a line extended by one day; the window ends the day before. One break per stock in 20
             sessions. Entry at the next open; close 5, 10 and 20 sessions later (20 decides)
  edge       return minus the mean return of all liquid stocks after the same day; returns cut at +/-100%
  judged     six cells: each textbook break. Passes: edge in the textbook direction in 2000-2012 and in 2013-now and
             |t| >= 1.5 (Newey-West, 20 lags). Usable: passes, an upward break, edge above 0.20% (one round trip)
  beside     breaks against the textbook, entry when the pattern appears (before any break), volume >= 1.5x, below the
             SMA 200, at least 40% below the 252-day high (SanDisk's case), false breaks: a close back across the line's
             level of the break day within 10 sessions

Random walks (150 series, no real price, run before the study) break up out of a falling wedge in 71% of cases and close
back across the line in 68%: the slope of the lines alone does that. RANDOM_UP stands beside the real shares.

Six cells at |t| >= 1.5 in a given direction: one passes the t-value by luck in about a third of such studies.
Research only: no rule in InvestorAce reads this.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

import hammer_allus_study as ha
import hammer_volume_study as hv
import volume_day_study as vd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'wedge.json'
OUT_MD = ROOT / 'backtests' / 'wedge.md'
WINDOWS = (40, 20)
CLOSE_IN, FLAT, TOUCH, TOUCHES, MIN_WIDTH = .4, .2, .1, 5, .05
HORIZONS = (5, 10, 20)
LAST = HORIZONS[-1]
GAP, FALSE_DAYS, HEAVY, DEEP = 20, 10, 1.5, -.4
TYPES = {1: 'Falling wedge', 2: 'Rising wedge', 3: 'Descending triangle', 4: 'Ascending triangle',
         5: 'Symmetrical triangle', 0: 'No pattern (control)'}
SIDES = {'up': 'up', 'down': 'down'}
JUDGED = ((1, 'up'), (2, 'down'), (3, 'down'), (4, 'up'), (5, 'up'), (5, 'down'))
SPLITS = {'heavy': 'volume ≥ 1.5×', 'light': 'volume below 1.5×', 'below': 'below the SMA 200', 'above': 'above the SMA 200',
          'deep': '≥ 40% below the 252-day high'}
RANDOM_UP = {'1': .71, '2': .30, '3': .58, '4': .43, '5': .50, '0': .53}
COLS = ['day', 'type', 'kind', 'window', 'false', 'ratio', 'below', 'deep'] + [f'r{k}' for k in HORIZONS]
BREAK_UP, BREAK_DOWN, FORMED = 1, -1, 0


def edge_line(y, x):
    """Slope and mid-window level of the lowest straight line above every point of each row (an edge of the hull)."""
    half = len(x) // 2
    a, b = x[:half, None], x[None, half:]
    mid = (y[:, :half, None] * b - y[:, None, half:] * a) / (b - a)
    best = mid.reshape(len(y), -1).argmax(axis=1)
    i, j = np.unravel_index(best, (half, len(x) - half))
    row = np.arange(len(y))
    return (y[row, half + j] - y[row, i]) / (x[half + j] - x[i]), mid[row, i, j]


def visits(near):
    """Number of separate runs of True per row."""
    return near[:, 0].astype(int) + (near[:, 1:] & ~near[:, :-1]).sum(axis=1)


def lines(h, l, w):
    """Per window end: pattern type (-1 = lines without touches) and both lines one session after the window."""
    n = len(h)
    kind, up, lo = np.full(n, -1), np.full(n, np.nan), np.full(n, np.nan)
    if n < w:
        return kind, up, lo
    x = np.arange(w) - (w - 1) / 2
    hh, ll = sliding_window_view(h, w), sliding_window_view(l, w)
    su, iu = edge_line(hh, x)
    sl, il = edge_line(-ll, x)
    sl, il = -sl, -il
    start, end = (iu + su * x[0]) - (il + sl * x[0]), (iu + su * x[-1]) - (il + sl * x[-1])
    tol = TOUCH * start[:, None]
    tu, tl = visits(iu[:, None] + su[:, None] * x - hh <= tol), visits(ll - il[:, None] - sl[:, None] * x <= tol)
    touch = (tu >= 2) & (tl >= 2) & (tu + tl >= TOUCHES)
    du, dl = su * (w - 1) / start, sl * (w - 1) / start
    ok = touch & (start > 0) & (end > 0) & (start >= MIN_WIDTH * ll[:, -1])
    close_in = dl - du >= CLOSE_IN
    k = np.full(len(su), -1)
    k[ok & ~close_in] = 0
    p = ok & close_in
    k[p & (du < -FLAT) & (dl < -FLAT)] = 1
    k[p & (du > FLAT) & (dl > FLAT)] = 2
    k[p & (du < -FLAT) & (np.abs(dl) <= FLAT)] = 3
    k[p & (np.abs(du) <= FLAT) & (dl > FLAT)] = 4
    k[p & (du < -FLAT) & (dl > FLAT)] = 5
    kind[w - 1:], up[w - 1:], lo[w - 1:] = k, iu + su * (x[-1] + 1), il + sl * (x[-1] + 1)
    return kind, up, lo


def patterns(h, l):
    """The pattern of each day: 40 sessions first, then 20; 0 = lines that do not close in, -1 = nothing."""
    kind, up, lo = lines(h, l, WINDOWS[0])
    size = np.full(len(h), WINDOWS[0])
    k2, u2, l2 = lines(h, l, WINDOWS[1])
    m = (kind <= 0) & (k2 > 0)
    kind, up, lo = np.where(m, k2, kind), np.where(m, u2, up), np.where(m, l2, lo)
    return kind, up, lo, np.where(m, WINDOWS[1], size)


def spaced(i, gap=GAP):
    out, last = [], -gap
    for k in i:
        if k - last >= gap:
            out.append(k)
            last = k
    return np.array(out, int)


class Days:
    """Sum and count of the returns of all liquid stocks per signal day and horizon (the comparison)."""

    def __init__(self, n):
        self.sum, self.n = np.zeros((n, len(HORIZONS))), np.zeros((n, len(HORIZONS)))

    def add(self, day, r):
        good = ~np.isnan(r)
        np.add.at(self.sum, day, np.where(good, r, 0.0))
        np.add.at(self.n, day, good)

    def mean(self):
        with np.errstate(invalid='ignore', divide='ignore'):
            return np.where(self.n > 0, self.sum / self.n, np.nan)


def scan(f, calendar, days, start=vd.START):
    """Breaks and new patterns of one stock (COLS); every liquid day goes into `days`."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    f = f[(f[['Open', 'High', 'Low', 'Close']] > 0).all(axis=1)]
    if len(f) < 260:
        return None
    o, h, l, c, v = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    h, l = np.maximum(h, np.maximum(o, c)), np.minimum(l, np.minimum(o, c))
    n = len(c)
    S = pd.Series
    dollar = S(c * v).rolling(20, min_periods=20).mean().to_numpy()
    sma = S(c).rolling(200, min_periods=200).mean().to_numpy()
    top = S(h).rolling(252, min_periods=200).max().to_numpy()
    avg = S(v).shift(1).rolling(vd.VOL_WINDOW, min_periods=vd.VOL_WINDOW).mean().to_numpy()
    entry = np.r_[o[1:], np.nan]
    r = np.full((n, len(HORIZONS)), np.nan)
    for j, k in enumerate(HORIZONS):
        r[:-k, j] = c[k:] / entry[:-k] - 1
    r = np.clip(r, -vd.CUT, vd.CUT)
    day = calendar.get_indexer(f.index)
    with np.errstate(invalid='ignore', divide='ignore'):
        ok = (day >= 0) & (f.index >= start) & (c >= ha.MIN_PRICE) & (dollar >= ha.MIN_DOLLAR_VOL) & ~np.isnan(sma)
        ratio = v / avg
    days.add(day[ok], r[ok])
    kind, up, lo, size = patterns(h, l)
    pk, pu, pl, ps = np.r_[-1, kind[:-1]], np.r_[np.nan, up[:-1]], np.r_[np.nan, lo[:-1]], np.r_[0, size[:-1]]
    with np.errstate(invalid='ignore'):
        above, under = c > pu, c < pl
    rows = []

    def add(i, types, way, windows, false):
        if i.size:
            rows.append(np.column_stack([day[i], types[i], np.full(i.size, way) if np.isscalar(way) else way[i], windows[i],
                                         false, ratio[i], c[i] < sma[i], c[i] / top[i] - 1 <= DEEP, r[i]]))

    way = np.where(above, BREAK_UP, BREAK_DOWN)
    for group in (pk > 0, pk == 0):                                 # the control does not use up a pattern's turn
        i = spaced(np.flatnonzero(ok & group & (above | under)))
        false = np.full(i.size, np.nan)
        for j, t in enumerate(i):
            if t + FALSE_DAYS < n:
                later = c[t + 1:t + 1 + FALSE_DAYS]
                false[j] = (later <= pu[t]).any() if above[t] else (later >= pl[t]).any()
        add(i, pk, way, ps, false)
    for t in range(1, 6):
        i = spaced(np.flatnonzero(ok & (kind == t) & (pk != t)))
        add(i, kind, FORMED, size, np.full(i.size, np.nan))
    return np.vstack(rows) if rows else None


def cell(d, base, split_day):
    d = d[d[f'r{LAST}'].notna()]
    out = {'n': int(len(d))}
    if not len(d):
        return out
    r, day = d[[f'r{k}' for k in HORIZONS]].to_numpy(float), d['day'].to_numpy(int)
    edge = r - base[day]
    x = pd.Series(edge[:, -1]).groupby(day).mean()
    late, false = day >= split_day, d['false'].dropna()
    return {**out, 'dates': int(len(x)), 'path': np.nanmean(r, axis=0).tolist(), 'edges': np.nanmean(edge, axis=0).tolist(),
            'mean': float(r[:, -1].mean()), 'median': float(np.median(r[:, -1])), 'pos': float((r[:, -1] > 0).mean()),
            'edge': float(edge[:, -1].mean()), 'beat': float((edge[:, -1] > 0).mean()), 'edge_daily': float(x.mean()),
            't': vd.nw_t(x, lag=LAST), 'early': float(edge[~late, -1].mean()) if (~late).any() else None,
            'late': float(edge[late, -1].mean()) if late.any() else None,
            'false': float(false.mean()) if len(false) else None}


def judge(c, side):
    if not c['n'] or c['t'] is None or c['early'] is None or c['late'] is None:
        return {'passes': False, 'usable': False}
    way = 1 if side == 'up' else -1
    ok = bool(all(way * c[k] > 0 for k in ('edge', 'early', 'late')) and way * c['t'] >= vd.T_PASS)
    return {'passes': ok, 'usable': bool(ok and way > 0 and c['edge'] > vd.COST)}


def summarize(d, days, calendar, split=vd.SPLIT):
    base, split_day = days.mean(), int(calendar.searchsorted(split))
    out = {'cells': {}, 'splits': {}, 'windows': {}, 'formed': {}, 'breaks': {}}
    for t in TYPES:
        x = d[d['type'] == t]
        n = {s: int((x['kind'] == w).sum()) for s, w in (('up', BREAK_UP), ('down', BREAK_DOWN))}
        total = n['up'] + n['down']
        out['breaks'][str(t)] = {**n, 'up_share': n['up'] / total if total else None}
        if t:
            out['formed'][str(t)] = cell(x[x['kind'] == FORMED], base, split_day)
        for s, w in (('up', BREAK_UP), ('down', BREAK_DOWN)):
            y = x[x['kind'] == w]
            c = cell(y, base, split_day)
            out['cells'][f'{t}|{s}'] = {**c, **judge(c, s), 'judged': (t, s) in JUDGED}
            if not t:
                continue
            for k in WINDOWS:
                out['windows'][f'{t}|{s}|{k}'] = cell(y[y['window'] == k], base, split_day)
            for name, m in (('heavy', y['ratio'] >= HEAVY), ('light', y['ratio'] < HEAVY), ('below', y['below'] == 1),
                            ('above', y['below'] == 0), ('deep', y['deep'] == 1)):
                out['splits'][f'{t}|{s}|{name}'] = cell(y[m], base, split_day)
    out['any'] = (np.nansum(days.sum, axis=0) / np.maximum(days.n.sum(axis=0), 1)).tolist()
    return out


def report(r, meta):
    p, s, t = vd._p, vd._s, vd._t
    L = [f'# InvestorAce™ — wedges and triangles: which way, and what follows ({meta["asof"]})', '',
         f'{meta["stocks"]:,} stocks with Yahoo prices (listed today, plus former S&P 500 members), signals '
         f'2000–{meta["asof"][:4]}, daily bars, lines over 40 or 20 sessions. Entry at the next open after a close beyond '
         'the line. Edge = return minus the mean of all liquid stocks after the same day. Most delisted stocks are '
         'missing. Rules fixed before the run; research only.', '',
         '## After the break: 20 sessions', '',
         '| Pattern | Break | Textbook | Cases | Mean | Median | Up | Edge | Beats the others | 2000–12 | 2013–now | t | '
         'False break | Passes | Usable |', '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for key, c in r['cells'].items():
        k, side = key.split('|')
        if c['n']:
            yes = lambda v: ('yes' if v else 'no') if c['judged'] else '—'
            L.append(f'| {TYPES[int(k)]} | {side} | {"yes" if c["judged"] else "—"} | {c["n"]:,} | {p(c["mean"])} | '
                     f'{p(c["median"])} | {s(c["pos"])} | {p(c["edge"])} | {s(c["beat"])} | {p(c["early"])} | '
                     f'{p(c["late"])} | {t(c["t"])} | {s(c["false"])} | {yes(c["passes"])} | {yes(c["usable"])} |')
    L += ['', f'Any liquid day of any stock: mean {p(r["any"][-1])} after 20 sessions.', '',
          '## Which way they break', '', '| Pattern | Breaks up | Breaks down | Share up | Random walk |', '|---|---:|---:|---:|---:|']
    L += [f'| {TYPES[int(k)]} | {b["up"]:,} | {b["down"]:,} | {s(b["up_share"])} | '
          f'{s(RANDOM_UP[k])} |' for k, b in r['breaks'].items()]
    L += ['', '## Bought when the pattern appears, before any break (information only)', '',
          '| Pattern | Cases | Mean | Up | Edge | 2000–12 | 2013–now | t |', '|---|---:|---:|---:|---:|---:|---:|---:|']
    L += [f'| {TYPES[int(k)]} | {c["n"]:,} | {p(c["mean"])} | {s(c["pos"])} | {p(c["edge"])} | {p(c["early"])} | '
          f'{p(c["late"])} | {t(c["t"])} |' for k, c in r['formed'].items() if c['n']]
    L += ['', '## Edge after 5, 10 and 20 sessions', '', '| Pattern | Break | 5 | 10 | 20 |', '|---|---|---:|---:|---:|']
    for key, c in r['cells'].items():
        k, side = key.split('|')
        if c['n']:
            L.append(f'| {TYPES[int(k)]} | {side} | ' + ' | '.join(p(x) for x in c['edges']) + ' |')
    L += ['', '## Splits (information only, not judged)', '',
          '| Pattern | Break | Split | Cases | Mean | Edge | 2000–12 | 2013–now | t |', '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for part in ('windows', 'splits'):
        for key, c in r[part].items():
            k, side, name = key.split('|')
            if c['n']:
                L.append(f'| {TYPES[int(k)]} | {side} | {SPLITS.get(name, name + " sessions")} | {c["n"]:,} | {p(c["mean"])} | '
                         f'{p(c["edge"])} | {p(c["early"])} | {p(c["late"])} | {t(c["t"])} |')
    won = [f'{TYPES[k]} {side}' for k, side in JUDGED if r['cells'][f'{k}|{side}']['passes']]
    use = [f'{TYPES[k]} {side}' for k, side in JUDGED if r['cells'][f'{k}|{side}']['usable']]
    L += ['', f'**Verdict.** {len(won)} of {len(JUDGED)} textbook breaks pass' + (f' ({"; ".join(won)})' if won else '')
          + f'; {len(use)} usable as a purchase' + (f' ({"; ".join(use)})' if use else '') + '.', '']
    return '\n'.join(L)


def main():
    import panic_backtest as pb
    ever = {pb.yahoo(t) for _, m in pb.fetch_members() for t in m}
    tickers = sorted(set(ha.fetch_universe()) | ever)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the trading calendar needs the index')
    calendar = idx.index
    days, parts, got = Days(len(calendar)), [], 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for f in frames.values():
            rows = scan(f, calendar, days)
            if rows is not None:
                parts.append(rows.astype('float32'))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr, flush=True)
    r = summarize(pd.DataFrame(np.vstack(parts), columns=COLS), days, calendar)
    r['meta'] = {'asof': str(calendar[-1].date()), 'tickers': len(tickers), 'stocks': got}
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(r, r['meta'])
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
