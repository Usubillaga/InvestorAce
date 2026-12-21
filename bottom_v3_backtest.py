"""Bottom v3: the owner's definition of a bottom (21 Dec 2026): "the lowest price after high red selling volume, a fall
of more than 70-80% from the highs, then the price oscillates near that low for about 6 months within 10-20%, it ends
in an uptrend; typical bottoms are double bottoms". Tested as an event, fixed before the run.

"Ends in an uptrend" is only known afterwards, so the entry is the week the close breaks above the base: no future
data. At week t, with the base window W = the 26 weeks before t:
  D  depth       the lowest low of W is at least 70% below the highest high of the 156 weeks before t
  R  range       highest high of W at most 25% above its lowest low (oscillates 10-20% around the low)
  O  old low     the lowest low is at least 8 weeks before t
  C  climax      a red week (close below the open or the previous close) with volume >= 2x the median of the 52 weeks
                 before it, from 4 weeks before to 2 weeks after the low
  W2 double      another low within 5% of the lowest low, at least 4 weeks away, with a 10% rally between them
  B  breakout    close at week t above the highest high of W (the trigger)
One event per stock per 52 weeks. Variants: A (owner, judged) = D+R+O+C+W2+B; B = without W2; C = without the climax;
D = depth 50% instead of 70% (all else as A); E = D+R+O+B only. Only A is judged; the others show which part matters.

Outcomes: forward 13/26/52-week return, excess over the mean of all stocks that week, hit = higher after 26 weeks,
crash = worst close within 13 weeks at least 20% below. t is over calendar quarters (mean excess of each quarter's
events), because events cluster in crashes. Pass for A: at least 30 events, 26-week excess t >= 2.0 and positive in
2006-2017 and 2018-now, and the owner hit rule (hit rate >= 65% and >= base + 10 points).

Second run (owner's request, 21 Dec 2026, after A found 2 events in 20 years): L = A with a looser base, fixed before
that run: the base window is the last 13 or the last 26 weeks (either one), its highest high at most 50% above its
lowest low, the low at least 6 weeks (13-week window) or 8 weeks (26-week window) old; climax, double bottom, depth
70% and breakout as in A. M = L without the climax and the double bottom (shown, not judged). L is judged with the
same pass rule as A.

Same universe as top_bottom_score_backtest.py (US filers with a $100M revenue quarter, Yahoo from 2005). Survivorship
matters most here: stocks that fell 70%+ and then were delisted are missing, so the results flatter the rule.
Research only: no trading rule reads this.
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
OUT_JSON = ROOT / 'backtests' / 'bottom_v3.json'
OUT_MD = ROOT / 'backtests' / 'bottom_v3.md'
BASE, LOOK, MED = 26, 156, 52
VARIANTS = {'A': dict(depth=0.70, climax=True, double=True), 'B': dict(depth=0.70, climax=True, double=False),
            'C': dict(depth=0.70, climax=False, double=True), 'D': dict(depth=0.50, climax=True, double=True),
            'E': dict(depth=0.70, climax=False, double=False),
            'L': dict(depth=0.70, climax=True, double=True, bases=(13, 26), spread=0.50),
            'M': dict(depth=0.70, climax=False, double=False, bases=(13, 26), spread=0.50)}
NAMES = {'A': 'Owner rule: depth 70% + climax + 6-month base + double bottom + breakout',
         'B': 'A without the double bottom', 'C': 'A without the selling climax', 'D': 'A with depth 50%',
         'E': 'Depth 70% + base + breakout only',
         'L': 'A with a looser base: 13 or 26 weeks within 50%',
         'M': 'L without climax and double bottom'}
JUDGED = ('A', 'L')
MIN_EVENTS, T_PASS = 30, 2.0


def _base_ok(lo, h, t, base, spread):
    """(index of the low inside the window, low, top) when the window of `base` weeks before t is a base, else None."""
    wl, wh = lo[t - base:t], h[t - base:t]
    il = int(np.argmin(wl))
    low, top = wl[il], wh.max()
    old = 8 if base >= 26 else 6
    if not low > 0 or top > low * (1 + spread) or base - il < old:
        return None
    return il, low, top


def events(w, depth=0.70, climax=True, double=True, bases=(BASE,), spread=0.25):
    """Indices of event weeks in one stock's weekly OHLCV frame."""
    o, h, lo, c, v = (w[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    n = len(c)
    med = pd.Series(v).shift(1).rolling(MED, min_periods=26).median().to_numpy()
    prev = np.r_[np.nan, c[:-1]]
    red_spike = (v >= 2 * med) & ((c < o) | (c < prev))

    def fits(t, base):
        got = _base_ok(lo, h, t, base, spread)
        if got is None:
            return False
        il, low, top = got
        if c[t] <= top or low > (1 - depth) * h[t - LOOK:t].max():
            return False
        j = t - base + il
        if climax and not red_spike[max(0, j - 4):j + 3].any():
            return False
        if double:
            wl, wh = lo[t - base:t], h[t - base:t]
            for k in range(base):
                if abs(k - il) >= 4 and wl[k] <= low * 1.05:
                    a, b = sorted((k, il))
                    if wh[a:b + 1].max() >= low * 1.10:
                        return True
            return False
        return True

    out, last = [], -10 ** 9
    for t in range(LOOK, n):
        if t - last < 52 or not c[t] > 0:
            continue
        if any(fits(t, base) for base in bases):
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
    rows, means = [], {}
    fwd = {}
    for sym, w in bars.items():
        w = w.dropna(subset=['Close'])
        w = w[(w['Close'] > 0) & (w['Low'] > 0)]
        if len(w) < LOOK + 30:
            continue
        c = w['Close'].astype(float)
        f = pd.DataFrame({hz: (c.shift(-hz) / c - 1).replace([np.inf, -np.inf], np.nan) for hz in tb.HORIZONS})
        a = c.to_numpy()
        worst = np.full(len(a), np.nan)
        for i in range(len(a) - 13):
            worst[i] = a[i + 1:i + 14].min() / a[i] - 1
        f['worst13'] = worst
        fwd[sym] = f
        for key, cfg in VARIANTS.items():
            for t in events(w, **cfg):
                rows.append(dict(variant=key, sym=sym, date=w.index[t], **{f'fwd{hz}': f[hz].iloc[t] for hz in tb.HORIZONS},
                                 worst13=worst[t]))
    allw = pd.concat([f.assign(date=f.index) for f in fwd.values()], ignore_index=True) if fwd else pd.DataFrame()
    for hz in tb.HORIZONS:
        means[hz] = allw.groupby('date')[hz].mean() if len(allw) else pd.Series(dtype=float)
    base_hit = float((allw[26].dropna() > 0).mean()) if len(allw) else None
    base_crash = float((allw['worst13'].dropna() <= tb.CRASH).mean()) if len(allw) else None
    halves_base = {}
    if len(allw):
        for name, m in (('2006-2017', allw['date'] < tb.HALF), ('2018-now', allw['date'] >= tb.HALF)):
            halves_base[name] = float((allw.loc[m, 26].dropna() > 0).mean())
    ev = pd.DataFrame(rows)
    out = dict(base_hit=base_hit, base_crash=base_crash, base_hit_halves=halves_base, variants={},
               stocks=len(fwd))
    for key in VARIANTS:
        g = ev[ev['variant'] == key].copy() if len(ev) else pd.DataFrame()
        r = dict(n=int(len(g)))
        if len(g):
            for hz in tb.HORIZONS:
                g[f'ex{hz}'] = g[f'fwd{hz}'] - g['date'].map(means[hz])
                r[f'ex{hz}'] = tb._mean(g[f'ex{hz}'])
                r[f'med{hz}'] = float(g[f'fwd{hz}'].median()) if g[f'fwd{hz}'].notna().any() else None
            q = g.dropna(subset=['ex26']).groupby(g['date'].dt.to_period('Q'))['ex26'].mean()
            r['t26'] = _t(list(q))
            r['quarters'] = int(len(q))
            h26 = g['fwd26'].dropna()
            r['hit'] = float((h26 > 0).mean()) if len(h26) else None
            r['crash'] = tb._mean((g['worst13'] <= tb.CRASH).astype(float).where(g['worst13'].notna()))
            r['halves'] = {}
            for name, m in (('2006-2017', g['date'] < tb.HALF), ('2018-now', g['date'] >= tb.HALF)):
                gh = g[m]
                hh = gh['fwd26'].dropna()
                r['halves'][name] = dict(n=int(len(gh)), ex26=tb._mean(gh['ex26']),
                                         hit=float((hh > 0).mean()) if len(hh) else None)
            r['by_year'] = {str(y): int(k) for y, k in g['date'].dt.year.value_counts().sort_index().items()}
            r['events'] = [dict(sym=s, date=d.date().isoformat(), fwd26=None if pd.isna(x) else round(float(x), 4))
                           for s, d, x in g.sort_values('date')[['sym', 'date', 'fwd26']].itertuples(index=False)][-40:]
        out['variants'][key] = r
    out['checks_by'] = {}
    for key in JUDGED:
        out['checks_by'][key] = _checks(out['variants'][key], base_hit)
    out['checks'] = out['checks_by']['A']
    out['passes'] = all(out['checks'].values())
    out['passes_L'] = all(out['checks_by']['L'].values())
    return out


def _checks(a, base_hit):
    return dict(enough=a['n'] >= MIN_EVENTS,
                  edge=bool(a.get('t26') is not None and a['t26'] >= T_PASS
                            and all((h['ex26'] or 0) > 0 for h in a.get('halves', {}).values())
                            and len(a.get('halves', {})) == 2),
                  hit=bool(a.get('hit') is not None and base_hit is not None and a['hit'] >= 0.65
                           and a['hit'] >= base_hit + 0.10))


def report(r):
    p, n = tb._p, tb._n
    L = ['# Bottom v3: the owner\'s bottom definition as an event', '',
         'Fixed before the run (bottom_v3_backtest.py). Entry = close above a 6-month base. Research only.', '',
         f"Stocks: {r['stocks']}. All stock-weeks: higher after 26 weeks {p(r['base_hit'])}, "
         f"crash within 13 weeks {p(r['base_crash'])}.", '',
         '| Variant | events | excess 13w | excess 26w | t (quarters) | excess 52w | median 26w | hit 26w | crash 13w |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key in VARIANTS:
        v = r['variants'][key]
        if not v['n']:
            L.append(f"| {key}: {NAMES[key]} | 0 | – | – | – | – | – | – | – |")
            continue
        L.append(f"| {key}: {NAMES[key]} | {v['n']} | {p(v['ex13'])} | {p(v['ex26'])} | {n(v['t26'], 1)} | "
                 f"{p(v['ex52'])} | {p(v['med26'])} | {p(v['hit'])} | {p(v['crash'])} |")
    for key in JUDGED:
        a = r['variants'][key]
        if a['n']:
            L += ['', f'Variant {key} by half: ' + '; '.join(
                f"{k}: {h['n']} events, excess 26w {p(h['ex26'])}, hit {p(h['hit'])} (base {p(r['base_hit_halves'].get(k))})"
                for k, h in a['halves'].items()) + '.', f"Events by year: {a['by_year']}.", '',
                  'Latest events: ' + ', '.join(f"{e['sym']} {e['date']} ({p(e['fwd26'])})" for e in a['events'][-15:]) + '.']
        ch = r['checks_by'][key]
        L += ['', f"Checks ({key}): {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in ch.items())} -> "
                  f"**{'PASSES' if all(ch.values()) else 'NOT CONFIRMED'}**"]
    L += ['',
          'Survivorship: stocks that fell 70%+ and were then delisted are missing, which flatters every variant.']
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
