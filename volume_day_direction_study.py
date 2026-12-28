"""InvestorAce™ study: which way does the price leave a heavy-volume day (owner, 28 Dec 2026: "the question is where the
price goes afterwards, it has to take a direction").

volume_day_study.py measures the average after the day. This one waits for the market to choose: the first close above
the heavy day's high (up) or below its low (down) within 10 sessions, and then asks whether that direction goes on.
Universe, liquidity, volume bands, comparison stocks and t are those of volume_day_study.py.

Fixed before the results of either study were known:
  part 1     how often the first break is up, down or missing, against every liquid day of the same stocks
  part 2     entry at the open after the break, return to the close 10 sessions after the break; edge = minus the
             mean of all liquid stocks after the break day
  judged     four cells (down or up day x break up or down), volume 2x to 3x, all stocks
  passes     the edge has the sign of the break in 2000-2012 and 2013-now, and |t| >= 1.5 (Newey-West, 10 lags)
  usable     passes, break up, edge above 0.20% for one round trip

Part 3 (owner, 28 Dec 2026: "important: if it sells and rebounds the next day because it is oversold, and if it falls
after being overbought"), written before this script ran but after the first result of volume_day_study.py was known:
  oversold   heavy down day with the 14-day RSI (Wilder) at 30 or less at its close; overbought: up day, RSI 70 or more
  next day   close against the heavy day's close: how often it turns, against RSI-extreme days of any volume and
             against every liquid day
  after it   entry at the open after that next day, 10 sessions, edge as in part 2
  judged     oversold + rebound must go on rising, overbought + fall must go on falling; volume 2x to 3x, same rule

Research only: no rule in InvestorAce reads this.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_allus_study as ha
import hammer_volume_study as hv
import volume_day_study as vd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'volume_day_direction.json'
OUT_MD = ROOT / 'backtests' / 'volume_day_direction.md'
WAIT = 10
COLS = ['up', 'band', 'late', 'dir', 'wait', 'day'] + [f'r{k}' for k in vd.HORIZONS] + ['hi', 'lo']
TURN_COLS = ['up', 'band', 'late', 'turn', 'move1', 'day0', 'day'] + [f'a{k}' for k in vd.HORIZONS] \
    + [f'r{k}' for k in vd.HORIZONS] + ['hi', 'lo']
RSI_WINDOW, OVERSOLD, OVERBOUGHT = 14, 30.0, 70.0
STATES = {'down': 'Oversold (RSI ≤ 30), heavy down day', 'up': 'Overbought (RSI ≥ 70), heavy up day'}
NEXT = {('down', 1): 'rebounds the next day', ('down', 0): 'does not rebound', ('up', 1): 'falls the next day',
        ('up', 0): 'does not fall'}
BREAKS = {1: 'break up', -1: 'break down'}


def first_break(h, l, c, wait=WAIT):
    """(direction, sessions waited) for every day: 1 up, -1 down, 0 none within `wait`; NaN when the window is cut."""
    n = len(c)
    way, when = np.zeros(n), np.zeros(n)
    for k in range(1, wait + 1):
        later = np.full(n, np.nan)
        later[:-k] = c[k:]
        with np.errstate(invalid='ignore'):
            hit = np.where(later > h, 1, np.where(later < l, -1, 0))
        new = (way == 0) & (hit != 0)
        way[new], when[new] = hit[new], k
    way[n - wait:] = np.nan                                     # same window for every day, also the quickly broken ones
    return way, when


def rsi(c, window=RSI_WINDOW):
    """Wilder's RSI; NaN for the first `window` closes."""
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / window, adjust=False).mean().to_numpy()
    down = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / window, adjust=False).mean().to_numpy()
    with np.errstate(invalid='ignore', divide='ignore'):
        out = 100 * up / (up + down)
    out[:window] = np.nan
    return out


def turns(c, ok, ratio, move, late, day, paths, next_any):
    """Part 3: RSI-extreme heavy days (TURN_COLS). next_any[key] += [days, up, down, sum of the next-day moves]."""
    n = len(c)
    r = rsi(c)
    after = np.r_[c[1:] / c[:-1] - 1, np.nan]
    after = np.clip(after, -vd.CUT, vd.CUT)
    with np.errstate(invalid='ignore'):
        low, high = ok & (r <= OVERSOLD) & (move < 0), ok & (r >= OVERBOUGHT) & (move > 0)
    for key, m in (('any', ok), ('down', low), ('up', high)):
        x = after[m & ~np.isnan(after)]
        next_any[key] += [x.size, (x > 0).sum(), (x < 0).sum(), x.sum()]
    with np.errstate(invalid='ignore'):
        i = np.flatnonzero((low | high) & (ratio >= vd.LOW) & np.isfinite(ratio) & ~np.isnan(after))
    i = i[i + 1 < n]
    if not i.size:
        return None
    up = move[i] > 0
    turn = np.where(up, after[i] < 0, after[i] > 0)
    p = paths[i + 1]
    return np.column_stack([up, ratio[i] > vd.HIGH, late[i], turn, after[i], day[i], day[i + 1], paths[i], p,
                            np.max(p, axis=1), np.min(p, axis=1)])


def scan(f, calendar, days, base, next_any=None, turned=None, start=vd.START, split=vd.SPLIT):
    """Heavy days of one stock (COLS); fills `days` (comparison) and base[half] = [up, down, none] over all days."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 260:
        return None
    o, h, l, c, v = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    n = len(c)
    avg = pd.Series(v).shift(1).rolling(vd.VOL_WINDOW, min_periods=vd.VOL_WINDOW).mean().to_numpy()
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    sma = pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    entry = np.r_[o[1:], np.nan]
    paths = np.full((n, vd.DAYS), np.nan)
    for k in vd.HORIZONS:
        paths[:-k, k - 1] = c[k:] / entry[:-k] - 1
    paths = np.clip(paths, -vd.CUT, vd.CUT)
    day = calendar.get_indexer(f.index)
    with np.errstate(invalid='ignore', divide='ignore'):
        ok = (day >= 0) & (f.index >= start) & (c >= ha.MIN_PRICE) & (dollar >= ha.MIN_DOLLAR_VOL) & ~np.isnan(sma)
        ratio, move = v / avg, c / np.r_[np.nan, c[:-1]] - 1
        sig = ok & np.isfinite(ratio) & (ratio >= vd.LOW) & np.isfinite(move) & (move != 0)
    days.add(day[ok], paths[ok])
    way, when = first_break(h, l, c)
    late = f.index >= split
    for half, m in ((0, ~late), (1, late)):
        w = way[ok & m]
        base[half] += [(w == 1).sum(), (w == -1).sum(), (w == 0).sum()]
    if turned is not None:
        t = turns(c, ok, ratio, move, late, day, paths, next_any)
        if t is not None:
            turned.append(t.astype('float32'))
    i = np.flatnonzero(sig & ~np.isnan(way))
    if not i.size:
        return None
    b = i + when[i].astype(int)                                 # the break day (the signal day itself when none came)
    p = np.where((way[i] != 0)[:, None], paths[b], np.nan)
    full = ~np.isnan(p[:, -1])
    hi, lo = np.where(full, np.max(p, axis=1), np.nan), np.where(full, np.min(p, axis=1), np.nan)
    return np.column_stack([move[i] > 0, ratio[i] > vd.HIGH, late[i], way[i], when[i], day[b], p, hi, lo])


def shares(up, down, none):
    n = up + down + none
    return {'n': int(n), 'up': up / n if n else None, 'down': down / n if n else None, 'none': none / n if n else None,
            'up_of_breaks': up / (up + down) if up + down else None}


def judge(c, way):
    if not c['n'] or c['t'] is None or c['early'] is None or c['late'] is None:
        return {'passes': False, 'usable': False}
    ok = bool(min(way * c['early'], way * c['late'], way * c['edge']) > 0 and way * c['t'] >= vd.T_PASS)
    return {'passes': ok, 'usable': bool(ok and way == 1 and c['edge'] > vd.COST)}


def summarize(d, days, base, calendar, split=vd.SPLIT):
    mean, split_day = days.mean(), int(calendar.searchsorted(split))
    out = {'any': {'all': shares(*(base[0] + base[1])), 'early': shares(*base[0]), 'late': shares(*base[1])},
           'first': {}, 'after': {}}
    for side in vd.SIDES:
        for band in vd.BANDS:
            x = d[(d['up'] == (side == 'up')) & (d['band'] == (band == '>3x'))]
            cnt = {part: [int((s['dir'] == w).sum()) for w in (1, -1, 0)]
                   for part, s in (('all', x), ('early', x[x['late'] == 0]), ('late', x[x['late'] == 1]))}
            hit = x[x['dir'] != 0]
            out['first'][f'{side}|{band}'] = {**{k: shares(*v) for k, v in cnt.items()},
                                              'wait': float(hit['wait'].median()) if len(hit) else None}
            for way in BREAKS:
                c = vd.cell(x[x['dir'] == way], mean, split_day)
                out['after'][f'{side}|{band}|{way}'] = {**c, **judge(c, way)}
    return out


def summarize_turns(d, days, next_any, calendar, split=vd.SPLIT):
    mean, split_day = days.mean(), int(calendar.searchsorted(split))
    out = {'next_any': {k: {'n': int(v[0]), 'up': v[1] / v[0] if v[0] else None, 'down': v[2] / v[0] if v[0] else None,
                            'mean': v[3] / v[0] if v[0] else None} for k, v in next_any.items()}, 'next': {}, 'now': {},
           'after': {}}
    for side in vd.SIDES:
        for band in vd.BANDS:
            x = d[(d['up'] == (side == 'up')) & (d['band'] == (band == '>3x'))]
            key = f'{side}|{band}'
            m = x['move1']
            out['next'][key] = {'n': int(len(x)), **({'up': float((m > 0).mean()), 'down': float((m < 0).mean()),
                                                      'mean': float(m.mean()), 'median': float(m.median())} if len(x) else {})}
            now = pd.DataFrame({'day': x['day0'], **{f'r{k}': x[f'a{k}'] for k in vd.HORIZONS}, 'hi': 0.0, 'lo': 0.0})
            out['now'][key] = vd.cell(now, mean, split_day)
            for turn in (1, 0):
                c = vd.cell(x[x['turn'] == turn], mean, split_day)
                way = 1 if (side == 'down') == bool(turn) else -1      # the way the next day went
                out['after'][f'{key}|{turn}'] = {**c, **judge(c, way)}
    return out


def report_turns(r):
    p, s, a = vd._p, vd._s, r['next_any']
    L = ['## Oversold and overbought: what the next day does', '',
         '| Day | Cases | Next day up | Next day down | Mean next day |', '|---|---:|---:|---:|---:|']
    for key, x in r['next'].items():
        side, band = key.split('|')
        if x['n']:
            L.append(f'| {STATES[side]}, {vd.BANDS[band]} | {x["n"]:,} | {s(x["up"])} | {s(x["down"])} | {p(x["mean"])} |')
    for key, label in (('down', 'Oversold down day, any volume'), ('up', 'Overbought up day, any volume'),
                       ('any', 'Any liquid day')):
        L.append(f'| {label} | {a[key]["n"]:,} | {s(a[key]["up"])} | {s(a[key]["down"])} | {p(a[key]["mean"])} |')
    L += ['', '## Entry at the next open without waiting: return and edge in brackets', '',
          '| Day | Cases | 1 session | 3 | 5 | 10 | t (10) |', '|---|---:|---:|---:|---:|---:|---:|']
    for key, c in r['now'].items():
        side, band = key.split('|')
        if c['n']:
            L.append(f'| {STATES[side]}, {vd.BANDS[band]} | {c["n"]:,} | ' + ' | '.join(
                f'{p(c["path"][k - 1])} ({p(c["edge_path"][k - 1])})' for k in (1, 3, 5, 10)) + f' | {vd._t(c["t"])} |')
    L += ['', '## After waiting for the next day: entry at the open after it, 10 sessions', '',
          '| Day | Next day | Cases | Mean | Up | Edge | 2000–12 | 2013–now | t | Passes | Usable |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for key, c in r['after'].items():
        side, band, turn = key.split('|')
        if c['n']:
            L.append(f'| {STATES[side]}, {vd.BANDS[band]} | {NEXT[side, int(turn)]} | {c["n"]:,} | {p(c["mean"])} | '
                     f'{s(c["pos"])} | {p(c["edge"])} | {p(c["early"])} | {p(c["late"])} | {vd._t(c["t"])} | '
                     f'{"yes" if c["passes"] else "no"} | {"yes" if c["usable"] else "no"} |')
    v = r['after']
    L += ['', '**Verdict (volume 2–3×):** oversold + rebound ' + ('goes on (passes)' if v['down|2-3x|1']['passes'] else
          'does not pass') + '; overbought + fall ' + ('goes on (passes)' if v['up|2-3x|1']['passes'] else 'does not pass')
          + '. "Passes" = the move goes on in the direction of the next day, both halves, |t| ≥ 1.5.', '']
    return '\n'.join(L)


def report(r, meta):
    p, s, a = vd._p, vd._s, r['any']['all']
    L = [f'# InvestorAce™ — which way the price leaves a heavy-volume day ({meta["asof"]})', '',
         f'{meta["stocks"]:,} stocks, signals 2000–{meta["asof"][:4]}, same universe and definitions as volume_day.md. Break = '
         'first close above the heavy day\'s high or below its low within 10 sessions. Rules fixed before the results '
         'of either study were known; research only.', '', '## First break within 10 sessions', '',
         '| Day | Days | Up | Down | None | Up, of the breaks | 2000–12 | 2013–now | Sessions to the break (median) |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key, f in r['first'].items():
        side, band = key.split('|')
        x = f['all']
        if x['n']:
            wait = '—' if f['wait'] is None else f'{f["wait"]:.0f}'
            L.append(f'| {vd.SIDES[side]}, {vd.BANDS[band]} | {x["n"]:,} | {s(x["up"])} | {s(x["down"])} | {s(x["none"])} | '
                     f'{s(x["up_of_breaks"])} | {s(f["early"]["up_of_breaks"])} | {s(f["late"]["up_of_breaks"])} | {wait} |')
    L.append(f'| Any liquid day | {a["n"]:,} | {s(a["up"])} | {s(a["down"])} | {s(a["none"])} | {s(a["up_of_breaks"])} | '
             f'{s(r["any"]["early"]["up_of_breaks"])} | {s(r["any"]["late"]["up_of_breaks"])} | |')
    L += ['', '## Does the break go on? Entry at the next open, 10 sessions', '',
          '| Day | Break | Cases | Mean | Up | Edge | 2000–12 | 2013–now | t | Passes | Usable |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for key, c in r['after'].items():
        side, band, way = key.split('|')
        if c['n']:
            L.append(f'| {vd.SIDES[side]}, {vd.BANDS[band]} | {BREAKS[int(way)]} | {c["n"]:,} | {p(c["mean"])} | '
                     f'{s(c["pos"])} | {p(c["edge"])} | {p(c["early"])} | {p(c["late"])} | {vd._t(c["t"])} | '
                     f'{"yes" if c["passes"] else "no"} | {"yes" if c["usable"] else "no"} |')
    won = [k for k, c in r['after'].items() if '|2-3x|' in k and c['passes']]
    L += ['', f'**Verdict (volume 2–3×):** {len(won)} of 4 cells pass' + (': ' + ', '.join(
        f'{vd.SIDES[k.split("|")[0]]}, {BREAKS[int(k.split("|")[2])]}' for k in won) if won else '') + '.', '']
    return '\n'.join(L)


def main():
    import panic_backtest as pb
    ever = {pb.yahoo(t) for _, m in pb.fetch_members() for t in m}
    tickers = sorted(set(ha.fetch_universe()) | ever)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the trading calendar needs the index')
    calendar = idx.index
    days, base, parts, got = vd.Days(len(calendar)), np.zeros((2, 3)), [], 0
    next_any, turned = {k: np.zeros(4) for k in ('any', 'down', 'up')}, []
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for f in frames.values():
            rows = scan(f, calendar, days, base, next_any, turned)
            if rows is not None:
                parts.append(rows.astype('float32'))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr, flush=True)
    r = summarize(pd.DataFrame(np.vstack(parts), columns=COLS), days, base, calendar)
    r['turns'] = summarize_turns(pd.DataFrame(np.vstack(turned), columns=TURN_COLS), days, next_any, calendar)
    r['meta'] = {'asof': str(calendar[-1].date()), 'tickers': len(tickers), 'stocks': got}
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(r, r['meta']) + '\n' + report_turns(r['turns'])
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
