"""Global breadth buy signal (the owner's question, 22 Dec 2026, on a chart of "BofA's Global Breadth Rule": 91% of
country indices below both their 50- and 200-day averages on 15 Dec 2026; buy threshold 88%; 24 prior signals since
2001, global stocks flat or higher after one month in 18 of 24). Fixed before the run.

Proxy for the country indices: US-listed iShares MSCI country funds (Yahoo, dividend-adjusted, USD) plus SPY for the
US, each counted from its first day with 200 sessions of history. Net breadth per day = share of countries below
both their 50- and 200-day averages minus the share above both (-100% to +100%, as on the chart).

Signal: net breadth >= 88% after it was below 88% the session before, at most one signal per 42 sessions (two
months), from 2001. Outcome: the forward return of a global proxy over 21, 42, 63 and 84 sessions (one to four
months): GLOBAL = 60% SPY + 40% the equal-weight mean of the other countries, rebalanced daily (a stand-in for MSCI
ACWI, which has no long free daily history). Baseline: the mean over every session from 2001.

Pass rule (judged horizon 63 sessions, three months): at least 10 signals; mean excess over the baseline with
t >= 2.0 over signals (each signal is an independent episode after the 42-session gap); excess positive in both
2001-2012 and 2013-now; flat-or-higher share >= baseline share + 10 points. Thresholds 80/85/90/95% are shown, not
judged. Research only: passing makes it a context note, never a trading rule.
"""
import json
import math
import statistics
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'country_breadth.json'
OUT_MD = ROOT / 'backtests' / 'country_breadth.md'
START = '1998-01-01'
FIRST = pd.Timestamp('2001-01-01')
SPLIT = pd.Timestamp('2013-01-01')
US = 'SPY'
COUNTRIES = ('EWA', 'EWC', 'EWG', 'EWH', 'EWJ', 'EWU', 'EWL', 'EWP', 'EWQ', 'EWI', 'EWN', 'EWD', 'EWK', 'EWO', 'EWS',
             'EWM', 'EWW', 'EWZ', 'EWT', 'EWY', 'EZA', 'FXI', 'ECH', 'TUR', 'EIS', 'THD', 'EPU', 'EIDO', 'EPHE',
             'EPOL', 'INDA', 'ENZL', 'EIRL', 'EDEN', 'ENOR', 'EFNL', 'KSA', 'QAT', 'UAE', 'ARGT', 'GREK', 'ICOL')
THRESHOLD = 0.88
SHOWN = (0.80, 0.85, 0.90, 0.95)
GAP = 42
HORIZONS = (21, 42, 63, 84)
JUDGED = 63
MIN_SIGNALS, T_PASS = 10, 2.0


def breadth(closes):
    """Daily net breadth (share below both averages minus share above both) and the number of countries counted."""
    s50, s200 = closes.rolling(50).mean(), closes.rolling(200).mean()
    ready = s200.notna() & closes.notna()
    below = ((closes < s50) & (closes < s200) & ready).sum(axis=1)
    above = ((closes > s50) & (closes > s200) & ready).sum(axis=1)
    n = ready.sum(axis=1)
    return ((below - above) / n.where(n > 0)), n


def global_index(closes):
    """60% SPY + 40% equal-weight other countries, daily rebalanced, as an index level."""
    r = closes.pct_change(fill_method=None)
    ex = r.drop(columns=[US], errors='ignore').mean(axis=1, skipna=True)
    g = 0.6 * r[US] + 0.4 * ex if US in r else ex
    return (1 + g.fillna(0.0)).cumprod()


def signals(net, threshold, first=FIRST, gap=GAP):
    """Days the net breadth crosses up to the threshold, one per `gap` sessions."""
    out, last = [], -10 ** 9
    vals = net.to_numpy()
    for i in range(1, len(vals)):
        if net.index[i] < first or not (vals[i] >= threshold) or vals[i - 1] >= threshold:
            continue
        if i - last >= gap:
            out.append(i)
            last = i
    return out


def _t(xs):
    xs = [x for x in xs if x is not None and math.isfinite(x)]
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd else None


def evaluate(level, net, threshold):
    """Signal list and statistics for one threshold."""
    idx = net.index
    fwd = {h: level.shift(-h) / level - 1 for h in HORIZONS}
    base_mask = idx >= FIRST
    base = {h: dict(mean=float(fwd[h][base_mask].mean()), up=float((fwd[h][base_mask].dropna() >= 0).mean()))
            for h in HORIZONS}
    rows = []
    for i in signals(net, threshold):
        d = idx[i]
        rows.append(dict(date=d.date().isoformat(), net=round(float(net.iloc[i]), 3),
                         **{f'r{h}': None if pd.isna(fwd[h].iloc[i]) else round(float(fwd[h].iloc[i]), 4)
                            for h in HORIZONS}))
    res = dict(threshold=threshold, n=len(rows), signals=rows, horizons={})
    for h in HORIZONS:
        xs = [r[f'r{h}'] for r in rows if r[f'r{h}'] is not None]
        ex = [x - base[h]['mean'] for x in xs]
        halves = {}
        for name, keep in (('2001-2012', lambda r: r['date'] < '2013'), ('2013-now', lambda r: r['date'] >= '2013')):
            hx = [r[f'r{h}'] - base[h]['mean'] for r in rows if keep(r) and r[f'r{h}'] is not None]
            halves[name] = dict(n=len(hx), excess=statistics.fmean(hx) if hx else None)
        res['horizons'][str(h)] = dict(
            n=len(xs), mean=statistics.fmean(xs) if xs else None, base=base[h]['mean'],
            excess=statistics.fmean(ex) if ex else None, t=_t(ex),
            up=sum(x >= 0 for x in xs) / len(xs) if xs else None, base_up=base[h]['up'],
            worst=min(xs) if xs else None, halves=halves)
    j = res['horizons'][str(JUDGED)]
    res['checks'] = dict(
        enough=j['n'] >= MIN_SIGNALS,
        edge=bool(j['t'] is not None and j['t'] >= T_PASS),
        halves=all((v['excess'] or 0) > 0 and v['n'] for v in j['halves'].values()),
        hit=bool(j['up'] is not None and j['up'] >= j['base_up'] + 0.10))
    res['passes'] = all(res['checks'].values())
    return res


def study(closes):
    closes = closes.sort_index()
    net, n = breadth(closes)
    level = global_index(closes)
    out = dict(judged=evaluate(level, net, THRESHOLD),
               shown={str(x): {k: v for k, v in evaluate(level, net, x).items() if k != 'signals'} for x in SHOWN},
               latest=dict(date=net.dropna().index[-1].date().isoformat(), net=round(float(net.dropna().iloc[-1]), 3),
                           countries=int(n.iloc[-1])),
               countries_by_year={str(y): int(v) for y, v in n.groupby(n.index.year).max().items()})
    return out


def report(r):
    p = lambda x: '–' if x is None else f'{100 * x:+.1f}%'
    q = lambda x: '–' if x is None else f'{100 * x:.0f}%'
    tt = lambda x: '–' if x is None else f'{x:+.2f}'
    j = r['judged']
    L = ['# Global breadth buy signal (country funds)', '', 'Fixed before the run (country_breadth_study.py). Research only.', '',
         f"Latest: {r['latest']['date']}, net breadth {100 * r['latest']['net']:+.0f}% over {r['latest']['countries']} countries.",
         f"Countries counted by year (max): {r['countries_by_year']}.", '',
         f"## Threshold {100 * THRESHOLD:.0f}% (judged): {j['n']} signals since 2001", '',
         '| Horizon | signals | mean | all days | excess | t | flat or higher | all days | worst |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for h in HORIZONS:
        v = j['horizons'][str(h)]
        L.append(f"| {h} sessions | {v['n']} | {p(v['mean'])} | {p(v['base'])} | {p(v['excess'])} | {tt(v['t'])} | "
                 f"{q(v['up'])} | {q(v['base_up'])} | {p(v['worst'])} |")
    hv = j['horizons'][str(JUDGED)]['halves']
    L += ['', f'{JUDGED}-session excess by half: ' + '; '.join(f"{k}: {v['n']} signals, {p(v['excess'])}" for k, v in hv.items()) + '.',
          '', '| Signal | net | 1 m | 2 m | 3 m | 4 m |', '|---|---:|---:|---:|---:|---:|']
    for s in j['signals']:
        L.append(f"| {s['date']} | {100 * s['net']:.0f}% | " + ' | '.join(p(s[f'r{h}']) for h in HORIZONS) + ' |')
    L += ['', f"Checks: {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in j['checks'].items())} -> "
              f"**{'PASSES' if j['passes'] else 'NOT CONFIRMED'}**", '', '## Other thresholds (shown, not judged)', '',
          '| Threshold | signals | 1 m excess (t) | 3 m excess (t) | 3 m flat or higher | all days |', '|---|---:|---:|---:|---:|---:|']
    for x, v in r['shown'].items():
        a, b = v['horizons']['21'], v['horizons'][str(JUDGED)]
        L.append(f"| {100 * float(x):.0f}% | {v['n']} | {p(a['excess'])} ({tt(a['t'])}) | {p(b['excess'])} ({tt(b['t'])}) | "
                 f"{q(b['up'])} | {q(b['base_up'])} |")
    L += ['', 'Proxy limits: country funds, not MSCI country indices; fewer countries before 2008 (see counts); '
              'GLOBAL = 60% SPY + 40% equal-weight other countries, not MSCI ACWI.']
    return '\n'.join(L) + '\n'


def main():
    import yfinance as yf
    tickers = [US, *COUNTRIES]
    raw = yf.download(tickers, start=START, auto_adjust=True, progress=False, threads=True)
    closes = raw['Close'].dropna(axis=1, how='all')
    closes = closes.where(closes > 0)
    r = study(closes)
    r['tickers'] = sorted(closes.columns)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
