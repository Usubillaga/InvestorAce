"""Bottom score v1 combined with the monthly uptrend (the owner's question, 21 Dec 2026: "el suelo 1 en combinacion con
el bot de suelo se ha probado?" - "usa una muestra lo mas grande posible y correla"). Fixed before the run.

Largest sample available here: every primary US listing in the SEC ticker list (NYSE, Nasdaq; no revenue filter),
Yahoo daily bars since 1993 folded into weeks. Weeks with a close below $1 are left out (events and control).

Signals at week t (one per stock per 13 weeks, from that week's bar and earlier):
  C4 (judged)  bottom score v1 >= 4 (top_bottom_score_backtest.scores) and a monthly uptrend
               (pullback_uptrend_backtest.monthly_up: completed months, close above the 10-month average, the average
               higher than 3 months earlier)
  C5           bottom score >= 5 and a monthly uptrend
  CB           bottom score >= 4, monthly uptrend and close 0-10% above the 10-month average (the trend-base bot's
               price rule; the bot's Buy label cannot be tested back in time)
  V4           bottom score >= 4 without the trend filter (for comparison)
  TB (judged)  monthly uptrend and close 0-10% above the 10-month average, no bottom score: the trend-base bot's
               rule without its Buy label (added 21 Dec 2026 on the owner's request, same pass rule as C4)
Control: the mean 26-week return of all stock-weeks in a monthly uptrend that week (V4 also against all stock-weeks).
Pass for C4: at least 30 events; 26-week return over the control with t >= 2.0 (calendar-quarter means) and positive
in 1995-2009 and 2010-now; higher after 26 weeks in >= 65% of events and >= the uptrend weeks' rate + 10 points.

Survivorship: only stocks listed today (bankrupt and delisted ones are missing). Research only.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import pullback_uptrend_backtest as pu
import top_bottom_score_backtest as tb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'bottom_trend_combo.json'
OUT_MD = ROOT / 'backtests' / 'bottom_trend_combo.md'
START = '1993-01-01'
FIRST = pd.Timestamp('1995-01-01')
SPLIT = pd.Timestamp('2010-01-01')
MIN_PRICE = 1.0
COOLDOWN = 13
VARIANTS = ('C4', 'C5', 'CB', 'V4', 'TB')
JUDGED = ('C4', 'TB')
NAMES = {'C4': 'Bottom score >= 4 + monthly uptrend (judged)', 'C5': 'Bottom score >= 5 + monthly uptrend',
         'CB': 'C4 + close 0-10% above the 10-month average (bot price rule)', 'V4': 'Bottom score >= 4, no trend filter',
         'TB': 'Monthly uptrend + close 0-10% above the 10-month average, no bottom score (trend-base bot, judged)'}
MIN_EVENTS, T_PASS = 30, 2.0
TIME_BUDGET = 34 * 60


def m10_distance(close):
    """Close over the 10-month average of completed months, per week."""
    m = close.resample('ME').last()
    sma = m.rolling(10).mean()
    sma.index = sma.index + pd.Timedelta(days=1)
    return close / sma.reindex(close.index, method='ffill') - 1


def stock(w):
    """(per-week frame for the control, {variant: [event indices]}) for one stock's weekly OHLCV."""
    w = w.dropna(subset=['Close'])
    w = w[(w['Close'] > 0) & (w['Low'] > 0)]
    if len(w) < 80:
        return None, {}
    c = w['Close'].astype(float)
    s = tb.scores(w)['bottom'].to_numpy()
    up = pu.monthly_up(c).to_numpy()
    d10 = m10_distance(c).to_numpy()
    ok = (c >= MIN_PRICE).to_numpy() & (w.index >= FIRST)
    f = pd.DataFrame({'date': w.index, 'up': up, 'ok': ok,
                      **{f'fwd{hz}': (c.shift(-hz) / c - 1).replace([np.inf, -np.inf], np.nan).to_numpy()
                         for hz in tb.HORIZONS}})
    a = c.to_numpy()
    worst = np.full(len(a), np.nan)
    if len(a) > 13:
        win = np.lib.stride_tricks.sliding_window_view(a[1:], 13).min(axis=1)
        worst[:len(win)] = win / a[:len(win)] - 1
    f['worst13'] = worst
    rules = {'C4': (s >= 4) & up, 'C5': (s >= 5) & up, 'CB': (s >= 4) & up & (d10 >= 0) & (d10 <= 0.10),
             'V4': s >= 4, 'TB': up & (d10 >= 0) & (d10 <= 0.10)}
    events = {}
    for key, flag in rules.items():
        flag = np.nan_to_num(flag.astype(float)) > 0
        out, last = [], -10 ** 9
        for i in np.flatnonzero(flag & ok):
            if i - last >= COOLDOWN:
                out.append(int(i))
                last = i
        events[key] = out
    return f, events


class Control:
    """Per-date sums of forward returns for uptrend weeks and all weeks, without keeping every row."""
    COLS = [f'fwd{hz}' for hz in tb.HORIZONS]

    def __init__(self):
        self.sums = {k: None for k in ('up', 'all')}
        self.buf = []

    def add(self, f):
        g = f[f['ok']]
        x = pd.DataFrame({'date': g['date'].to_numpy(), 'up': g['up'].to_numpy()})
        for col in self.COLS:
            x[col], x['n_' + col] = g[col].fillna(0.0).to_numpy(), g[col].notna().to_numpy().astype(float)
        x['hits'] = (g['fwd26'] > 0).to_numpy().astype(float)
        x['crash'] = (g['worst13'] <= tb.CRASH).to_numpy().astype(float)
        x['n_crash'] = g['worst13'].notna().to_numpy().astype(float)
        self.buf.append(x)
        if len(self.buf) >= 200:
            self.flush()

    def flush(self):
        if not self.buf:
            return
        x = pd.concat(self.buf, ignore_index=True)
        self.buf = []
        for key, part in (('all', x), ('up', x[x['up']])):
            s = part.drop(columns='up').groupby('date').sum()
            self.sums[key] = s if self.sums[key] is None else self.sums[key].add(s, fill_value=0.0)

    def mean(self, key, hz):
        self.flush()
        s = self.sums[key]
        if s is None:
            return {}
        s = s[s[f'n_fwd{hz}'] > 0]
        return (s[f'fwd{hz}'] / s[f'n_fwd{hz}']).to_dict()

    def rates(self, key, lo=None, hi=None):
        self.flush()
        s = self.sums[key]
        if s is None:
            return dict(hit=None, crash=None, weeks=0)
        if lo is not None:
            s = s[s.index >= lo]
        if hi is not None:
            s = s[s.index < hi]
        t = s.sum()
        n26 = t.get('n_fwd26', 0)
        return dict(hit=float(t['hits'] / n26) if n26 else None,
                    crash=float(t['crash'] / t['n_crash']) if t.get('n_crash', 0) else None, weeks=int(n26))


def _t(xs):
    xs = [x for x in xs if x is not None and np.isfinite(x)]
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd else None


def study(rows, ctl):
    ev = pd.DataFrame(rows)
    up_mean = {hz: ctl.mean('up', hz) for hz in tb.HORIZONS}
    all_mean = {hz: ctl.mean('all', hz) for hz in tb.HORIZONS}
    out = dict(base=dict(up=ctl.rates('up'), all=ctl.rates('all'),
                         up_halves={'1995-2009': ctl.rates('up', hi=SPLIT), '2010-now': ctl.rates('up', lo=SPLIT)}),
               variants={})
    for key in VARIANTS:
        g = ev[ev['variant'] == key].copy() if len(ev) else pd.DataFrame()
        r = dict(n=int(len(g)))
        if len(g):
            for hz in tb.HORIZONS:
                g[f'ctl{hz}'] = g[f'fwd{hz}'] - g['date'].map(up_mean[hz])
                g[f'ex{hz}'] = g[f'fwd{hz}'] - g['date'].map(all_mean[hz])
                r[f'ctl{hz}'], r[f'ex{hz}'] = tb._mean(g[f'ctl{hz}']), tb._mean(g[f'ex{hz}'])
            r['med26'] = float(g['fwd26'].median()) if g['fwd26'].notna().any() else None
            q = g.dropna(subset=['ctl26']).groupby(g['date'].dt.to_period('Q'))['ctl26'].mean()
            r['t26'], r['quarters'] = _t(list(q)), int(len(q))
            h = g['fwd26'].dropna()
            r['hit'] = float((h > 0).mean()) if len(h) else None
            r['crash'] = tb._mean((g['worst13'] <= tb.CRASH).astype(float).where(g['worst13'].notna()))
            r['halves'] = {}
            for name, m in (('1995-2009', g['date'] < SPLIT), ('2010-now', g['date'] >= SPLIT)):
                hh = g.loc[m, 'fwd26'].dropna()
                r['halves'][name] = dict(n=int(m.sum()), ctl26=tb._mean(g.loc[m, 'ctl26']),
                                         hit=float((hh > 0).mean()) if len(hh) else None)
            r['by_year'] = {str(y): int(k) for y, k in g['date'].dt.year.value_counts().sort_index().items()}
            r['latest'] = [dict(sym=s, date=d.date().isoformat(), fwd26=None if pd.isna(x) else round(float(x), 4))
                           for s, d, x in g.sort_values('date')[['sym', 'date', 'fwd26']].itertuples(index=False)][-15:]
        out['variants'][key] = r
    out['judged'] = {key: _checks(out['variants'][key], out['base']['up']['hit']) for key in JUDGED}
    out['checks'], out['passes'] = out['judged']['C4']['checks'], out['judged']['C4']['passes']
    return out


def _checks(c, base):
    checks = dict(
        enough=c['n'] >= MIN_EVENTS,
        edge=bool(c.get('t26') is not None and c['t26'] >= T_PASS and len(c.get('halves', {})) == 2
                  and all((h['ctl26'] or 0) > 0 for h in c['halves'].values())),
        hit=bool(c.get('hit') is not None and base is not None and c['hit'] >= 0.65 and c['hit'] >= base + 0.10))
    return dict(checks=checks, passes=all(checks.values()))


def report(r):
    p, n = tb._p, tb._n
    b = r['base']
    L = ['# Bottom score v1 + monthly uptrend (largest sample)', '',
         'Fixed before the run (bottom_trend_combo_backtest.py). Research only.', '',
         f"Stock-weeks (close >= $1, 1995-now): all {b['all']['weeks']}, higher after 26 weeks {p(b['all']['hit'])}, "
         f"crash 13w {p(b['all']['crash'])}; in a monthly uptrend {b['up']['weeks']}, higher {p(b['up']['hit'])}, "
         f"crash {p(b['up']['crash'])}.", '',
         '| Variant | events | vs uptrend 13w | vs uptrend 26w | t (quarters) | vs uptrend 52w | vs all 26w | median 26w | hit 26w | crash 13w |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key in VARIANTS:
        v = r['variants'][key]
        if not v['n']:
            L.append(f"| {key}: {NAMES[key]} | 0 |" + ' – |' * 8)
            continue
        L.append(f"| {key}: {NAMES[key]} | {v['n']} | {p(v['ctl13'])} | {p(v['ctl26'])} | {n(v['t26'], 1)} | "
                 f"{p(v['ctl52'])} | {p(v['ex26'])} | {p(v['med26'])} | {p(v['hit'])} | {p(v['crash'])} |")
    for key in JUDGED:
        c = r['variants'][key]
        if c['n']:
            L += ['', f'{key} by half: ' + '; '.join(
                f"{k}: {h['n']} events, vs uptrend 26w {p(h['ctl26'])}, hit {p(h['hit'])} "
                f"(uptrend base {p(b['up_halves'][k]['hit'])})" for k, h in c['halves'].items()) + '.',
                  f"Events by year: {c['by_year']}.", '',
                  'Latest: ' + ', '.join(f"{e['sym']} {e['date']} ({p(e['fwd26'])})" for e in c['latest']) + '.']
        j = r.get('judged', {}).get(key) or dict(checks=r['checks'], passes=r['passes'])
        L += ['', f"Checks ({key}): {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in j['checks'].items())}"
                  f" -> **{'PASSES' if j['passes'] else 'NOT CONFIRMED'}**"]
    L += ['',
          'Survivorship: listed stocks only. The trend-base bot\'s Buy label cannot be tested back in time.']
    if r.get('coverage'):
        L += ['', f"Coverage: {r['coverage']}"]
    return '\n'.join(L) + '\n'


def main():
    import yfinance as yf
    import market_universe as mu
    from weinstein_backtest import weekly
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    wanted = sorted({row['yahoo'] for row in mu.parse_universe(sec.get_json(mu.TICKERS_URL))})
    import time
    t0, stopped = time.time(), None
    ctl, rows, priced = Control(), [], 0
    for i in range(0, len(wanted), 200):
        if time.time() - t0 > TIME_BUDGET:                        # stay inside the 45-minute job limit
            stopped = i
            break
        part = wanted[i:i + 200]
        try:
            raw = yf.download(part, start=START, auto_adjust=True, progress=False, threads=True, group_by='ticker')
        except Exception as exc:                                    # one failed batch must not stop the study
            print(f'batch {i}: {type(exc).__name__}')
            continue
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s not in have:
                continue
            fr = raw[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
            if len(fr) < 400:
                continue
            f, events = stock(weekly(fr))
            if f is None:
                continue
            priced += 1
            ctl.add(f)
            for key, idx in events.items():
                for t in idx:
                    rows.append(dict(variant=key, sym=s, date=f['date'].iloc[t],
                                     **{f'fwd{hz}': f[f'fwd{hz}'].iloc[t] for hz in tb.HORIZONS},
                                     worst13=f['worst13'].iloc[t]))
        print(f'{min(i + 200, len(wanted))}/{len(wanted)} symbols, {priced} priced, {len(rows)} events', flush=True)
    r = study(rows, ctl)
    r['coverage'] = dict(symbols_wanted=len(wanted), priced=priced, stopped_at_symbol=stopped, sec_calls=sec.calls, sec_failures=sec.failures)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
