"""When does the extra crash risk of a stock far below its 52-week high go away? (owner, 27 Dec 2026: "Sí, haz la
prueba", after far_high_risk_study.py passed and the flag joined the crash-risk alert.)

Rule, fixed before the run (universe, weekly bars, judged on 2010-now):
  far       as far_high_risk_study.py: lowest 10% of close / 52-week high across the universe that week
  exit      a stock that was far leaves the group once it closes 2 weeks in a row outside it (as stage changes are
            confirmed in substage_backtest.py); the exit week is the second of them
  buckets   every non-far stock-week is X1 (1-4 weeks after its latest exit), X2 (5-13), X3 (14-26) or R (no exit in
            the last 26 weeks); far weeks are F; the 1 unconfirmed week after leaving far stays F
  residual  crash (worst weekly close in the next 13 weeks at least 20% below entry) minus the crash rate of the same
            sub-stage x volatility cell over the same period
  test      per bucket, per week: mean residual of the bucket minus that of R; passes with mean > 0, t >= 2.0 (one week
            in 13, no overlap) and > 0 in 2010-2017 and in 2018-now
  decision  the flag stays on after the exit for the buckets that pass in a row from X1 (none: it ends at the exit)
Research only until the owner decides. No trading rule in InvestorAce reads this.
"""
import json
from pathlib import Path

import pandas as pd

import far_high_risk_study as fr
import substage_backtest as sb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'far_exit.json'
OUT_MD = ROOT / 'backtests' / 'far_exit.md'
CONFIRM = 2
BUCKETS = (('X1', 1, 4), ('X2', 5, 13), ('X3', 14, 26))
NAMES = {'F': 'still far', 'X1': '1–4 weeks after exit', 'X2': '5–13 weeks after exit',
         'X3': '14–26 weeks after exit', 'R': 'rest (no exit in 26 weeks)'}


def buckets(flags):
    """Per week of one stock (flags 'F'/'R'/None in date order): 'F', 'X1', 'X2', 'X3', 'R' or None."""
    out, was_far, run, since = [], False, 0, None
    for f in flags:
        if f is None:
            out.append(None)
            continue
        if f == 'F':
            was_far, run, since = True, 0, None
            out.append('F')
            continue
        run += 1
        if was_far and run < CONFIRM:
            out.append('F')                               # leaving, not yet confirmed
            continue
        if was_far and run == CONFIRM:
            was_far, since = False, 0
        if since is not None:
            since += 1
        b = 'R'
        if since is not None:
            for name, lo, hi in BUCKETS:
                if lo <= since <= hi:
                    b = name
        out.append(b)
    return out


def with_buckets(p):
    q = p.sort_values(['sym', 'date']).copy()
    q['bk'] = None
    for _, idx in q.groupby('sym').groups.items():
        q.loc[idx, 'bk'] = buckets(list(q.loc[idx, 'far']))
    return q


def bucket_test(p, lo, hi):
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p['low13'].notna() & p['vb'].notna() & p['bk'].notna()].copy()
    out = {}
    if not len(q):
        return out
    q['crashed'] = (q['low13'] <= sb.CRASH).astype(float)
    q['resid'] = q['crashed'] - q.groupby(['sub', 'vb'])['crashed'].transform('mean')
    w = q.groupby(['date', 'bk'])['resid'].mean().unstack()
    for b in ('F', 'X1', 'X2', 'X3', 'R'):
        g = q[q['bk'] == b]
        d = (w.get(b) - w.get('R')).dropna() if b in w and 'R' in w else pd.Series(dtype=float)
        keep = set(sorted(d.index)[::13])
        out[b] = dict(obs=int(len(g)), crash=float(g['crashed'].mean()) if len(g) else None,
                      lift=float(g['resid'].mean()) if len(g) else None,
                      spread=float(d.mean()) if len(d) and b != 'R' else None,
                      t=sb._t([v for k, v in d.items() if k in keep]) if b != 'R' else None)
    return out


def study(p):
    end = '2100-01-01'
    r = dict(schema='far-exit-v1', assets=int(p['sym'].nunique()) if len(p) else 0,
             test=bucket_test(p, sb.OOS, end), h1=bucket_test(p, sb.OOS, sb.HALF), h2=bucket_test(p, sb.HALF, end),
             design=bucket_test(p, '1900-01-01', sb.OOS))
    passes = {}
    for b, _, _ in BUCKETS:
        t, a, c = (r[k].get(b, {}) for k in ('test', 'h1', 'h2'))
        passes[b] = bool((t.get('spread') or 0) > 0 and (t.get('t') or 0) >= sb.T_PASS
                         and (a.get('spread') or 0) > 0 and (c.get('spread') or 0) > 0)
    r['passes'] = passes
    keep = 0
    for b, _, hi in BUCKETS:
        if not passes[b]:
            break
        keep = hi
    r['keep_weeks'] = keep
    return r


def _p(x, d=1):
    return '–' if x is None else f'{x * 100:+.{d}f} pp'


def _c(x):
    return '–' if x is None else f'{x * 100:.1f}%'


def report(r):
    t = r['test']
    lines = ['# After the far-below-52-week-high flag: when does the extra crash risk end?', '',
             f"Universe: {r['assets']} stocks, weekly bars, 2010-now. Exit = 2 weekly closes in a row outside the "
             'far 10%. Residual = crash minus the rate of the same sub-stage x volatility cell. Rule fixed before the '
             'run.', '',
             '| Group | Stock-weeks | Crash rate | Above its cell | vs rest (t) | 2010-17 | 2018-now | Passes |',
             '|---|---:|---:|---:|---:|---:|---:|---|']
    for b in ('F', 'X1', 'X2', 'X3', 'R'):
        x = t.get(b, {})
        tt = '–' if x.get('t') is None else f"{x['t']:.1f}"
        ps = '' if b in ('F', 'R') else ('YES' if r['passes'].get(b) else 'no')
        lines.append(f"| {NAMES[b]} | {x.get('obs', 0):,} | {_c(x.get('crash'))} | {_p(x.get('lift'))} | "
                     f"{_p(x.get('spread'))} ({tt}) | {_p(r['h1'].get(b, {}).get('spread'))} | "
                     f"{_p(r['h2'].get(b, {}).get('spread'))} | {ps} |")
    k = r['keep_weeks']
    lines += ['', (f'**The extra risk lasts {k} weeks after the exit**: the flag would stay on for {k} weeks '
                   '(owner decides).') if k else
              '**The extra risk ends at the exit**: the flag can switch off when the stock leaves the far 10%.',
              '', 'Research only: no trading rule in InvestorAce reads this.', '']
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
    nears = {s: fr.nearness(w['Close'], w['High']) for s, w in bars.items()}
    r = study(with_buckets(fr.with_far(p, nears)))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
