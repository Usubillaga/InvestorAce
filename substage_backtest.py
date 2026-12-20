"""Weinstein sub-stages as a ranking of the universe (the user's proposal, 20 Dec 2026), back-tested on weekly bars.

Proposal: order the universe by Weinstein sub-stage instead of fundamentals, in this priority:
  2 early, 1 late, 1 early, 2 late, 4 late, 3 early, 4 early, 3 late.

Definitions, fixed before the run:
  stage     weekly close vs the 40-week SMA and the SMA vs 4 weeks earlier (signal_checks.stage):
            2 above and rising, 1 above and not rising, 3 below and rising, 4 below and not rising
  run       consecutive weeks in the current stage (a one-week flip starts a new run)
  early     run <= 8 weeks; late = run > 8 weeks, and stage 2 also counts as late when the close is more than 25%
            above the 40-week SMA (extended)

Universe: every InvestorAce universe member (engine.DATA yf symbols), daily bars since 1993 from Yahoo folded into
weeks ending Friday (weinstein_backtest.weekly). Excess = forward close-to-close return minus the mean of all universe
members with a sub-stage that week. To keep weeks independent, t-statistics use one week in every `horizon` weeks.

Pass rule (fixed before the run), judged on 2010-now at 13 AND 26 weeks:
  a. Spearman correlation between the user's priority and the sub-stages' mean excess >= 0.6
  b. the top two (2 early, 1 late) minus the bottom two (4 early, 3 late), per week: positive with t >= 2.0
  c. b positive in both halves (2010-2017 and 2018-now)
Reference only: before 2010; crash rate = worst weekly close in the next 13 weeks at least 20% below entry.

Survivorship: today's universe, chosen partly because the companies did well; the excess within the same universe and
week is the fairer number. Research only: no rule in InvestorAce reads this.
"""
import json
import math
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'substage.json'
OUT_MD = ROOT / 'backtests' / 'substage.md'
SMA_WEEKS, SLOPE_WEEKS = 40, 4
EARLY_WEEKS = 8
EXTENDED = 0.25
HORIZONS = (13, 26)
OOS, HALF = '2010-01-01', '2018-01-01'
CRASH = -0.20
ORDER = ('2e', '1l', '1e', '2l', '4l', '3e', '4e', '3l')
TOP, BOTTOM = ('2e', '1l'), ('4e', '3l')
RHO_PASS, T_PASS = 0.6, 2.0
NAMES = {'2e': '2 early', '1l': '1 late', '1e': '1 early', '2l': '2 late', '4l': '4 late', '3e': '3 early',
         '4e': '4 early', '3l': '3 late'}


def substages(close):
    """Series of sub-stage codes ('2e', '4l', ...) or None per week; each value uses that week's close and earlier."""
    close = pd.Series(close, dtype=float)
    sma = close.rolling(SMA_WEEKS).mean()
    before = sma.shift(SLOPE_WEEKS)
    above, rising = close > sma, sma > before
    stage = np.where(above, np.where(rising, 2, 1), np.where(rising, 3, 4))
    known = before.notna().to_numpy()
    out, run, prev = [], 0, None
    ext = (close / sma - 1).to_numpy()
    for i, st in enumerate(stage):
        if not known[i]:
            out.append(None)
            run, prev = 0, None
            continue
        run = run + 1 if st == prev else 1
        prev = st
        late = run > EARLY_WEEKS or (st == 2 and ext[i] > EXTENDED)
        out.append(f"{st}{'l' if late else 'e'}")
    return pd.Series(out, index=close.index, dtype=object)


def panel(weeklies):
    """Long frame: date, symbol, sub-stage, forward returns per horizon, forward 13-week worst close."""
    rows = []
    for sym, c in weeklies.items():
        c = c.dropna()
        if len(c) < SMA_WEEKS + SLOPE_WEEKS + max(HORIZONS):
            continue
        sub = substages(c)
        a = c.to_numpy(float)
        low = np.full(len(a), np.nan)
        for i in range(len(a) - 13):
            low[i] = np.min(a[i + 1:i + 14]) / a[i] - 1
        f = pd.DataFrame({'date': c.index, 'sym': sym, 'sub': sub.to_numpy(), 'low13': low})
        for hz in HORIZONS:
            f[f'fwd{hz}'] = (c.shift(-hz) / c - 1).to_numpy()
        rows.append(f[f['sub'].notna()])
    p = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    for hz in HORIZONS:
        p[f'ex{hz}'] = p[f'fwd{hz}'] - p.groupby('date')[f'fwd{hz}'].transform('mean')
    return p


def _t(xs):
    xs = [x for x in xs if np.isfinite(x)]
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd else None


def spearman(a, b):
    ra, rb = pd.Series(a).rank(), pd.Series(b).rank()
    return float(np.corrcoef(ra, rb)[0, 1]) if len(a) >= 3 and ra.std() and rb.std() else None


def judge(p, lo, hi, hz):
    """Per sub-stage stats and the top-minus-bottom spread at one horizon inside [lo, hi)."""
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p[f'ex{hz}'].notna()]
    dates = sorted(q['date'].unique())
    keep = set(dates[::hz])                                   # one week in every `hz`: no overlapping windows
    per_week = q.groupby(['date', 'sub'])[f'ex{hz}'].mean().unstack()
    out = {}
    for s in ORDER:
        g = q[q['sub'] == s]
        col = per_week[s].dropna() if s in per_week else pd.Series(dtype=float)
        out[s] = dict(obs=int(len(g)), share=float(len(g) / len(q)) if len(q) else None,
                      excess=float(col.mean()) if len(col) else None,
                      t=_t([v for d, v in col.items() if d in keep]),
                      crash=float((g['low13'] <= CRASH).mean()) if len(g) and hz == HORIZONS[0] else None)
    top = per_week[[s for s in TOP if s in per_week]].mean(axis=1)
    bottom = per_week[[s for s in BOTTOM if s in per_week]].mean(axis=1)
    spread = (top - bottom).dropna()
    ex = [out[s]['excess'] for s in ORDER]
    rho = spearman([-i for i in range(len(ORDER))], ex) if all(x is not None for x in ex) else None
    return dict(subs=out, spread=float(spread.mean()) if len(spread) else None,
                spread_t=_t([v for d, v in spread.items() if d in keep]), rho=rho,
                weeks=int(len(dates)), names=int(q['sym'].nunique()))


def study(p):
    r = dict(schema='substage-v1', order=list(ORDER), assets=int(p['sym'].nunique()) if len(p) else 0)
    for hz in HORIZONS:
        r[f'test{hz}'] = judge(p, OOS, '2100-01-01', hz)
        r[f'design{hz}'] = judge(p, '1900-01-01', OOS, hz)
        r[f'h1_{hz}'] = judge(p, OOS, HALF, hz)
        r[f'h2_{hz}'] = judge(p, HALF, '2100-01-01', hz)
    checks = {}
    for hz in HORIZONS:
        t = r[f'test{hz}']
        checks[hz] = dict(a=(t['rho'] or -1) >= RHO_PASS,
                          b=(t['spread'] or 0) > 0 and (t['spread_t'] or 0) >= T_PASS,
                          c=(r[f'h1_{hz}']['spread'] or 0) > 0 and (r[f'h2_{hz}']['spread'] or 0) > 0)
    r['checks'] = checks
    r['passes'] = all(all(c.values()) for c in checks.values())
    return r


def _p(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


def _f(x, d=1):
    return '—' if x is None else f'{x:.{d}f}'


def report(r):
    lines = ['# Weinstein sub-stages as a ranking of the universe', '',
             f"{r['assets']} InvestorAce universe members, weekly bars since 1993. Stage from the 40-week SMA and its "
             f'4-week slope; early = {EARLY_WEEKS} weeks or fewer in the stage, stage 2 also late when more than '
             f'{100 * EXTENDED:.0f}% above the SMA. Excess = forward return minus the universe mean of the same week. '
             "Today's universe (survivorship risk).", '',
             'Priority tested (the user\'s): ' + ' > '.join(NAMES[s] for s in ORDER), '',
             f"**{'CONFIRMED' if r['passes'] else 'NOT CONFIRMED'}: "
             + ('the order ranks future returns as proposed.' if r['passes'] else
                'the proposed order does not rank future returns as proposed; nothing in the model changes.') + '**', '']
    for hz in HORIZONS:
        for key, title in ((f'test{hz}', '2010-now (decides)'), (f'design{hz}', 'before 2010 (reference)')):
            j = r[key]
            lines += [f'## {hz} weeks · {title}', '',
                      f"{j['weeks']} weeks, {j['names']} names. Spearman(priority, excess) = {_f(j['rho'], 2)}; "
                      f"top two minus bottom two = {_p(j['spread'])} (t {_f(j['spread_t'])}).", '',
                      '| Priority | Sub-stage | Share | Mean excess | t | Crash rate 13 w |', '|---:|---|---:|---:|---:|---:|']
            for i, s in enumerate(ORDER, 1):
                x = j['subs'][s]
                share = '—' if x['share'] is None else f"{100 * x['share']:.1f}%"
                crash = '—' if x['crash'] is None else f"{100 * x['crash']:.1f}%"
                lines.append(f"| {i} | {NAMES[s]} | {share} | {_p(x['excess'])} | {_f(x['t'])} | {crash} |")
            lines.append('')
        c = r['checks'][hz]
        lines += [f"Checks at {hz} weeks: a Spearman ≥ {RHO_PASS} {'✓' if c['a'] else '✗'} · b spread t ≥ {T_PASS} "
                  f"{'✓' if c['b'] else '✗'} · c both halves positive {'✓' if c['c'] else '✗'} "
                  f"(2010-17 {_p(r[f'h1_{hz}']['spread'])}, 2018-now {_p(r[f'h2_{hz}']['spread'])})", '']
    lines += ['Research only: no rule in InvestorAce reads this.', '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import engine
    from weinstein_backtest import weekly
    syms = sorted({d['yf'] for d in engine.DATA.values() if d.get('yf')})
    raw = yf.download(syms, start='1993-01-01', auto_adjust=True, progress=False, threads=False, group_by='ticker')
    have = set(raw.columns.get_level_values(0))
    weeklies = {s: weekly(raw[s][['Open', 'High', 'Low', 'Close', 'Volume']])['Close'] for s in syms if s in have}
    r = study(panel(weeklies))
    r['missing'] = sorted(set(syms) - set(weeklies))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
