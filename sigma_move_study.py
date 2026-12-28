"""InvestorAce™ study: oversold and overbought by RSI together with an unusually large move, 2 to 3 standard deviations
(owner, 28 Dec 2026: "oversold and overbought with RSI, also with a large price change, 2 or 3x normal on the bell curve").

Universe, liquidity, entry, comparison stocks, halves and t are those of volume_day_study.py. Written after its result was
known and before volume_day_direction_study.py had one.

Fixed before the run:
  sigma      the day's log move / standard deviation of the stock's previous 60 daily log moves (the day itself left out);
             2 to 3 decides, above 3 beside it. The bell curve expects 2.1% and 0.1% of days per side; the real shares
             are reported, because prices have far more extreme days than the curve
  RSI        14 days (Wilder) at the close of that day: <= 30 oversold after a fall, >= 70 overbought after a rise
  now        entry at the next open, 10 sessions
  turn       wait one day; only if it closes against the move (up after a fall, down after a rise), entry at the open
             after it, 10 sessions
  sets       move alone; move + RSI (decides); move + RSI + volume >= 2x its 20-day mean
  judged     four cells: move 2 to 3 sigma + RSI, down and up, now and turn. The idea under test is the reversal: edge
             above zero after a fall, below zero after a rise, in 2000-2012 and 2013-now, |t| >= 1.5 (Newey-West, 10)
  usable     passes after a fall with an edge above 0.20% (one round trip). A pass after a rise is a warning, not a trade

Research only: no rule in InvestorAce reads this.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_allus_study as ha
import hammer_volume_study as hv
import volume_day_direction_study as dd
import volume_day_study as vd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'sigma_move.json'
OUT_MD = ROOT / 'backtests' / 'sigma_move.md'
SIGMA_WINDOW = 60
SIDES = {'down': 'Fall', 'up': 'Rise'}
BANDS = {'2-3s': '2–3σ', '>3s': 'above 3σ'}
SETS = {'move': 'move alone', 'rsi': 'move + RSI', 'rsi_vol': 'move + RSI + volume ≥ 2×'}
GAUSS = {'2-3s': 0.0214, '>3s': 0.00135}
COLS = ['up', 'far', 'rsi', 'vol', 'turn', 'move1', 'day0', 'day'] + [f'a{k}' for k in vd.HORIZONS] \
    + [f'r{k}' for k in vd.HORIZONS] + ['hi', 'lo']


def zscore(c, window=SIGMA_WINDOW):
    """Log move of each day in standard deviations of the previous `window` days."""
    r = np.diff(np.log(c), prepend=np.nan)
    sd = pd.Series(r).shift(1).rolling(window, min_periods=window).std(ddof=1).to_numpy()
    with np.errstate(invalid='ignore', divide='ignore'):
        z = r / sd
    z[~np.isfinite(z)] = np.nan
    return z


def scan(f, calendar, days, count, start=vd.START):
    """Large-move days of one stock (COLS); fills `days` (comparison) and count = [days, per side and band]."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 260:
        return None
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    n = len(c)
    avg = pd.Series(v).shift(1).rolling(vd.VOL_WINDOW, min_periods=vd.VOL_WINDOW).mean().to_numpy()
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    entry = np.r_[o[1:], np.nan]
    paths = np.full((n, vd.DAYS), np.nan)
    for k in vd.HORIZONS:
        paths[:-k, k - 1] = c[k:] / entry[:-k] - 1
    paths = np.clip(paths, -vd.CUT, vd.CUT)
    day = calendar.get_indexer(f.index)
    z, rsi = zscore(c), dd.rsi(c)
    after = np.clip(np.r_[c[1:] / c[:-1] - 1, np.nan], -vd.CUT, vd.CUT)
    with np.errstate(invalid='ignore'):
        ok = (day >= 0) & (f.index >= start) & (np.arange(n) >= 199) & (c >= ha.MIN_PRICE) & (dollar >= ha.MIN_DOLLAR_VOL)
        ok &= ~np.isnan(z)
        big = np.abs(z)
        count['days'] += int(ok.sum())
        for side, m in (('down', z < 0), ('up', z > 0)):
            count[f'{side}|2-3s'] += int((ok & m & (big >= 2) & (big <= 3)).sum())
            count[f'{side}|>3s'] += int((ok & m & (big > 3)).sum())
        heavy = v >= vd.LOW * avg
    days.add(day[ok], paths[ok])
    i = np.flatnonzero(ok & (big >= 2) & ~np.isnan(after))
    if not i.size:
        return None
    up = z[i] > 0
    extreme = np.where(up, rsi[i] >= dd.OVERBOUGHT, rsi[i] <= dd.OVERSOLD)
    turn = np.where(up, after[i] < 0, after[i] > 0)
    p = paths[i + 1]
    return np.column_stack([up, big[i] > 3, extreme, heavy[i], turn, after[i], day[i], day[i + 1], paths[i], p,
                            np.max(p, axis=1), np.min(p, axis=1)])


def judge(c, way):
    j = dd.judge(c, way)
    return {'passes': j['passes'], 'usable': j['usable']}


def summarize(d, days, count, calendar, split=vd.SPLIT):
    mean, split_day = days.mean(), int(calendar.searchsorted(split))
    out = {'count': {k: {'n': count[k], 'share': count[k] / count['days'] if count['days'] else None}
                     for k in count if k != 'days'}, 'days': count['days'], 'cells': {}}
    for side in SIDES:
        way = 1 if side == 'down' else -1                          # the reversal
        for band in BANDS:
            x = d[(d['up'] == (side == 'up')) & (d['far'] == (band == '>3s'))]
            for name in SETS:
                y = x if name == 'move' else x[x['rsi'] == 1] if name == 'rsi' else x[(x['rsi'] == 1) & (x['vol'] == 1)]
                now = pd.DataFrame({'day': y['day0'], **{f'r{k}': y[f'a{k}'] for k in vd.HORIZONS}, 'hi': 0.0, 'lo': 0.0})
                a, b = vd.cell(now, mean, split_day), vd.cell(y[y['turn'] == 1], mean, split_day)
                out['cells'][f'{side}|{band}|{name}'] = {
                    'n': int(len(y)), 'turns': float(y['turn'].mean()) if len(y) else None,
                    'move1': float(y['move1'].mean()) if len(y) else None,
                    'now': {**a, **judge(a, way)}, 'turn': {**b, **judge(b, way)}}
    return out


def report(r, meta):
    p, s, t = vd._p, vd._s, vd._t
    L = [f'# InvestorAce™ — large moves (2–3σ) with RSI: does the price turn? ({meta["asof"]})', '',
         f'{meta["stocks"]:,} stocks, signals 2000–{meta["asof"][:4]}, same universe as volume_day.md. σ = standard deviation '
         'of the stock\'s previous 60 daily moves. RSI ≤ 30 after a fall, ≥ 70 after a rise. Edge = return minus the mean of '
         'all liquid stocks after the same day. Rules fixed before the run; research only.', '',
         '## How often: the bell curve and reality', '', '| Move | Days | Share of all days | Bell curve | Times as often |',
         '|---|---:|---:|---:|---:|']
    for key, c in r['count'].items():
        side, band = key.split('|')
        if c['share'] is not None:
            L.append(f'| {SIDES[side]} {BANDS[band]} | {c["n"]:,} | {c["share"] * 100:.2f}% | {GAUSS[band] * 100:.2f}% | '
                     f'{c["share"] / GAUSS[band]:.1f} |')
    for part, title in (('now', 'Entry at the next open, 10 sessions'),
                        ('turn', 'Only if the next day turns: entry at the open after it, 10 sessions')):
        L += ['', f'## {title}', '', '| Move | Set | Cases | Turns the next day | Mean | Up | Edge | 2000–12 | 2013–now | t | '
              'Passes | Usable |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|']
        for key, x in r['cells'].items():
            side, band, name = key.split('|')
            c = x[part]
            if c['n']:
                L.append(f'| {SIDES[side]} {BANDS[band]} | {SETS[name]} | {c["n"]:,} | {s(x["turns"])} | {p(c["mean"])} | '
                         f'{s(c["pos"])} | {p(c["edge"])} | {p(c["early"])} | {p(c["late"])} | {t(c["t"])} | '
                         f'{"yes" if c["passes"] else "no"} | {"yes" if c["usable"] else "no"} |')
    L += ['', '## Session by session, move + RSI, entry at the next open: mean return (edge)', '',
          '| Move | ' + ' | '.join(str(k) for k in vd.HORIZONS) + ' |', '|---|' + '---:|' * vd.DAYS]
    for side in SIDES:
        for band in BANDS:
            c = r['cells'][f'{side}|{band}|rsi']['now']
            if c['n']:
                L.append(f'| {SIDES[side]} {BANDS[band]} | ' + ' | '.join(
                    f'{p(x)} ({p(y)})' for x, y in zip(c['path'], c['edge_path'])) + ' |')
    won = [f'{SIDES[a].lower()}, {"entry at once" if b == "now" else "after the turn"}' for a in SIDES for b in ('now', 'turn')
           if r['cells'][f'{a}|2-3s|rsi'][b]['passes']]
    L += ['', f'**Verdict (2–3σ + RSI, reversal):** {len(won)} of 4 cells pass' + (': ' + '; '.join(won) if won else '') + '.', '']
    return '\n'.join(L)


def main():
    import panic_backtest as pb
    ever = {pb.yahoo(t) for _, m in pb.fetch_members() for t in m}
    tickers = sorted(set(ha.fetch_universe()) | ever)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the trading calendar needs the index')
    calendar = idx.index
    days, parts, got = vd.Days(len(calendar)), [], 0
    count = {'days': 0, **{f'{s}|{b}': 0 for s in SIDES for b in BANDS}}
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for f in frames.values():
            rows = scan(f, calendar, days, count)
            if rows is not None:
                parts.append(rows.astype('float32'))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr, flush=True)
    r = summarize(pd.DataFrame(np.vstack(parts), columns=COLS), days, count, calendar)
    r['meta'] = {'asof': str(calendar[-1].date()), 'tickers': len(tickers), 'stocks': got}
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(r, r['meta'])
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
