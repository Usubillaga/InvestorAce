"""Point-in-time test: do the current-window inputs (latest quarter) predict returns better than the fiscal-year
inputs the official model uses? (User's request, 9 Dec 2026, after ttm_study.py found 6 label changes in 104 stocks.)
Research only: no label, score or trading rule reads this.

What differs between the two readings in the official v18.1 model, and only that, is tested:
  g  revenue growth                        weight 10%   GROWTH bands of autoscore
  d  change in shares                      weight  2%   DILUTION bands
  r  shareholder yield, buyback part only  weight  3%   RETURNS bands on max(0, -share change); dividends are the
                                                        same in both readings and not in the SEC frames, so left out
The rest of the score (quality, valuation, macro) cannot be rebuilt point in time from free data and is the same in
both readings anyway.

Readings at each sample date, using only data usable by then:
  FY  latest calendar-year frame vs the year before (usable 75 days after the year end), like the official model
  Q   latest quarter vs the same quarter a year earlier (usable 50 days after the quarter end, Q4 75 days)
  Revenue: SEC XBRL frames (revenue tags), Q4 derived as the year minus Q1-Q3 when not reported.
  Shares: weighted average diluted shares (WeightedAverageNumberOfDilutedSharesOutstanding), quarter vs year-ago
  quarter and year vs prior year; no derived Q4 (averages do not subtract).
  composite = (0.10 g + 0.03 r + 0.02 d) / 0.15 for each reading.

Sample dates: last weekly close of February, May, August and November, 2012 on; forward return 13 weeks (no overlap);
liquid stocks only (close >= $10, 10-week mean dollar volume >= $20M); excess = forward return minus the mean of all
liquid stocks with both readings on that date.

Methods:
  1  rank IC (Spearman) of each composite with the forward return per date; mean and t across dates
  2  IC difference Q - FY per date: mean, t, and the same in 2012-2018 and 2019-2026
  3  where the readings disagree: excess of stocks whose Q composite is at least one band step (>= 1.0 point of g,
     or the composite >= 0.67) ABOVE their FY composite vs those as far BELOW; spread per date, t
  4  the same with g alone and with d/r alone

Pass rule, fixed before the run. Q is better only if all hold:
  a  method 2: mean IC difference > 0 with t >= 2.0
  b  method 2 positive in both sub-periods
  c  method 3: spread > 0 with t >= 2.0
Otherwise the official model keeps the fiscal-year inputs.

Survivorship: today's ticker map (SEC company_tickers_exchange), so delisted companies are missing. That affects both
readings alike, so the difference between them is less biased than either level.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import autoscore
import owner_earnings_backtest as ob
import weinstein_backtest as wb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'pit_growth.json'
OUT_MD = ROOT / 'backtests' / 'pit_growth.md'
FIRST_YEAR, LAST_YEAR = 2009, 2026
START, SPLIT = '2012-01-01', '2019-01-01'
HZ = 13
MONTHS = (2, 5, 8, 11)
LAG_DAYS, LAG_Q4_DAYS, LAG_FY_DAYS = 50, 75, 75
STALE_Q_DAYS, STALE_FY_DAYS = 200 + 75, 365 + 75
MIN_QUARTER_REVENUE = 1e8
W = dict(g=.10, r=.03, d=.02)
REVENUE = ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet',
           'RevenueFromContractWithCustomerIncludingAssessedTax')
SHARES = ('WeightedAverageNumberOfDilutedSharesOutstanding',)
T_PASS = 2.0
STEP = 0.67          # composite gap counted as a disagreement (about one band step of g)


# ---------------------------------------------------------------- fundamentals
def collect(get_frame, years):
    """(quarters, annual): {(y, q): {cik: {rev, sh}}}, {y: {cik: {rev, sh}}}; Q4 revenue derived where missing."""
    quarters, annual = {}, {}
    for y in years:
        for field, tags, unit in (('rev', REVENUE, 'USD'), ('sh', SHARES, 'shares')):
            for q in (1, 2, 3, 4):
                for tag in tags:
                    for cik, v in ob.frame_values(get_frame(tag, unit, f'CY{y}Q{q}')).items():
                        quarters.setdefault((y, q), {}).setdefault(cik, {}).setdefault(field, v)
            for tag in tags:
                for cik, v in ob.frame_values(get_frame(tag, unit, f'CY{y}')).items():
                    annual.setdefault(y, {}).setdefault(cik, {}).setdefault(field, v)
        for cik, a in (annual.get(y) or {}).items():
            q4 = quarters.setdefault((y, 4), {}).setdefault(cik, {})
            if 'rev' in q4 or a.get('rev') is None:
                continue
            parts = [((quarters.get((y, q)) or {}).get(cik) or {}).get('rev') for q in (1, 2, 3)]
            if all(p is not None for p in parts):
                q4['rev'] = a['rev'] - sum(parts)
    return quarters, annual


def _pct(cur, prev):
    if cur is None or prev is None or prev <= 0 or cur <= 0:
        return None
    return 100 * (cur / prev - 1)


def readings(quarters, annual, cik):
    """Two tables indexed by the day each reading becomes usable: columns end, g, sh (percent changes)."""
    q_rows, fy_rows = [], []
    for (y, q), by in quarters.items():
        cur, prev = (by.get(cik) or {}), ((quarters.get((y - 1, q)) or {}).get(cik) or {})
        g, sh = _pct(cur.get('rev'), prev.get('rev')), _pct(cur.get('sh'), prev.get('sh'))
        if g is None and sh is None:
            continue
        end = pd.Timestamp(y, 3 * q, 1) + pd.offsets.MonthEnd(0)
        q_rows.append(dict(avail=end + pd.Timedelta(days=LAG_Q4_DAYS if q == 4 else LAG_DAYS), end=end, g=g, sh=sh))
    for y, by in annual.items():
        cur, prev = (by.get(cik) or {}), ((annual.get(y - 1) or {}).get(cik) or {})
        g, sh = _pct(cur.get('rev'), prev.get('rev')), _pct(cur.get('sh'), prev.get('sh'))
        if g is None and sh is None:
            continue
        end = pd.Timestamp(y, 12, 31)
        fy_rows.append(dict(avail=end + pd.Timedelta(days=LAG_FY_DAYS), end=end, g=g, sh=sh))

    def table(rows):
        if not rows:
            return None
        return pd.DataFrame(rows).sort_values('avail').drop_duplicates('avail', keep='last').set_index('avail')
    return table(q_rows), table(fy_rows)


def at(table, date, stale):
    """Latest usable row at `date` that is not older than `stale` days, or None."""
    if table is None:
        return None
    p = np.searchsorted(table.index.values, np.datetime64(date), side='right') - 1
    if p < 0:
        return None
    row = table.iloc[p]
    return None if (date - row['end']).days > stale else row


def components(g, sh):
    """Model band scores (g, r, d) from revenue growth and share change in percent; None where unknown."""
    gs = autoscore._band(g, autoscore.GROWTH, default=None) if g is not None and not pd.isna(g) else None
    if sh is None or pd.isna(sh):
        return gs, None, None
    return (gs, autoscore._band(max(0., -sh), autoscore.RETURNS, default=None),
            autoscore._band(sh, autoscore.DILUTION, default=None))


def composite(g, r, d):
    if g is None or r is None or d is None:
        return None
    return (W['g'] * g + W['r'] * r + W['d'] * d) / sum(W.values())


# ---------------------------------------------------------------- panel
def sample_mask(index):
    m = np.asarray(index.month)
    return np.isin(m, MONTHS) & (np.append(m[1:], -1) != m)


def stock_rows(sym, w, q_table, fy_table):
    c = w['Close']
    fwd = (c.shift(-HZ) / c - 1).to_numpy()
    dv = (c * w['Volume']).rolling(10).mean() / 5            # weekly volume: mean daily dollar volume
    liquid = ((c >= 10) & (dv >= 20e6)).to_numpy()
    keep = sample_mask(w.index) & (w.index >= pd.Timestamp(START)) & ~np.isnan(fwd) & liquid
    rows = []
    for i in np.flatnonzero(keep):
        d = w.index[i]
        q, fy = at(q_table, d, STALE_Q_DAYS), at(fy_table, d, STALE_FY_DAYS)
        if q is None or fy is None:
            continue
        gq, rq, dq = components(q['g'], q['sh'])
        gf, rf, df = components(fy['g'], fy['sh'])
        rows.append(dict(date=d, sym=sym, fwd=float(fwd[i]), g_q=gq, r_q=rq, d_q=dq, g_fy=gf, r_fy=rf, d_fy=df,
                         c_q=composite(gq, rq, dq), c_fy=composite(gf, rf, df)))
    return rows


def _t(xs):
    return wb._t(list(xs))


def _mean(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return statistics.fmean(xs) if xs else None


def ic_series(panel, col):
    out = {}
    for d, g in panel.dropna(subset=[col]).groupby('date'):
        if len(g) >= 30 and g[col].nunique() > 1:
            out[d] = g[col].rank().corr(g['fwd'].rank())
    return pd.Series(out, dtype=float)


def ic_summary(s):
    return dict(dates=len(s), ic=_mean(s), t=_t(s))


def difference(panel, a, b, split):
    sa, sb = ic_series(panel, a), ic_series(panel, b)
    diff = (sa - sb).dropna()
    return dict(all=ic_summary(diff), early=ic_summary(diff[diff.index < split]),
                late=ic_summary(diff[diff.index >= split]))


def disagreement(panel, q, fy, step):
    """Excess of stocks where Q reads >= step better than FY minus those reading >= step worse, per date."""
    p = panel.dropna(subset=[q, fy])
    gap = p[q] - p[fy]
    up, down = p[gap >= step], p[gap <= -step]
    a, b = up.groupby('date')['excess'].mean(), down.groupby('date')['excess'].mean()
    spread = (a - b).dropna()
    return dict(up_names=int(len(up)), down_names=int(len(down)), up_excess=_mean(a), down_excess=_mean(b),
                dates=len(spread), spread=_mean(spread), t=_t(spread),
                years_positive=float((spread.groupby(spread.index.year).mean() > 0).mean()) if len(spread) else None)


def study(frames, quarters, annual, tickers, today=None):
    cik_of = {s: c for c, s in tickers.items()}
    rows = []
    for sym, f in frames.items():
        w = wb.weekly(f, today)
        if len(w) < 60 or sym not in cik_of:
            continue
        q_table, fy_table = readings(quarters, annual, cik_of[sym])
        rows += stock_rows(sym, w, q_table, fy_table)
    panel = pd.DataFrame(rows)
    if panel.empty:
        return dict(schema='pit-growth-v1', stocks=0)
    both = panel.dropna(subset=['c_q', 'c_fy']).copy()
    both['excess'] = both['fwd'] - both.groupby('date')['fwd'].transform('mean')
    panel = panel.merge(both[['date', 'sym', 'excess']], on=['date', 'sym'], how='left')
    split = pd.Timestamp(SPLIT)
    r = dict(schema='pit-growth-v1', stocks=int(both['sym'].nunique()), rows=int(len(both)),
             dates=int(both['date'].nunique()), first=str(both['date'].min().date()), last=str(both['date'].max().date()),
             ic={k: ic_summary(ic_series(both, k)) for k in ('c_q', 'c_fy', 'g_q', 'g_fy', 'd_q', 'd_fy')},
             ic_difference=difference(both, 'c_q', 'c_fy', split),
             ic_difference_g=difference(both, 'g_q', 'g_fy', split),
             disagree=disagreement(both, 'c_q', 'c_fy', STEP),
             disagree_g=disagreement(both, 'g_q', 'g_fy', 1.0),
             disagree_d=disagreement(both.assign(dr_q=both['d_q'] + both['r_q'], dr_fy=both['d_fy'] + both['r_fy']),
                                     'dr_q', 'dr_fy', 1.0),
             share_disagree=float(((both['c_q'] - both['c_fy']).abs() >= STEP).mean()))
    d2, d3 = r['ic_difference'], r['disagree']
    checks = dict(
        a=bool(d2['all']['ic'] is not None and d2['all']['ic'] > 0 and (d2['all']['t'] or 0) >= T_PASS),
        b=bool((d2['early']['ic'] or 0) > 0 and (d2['late']['ic'] or 0) > 0),
        c=bool(d3['spread'] is not None and d3['spread'] > 0 and (d3['t'] or 0) >= T_PASS))
    r['checks'] = checks
    r['confirmed'] = all(checks.values())
    return r


# ---------------------------------------------------------------- report
def _f(x, d=3, sign=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return '—'
    return f'{x:+.{d}f}' if sign else f'{x:.{d}f}'


def _pp(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.2f}%'


def report(r):
    if not r.get('stocks'):
        return '# Point-in-time test: quarter vs fiscal-year inputs\n\nNo data.\n'
    ic, d2, d3 = r['ic'], r['ic_difference'], r['disagree']
    verdict = ('CONFIRMED: the latest-quarter inputs predicted 13-week returns better than the fiscal-year inputs.'
               if r['confirmed'] else
               'NOT CONFIRMED: the official model keeps the fiscal-year inputs.')
    out = ['# Point-in-time test: latest-quarter vs fiscal-year inputs', '',
           f"{r['stocks']} US stocks, {r['rows']} stock-dates, {r['dates']} sample dates {r['first']} to {r['last']}; "
           f"13-week forward returns. The two readings disagree by at least {STEP} composite points in "
           f"{100 * r['share_disagree']:.1f}% of the stock-dates.", '', f'**{verdict}**', '',
           '| Check | Result |', '|---|---|',
           f"| a  IC difference Q − FY > 0, t ≥ 2 | {_f(d2['all']['ic'])} (t {_f(d2['all']['t'], 1, False)}) "
           f"{'✓' if r['checks']['a'] else '✗'} |",
           f"| b  positive 2012-2018 and 2019-2026 | {_f(d2['early']['ic'])} / {_f(d2['late']['ic'])} "
           f"{'✓' if r['checks']['b'] else '✗'} |",
           f"| c  disagreement spread > 0, t ≥ 2 | {_pp(d3['spread'])} (t {_f(d3['t'], 1, False)}) "
           f"{'✓' if r['checks']['c'] else '✗'} |", '',
           '## Rank IC with the 13-week return (mean across dates)', '',
           '| Input | Quarter (Q) | Fiscal year (FY) |', '|---|---|---|']
    for name, a, b in (('Composite g + r + d', 'c_q', 'c_fy'), ('Growth g', 'g_q', 'g_fy'),
                       ('Dilution d', 'd_q', 'd_fy')):
        out.append(f"| {name} | {_f(ic[a]['ic'])} (t {_f(ic[a]['t'], 1, False)}) | "
                   f"{_f(ic[b]['ic'])} (t {_f(ic[b]['t'], 1, False)}) |")
    out += ['', '## Where the readings disagree (excess return over 13 weeks)', '',
            '| Inputs | Q better: names / excess | Q worse: names / excess | Spread | t | Years positive |',
            '|---|---|---|---|---|---|']
    years = lambda v: '—' if v is None else f'{100 * v:.0f}%'
    for name, k in (('Composite', 'disagree'), ('Growth only', 'disagree_g'), ('Shares only (d + r)', 'disagree_d')):
        x = r[k]
        out.append(f"| {name} | {x['up_names']} / {_pp(x['up_excess'])} | {x['down_names']} / {_pp(x['down_excess'])} | "
                   f"{_pp(x['spread'])} | {_f(x['t'], 1, False)} | "
                   f"{years(x['years_positive'])} |")
    g = r['ic_difference_g']
    out += ['', f"Growth alone, IC difference Q − FY: {_f(g['all']['ic'])} (t {_f(g['all']['t'], 1, False)}); "
            f"2012-2018 {_f(g['early']['ic'])}, 2019-2026 {_f(g['late']['ic'])}.", '',
            'Research only. Survivorship: today\'s SEC ticker map; delisted companies are missing for both readings.']
    if r.get('coverage'):
        out += ['', f"Coverage: {r['coverage']}"]
    return '\n'.join(out) + '\n'


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    quarters, annual = collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
                               range(FIRST_YEAR, LAST_YEAR + 1))
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= MIN_QUARTER_REVENUE})
    frames = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start='2010-06-01', auto_adjust=True, progress=False, threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
                if len(fr) > 300:
                    frames[s] = fr
    r = study(frames, quarters, annual, tickers)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(frames))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
