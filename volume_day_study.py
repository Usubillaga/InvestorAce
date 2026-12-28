"""InvestorAce™ study: one heavy-volume day, down or up, and the next 10 sessions (owner, 28 Dec 2026: "backtest for
the stocks whose selling volume was 2x to 3x higher on one day, what happens in the next 10 days, and likewise the
ones with higher buying volume").

Daily bars do not say who started a trade: every share sold was also bought. "Selling" is therefore a heavy day that
closes below the previous close, "buying" one that closes above it; "clear" days also close in the bottom / top
quarter of the day's range.

Universe: every NYSE and Nasdaq company in the SEC's ticker file today (hammer_allus_study.universe) plus every former
S&P 500 member Yahoo still prices; daily bars adjusted for splits and dividends, signals from 2000. Most delisted
stocks are missing: returns are flattered, the comparison with other stocks of the same day less so. Liquidity, for
signals and comparison alike: close >= $5 and 20-day average dollar volume >= $1M.

Fixed before the run:
  volume     the day's volume / mean of the previous 20 sessions: 2x to 3x (decides), above 3x (beside it)
  entry      next session's open; return to the close 1 ... 10 sessions later
  edge       return minus the mean return of all liquid stocks after the same day (same market, same dates); returns
             are cut at +/-100% so that a broken price cannot make the mean
  groups     S&P 500 members on that day, all other stocks, all together (decides)
  splits     clear days, day's move (< 2%, 2-5%, >= 5%), above / below the SMA 200; information only
  t          Newey-West with 10 lags on the daily mean edges (owner's bar since 28 Dec 2026: 1.5)
  passes     down and up days are judged on their own, in either direction (a fall that goes on is a result too):
             mean 10-session edge with the same sign in 2000-2012 and 2013-now, and |t| >= 1.5
  usable     passes, the edge is a gain (> 0) and exceeds 0.20% for one round trip

Research only: no rule in InvestorAce reads this.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_allus_study as ha
import hammer_volume_study as hv

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'volume_day.json'
OUT_MD = ROOT / 'backtests' / 'volume_day.md'
START, SPLIT = pd.Timestamp('2000-01-01'), pd.Timestamp('2013-01-01')
DAYS = 10
HORIZONS = tuple(range(1, DAYS + 1))
VOL_WINDOW, LOW, HIGH = 20, 2.0, 3.0
T_PASS, COST, CUT = 1.5, 0.002, 1.0
SIDES = {'down': 'Down day ("selling")', 'up': 'Up day ("buying")'}
BANDS = {'2-3x': 'volume 2–3×', '>3x': 'volume above 3×'}
GROUPS = {'all': 'All stocks (decides)', 'member': 'S&P 500 members', 'other': 'Outside the S&P 500'}
SPLITS = {'clear': 'closes in the extreme quarter of the range', 'move<2': 'move under 2%', 'move2-5': 'move 2–5%',
          'move>=5': 'move 5% or more', 'above': 'above the SMA 200', 'below': 'below the SMA 200'}
COLS = ['day', 'member', 'up', 'ratio', 'move', 'clear', 'above'] + [f'r{k}' for k in HORIZONS] + ['hi', 'lo']


class Days:
    """Sum and count of the returns of all liquid stocks, per signal day and horizon (the comparison)."""

    def __init__(self, n):
        self.sum, self.n = np.zeros((n, DAYS)), np.zeros((n, DAYS))
        self.best = {'big_up': 0, 'big_down': 0, 'pos': 0, 'n': 0}

    def add(self, day, r):
        good = ~np.isnan(r)
        np.add.at(self.sum, day, np.where(good, r, 0.0))
        np.add.at(self.n, day, good)
        x = r[good[:, -1], -1]
        for key, m in (('big_up', x >= .05), ('big_down', x <= -.05), ('pos', x > 0), ('n', x == x)):
            self.best[key] += int(m.sum())

    def mean(self):
        with np.errstate(invalid='ignore', divide='ignore'):
            return np.where(self.n > 0, self.sum / self.n, np.nan)


def scan(f, calendar, member, days, start=START):
    """Rows (COLS) for one stock's heavy days; every liquid day goes into `days`. member: bool per calendar day."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 260:
        return None
    o, h, l, c, v = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    n = len(c)
    avg = pd.Series(v).shift(1).rolling(VOL_WINDOW, min_periods=VOL_WINDOW).mean().to_numpy()
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    sma = pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    prev = np.r_[np.nan, c[:-1]]
    entry = np.r_[o[1:], np.nan]
    paths = np.full((n, DAYS), np.nan)
    for k in HORIZONS:
        paths[:-k, k - 1] = c[k:] / entry[:-k] - 1
    paths = np.clip(paths, -CUT, CUT)
    day = calendar.get_indexer(f.index)
    with np.errstate(invalid='ignore', divide='ignore'):
        ok = (day >= 0) & (f.index >= start) & (c >= ha.MIN_PRICE) & (dollar >= ha.MIN_DOLLAR_VOL) & ~np.isnan(sma)
        ratio, move = v / avg, c / prev - 1
        place = np.where(h > l, (c - l) / (h - l), 0.5)
        sig = ok & np.isfinite(ratio) & (ratio >= LOW) & np.isfinite(move) & (move != 0)
    days.add(day[ok], paths[ok])
    i = np.flatnonzero(sig)
    if not i.size:
        return None
    up = move[i] > 0
    clear = np.where(up, place[i] >= .75, place[i] <= .25)
    p = paths[i]
    full = ~np.isnan(p[:, -1])
    hi, lo = np.where(full, np.max(p, axis=1), np.nan), np.where(full, np.min(p, axis=1), np.nan)
    return np.column_stack([day[i], member[day[i]], up, ratio[i], move[i], clear, c[i] > sma[i], p, hi, lo])


def nw_t(series, lag=DAYS):
    """Newey-West t of the mean of a series of daily mean edges."""
    x = np.asarray(series, float)
    n = len(x)
    if n < 30:
        return None
    e = x - x.mean()
    var = (e @ e) / n
    for k in range(1, lag + 1):
        var += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean() / math.sqrt(var / n)) if var > 0 else None


def cell(d, base, split_day):
    """Everything reported for one set of signals (rows with a full 10-session window)."""
    d = d[d[f'r{DAYS}'].notna()]
    out = {'n': int(len(d))}
    if not len(d):
        return out
    r = d[[f'r{k}' for k in HORIZONS]].to_numpy()
    day = d['day'].to_numpy(int)
    edge = r - base[day]
    x = pd.Series(edge[:, -1]).groupby(day).mean()                 # one value per signal day
    late = day >= split_day
    return {**out, 'dates': int(len(x)), 'path': np.nanmean(r, axis=0).tolist(),
            'edge_path': np.nanmean(edge, axis=0).tolist(), 'mean': float(r[:, -1].mean()),
            'median': float(np.median(r[:, -1])), 'pos': float((r[:, -1] > 0).mean()),
            'edge': float(edge[:, -1].mean()), 'edge_median': float(np.median(edge[:, -1])),
            'beat': float((edge[:, -1] > 0).mean()), 'edge_daily': float(x.mean()), 't': nw_t(x),
            'early': float(edge[~late, -1].mean()) if (~late).any() else None,
            'late': float(edge[late, -1].mean()) if late.any() else None,
            'big_up': float((r[:, -1] >= .05).mean()), 'big_down': float((r[:, -1] <= -.05).mean()),
            'hi': float(d['hi'].median()), 'lo': float(d['lo'].median())}


def judge(c):
    if not c['n'] or c['t'] is None or c['early'] is None or c['late'] is None:
        return {'passes': False, 'usable': False}
    same = c['early'] * c['late'] > 0 and c['early'] * c['t'] > 0 and c['edge'] * c['t'] > 0
    ok = bool(same and abs(c['t']) >= T_PASS)
    return {'passes': ok, 'usable': bool(ok and c['edge'] > COST)}


def masks(d):
    m = d['move'].abs()
    return {'clear': d['clear'] == 1, 'move<2': m < .02, 'move2-5': (m >= .02) & (m < .05), 'move>=5': m >= .05,
            'above': d['above'] == 1, 'below': d['above'] == 0}


def summarize(d, days, calendar, split=SPLIT):
    base, split_day = days.mean(), int(calendar.searchsorted(split))
    out = {'cells': {}, 'splits': {}}
    for side in SIDES:
        s = d[d['up'] == (side == 'up')]
        for band in BANDS:
            b = s[s['ratio'] <= HIGH] if band == '2-3x' else s[s['ratio'] > HIGH]
            for g in GROUPS:
                x = b if g == 'all' else b[b['member'] == (g == 'member')]
                c = cell(x, base, split_day)
                out['cells'][f'{side}|{band}|{g}'] = {**c, **judge(c)}
            if band == '2-3x':
                for name, m in masks(b).items():
                    out['splits'][f'{side}|{name}'] = cell(b[m], base, split_day)
    q = days.best
    out['any'] = {'n': q['n'], **{k: q[k] / q['n'] if q['n'] else None for k in ('pos', 'big_up', 'big_down')},
                  'path': (np.nansum(days.sum, axis=0) / np.maximum(days.n.sum(axis=0), 1)).tolist()}
    return out


def _p(x, d=2):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def _s(x):
    return '—' if x is None else f'{x * 100:.0f}%'


def _t(x):
    return '—' if x is None else f'{x:.1f}'


def report(r, meta):
    a = r['any']
    L = [f'# InvestorAce™ — one heavy-volume day and the next 10 sessions ({meta["asof"]})', '',
         f'{meta["stocks"]:,} stocks with Yahoo prices (NYSE and Nasdaq companies listed today and former S&P 500 '
         f'members), signals 2000–{meta["asof"][:4]}, close ≥ $5 and 20-day dollar volume ≥ $1M. Volume against the mean '
         'of the previous 20 sessions. Entry at the next open. Edge = return minus the mean of all liquid stocks after '
         'the same day. Daily bars do not show who started the trades: "selling" is a heavy day that closes lower, '
         '"buying" one that closes higher. Most delisted stocks are missing. Rules fixed before the run; research only.',
         '', '## The next 10 sessions', '',
         '| Day | Group | Signals | Mean | Median | Up | Edge | Edge median | Beats the others | 2000–12 | 2013–now | t | '
         'Passes | Usable |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for key, c in r['cells'].items():
        side, band, g = key.split('|')
        if not c['n']:
            continue
        L.append(f'| {SIDES[side]}, {BANDS[band]} | {GROUPS[g]} | {c["n"]:,} | {_p(c["mean"])} | {_p(c["median"])} | '
                 f'{_s(c["pos"])} | {_p(c["edge"])} | {_p(c["edge_median"])} | {_s(c["beat"])} | {_p(c["early"])} | '
                 f'{_p(c["late"])} | {_t(c["t"])} | {"yes" if c["passes"] else "no"} | '
                 f'{"yes" if c["usable"] else "no"} |')
    L += ['', f'Any liquid day of any stock: mean {_p(a["path"][-1])}, up {_s(a["pos"])}, +5% or more {_s(a["big_up"])}, '
          f'−5% or worse {_s(a["big_down"])} after 10 sessions.', '',
          '## Session by session (all stocks): mean return, and edge in brackets', '',
          '| Day | ' + ' | '.join(str(k) for k in HORIZONS) + ' |', '|---|' + '---:|' * DAYS]
    for side in SIDES:
        for band in BANDS:
            c = r['cells'][f'{side}|{band}|all']
            if c['n']:
                L.append(f'| {SIDES[side]}, {BANDS[band]} | ' + ' | '.join(
                    f'{_p(x)} ({_p(y)})' for x, y in zip(c['path'], c['edge_path'])) + ' |')
    L.append('| Any day | ' + ' | '.join(_p(x) for x in a['path']) + ' |')
    L += ['', '## Risk within the 10 sessions (all stocks)', '',
          '| Day | +5% or more | −5% or worse | Best close (median) | Worst close (median) |', '|---|---:|---:|---:|---:|']
    for side in SIDES:
        for band in BANDS:
            c = r['cells'][f'{side}|{band}|all']
            if c['n']:
                L.append(f'| {SIDES[side]}, {BANDS[band]} | {_s(c["big_up"])} | {_s(c["big_down"])} | {_p(c["hi"], 1)} | '
                         f'{_p(c["lo"], 1)} |')
    L += ['', '## Volume 2–3×, split (information only, not judged)', '',
          '| Day | Split | Signals | Mean | Up | Edge | 2000–12 | 2013–now | t |', '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for key, c in r['splits'].items():
        side, name = key.split('|')
        if c['n']:
            L.append(f'| {SIDES[side]} | {SPLITS[name]} | {c["n"]:,} | {_p(c["mean"])} | {_s(c["pos"])} | {_p(c["edge"])} | '
                     f'{_p(c["early"])} | {_p(c["late"])} | {_t(c["t"])} |')
    L += ['', '**Verdict (volume 2–3×, all stocks).** ' + ' '.join(
        f'{SIDES[s]}: {"passes" if r["cells"][f"{s}|2-3x|all"]["passes"] else "does not pass"}, '
        f'{"usable" if r["cells"][f"{s}|2-3x|all"]["usable"] else "not usable as a purchase"} '
        f'(edge {_p(r["cells"][f"{s}|2-3x|all"].get("edge"))}).' for s in SIDES),
        '', f'Passes: same sign in both halves and |t| ≥ {T_PASS} (Newey-West, 10 lags); usable: also a gain above '
        f'{COST * 100:.2f}% for one round trip.', '']
    return '\n'.join(L)


def main():
    import panic_backtest as pb
    import panic_history as ph
    rows = pb.fetch_members()
    ever = {pb.yahoo(t) for _, m in rows for t in m}
    tickers = sorted(set(ha.fetch_universe()) | ever)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the trading calendar needs the index')
    calendar = idx.index
    members = ph.membership(rows, calendar, sorted(ever))
    none = np.zeros(len(calendar), bool)
    days, parts, got = Days(len(calendar)), [], 0
    for i in range(0, len(tickers), hv.CHUNK):                    # one chunk in memory at a time
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            rows_ = scan(f, calendar, members[t].to_numpy(bool) if t in members.columns else none, days)
            if rows_ is not None:
                parts.append(rows_.astype('float32'))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr, flush=True)
    d = pd.DataFrame(np.vstack(parts), columns=COLS)
    result = summarize(d, days, calendar)
    result['meta'] = {'asof': str(calendar[-1].date()), 'tickers': len(tickers), 'stocks': got}
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, result['meta'])
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
