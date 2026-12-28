"""Does distance below the 52-week high add crash information beyond sub-stage and volatility? (owner, 27 Dec 2026:
"Sí, prueba el riesgo de las lejanas al máximo").

Why: in backtests/high52.md the 10% of stocks farthest below their 52-week high (outside the S&P 500) lagged by
-10.6% over 6 months (t -3.1). That group was not the one fixed to decide, so this asks a new risk question, with
the rule fixed before the run, on the universe the crash-risk alert actually covers.

Rule, fixed before the run (as the volume test E in substage_backtest.py):
  nearness  weekly close / highest weekly high of the last 52 weeks (that week included)
  far       each week, the lowest 10% of nearness across the universe; rest = everyone else
  residual  crash (worst weekly close in the next 13 weeks at least 20% below entry) minus the crash rate of the
            stock-week's sub-stage x volatility-tercile cell over the same period
  passes    per week, mean residual of far minus that of the rest > 0 with t >= 2.0 (one week in 13, no overlap),
            and > 0 in 2010-2017 and in 2018-now. Judged on 2010-now.
Only if it passes may the owner decide to show it on the alert. Research only: no rule in InvestorAce reads this.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import substage_backtest as sb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'far_high_risk.json'
OUT_MD = ROOT / 'backtests' / 'far_high_risk.md'
WEEKS = 52
DECILE = 0.10


def nearness(close, high):
    hi = pd.Series(high, dtype=float).rolling(WEEKS, min_periods=WEEKS).max()
    return pd.Series(close, dtype=float) / hi


def with_far(p, nears):
    """Panel plus `near` and `far` (lowest DECILE of nearness that week; None where nearness is missing)."""
    long = pd.DataFrame(nears).stack(future_stack=True).rename('near').reset_index()
    long.columns = ['date', 'sym', 'near']
    q = p.merge(long, on=['date', 'sym'], how='left')
    cut = q.groupby('date')['near'].transform(lambda s: s.quantile(DECILE) if s.notna().sum() >= 10 else np.nan)
    q['far'] = np.where(q['near'].isna() | cut.isna(), None, np.where(q['near'] <= cut, 'F', 'R'))
    return q


def far_test(p, lo, hi):
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p['low13'].notna() & p['vb'].notna() & p['far'].notna()].copy()
    if not len(q):
        return dict(obs=0, spread=None, spread_t=None, classes={})
    q['crashed'] = (q['low13'] <= sb.CRASH).astype(float)
    q['resid'] = q['crashed'] - q.groupby(['sub', 'vb'])['crashed'].transform('mean')
    w = q.groupby(['date', 'far'])['resid'].mean().unstack()
    diff = (w.get('F') - w.get('R')).dropna() if {'F', 'R'} <= set(w) else pd.Series(dtype=float)
    keep = set(sorted(diff.index)[::13])
    classes = {}
    for c in ('F', 'R'):
        g = q[q['far'] == c]
        classes[c] = dict(obs=int(len(g)), crash=float(g['crashed'].mean()) if len(g) else None,
                          lift=float(g['resid'].mean()) if len(g) else None,
                          subs={s: int(n) for s, n in g['sub'].value_counts().head(4).items()},
                          high_vol=float((g['vb'] == 'H').mean()) if len(g) else None)
    return dict(obs=int(len(q)), spread=float(diff.mean()) if len(diff) else None,
                spread_t=sb._t([v for d, v in diff.items() if d in keep]), classes=classes)


def study(p):
    end = '2100-01-01'
    r = dict(schema='far-high-risk-v1', assets=int(p['sym'].nunique()) if len(p) else 0, weeks=WEEKS, decile=DECILE,
             test=far_test(p, sb.OOS, end), h1=far_test(p, sb.OOS, sb.HALF), h2=far_test(p, sb.HALF, end),
             design=far_test(p, '1900-01-01', sb.OOS))
    r['passes'] = bool((r['test']['spread'] or 0) > 0 and (r['test']['spread_t'] or 0) >= sb.T_PASS
                       and (r['h1']['spread'] or 0) > 0 and (r['h2']['spread'] or 0) > 0)
    return r


def _p(x, d=1):
    return '–' if x is None else f'{x * 100:+.{d}f} pp'


def _c(x):
    return '–' if x is None else f'{x * 100:.1f}%'


def report(r):
    t = r['test']
    f, rest = t['classes'].get('F', {}), t['classes'].get('R', {})
    tt = '–' if t['spread_t'] is None else f"{t['spread_t']:.1f}"
    names = lambda d: ', '.join(f"{sb.NAMES.get(k, k)} {v:,}" for k, v in (d or {}).items())  # noqa: E731
    lines = ['# Far below the 52-week high: extra crash risk?', '',
             f"Universe: {r['assets']} stocks, weekly bars. Far = lowest {int(r['decile'] * 100)}% of close / "
             f"{r['weeks']}-week high each week. Residual = crash minus the crash rate of the same sub-stage x "
             'volatility cell. Judged on 2010-now; rule fixed before the run.', '',
             '| Group | Stock-weeks | Crash rate | Above its cell | High-vol share | Commonest sub-stages |',
             '|---|---:|---:|---:|---:|---|',
             f"| Far | {f.get('obs', 0):,} | {_c(f.get('crash'))} | {_p(f.get('lift'))} | {_c(f.get('high_vol'))} "
             f"| {names(f.get('subs'))} |",
             f"| Rest | {rest.get('obs', 0):,} | {_c(rest.get('crash'))} | {_p(rest.get('lift'))} | "
             f"{_c(rest.get('high_vol'))} | {names(rest.get('subs'))} |", '',
             f"Far minus rest, per week: {_p(t['spread'])} (t {tt}); 2010-17 {_p(r['h1']['spread'])}, "
             f"2018-now {_p(r['h2']['spread'])}; before 2010 {_p(r['design']['spread'])}.",
             '', f"**Far below the high {'ADDS' if r['passes'] else 'DOES NOT ADD'} crash information beyond stage and "
             'volatility** (pass: t ≥ 2 and both halves positive).', '',
             'Research only: no trading rule in InvestorAce reads this.', '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import engine
    from weinstein_backtest import weekly
    syms = sorted({d['yf'] for d in engine.DATA.values() if d.get('yf')})
    raw = yf.download(syms, start='1993-01-01', auto_adjust=True, progress=False, threads=False, group_by='ticker')
    have = set(raw.columns.get_level_values(0))
    bars = {s: weekly(raw[s][['Open', 'High', 'Low', 'Close', 'Volume']]) for s in syms if s in have}
    bars = {s: w for s, w in bars.items() if len(w)}
    p = sb.panel({s: w['Close'] for s, w in bars.items()})
    nears = {s: nearness(w['Close'], w['High']) for s, w in bars.items()}
    r = study(with_far(p, nears))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
