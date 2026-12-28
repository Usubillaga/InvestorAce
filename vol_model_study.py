"""Does a better volatility estimate sharpen the crash-risk alert? (user's request, 27 Dec 2026)

The alert (weekly_digest.py, risk_view) puts every stock in a volatility tercile from the 26-week standard deviation
of weekly log returns (substage_backtest.volatility); high minus low tercile separated crash risk (t >= 2, both
halves). This study swaps only that estimate and keeps everything else (sub-stages, terciles per week, crash = worst
weekly close in the next 13 weeks at least 20% below entry).

Candidates, fixed before the run (parameters only from data before 2010, so 2010-now stays out of sample):
  ewma    RiskMetrics EWMA of squared weekly log returns, lambda 0.94
  garch   GARCH(1,1), parameters pooled over all stocks by maximum likelihood on weeks before 2010 (grid search);
          long-run variance per stock = expanding mean of squared returns up to that week (no look-ahead);
          the estimate is the average variance forecast over the next 13 weeks
  gjr     GJR-GARCH(1,1): GARCH plus an extra term for down weeks (leverage), fitted the same way
  har     HAR-RV on daily bars: weekly realized variance (sum of squared daily log returns); log of the mean realized
          variance of the next 13 weeks regressed on the logs of the last 1, 4 and 26 weeks' means, pooled OLS on
          weeks before 2010

Pass rule, fixed before the run, per candidate (2010-now): per week, the candidate's high-minus-low crash spread
minus the 26-week one; mean > 0 with t >= 2.0 (one week in 13, no overlap) and > 0 in both halves (2010-17,
2018-now). Four candidates are tried, so one pass at t just above 2 can be luck; the report says so.
Information only (no pass): out-of-sample Brier score of the sub-stage x tercile crash rates fitted on 2010-17 and
applied to 2018-now, and the share of stock-weeks whose tercile changes.

Universe and survivorship as substage_backtest.py. Research only: the alert keeps the 26-week estimate unless a
candidate passes and the owner decides to switch.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import substage_backtest as sb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'vol_model.json'
OUT_MD = ROOT / 'backtests' / 'vol_model.md'
DESIGN_END = sb.OOS                 # parameters from weeks before this date
LAMBDA = 0.94
HORIZON = 13
MIN_LR = 26                         # squared returns needed before a long-run variance exists
GRID_A = np.round(np.arange(0.02, 0.21, 0.02), 3)
GRID_B = np.round(np.arange(0.60, 0.981, 0.02), 3)
GRID_G = np.round(np.arange(0.0, 0.21, 0.04), 3)
CANDIDATES = ('ewma', 'garch', 'gjr', 'har')
NAMES = {'base': '26-week SD (today)', 'ewma': 'EWMA (lambda 0.94)', 'garch': 'GARCH(1,1)',
         'gjr': 'GJR-GARCH(1,1)', 'har': 'HAR-RV (daily bars)'}


def returns_matrix(weeklies):
    """Weekly log returns, weeks x symbols (NaN where a symbol has no bar)."""
    c = pd.DataFrame({s: v.dropna() for s, v in weeklies.items()}).sort_index()
    return np.log(c).diff()


def ewma(r, lam=LAMBDA):
    """Per-column EWMA volatility (weekly SD); starts after MIN_LR returns."""
    out = pd.DataFrame(index=r.index, columns=r.columns, dtype=float)
    a = r.to_numpy(float)
    s2 = np.full(a.shape[1], np.nan)
    n = np.zeros(a.shape[1])
    res = np.full(a.shape, np.nan)
    for t in range(a.shape[0]):
        x = a[t]
        ok = np.isfinite(x)
        start = ok & ~np.isfinite(s2)
        s2[start] = x[start] ** 2
        upd = ok & ~start
        s2[upd] = lam * s2[upd] + (1 - lam) * x[upd] ** 2
        n[ok] += 1
        res[t] = np.where(n >= MIN_LR, np.sqrt(s2), np.nan)
    out[:] = res
    return out


def long_run(r):
    """Expanding mean of squared returns up to each week (MIN_LR needed)."""
    sq = r ** 2
    return sq.expanding(min_periods=MIN_LR).mean()


def garch_filter(a, lr, alpha, beta, gamma):
    """Variance recursion for parameter arrays (K,) over returns a (T,N) with long-run variance lr (T,N).
    sigma2_{t+1} = omega_t + (alpha + gamma * [r_t < 0]) r_t^2 + beta sigma2_t, omega_t = (1-alpha-beta-gamma/2) lr_t.
    Yields (t, sigma2 for week t+1) with shape (K, N); a symbol starts at its long-run variance.
    """
    k = len(alpha)
    s2 = np.full((k, a.shape[1]), np.nan)
    al, be, ga = alpha[:, None], beta[:, None], gamma[:, None]
    for t in range(a.shape[0]):
        x, l = a[t], lr[t]
        ok = np.isfinite(x) & np.isfinite(l)
        prev = s2
        start = ok[None, :] & ~np.isfinite(prev)
        om = (1 - al - be - ga / 2) * l[None, :]
        new = om + (al + ga * (x < 0)[None, :]) * (x ** 2)[None, :] + be * prev
        s2 = np.where(start, l[None, :], np.where(ok[None, :], new, prev))
        yield t, s2


def fit_garch(r, gjr=False, end=DESIGN_END):
    """Pooled (alpha, beta, gamma) maximising the Gaussian log-likelihood of next week's return, weeks before `end`."""
    d = r[r.index < end]
    a = d.to_numpy(float)
    lr = long_run(d).to_numpy(float)
    combos = [(x, y, g) for x in GRID_A for y in GRID_B for g in (GRID_G if gjr else [0.0])
              if x + y + g / 2 < 0.995]
    al, be, ga = (np.array(v) for v in zip(*combos))
    ll = np.zeros(len(combos))
    prev = None
    for t, s2 in garch_filter(a, lr, al, be, ga):
        if prev is not None:
            x = a[t]
            ok = np.isfinite(x)[None, :] & np.isfinite(prev) & (prev > 0)
            v = np.where(ok, prev, 1.0)
            ll += np.where(ok, -0.5 * (np.log(v) + (np.nan_to_num(x) ** 2)[None, :] / v), 0.0).sum(axis=1)
        prev = s2
    i = int(np.argmax(ll))
    return dict(alpha=float(al[i]), beta=float(be[i]), gamma=float(ga[i]), loglik=float(ll[i]),
                weeks=int(len(d)), combos=len(combos))


def garch_vol(r, prm, horizon=HORIZON):
    """Average variance forecast over the next `horizon` weeks, as an SD, per week and symbol."""
    a = r.to_numpy(float)
    lr = long_run(r).to_numpy(float)
    al, be, ga = (np.array([prm[k]]) for k in ('alpha', 'beta', 'gamma'))
    pers = prm['alpha'] + prm['beta'] + prm['gamma'] / 2
    w = np.mean([pers ** h for h in range(horizon)])
    res = np.full(a.shape, np.nan)
    for t, s2 in garch_filter(a, lr, al, be, ga):
        res[t] = np.sqrt(np.clip(lr[t] + w * (s2[0] - lr[t]), 0, None))
    return pd.DataFrame(res, index=r.index, columns=r.columns)


def weekly_rv(daily_close):
    """Weekly realized variance (sum of squared daily log returns), weeks ending Friday."""
    d = np.log(pd.Series(daily_close, dtype=float).dropna()).diff() ** 2
    return d.resample('W-FRI').sum(min_count=1)


def har_features(rv):
    f = pd.DataFrame({'w1': rv, 'w4': rv.rolling(4).mean(), 'w26': rv.rolling(26).mean()})
    f['target'] = rv[::-1].rolling(HORIZON).mean()[::-1].shift(-1)
    return f


def fit_har(rvs, end=DESIGN_END):
    """Pooled OLS of log target on [1, log w1, log w4, log w26], weeks before `end` (zero RV weeks dropped)."""
    rows = []
    for rv in rvs.values():
        f = har_features(rv)
        f = f[(f.index < end)].replace(0, np.nan).dropna()
        rows.append(np.log(f))
    x = pd.concat(rows) if rows else pd.DataFrame(columns=['w1', 'w4', 'w26', 'target'])
    if len(x) < 10:
        return None
    X = np.column_stack([np.ones(len(x)), x['w1'], x['w4'], x['w26']])
    coef, *_ = np.linalg.lstsq(X, x['target'].to_numpy(), rcond=None)
    return dict(const=float(coef[0]), w1=float(coef[1]), w4=float(coef[2]), w26=float(coef[3]), obs=int(len(x)))


def har_vol(rv, prm):
    """Forecast weekly SD from the HAR fit (NaN where any input is zero or missing)."""
    f = har_features(rv)[['w1', 'w4', 'w26']].replace(0, np.nan)
    z = prm['const'] + prm['w1'] * np.log(f['w1']) + prm['w4'] * np.log(f['w4']) + prm['w26'] * np.log(f['w26'])
    return np.sqrt(np.exp(z))


def with_vol(p, vols):
    """Copy of the panel with `vol` replaced by vols[sym] at each date and terciles recomputed per week."""
    q = p.drop(columns=['vol', 'vb']).copy()
    long = vols.stack(future_stack=True).rename('vol').reset_index()
    long.columns = ['date', 'sym', 'vol']
    q = q.merge(long, on=['date', 'sym'], how='left')
    q['vb'] = q.groupby('date', group_keys=False)['vol'].apply(sb.terciles)
    return q


def _spread_series(p, lo, hi):
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p['low13'].notna() & p['vb'].notna()].copy()
    q['crashed'] = (q['low13'] <= sb.CRASH).astype(float)
    w = q.groupby(['date', 'vb'])['crashed'].mean().unstack()
    return (w.get('H') - w.get('L')).dropna() if {'H', 'L'} <= set(w) else pd.Series(dtype=float)


def compare(base, cand, lo, hi):
    """Per-week candidate H-L crash spread minus the base's, mean and t (one week in 13)."""
    d = (_spread_series(cand, lo, hi) - _spread_series(base, lo, hi)).dropna()
    keep = set(sorted(d.index)[::HORIZON])
    return dict(diff=float(d.mean()) if len(d) else None, t=sb._t([v for k, v in d.items() if k in keep]),
                weeks=int(len(d)))


def brier(p):
    """Crash rates per sub-stage x tercile fitted on 2010-17, scored on 2018-now (lower is better)."""
    q = p[p['low13'].notna() & p['vb'].notna()].copy()
    q['crashed'] = (q['low13'] <= sb.CRASH).astype(float)
    fit = q[(q['date'] >= sb.OOS) & (q['date'] < sb.HALF)].groupby(['sub', 'vb'])['crashed'].mean()
    test = q[q['date'] >= sb.HALF]
    pred = test.set_index(['sub', 'vb']).index.map(fit.to_dict().get)
    pred = pd.Series(pred, index=test.index, dtype=float)
    ok = pred.notna()
    return float(((pred[ok] - test.loc[ok, 'crashed']) ** 2).mean()) if ok.any() else None


def evaluate(p, panels):
    """`p` is the base panel (26-week SD); `panels` maps a candidate name to its panel."""
    out = dict(base=dict(risk=sb.crash_grid(p, sb.OOS, '2100-01-01')['spread'], brier=brier(p)))
    end = '2100-01-01'
    for name, q in panels.items():
        full, h1, h2 = compare(p, q, sb.OOS, end), compare(p, q, sb.OOS, sb.HALF), compare(p, q, sb.HALF, end)
        k = sb.crash_grid(q, sb.OOS, end)
        a = p[['date', 'sym', 'vb']].merge(q[['date', 'sym', 'vb']], on=['date', 'sym'], suffixes=('', '_c'))
        a = a[(a['date'] >= sb.OOS) & a['vb'].notna() & a['vb_c'].notna()]
        out[name] = dict(full=full, h1=h1, h2=h2, spread=k['spread'], spread_t=k['spread_t'], buckets=k['buckets'],
                         brier=brier(q), changed=float((a['vb'] != a['vb_c']).mean()) if len(a) else None,
                         passes=bool((full['diff'] or 0) > 0 and (full['t'] or 0) >= sb.T_PASS
                                     and (h1['diff'] or 0) > 0 and (h2['diff'] or 0) > 0))
    return out


def _p(x, d=1):
    return '–' if x is None else f'{x * 100:+.{d}f} pp'


def _f(x, d=2):
    return '–' if x is None else f'{x:.{d}f}'


def report(r):
    b = r['result']['base']
    lines = ['# Volatility models for the crash-risk alert', '',
             'Same sub-stages, terciles and crash definition as backtests/substage.md; only the volatility estimate '
             'changes. Parameters from weeks before 2010; judged on 2010-now.', '',
             f"Assets: {r['assets']}. GARCH {r['garch']}; GJR {r['gjr']}; HAR {r['har']}.", '',
             '| Estimate | High − low crash spread | Gain vs 26-week (t) | 2010-17 | 2018-now | Brier 2018-now '
             '| Terciles changed | Passes |',
             '|---|---:|---:|---:|---:|---:|---:|---|',
             f"| {NAMES['base']} | {_p(b['risk'])} | – | – | – | {_f(b['brier'], 4)} | – | (today) |"]
    for n in CANDIDATES:
        c = r['result'].get(n)
        if not c:
            lines.append(f'| {NAMES[n]} | not run | | | | | | |')
            continue
        lines.append(f"| {NAMES[n]} | {_p(c['spread'])} | {_p(c['full']['diff'], 2)} ({_f(c['full']['t'], 1)}) | "
                     f"{_p(c['h1']['diff'], 2)} | {_p(c['h2']['diff'], 2)} | {_f(c['brier'], 4)} | "
                     f"{_f((c['changed'] or 0) * 100, 0)}% | {'YES' if c['passes'] else 'no'} |")
    won = [NAMES[n] for n in CANDIDATES if r['result'].get(n, {}).get('passes')]
    lines += ['', ('**PASSES: ' + ', '.join(won) + '.** Four candidates were tried; the owner decides whether '
                   'the alert switches.') if won else
              '**NO CANDIDATE PASSES**: the alert keeps the 26-week standard deviation.',
              '', 'Pass: gain in the per-week high-minus-low crash spread > 0 with t ≥ 2 (one week in 13) and > 0 in '
              'both halves. Brier and changed terciles are information only.', '',
              'Research only: no trading rule in InvestorAce reads this.', '']
    return '\n'.join(lines)


def run(weeklies, dailies=None):
    p = sb.panel(weeklies)
    r = returns_matrix(weeklies)
    gp, jp = fit_garch(r), fit_garch(r, gjr=True)
    vols = {'ewma': ewma(r), 'garch': garch_vol(r, gp), 'gjr': garch_vol(r, jp)}
    hp = None
    if dailies:
        rvs = {s: weekly_rv(c) for s, c in dailies.items() if s in weeklies}
        hp = fit_har(rvs)
        if hp:
            vols['har'] = pd.DataFrame({s: har_vol(rv, hp) for s, rv in rvs.items()}).reindex(r.index)
    panels = {n: with_vol(p, v) for n, v in vols.items()}
    res = evaluate(p, panels)
    keys = ('alpha', 'beta', 'gamma', 'w1', 'w4', 'w26')
    fmt = lambda d: d and ', '.join(f'{k} {v:.3f}' for k, v in d.items() if k in keys)  # noqa: E731
    return dict(schema='vol-model-v1', assets=int(p['sym'].nunique()) if len(p) else 0,
                garch=fmt(gp), gjr=fmt(jp), har=fmt(hp) or 'not run', params=dict(garch=gp, gjr=jp, har=hp),
                result=res)


def main():
    import yfinance as yf
    import engine
    from weinstein_backtest import weekly
    syms = sorted({d['yf'] for d in engine.DATA.values() if d.get('yf')})
    raw = yf.download(syms, start='1993-01-01', auto_adjust=True, progress=False, threads=False, group_by='ticker')
    have = set(raw.columns.get_level_values(0))
    weeklies = {s: weekly(raw[s][['Open', 'High', 'Low', 'Close', 'Volume']])['Close'] for s in syms if s in have}
    weeklies = {s: w for s, w in weeklies.items() if len(w.dropna())}
    dailies = {s: raw[s]['Close'].dropna() for s in weeklies}
    r = run(weeklies, dailies)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
