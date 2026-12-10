"""Trend gate for cheap stocks: does it cut the losses? (user's request, 10 Dec 2026)

The falling-knife study (#359, knife_filter_backtest.py) asked whether a trend filter raises the
average return of cheap stocks; it did not pass. The user's argument is different: safety. A
cheap stock in a falling trend can keep falling for months ("Messer ohne Boden"), and the trend
filters in tsmom_backtest.py cut the maximum drawdown of 27 of 30 assets. This study measures the
loss side directly, on the same data as #359.

Same base set as #359: liquid US stocks in the top fifth by FCF-after-SBC yield (SEC XBRL frames,
point in time), last weekly close of Feb/May/Aug/Nov from 2012, held 13 weeks, dividend-adjusted.

Gate variants (data known on the sample date only):
  G1  exclude a falling trend: weekly close below its 40-week average AND that average lower than
      4 weeks earlier (flag B of #359)
  G2  uptrend only: weekly close above its 40-week average AND that average higher than 4 weeks
      earlier

Measured:
  crash    share of names whose worst weekly close in the next 13 weeks is >= 20% below entry
  book     equal-weight portfolio of the cheap set, rebalanced every sample date (non-overlapping
           13-week holds; an empty gated set sits in cash at 0%), versus the ungated cheap set

Pass rule per variant, fixed before the run. A variant passes only if all hold:
  a  crash rate of the excluded names minus the kept names > 0 per date, t >= 2.4 (two variants,
     Bonferroni), positive in both halves (2012-2018 / 2019-2026)
  b  book maximum drawdown at least 20% smaller (relative) than the ungated book
  c  book CAGR at most 1.0 point per year below the ungated book
  d  at least 12 dates with >= 3 names on each side
A passing variant may be proposed as a model rule: a Buy in that trend state is shown as
"Buy - wait for trend", ranked behind every Buy without it and not opened as a new position.
A failing one changes nothing.

Stages (information, no pass rule): simplified Weinstein stages on the weekly chart, the same
definition the scoreboard shows: 2 close above a rising 40-week average, 4 below a falling one,
1 above a still-falling average (basing), 3 below a still-rising one (topping). Reported per
stage: share of cheap stock-dates, crash rate, mean 13-week return and excess over the cheap set
that date, with t across dates. Drawdowns are measured on 13-week steps, so the true intra-quarter
drawdown is larger for every book alike.

Runs on GitHub via research-study.yml (Yahoo prices); results in backtests/trend_gate.{json,md}.
The stage table and sell_stage4_backtest.py run together when both files change in one push.
"""
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

import knife_filter_backtest as kf
import pit_growth_backtest as pg

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'trend_gate.json'
OUT_MD = ROOT / 'backtests' / 'trend_gate.md'
CRASH = -0.20
T_PASS = 2.4
MAX_DD_CUT = 0.20
MAX_CAGR_GIVE = 0.01
PER_YEAR = 4
GATES = ('G1', 'G2')
LABELS = {'G1': 'G1 exclude falling trend', 'G2': 'G2 uptrend only'}


def trend_states(close):
    sma = close.rolling(kf.SMA_WEEKS).mean()
    prev = sma.shift(kf.SLOPE_WEEKS)
    known = prev.notna()
    falling = ((close < sma) & (sma < prev)).where(known)
    rising = ((close > sma) & (sma > prev)).where(known)
    return falling, rising


def stage_of(close, i):
    sma = close.rolling(kf.SMA_WEEKS).mean()
    now, before, last = sma.iloc[i], sma.iloc[i - kf.SLOPE_WEEKS], close.iloc[i]
    above, rising = last > now, now > before
    return 2 if above and rising else 1 if above else 3 if rising else 4


def stage_table(cheap):
    """Per stage: share, crash rate, mean return, per-date excess over the cheap set with t."""
    p = cheap.copy()
    p['excess'] = p['fwd'] - p.groupby('date')['fwd'].transform('mean')
    out = {}
    for st in (1, 2, 3, 4):
        g = p[p['stage'] == st]
        per = g.groupby('date')['excess'].mean() if len(g) else pd.Series(dtype=float)
        out[st] = dict(share=float(len(g) / len(p)) if len(p) else None,
                       crash=float((g['low'] <= CRASH).mean()) if len(g) else None,
                       fwd=kf._mean(g['fwd']), excess=kf._mean(per), t=kf._t(per), dates=int(len(per)))
    return out


def forward_low(adj, horizon=kf.HZ):
    """Worst weekly close in the next `horizon` weeks relative to today's close (<= 0 when it fell)."""
    a = adj.to_numpy(dtype=float)
    out = np.full(len(a), np.nan)
    for i in range(len(a) - horizon):
        out[i] = np.min(a[i + 1:i + 1 + horizon]) / a[i] - 1
    return out


def stock_rows(sym, w, c_table):
    adj, c = w['Adj'], w['Close']
    fwd = (adj.shift(-kf.HZ) / adj - 1).to_numpy()
    low = forward_low(adj)
    dv = (c * w['Volume']).rolling(10).mean() / 5
    liquid = ((c >= 10) & (dv >= 20e6)).to_numpy()
    falling, rising = (s.to_numpy() for s in trend_states(c))
    keep = pg.sample_mask(w.index) & (w.index >= pd.Timestamp(kf.START)) & ~np.isnan(fwd) & liquid
    rows = []
    for i in np.flatnonzero(keep):
        cf = pg.at(c_table, w.index[i], kf.STALE_FY_DAYS)
        if cf is None or not w['Raw'].iloc[i] > 0 or pd.isna(falling[i]):
            continue
        rows.append(dict(date=w.index[i], sym=sym, fwd=float(fwd[i]), low=float(low[i]),
                         yld=cf['fcf'] / (w['Raw'].iloc[i] * cf['shares']),
                         G1=not bool(falling[i]), G2=bool(rising[i]), stage=stage_of(c, i)))
    return rows


def cheap_set(panel):
    p = panel.copy()
    p['pct'] = p.groupby('date')['yld'].rank(pct=True, method='first')
    return p[p['pct'] > 1 - kf.TOP]


def book(returns):
    """CAGR, max drawdown and worst step of a chained series of 13-week returns."""
    r = pd.Series(returns, dtype=float).sort_index()
    if r.empty:
        return dict(cagr=None, max_dd=None, worst=None, steps=0)
    curve = (1 + r).cumprod()
    dd = curve / curve.cummax().clip(lower=1.0) - 1
    years = len(r) / PER_YEAR
    return dict(cagr=float(curve.iloc[-1] ** (1 / years) - 1), max_dd=float(min(dd.min(), 0.0)),
                worst=float(r.min()), steps=int(len(r)))


def gate_result(cheap, gate, base_book):
    crash_diff, held = {}, {}
    for d, g in cheap.groupby('date'):
        kept, out = g[g[gate]], g[~g[gate]]
        held[d] = float(kept['fwd'].mean()) if len(kept) else 0.0
        if len(kept) >= kf.MIN_SIDE and len(out) >= kf.MIN_SIDE:
            crash_diff[d] = float((out['low'] <= CRASH).mean() - (kept['low'] <= CRASH).mean())
    s = pd.Series(crash_diff, dtype=float)
    early, late = s[s.index < kf.SPLIT], s[s.index >= kf.SPLIT]
    kept_all, out_all = cheap[cheap[gate]], cheap[~cheap[gate]]
    b = book(held)
    r = dict(dates=int(len(s)), share_excluded=float(len(out_all) / len(cheap)) if len(cheap) else None,
             crash_kept=float((kept_all['low'] <= CRASH).mean()) if len(kept_all) else None,
             crash_excluded=float((out_all['low'] <= CRASH).mean()) if len(out_all) else None,
             fwd_kept=kf._mean(kept_all['fwd']), fwd_excluded=kf._mean(out_all['fwd']),
             crash_diff=kf._mean(s), t=kf._t(s), early=kf._mean(early), late=kf._mean(late), book=b)
    dd_ok = (b['max_dd'] is not None and base_book['max_dd'] is not None and base_book['max_dd'] < 0
             and abs(b['max_dd']) <= (1 - MAX_DD_CUT) * abs(base_book['max_dd']))
    cagr_ok = (b['cagr'] is not None and base_book['cagr'] is not None
               and b['cagr'] >= base_book['cagr'] - MAX_CAGR_GIVE)
    r['checks'] = dict(a=bool((r['crash_diff'] or 0) > 0 and (r['t'] or 0) >= T_PASS
                              and (r['early'] or 0) > 0 and (r['late'] or 0) > 0),
                       b=bool(dd_ok), c=bool(cagr_ok), d=bool(r['dates'] >= kf.MIN_DATES))
    r['passes'] = all(r['checks'].values())
    return r


def study(frames, cash, tickers, today=None):
    cik_of = {s: c for c, s in tickers.items()}
    rows = []
    for sym, f in frames.items():
        if sym not in cik_of:
            continue
        w = kf.weekly_prices(f, today)
        if len(w) < 60:
            continue
        rows += stock_rows(sym, w, kf.cash_table(cash, cik_of[sym]))
    panel = pd.DataFrame(rows)
    if panel.empty:
        return dict(schema='trend-gate-v1', stocks=0)
    cheap = cheap_set(panel)
    base = book({d: float(g['fwd'].mean()) for d, g in cheap.groupby('date')})
    r = dict(schema='trend-gate-v1', stocks=int(panel['sym'].nunique()), dates=int(panel['date'].nunique()),
             first=str(panel['date'].min().date()), last=str(panel['date'].max().date()),
             cheap_rows=int(len(cheap)), crash_all=float((cheap['low'] <= CRASH).mean()), base=base,
             gates={g: gate_result(cheap, g, base) for g in GATES}, stages=stage_table(cheap))
    r['passed'] = [g for g in GATES if r['gates'][g]['passes']]
    return r


def _pp(x, d=1):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.{d}f}%'


def _p(x):
    return '—' if x is None else f'{100 * x:.1f}%'


def report(r):
    if not r.get('stocks'):
        return '# Trend gate for cheap stocks\n\nNo data.\n'
    verdict = (f"CONFIRMED for {', '.join(r['passed'])}: the gate may be proposed as a model rule."
               if r['passed'] else 'NOT CONFIRMED: no gate passes all four checks; the model keeps its rules.')
    b = r['base']
    out = ['# Trend gate for cheap stocks: losses, not averages', '',
           f"{r['stocks']} US stocks, {r['dates']} dates {r['first']} to {r['last']}. Cheap set = top fifth by "
           f"FCF-after-SBC yield ({r['cheap_rows']} stock-dates). Crash = worst weekly close in 13 weeks "
           f"≥ 20% below entry; {_p(r['crash_all'])} of all cheap stock-dates.", '', f'**{verdict}**', '',
           '| Book | CAGR | Max drawdown (13-week steps) | Worst 13 weeks |', '|---|---:|---:|---:|',
           f"| Ungated cheap set | {_pp(b['cagr'])} | {_pp(b['max_dd'])} | {_pp(b['worst'])} |"]
    for g in GATES:
        x = r['gates'][g]['book']
        out.append(f"| {LABELS[g]} | {_pp(x['cagr'])} | {_pp(x['max_dd'])} | {_pp(x['worst'])} |")
    out += ['', '| Gate | Excluded share | Crash rate kept | Crash rate excluded | 13-week return kept | '
            'excluded | Crash diff per date | t | Halves | Checks a/b/c/d | Passes |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|']
    for g in GATES:
        x = r['gates'][g]
        ch = '/'.join('✓' if x['checks'][k] else '✗' for k in 'abcd')
        out.append(f"| {LABELS[g]} | {_p(x['share_excluded'])} | {_p(x['crash_kept'])} | {_p(x['crash_excluded'])} | "
                   f"{_pp(x['fwd_kept'])} | {_pp(x['fwd_excluded'])} | {_pp(x['crash_diff'])} | {kf._f(x['t'])} | "
                   f"{_pp(x['early'])} / {_pp(x['late'])} | {ch} | {'yes' if x['passes'] else 'no'} |")
    if r.get('stages'):
        names = {1: '1 basing', 2: '2 advancing', 3: '3 topping', 4: '4 declining'}
        out += ['', '## By weekly stage (information, no pass rule)', '',
                '| Stage | Share of cheap stock-dates | Crash rate | 13-week return | Excess vs cheap set | t | Dates |',
                '|---|---:|---:|---:|---:|---:|---:|']
        for st in (1, 2, 3, 4):
            x = r['stages'][st] if st in r['stages'] else r['stages'][str(st)]
            out.append(f"| {names[st]} | {_p(x['share'])} | {_p(x['crash'])} | {_pp(x['fwd'])} | {_pp(x['excess'], 2)} | "
                       f"{kf._f(x['t'])} | {x['dates']} |")
    out += ['', 'Pass rule (fixed before the run): a crash rate higher among excluded names, t ≥ 2.4, both halves; '
            'b book max drawdown ≥ 20% smaller; c CAGR at most 1 point/year lower; d ≥ 12 dates with ≥ 3 names '
            'per side.', '', "Research only. Survivorship: today's SEC ticker map; delisted companies are missing."]
    if r.get('coverage'):
        out += ['', f"Coverage: {r['coverage']}"]
    return '\n'.join(out) + '\n'


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    get = lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2)
    years = range(kf.FIRST_YEAR, kf.LAST_YEAR + 1)
    quarters, _ = pg.collect(get, years)
    cash = kf.collect_cash(get, years)
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= pg.MIN_QUARTER_REVENUE})
    frames = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start='2010-06-01', auto_adjust=False, actions=True, progress=False, threads=True,
                          group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                cols = [c for c in ('Close', 'Adj Close', 'Volume', 'Stock Splits') if c in raw[s].columns]
                if not {'Close', 'Volume'} <= set(cols):   # a failed batch can come back without columns
                    continue
                fr = raw[s][cols].dropna(subset=['Close'])
                if len(fr) > 300:
                    frames[s] = fr
    r = study(frames, cash, tickers)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(frames))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
