"""Buy the bottom of a pullback only while the monthly trend is still up (the owner's request, 21 Dec 2026: "Comprar
solo suelo teorico en acciones que el mes esta aun en tendencia alcista"). Fixed before the run.

Monthly uptrend at week t (completed months only): the last month-end close above its 10-month average and that
average higher than 3 months earlier.
Pullback bottom ("suelo teorico", the owner's bottom criteria scaled to a pullback), at week t:
  P1 pullback   the lowest weekly low of the last 13 weeks comes after the 52-week high and is 15-40% below it
  P2 climax     a red week (close below the open or the previous close) with volume >= 2x the median of the 52 weeks
                before it, from 3 weeks before to 1 week after that low
  P3 held       the low is at least 3 weeks old
  T  trigger    the close at t is above every weekly high since the low (the bounce turns up)
One event per stock per 26 weeks. Variants:
  U  (judged)   monthly uptrend + P1 + P2 + P3 + T
  U2            U + double bottom (another low within 5% of it, at least 3 weeks away, 8% rally between)
  U3            U without the climax
  N             P1 + P2 + P3 + T without the uptrend filter (shows what the filter adds)
Comparison: the event's 26-week return minus the mean 26-week return of all stocks in a monthly uptrend that week
(control: just owning uptrend stocks). Also shown against all stocks.
Pass for U: at least 30 events; control excess t >= 2.0 over calendar quarters and positive in 2006-2017 and
2018-now; owner hit rule: higher after 26 weeks in >= 65% and >= the uptrend weeks' rate + 10 points.

Same universe as top_bottom_score_backtest.py. Survivorship: listed stocks only. Research only.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import top_bottom_score_backtest as tb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'pullback_uptrend.json'
OUT_MD = ROOT / 'backtests' / 'pullback_uptrend.md'
VARIANTS = {'U': dict(trend=True, climax=True, double=False), 'U2': dict(trend=True, climax=True, double=True),
            'U3': dict(trend=True, climax=False, double=False), 'N': dict(trend=False, climax=True, double=False)}
NAMES = {'U': 'Monthly uptrend + pullback bottom (judged)', 'U2': 'U + double bottom', 'U3': 'U without the climax',
         'N': 'Pullback bottom without the uptrend filter'}
MIN_EVENTS, T_PASS = 30, 2.0


def monthly_up(close):
    """Boolean per week: monthly uptrend from completed months before that week."""
    m = close.resample('ME').last()
    sma = m.rolling(10).mean()
    up = (m > sma) & (sma > sma.shift(3))
    up.index = up.index + pd.Timedelta(days=1)          # a month counts from the day after it ends
    return up.astype(float).reindex(close.index, method='ffill').fillna(0.0).astype(bool)


def events(w, up, trend=True, climax=True, double=False):
    o, h, lo, c, v = (w[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    upv = up.to_numpy()
    n = len(c)
    med = pd.Series(v).shift(1).rolling(52, min_periods=26).median().to_numpy()
    prev = np.r_[np.nan, c[:-1]]
    red_spike = (v >= 2 * med) & ((c < o) | (c < prev))
    out, last = [], -10 ** 9
    for t in range(52, n):
        if t - last < 26 or (trend and not upv[t]):
            continue
        ih = t - 52 + int(np.argmax(h[t - 52:t]))
        hi52 = h[ih]
        il = t - 13 + int(np.argmin(lo[t - 13:t]))
        low = lo[il]
        if il <= ih or not (0.60 * hi52 <= low <= 0.85 * hi52) or t - il < 3:
            continue
        if c[t] <= h[il + 1:t].max():
            continue
        if climax and not red_spike[max(0, il - 3):il + 2].any():
            continue
        if double:
            ok = False
            for k in range(max(0, il - 13), t):
                if abs(k - il) >= 3 and lo[k] <= low * 1.05:
                    a, b = sorted((k, il))
                    if h[a:b + 1].max() >= low * 1.08:
                        ok = True
                        break
            if not ok:
                continue
        out.append(t)
        last = t
    return out


def _t(xs):
    xs = [x for x in xs if x is not None and np.isfinite(x)]
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd else None


def study(bars):
    frames, rows = [], []
    for sym, w in bars.items():
        w = w.dropna(subset=['Close'])
        w = w[(w['Close'] > 0) & (w['Low'] > 0)]
        if len(w) < 80:
            continue
        c = w['Close'].astype(float)
        up = monthly_up(c)
        f = pd.DataFrame({'date': w.index, 'up': up.to_numpy()})
        for hz in tb.HORIZONS:
            f[f'fwd{hz}'] = (c.shift(-hz) / c - 1).replace([np.inf, -np.inf], np.nan).to_numpy()
        a = c.to_numpy()
        worst = np.full(len(a), np.nan)
        for i in range(len(a) - 13):
            worst[i] = a[i + 1:i + 14].min() / a[i] - 1
        f['worst13'] = worst
        frames.append(f[f['date'] >= tb.FIRST])
        for key, cfg in VARIANTS.items():
            for t in events(w, up, **cfg):
                if w.index[t] >= tb.FIRST:
                    rows.append(dict(variant=key, sym=sym, date=w.index[t], up=bool(up.iloc[t]),
                                     **{f'fwd{hz}': f[f'fwd{hz}'].iloc[t] for hz in tb.HORIZONS}, worst13=worst[t]))
    allw = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    upw = allw[allw['up']] if len(allw) else allw
    mean_all = {hz: allw.groupby('date')[f'fwd{hz}'].mean() for hz in tb.HORIZONS} if len(allw) else {}
    mean_up = {hz: upw.groupby('date')[f'fwd{hz}'].mean() for hz in tb.HORIZONS} if len(upw) else {}

    def rate(d, col='fwd26'):
        s = d[col].dropna()
        return float((s > 0).mean()) if len(s) else None
    out = dict(stocks=len(frames), base=dict(
        all_hit=rate(allw), up_hit=rate(upw), up_share=float(allw['up'].mean()) if len(allw) else None,
        up_crash=tb._mean((upw['worst13'] <= tb.CRASH).astype(float).where(upw['worst13'].notna())) if len(upw) else None,
        up_hit_halves={k: rate(upw[m]) for k, m in (('2006-2017', upw['date'] < tb.HALF),
                                                    ('2018-now', upw['date'] >= tb.HALF))} if len(upw) else {}),
        variants={})
    ev = pd.DataFrame(rows)
    for key in VARIANTS:
        g = ev[ev['variant'] == key].copy() if len(ev) else pd.DataFrame()
        r = dict(n=int(len(g)))
        if len(g):
            for hz in tb.HORIZONS:
                g[f'ctl{hz}'] = g[f'fwd{hz}'] - g['date'].map(mean_up[hz])
                g[f'ex{hz}'] = g[f'fwd{hz}'] - g['date'].map(mean_all[hz])
                r[f'ctl{hz}'] = tb._mean(g[f'ctl{hz}'])
                r[f'ex{hz}'] = tb._mean(g[f'ex{hz}'])
            r['med26'] = float(g['fwd26'].median()) if g['fwd26'].notna().any() else None
            q = g.dropna(subset=['ctl26']).groupby(g['date'].dt.to_period('Q'))['ctl26'].mean()
            r['t26'], r['quarters'] = _t(list(q)), int(len(q))
            r['hit'] = rate(g)
            r['crash'] = tb._mean((g['worst13'] <= tb.CRASH).astype(float).where(g['worst13'].notna()))
            r['halves'] = {}
            for name, m in (('2006-2017', g['date'] < tb.HALF), ('2018-now', g['date'] >= tb.HALF)):
                r['halves'][name] = dict(n=int(m.sum()), ctl26=tb._mean(g.loc[m, 'ctl26']), hit=rate(g[m]))
            r['by_year'] = {str(y): int(k) for y, k in g['date'].dt.year.value_counts().sort_index().items()}
            r['latest'] = [dict(sym=s, date=d.date().isoformat(), fwd26=None if pd.isna(x) else round(float(x), 4))
                           for s, d, x in g.sort_values('date')[['sym', 'date', 'fwd26']].itertuples(index=False)][-20:]
        out['variants'][key] = r
    u, base = out['variants']['U'], out['base']['up_hit']
    out['checks'] = dict(
        enough=u['n'] >= MIN_EVENTS,
        edge=bool(u.get('t26') is not None and u['t26'] >= T_PASS and len(u.get('halves', {})) == 2
                  and all((h['ctl26'] or 0) > 0 for h in u['halves'].values())),
        hit=bool(u.get('hit') is not None and base is not None and u['hit'] >= 0.65 and u['hit'] >= base + 0.10))
    out['passes'] = all(out['checks'].values())
    return out


def report(r):
    p, n = tb._p, tb._n
    b = r['base']
    L = ['# Pullback bottoms bought only in a monthly uptrend', '',
         'Fixed before the run (pullback_uptrend_backtest.py). Research only.', '',
         f"Stocks: {r['stocks']}. Stock-weeks in a monthly uptrend: {p(b['up_share'])}; of those, higher after 26 "
         f"weeks {p(b['up_hit'])} (all weeks {p(b['all_hit'])}), crash within 13 weeks {p(b['up_crash'])}.", '',
         '| Variant | events | vs uptrend 13w | vs uptrend 26w | t (quarters) | vs uptrend 52w | vs all 26w | median 26w | hit 26w | crash 13w |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key in VARIANTS:
        v = r['variants'][key]
        if not v['n']:
            L.append(f"| {key}: {NAMES[key]} | 0 |" + ' – |' * 8)
            continue
        L.append(f"| {key}: {NAMES[key]} | {v['n']} | {p(v['ctl13'])} | {p(v['ctl26'])} | {n(v['t26'], 1)} | "
                 f"{p(v['ctl52'])} | {p(v['ex26'])} | {p(v['med26'])} | {p(v['hit'])} | {p(v['crash'])} |")
    u = r['variants']['U']
    if u['n']:
        L += ['', 'U by half: ' + '; '.join(
            f"{k}: {h['n']} events, vs uptrend 26w {p(h['ctl26'])}, hit {p(h['hit'])} "
            f"(uptrend base {p(b['up_hit_halves'].get(k))})" for k, h in u['halves'].items()) + '.',
              f"Events by year: {u['by_year']}.", '',
              'Latest: ' + ', '.join(f"{e['sym']} {e['date']} ({p(e['fwd26'])})" for e in u['latest'][-12:]) + '.']
    L += ['', f"Checks (U): {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in r['checks'].items())} -> "
              f"**{'PASSES' if r['passes'] else 'NOT CONFIRMED'}**", '',
          'Survivorship: listed stocks only.']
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
