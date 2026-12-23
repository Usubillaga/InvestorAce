"""Does volume confirm a Weinstein breakout? (the owner's request, 22 Dec 2026, before building a volume scanner:
"we have no volume scanner"). Fixed before the run.

Breakout at week t (weekly bars, completed weeks only):
  B1 base      the 26 weeks before t span at most 50% (highest high / lowest low - 1 <= 0.50)
  B2 breakout  the close at t is above the highest high of those 26 weeks
  B3 trend     the close is above its 30-week average and that average is not lower than 4 weeks earlier
Volume ratio = volume at t / mean volume of the 10 weeks before t.
Variants (one event per stock per 26 weeks within each variant):
  V2  (judged) breakout with volume ratio >= 2.0 (Weinstein: at least twice the recent average)
  LOW          breakout with volume ratio < 1.2 (the breakouts Weinstein warns about)
  ALL          every breakout, whatever the volume
  SPIKE        no breakout needed: volume ratio >= 3.0 on an up week (close above the previous close), close above a
               rising 30-week average: what a plain "unusual volume" scanner would flag
Outcome: return over 13, 26 and 52 weeks minus the mean return of all stocks that week ("excess"); failure = the
close falls back below the breakout level (the 26-week high) within 8 weeks; crash = worst close within 13 weeks
<= -20%.
Pass for V2: at least 30 events; 26-week excess t >= 2.0 over calendar quarters and positive in 2006-2017 and
2018-now; V2's 26-week excess above LOW's in both halves; V2 fails no more often than LOW.
Passing would justify a volume scanner as a reason to look, never an order. Same universe as
pullback_uptrend_backtest.py. Survivorship: listed stocks only. Research only.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

import top_bottom_score_backtest as tb
from pullback_uptrend_backtest import _t

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'volume_breakout.json'
OUT_MD = ROOT / 'backtests' / 'volume_breakout.md'
BASE, MAX_RANGE, SMA, SLOPE, VOL_WIN = 26, 0.50, 30, 4, 10
HIGH_VOL, LOW_VOL, SPIKE_VOL = 2.0, 1.2, 3.0
FAIL_WEEKS, GAP = 8, 26
MIN_EVENTS, T_PASS = 30, 2.0
VARIANTS = ('V2', 'LOW', 'ALL', 'SPIKE')
NAMES = {'V2': 'Breakout, volume >= 2x (judged)', 'LOW': 'Breakout, volume < 1.2x', 'ALL': 'Every breakout',
         'SPIKE': 'Volume >= 3x up week, rising 30w avg'}


def signals(w):
    """Per-week arrays: breakout flag, breakout level, volume ratio, spike flag."""
    h, lo, c, v = (w[k].to_numpy(float) for k in ('High', 'Low', 'Close', 'Volume'))
    cs = pd.Series(c)
    sma = cs.rolling(SMA).mean().to_numpy()
    rising = sma >= np.r_[np.full(SLOPE, np.nan), sma[:-SLOPE]]
    hi = pd.Series(h).shift(1).rolling(BASE).max().to_numpy()
    lw = pd.Series(lo).shift(1).rolling(BASE).min().to_numpy()
    avg = pd.Series(v).shift(1).rolling(VOL_WIN).mean().to_numpy()
    with np.errstate(divide='ignore', invalid='ignore'):
        ratio = np.where(avg > 0, v / avg, np.nan)
        base_ok = (hi / lw - 1) <= MAX_RANGE
    trend = (c > sma) & rising
    brk = base_ok & (c > hi) & trend
    prev = np.r_[np.nan, c[:-1]]
    spike = (ratio >= SPIKE_VOL) & (c > prev) & trend
    return brk, hi, ratio, spike


def events(w):
    """{variant: [(t, level)]}, one event per stock per GAP weeks within each variant."""
    brk, hi, ratio, spike = signals(w)
    want = {'V2': brk & (ratio >= HIGH_VOL), 'LOW': brk & (ratio < LOW_VOL), 'ALL': brk & np.isfinite(ratio),
            'SPIKE': spike}
    out = {}
    for key, mask in want.items():
        got, last = [], -10 ** 9
        for t in np.flatnonzero(mask):
            if t - last >= GAP:
                got.append((int(t), float(hi[t]) if np.isfinite(hi[t]) else float(w['Close'].iloc[t])))
                last = t
        out[key] = got
    return out


def study(bars):
    frames, rows = [], []
    for sym, w in bars.items():
        w = w.dropna(subset=['Close'])
        w = w[(w['Close'] > 0) & (w['Low'] > 0) & (w['Volume'] >= 0)]
        if len(w) < 80:
            continue
        c = w['Close'].astype(float)
        a = c.to_numpy()
        f = pd.DataFrame({'date': w.index})
        for hz in tb.HORIZONS:
            f[f'fwd{hz}'] = (c.shift(-hz) / c - 1).replace([np.inf, -np.inf], np.nan).to_numpy()
        frames.append(f[f['date'] >= tb.FIRST])
        for key, evs in events(w).items():
            for t, level in evs:
                if w.index[t] < tb.FIRST:
                    continue
                nxt = a[t + 1:t + 1 + FAIL_WEEKS]
                fail = bool((nxt < level).any()) if len(nxt) == FAIL_WEEKS else None
                nx13 = a[t + 1:t + 14]
                crash = bool(nx13.min() / a[t] - 1 <= tb.CRASH) if len(nx13) == 13 else None
                rows.append(dict(variant=key, sym=sym, date=w.index[t], fail=fail, crash=crash,
                                 **{f'fwd{hz}': f[f'fwd{hz}'].iloc[t] for hz in tb.HORIZONS}))
    allw = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    mean_all = {hz: allw.groupby('date')[f'fwd{hz}'].mean() for hz in tb.HORIZONS} if len(allw) else {}
    out = dict(stocks=len(frames), variants={})
    ev = pd.DataFrame(rows)

    def share(s):
        s = s.dropna()
        return float(s.astype(float).mean()) if len(s) else None
    for key in VARIANTS:
        g = ev[ev['variant'] == key].copy() if len(ev) else pd.DataFrame()
        r = dict(n=int(len(g)))
        if len(g):
            for hz in tb.HORIZONS:
                g[f'ex{hz}'] = g[f'fwd{hz}'] - g['date'].map(mean_all[hz])
                r[f'ex{hz}'] = tb._mean(g[f'ex{hz}'])
            r['med26'] = float(g['fwd26'].median()) if g['fwd26'].notna().any() else None
            r['hit26'] = share(g['fwd26'].dropna() > 0)
            q = g.dropna(subset=['ex26']).groupby(g['date'].dt.to_period('Q'))['ex26'].mean()
            r['t26'], r['quarters'] = _t(list(q)), int(len(q))
            r['fail'], r['crash'] = share(g['fail']), share(g['crash'])
            r['halves'] = {}
            for name, m in (('2006-2017', g['date'] < tb.HALF), ('2018-now', g['date'] >= tb.HALF)):
                r['halves'][name] = dict(n=int(m.sum()), ex26=tb._mean(g.loc[m, 'ex26']), fail=share(g.loc[m, 'fail']))
            r['latest'] = [dict(sym=s, date=d.date().isoformat(), fwd26=None if pd.isna(x) else round(float(x), 4))
                           for s, d, x in g.sort_values('date')[['sym', 'date', 'fwd26']].itertuples(index=False)][-15:]
        out['variants'][key] = r
    v2, low = out['variants']['V2'], out['variants']['LOW']
    halves_ok = lambda a, b: bool(a.get('halves') and b.get('halves') and all(
        (a['halves'][k]['ex26'] is not None and b['halves'][k]['ex26'] is not None
         and a['halves'][k]['ex26'] > b['halves'][k]['ex26']) for k in a['halves']))
    out['checks'] = dict(
        enough=v2['n'] >= MIN_EVENTS,
        edge=bool(v2.get('t26') is not None and v2['t26'] >= T_PASS and len(v2.get('halves', {})) == 2
                  and all((h['ex26'] or 0) > 0 for h in v2['halves'].values())),
        beats_low=halves_ok(v2, low),
        fewer_failures=bool(v2.get('fail') is not None and low.get('fail') is not None and v2['fail'] <= low['fail']))
    out['passes'] = all(out['checks'].values())
    return out


def report(r):
    p, n = tb._p, tb._n
    L = ['# Volume and Weinstein breakouts', '', 'Fixed before the run (volume_breakout_backtest.py). Research only.', '',
         f"Stocks: {r['stocks']}.", '',
         '| Variant | events | excess 13w | excess 26w | t (quarters) | excess 52w | median 26w | hit 26w | fail 8w | crash 13w |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key in VARIANTS:
        v = r['variants'][key]
        if not v['n']:
            L.append(f"| {key}: {NAMES[key]} | 0 |" + ' – |' * 8)
            continue
        L.append(f"| {key}: {NAMES[key]} | {v['n']} | {p(v['ex13'])} | {p(v['ex26'])} | {n(v['t26'], 1)} | "
                 f"{p(v['ex52'])} | {p(v['med26'])} | {p(v['hit26'])} | {p(v['fail'])} | {p(v['crash'])} |")
    L.append('')
    for key in ('V2', 'LOW', 'SPIKE'):
        v = r['variants'][key]
        if v['n']:
            L.append(f"{key} by half: " + '; '.join(f"{k}: {h['n']} events, excess 26w {p(h['ex26'])}, fail {p(h['fail'])}"
                                                    for k, h in v['halves'].items()) + '.')
    v2 = r['variants']['V2']
    if v2['n']:
        L += ['', 'V2 latest: ' + ', '.join(f"{e['sym']} {e['date']} ({p(e['fwd26'])})" for e in v2['latest'][-12:]) + '.']
    L += ['', f"Checks (V2): {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in r['checks'].items())} -> "
              f"**{'PASSES' if r['passes'] else 'NOT CONFIRMED'}**", '', 'Survivorship: listed stocks only.']
    if r.get('coverage'):
        L += ['', f"Coverage: {r['coverage']}"]
    return '\n'.join(L) + '\n'


def main():
    import yfinance as yf
    import market_universe as mu
    import growth_base_backtest as gb
    from weinstein_backtest import weekly
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    quarters = gb.collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
                          range(gb.FIRST_YEAR, gb.LAST_YEAR + 1), fields=(('rev', gb.REVENUE, 'USD'),))
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= gb.MIN_QUARTER_REVENUE})
    bars = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start=tb.START, auto_adjust=True, progress=False, threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
                if len(fr) > 300:
                    bars[s] = weekly(fr)
    r = study(bars)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(bars))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
