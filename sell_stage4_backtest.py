"""Sell rule "stage 4": sell a held cheap stock once its weekly chart enters stage 4 (user's request, 10 Dec 2026).

Follows the trend-gate study (trend_gate_backtest.py, rule G1 = do not buy in stage 4). The question here is
the exit: once bought, should a position be sold when the weekly close falls below a falling 40-week average?
The user proposed shorting from stage 3; shorts were already tested and lowered returns (backtests/latest.md),
so the safer alternative "sell, don't short" is tested instead.

Entries: same base set as the knife and trend-gate studies (liquid US stocks, top fifth by FCF-after-SBC
yield, SEC XBRL point in time), last weekly close of Feb/May/Aug/Nov from 2012, entered only when NOT in a
falling trend (rule G1). Two holding horizons, 13 and 52 weeks, each judged on its own:
  hold   keep the position to the end of the horizon
  exit   sell at the first weekly close in stage 4 (close below the 40-week average, the average lower than
         4 weeks earlier); the proceeds sit in cash at 0% until the horizon ends
Returns are dividend-adjusted. Exit at the weekly close that triggers (no slippage, no costs; both
understate the cost of selling, so a pass must be clear).

Pass rule per horizon, fixed before the run. The exit rule passes only if all hold:
  a  per date, the share of positions ending the horizon 20% or more below entry is lower with the exit
     rule: mean difference > 0, t >= 2.4 (two horizons, Bonferroni), positive in both halves
  b  per date, the mean position return with the exit rule is at most 0.5 points (13 weeks) or 2 points
     (52 weeks) below holding
  c  at least 12 dates with >= 10 positions
Reported as information: share of positions sold, whipsaws (sold, but the stock ended the horizon above the
exit price), the worst position, and the equal-weight 13-week book (CAGR, max drawdown).
Runs on GitHub via research-study.yml (Yahoo prices); results in backtests/sell_stage4.{json,md}.
"""
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

import knife_filter_backtest as kf
import pit_growth_backtest as pg
import trend_gate_backtest as tg

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'sell_stage4.json'
OUT_MD = ROOT / 'backtests' / 'sell_stage4.md'
HORIZONS = (13, 52)
BIG_LOSS = -0.20
T_PASS = 2.4
MAX_GIVE = {13: 0.005, 52: 0.02}
MIN_POSITIONS = 10


def paths(adj, falling, i, horizon):
    """(hold return, exit return, sold, whipsaw) for an entry at week i, or None past the data."""
    if i + horizon >= len(adj):
        return None
    a0 = adj[i]
    hold = adj[i + horizon] / a0 - 1
    for j in range(i + 1, i + horizon + 1):
        if falling[j]:
            exit_ret = adj[j] / a0 - 1
            return hold, exit_ret, True, bool(adj[i + horizon] > adj[j])
    return hold, hold, False, False


def stock_rows(sym, w, c_table):
    adj_s, c = w['Adj'], w['Close']
    adj = adj_s.to_numpy(dtype=float)
    falling_s, _ = tg.trend_states(c)
    falling = [None if pd.isna(x) else bool(x) for x in falling_s.to_numpy()]
    dv = (c * w['Volume']).rolling(10).mean() / 5
    liquid = ((c >= 10) & (dv >= 20e6)).to_numpy()
    keep = pg.sample_mask(w.index) & (w.index >= pd.Timestamp(kf.START)) & liquid
    rows = []
    for i in np.flatnonzero(keep):
        if falling[i] is None:
            continue
        cf = pg.at(c_table, w.index[i], kf.STALE_FY_DAYS)
        if cf is None or not w['Raw'].iloc[i] > 0:
            continue
        row = dict(date=w.index[i], sym=sym, yld=cf['fcf'] / (w['Raw'].iloc[i] * cf['shares']),
                   eligible=not falling[i])                 # rule G1: no entry in stage 4
        for h in HORIZONS:
            p = paths(adj, falling, i, h)
            if p is not None:
                row.update({f'hold{h}': p[0], f'exit{h}': p[1], f'sold{h}': p[2], f'whip{h}': p[3]})
        if f'hold{HORIZONS[0]}' in row:
            rows.append(row)
    return rows


def cheap_set(panel):
    """Top fifth by yield per date among all stocks with a yield that date (entry-eligible or not)."""
    p = panel.copy()
    p['pct'] = p.groupby('date')['yld'].rank(pct=True, method='first')
    p = p[p['pct'] > 1 - kf.TOP]
    return p[p['eligible'].astype(bool)]


def horizon_result(cheap, h):
    hold, ext, sold, whip = f'hold{h}', f'exit{h}', f'sold{h}', f'whip{h}'
    known = cheap[cheap[hold].notna()] if hold in cheap else cheap.iloc[0:0]
    loss_diff, ret_diff, book_hold, book_exit = {}, {}, {}, {}
    for d, g in known.groupby('date'):
        if len(g) < MIN_POSITIONS:
            continue
        loss_diff[d] = float((g[hold] <= BIG_LOSS).mean() - (g[ext] <= BIG_LOSS).mean())
        ret_diff[d] = float(g[ext].mean() - g[hold].mean())
        book_hold[d], book_exit[d] = float(g[hold].mean()), float(g[ext].mean())
    s, r = pd.Series(loss_diff, dtype=float), pd.Series(ret_diff, dtype=float)
    early, late = s[s.index < kf.SPLIT], s[s.index >= kf.SPLIT]
    n_sold = int(known[sold].astype(bool).sum()) if len(known) else 0
    out = dict(horizon=h, positions=int(len(known)), dates=int(len(s)),
               sold_share=float(n_sold / len(known)) if len(known) else None,
               whipsaw_share=float(known[whip].astype(bool).sum() / n_sold) if n_sold else None,
               big_loss_hold=float((known[hold] <= BIG_LOSS).mean()) if len(known) else None,
               big_loss_exit=float((known[ext] <= BIG_LOSS).mean()) if len(known) else None,
               worst_hold=float(known[hold].min()) if len(known) else None,
               worst_exit=float(known[ext].min()) if len(known) else None,
               mean_hold=kf._mean(known[hold]), mean_exit=kf._mean(known[ext]),
               loss_diff=kf._mean(s), t=kf._t(s), early=kf._mean(early), late=kf._mean(late),
               ret_diff=kf._mean(r), ret_t=kf._t(r))
    if h == 13:
        out['book_hold'], out['book_exit'] = tg.book(book_hold), tg.book(book_exit)
    out['checks'] = dict(a=bool((out['loss_diff'] or 0) > 0 and (out['t'] or 0) >= T_PASS
                                and (out['early'] or 0) > 0 and (out['late'] or 0) > 0),
                         b=bool(out['ret_diff'] is not None and out['ret_diff'] >= -MAX_GIVE[h]),
                         c=bool(out['dates'] >= kf.MIN_DATES))
    out['passes'] = all(out['checks'].values())
    return out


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
        return dict(schema='sell-stage4-v1', stocks=0)
    cheap = cheap_set(panel)
    r = dict(schema='sell-stage4-v1', stocks=int(panel['sym'].nunique()), dates=int(panel['date'].nunique()),
             first=str(panel['date'].min().date()), last=str(panel['date'].max().date()),
             horizons={str(h): horizon_result(cheap, h) for h in HORIZONS})
    r['passed'] = [h for h in r['horizons'] if r['horizons'][h]['passes']]
    return r


def _pp(x, d=1):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.{d}f}%'


def _p(x):
    return '—' if x is None else f'{100 * x:.1f}%'


def report(r):
    if not r.get('stocks'):
        return '# Sell rule stage 4\n\nNo data.\n'
    verdict = (f"CONFIRMED for {', '.join(h + ' weeks' for h in r['passed'])}: the sell rule may be proposed."
               if r['passed'] else 'NOT CONFIRMED: the sell rule passes for no horizon; the model keeps its rules.')
    out = ['# Sell rule "stage 4" for cheap stocks bought outside stage 4', '',
           f"{r['stocks']} US stocks, {r['dates']} entry dates {r['first']} to {r['last']}. Entries: top fifth by "
           'FCF-after-SBC yield, not in a falling weekly trend (rule G1).', '', f'**{verdict}**', '',
           '| Horizon | Positions | Sold by the rule | Whipsaws (ended above exit) | Loss ≥ 20%: hold → exit | '
           'Mean return: hold → exit | Worst position: hold → exit | Loss diff per date | t | Halves | '
           'Return diff per date | Checks a/b/c | Passes |',
           '|---|---:|---:|---:|---|---|---|---:|---:|---|---:|---|---|']
    for h, x in r['horizons'].items():
        ch = '/'.join('✓' if x['checks'][k] else '✗' for k in 'abc')
        out.append(f"| {h} weeks | {x['positions']} | {_p(x['sold_share'])} | {_p(x['whipsaw_share'])} | "
                   f"{_p(x['big_loss_hold'])} → {_p(x['big_loss_exit'])} | {_pp(x['mean_hold'])} → {_pp(x['mean_exit'])} | "
                   f"{_pp(x['worst_hold'], 0)} → {_pp(x['worst_exit'], 0)} | {_pp(x['loss_diff'])} | {kf._f(x['t'])} | "
                   f"{_pp(x['early'])} / {_pp(x['late'])} | {_pp(x['ret_diff'], 2)} | {ch} | "
                   f"{'yes' if x['passes'] else 'no'} |")
    b13 = r['horizons'].get('13', {})
    if b13.get('book_hold'):
        bh, be = b13['book_hold'], b13['book_exit']
        out += ['', '| 13-week book | CAGR | Max drawdown (13-week steps) |', '|---|---:|---:|',
                f"| hold | {_pp(bh['cagr'])} | {_pp(bh['max_dd'])} |", f"| exit in stage 4 | {_pp(be['cagr'])} | {_pp(be['max_dd'])} |"]
    out += ['', 'Pass rule (fixed before the run): a fewer positions ending ≥ 20% down, t ≥ 2.4, both halves; '
            'b mean return at most 0.5 points (13 weeks) / 2 points (52 weeks) lower; c ≥ 12 dates with ≥ 10 '
            'positions. Exit at the triggering weekly close, no costs.', '',
            "Research only. Survivorship: today's SEC ticker map; delisted companies are missing."]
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
