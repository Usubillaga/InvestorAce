"""Falling-knife filters for cheap stocks (user's request, 10 Dec 2026, after Adobe ranked first of 108 in the
model with Buy 8.37 while its price fell 71% from the high and its remaining performance obligations grew only ~4%).
Research only: no label, score or trading rule reads this. A rule change needs this test to pass first.

The model's top ranks are driven by the cash yield (FCF after stock-based compensation / market value). The question:
among the cheapest stocks by that yield, would a penalty for slowing growth or a trend filter have avoided the losers?

Base set at each sample date: liquid US stocks (close >= $10, 10-week mean dollar volume >= $20M) in the top fifth
by FCF yield, FCF = operating cash flow - capex - stock-based compensation of the latest calendar year (SEC XBRL
frames, usable 75 days after the year end, stale after 365 + 75 days; an unreported SBC is not estimated, nothing is
deducted, as in the model), market value = price as traded x diluted weighted shares of that year.

Flags, each from data usable on the sample date only:
  A1  revenue deceleration: latest-quarter revenue growth year over year at least 5 points below the same reading
      four quarters earlier (quarters usable 50 days after the quarter end, Q4 75 days)
  A2  forward book lagging: remaining performance obligations (RPO, instant frames) growth year over year at least
      5 points below the same quarter's revenue growth (the Adobe Q4 FY26 pattern: RPO ~+4% vs revenue +11%).
      RPO is disclosed broadly only since 2018 (ASC 606), so A2 is judged on its own halves (split mid-2022).
  B   trend: weekly close below its 40-week average and that average lower than 4 weeks earlier (falling stage)
  A1+B, A2+B are reported as information.

Sample dates: last weekly close of February, May, August and November, 2012 on; forward return 13 weeks (no
overlap; dividend-adjusted); excess = forward return minus the mean of all liquid stocks with a yield that date.

Pass rule per flag, fixed before the run. A flag would justify a model penalty only if all hold:
  a  per-date spread (excess of unflagged cheap names minus flagged cheap names) > 0 with t >= 2.0 across dates
  b  the spread is positive in both halves (2012-2018 / 2019-2026; for A2 before / after 2022-07-01)
  c  at least 12 dates with >= 3 flagged and >= 3 unflagged cheap names
The 52-week forward spread is reported but not tested (overlapping windows).

Survivorship: today's ticker map (SEC company_tickers_exchange); delisted companies are missing for every flag alike.
Runs on GitHub via research-study.yml (Yahoo prices); results land in backtests/knife_filter.{json,md}.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import owner_earnings_backtest as ob
import pit_growth_backtest as pg
import weinstein_backtest as wb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'knife_filter.json'
OUT_MD = ROOT / 'backtests' / 'knife_filter.md'
FIRST_YEAR, LAST_YEAR = 2009, 2026
START = '2012-01-01'
SPLIT, SPLIT_RPO = pd.Timestamp('2019-01-01'), pd.Timestamp('2022-07-01')
HZ, HZ_LONG = 13, 52
LAG_FY_DAYS, STALE_FY_DAYS = 75, 365 + 75
DECEL_PTS = 5.0
RPO_GAP_PTS = 5.0
SMA_WEEKS, SLOPE_WEEKS = 40, 4
TOP = 0.2
MIN_SIDE, MIN_DATES = 3, 12
T_PASS = 2.0
FLAGS = ('A1', 'A2', 'B', 'A1B', 'A2B')
TESTED = ('A1', 'A2', 'B')
LABELS = {'A1': 'A1 revenue growth slowed >= 5 pts', 'A2': 'A2 RPO growth >= 5 pts below revenue growth',
          'B': 'B falling trend (below falling 40-week average)', 'A1B': 'A1 and B', 'A2B': 'A2 and B'}
CASH = {
    'ocf': ('NetCashProvidedByUsedInOperatingActivities', 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'),
    'capex': ('PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets'),
    'sbc': ('ShareBasedCompensation', 'AllocatedShareBasedCompensationExpense'),
    'shares': ('WeightedAverageNumberOfDilutedSharesOutstanding',),
}
RPO = ('RevenueRemainingPerformanceObligation',)


# ---------------------------------------------------------------- fundamentals
def collect_cash(get_frame, years):
    """{year: {cik: {ocf, capex, sbc, shares}}} from calendar-year frames."""
    out = {}
    for y in years:
        for field, tags in CASH.items():
            unit = 'shares' if field == 'shares' else 'USD'
            for tag in tags:
                for cik, v in ob.frame_values(get_frame(tag, unit, f'CY{y}')).items():
                    out.setdefault(y, {}).setdefault(cik, {}).setdefault(field, v)
    return out


def collect_rpo(get_frame, years):
    """{(y, q): {cik: rpo}} from instant frames at quarter ends."""
    out = {}
    for y in years:
        for q in (1, 2, 3, 4):
            for tag in RPO:
                for cik, v in ob.frame_values(get_frame(tag, 'USD', f'CY{y}Q{q}I')).items():
                    out.setdefault((y, q), {}).setdefault(cik, v)
    return out


def cash_table(cash, cik):
    """Rows indexed by the day each year's figures are usable: end, fcf (after SBC), shares."""
    rows = []
    for y, by in cash.items():
        r = by.get(cik) or {}
        if r.get('ocf') is None or r.get('capex') is None or not r.get('shares'):
            continue
        fcf = r['ocf'] - abs(r['capex']) - max(0.0, r.get('sbc') or 0.0)
        end = pd.Timestamp(y, 12, 31)
        rows.append(dict(avail=end + pd.Timedelta(days=LAG_FY_DAYS), end=end, fcf=fcf, shares=r['shares']))
    if not rows:
        return None
    return pd.DataFrame(rows).sort_values('avail').drop_duplicates('avail', keep='last').set_index('avail')


def growth_table(quarters, rpo, cik):
    """Quarter rows indexed by availability: end, g (revenue YoY %), decel (g minus g four quarters earlier),
    rpo_gap (RPO YoY % minus g)."""
    g_by_end, rows = {}, []
    for (y, q), by in quarters.items():
        cur, prev = (by.get(cik) or {}), ((quarters.get((y - 1, q)) or {}).get(cik) or {})
        g = pg._pct(cur.get('rev'), prev.get('rev'))
        if g is not None:
            g_by_end[(y, q)] = g
    for (y, q), g in g_by_end.items():
        before = g_by_end.get((y - 1, q))
        r_now = (rpo.get((y, q)) or {}).get(cik)
        r_prev = (rpo.get((y - 1, q)) or {}).get(cik)
        rg = pg._pct(r_now, r_prev)
        end = pd.Timestamp(y, 3 * q, 1) + pd.offsets.MonthEnd(0)
        rows.append(dict(avail=end + pd.Timedelta(days=pg.LAG_Q4_DAYS if q == 4 else pg.LAG_DAYS), end=end, g=g,
                         decel=None if before is None else g - before,
                         rpo_gap=None if rg is None else rg - g))
    if not rows:
        return None
    return pd.DataFrame(rows).sort_values('avail').drop_duplicates('avail', keep='last').set_index('avail')


# ---------------------------------------------------------------- prices
def weekly_prices(f, today=None):
    """Weekly frame: Close (split-adjusted), Adj (dividend-adjusted, for returns), Raw (as traded), Volume."""
    f = f.dropna(subset=['Close']).copy()
    splits = f['Stock Splits'].fillna(0.0).replace(0.0, 1.0) if 'Stock Splits' in f else pd.Series(1.0, index=f.index)
    later = splits[::-1].cumprod()[::-1].shift(-1).fillna(1.0)      # product of splits strictly after each day
    d = pd.DataFrame({'Close': f['Close'], 'Adj': f.get('Adj Close', f['Close']), 'Raw': f['Close'] * later,
                      'Volume': f['Volume']})
    w = d.resample('W-FRI').agg({'Close': 'last', 'Adj': 'last', 'Raw': 'last', 'Volume': 'sum'}).dropna(subset=['Close'])
    today = pd.Timestamp(today or pd.Timestamp.now(tz='UTC').date())
    if len(w) and w.index[-1] >= today:
        w = w.iloc[:-1]
    return w


def falling_trend(close):
    sma = close.rolling(SMA_WEEKS).mean()
    return ((close < sma) & (sma < sma.shift(SLOPE_WEEKS))).where(sma.shift(SLOPE_WEEKS).notna())


# ---------------------------------------------------------------- panel
def stock_rows(sym, w, c_table, g_table):
    adj, c = w['Adj'], w['Close']
    fwd = (adj.shift(-HZ) / adj - 1).to_numpy()
    fwd_long = (adj.shift(-HZ_LONG) / adj - 1).to_numpy()
    dv = (c * w['Volume']).rolling(10).mean() / 5
    liquid = ((c >= 10) & (dv >= 20e6)).to_numpy()
    trend = falling_trend(c).to_numpy()
    keep = pg.sample_mask(w.index) & (w.index >= pd.Timestamp(START)) & ~np.isnan(fwd) & liquid
    rows = []
    for i in np.flatnonzero(keep):
        d = w.index[i]
        cf = pg.at(c_table, d, STALE_FY_DAYS)
        if cf is None or not w['Raw'].iloc[i] > 0:
            continue
        gq = pg.at(g_table, d, pg.STALE_Q_DAYS)
        dec = None if gq is None or pd.isna(gq['decel']) else float(gq['decel'])
        gap = None if gq is None or pd.isna(gq['rpo_gap']) else float(gq['rpo_gap'])
        b = None if pd.isna(trend[i]) else bool(trend[i])
        a1 = None if dec is None else dec <= -DECEL_PTS
        a2 = None if gap is None else gap <= -RPO_GAP_PTS
        both = lambda x, y: None if x is None or y is None else (x and y)
        rows.append(dict(date=d, sym=sym, fwd=float(fwd[i]),
                         fwd_long=None if np.isnan(fwd_long[i]) else float(fwd_long[i]),
                         yld=cf['fcf'] / (w['Raw'].iloc[i] * cf['shares']),
                         A1=a1, A2=a2, B=b, A1B=both(a1, b), A2B=both(a2, b)))
    return rows


def _t(xs):
    return wb._t(list(xs))


def _mean(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return statistics.fmean(xs) if xs else None


def cheap_set(panel):
    """Top fifth by yield per date, with excess returns against all stocks with a yield that date."""
    p = panel.copy()
    p['excess'] = p['fwd'] - p.groupby('date')['fwd'].transform('mean')
    p['excess_long'] = p['fwd_long'] - p.groupby('date')['fwd_long'].transform('mean')
    p['pct'] = p.groupby('date')['yld'].rank(pct=True, method='first')
    return p[p['pct'] > 1 - TOP]


def flag_result(cheap, flag, split):
    known = cheap[cheap[flag].notna()]
    per, per_long = {}, {}
    for d, g in known.groupby('date'):
        on, off = g[g[flag].astype(bool)], g[~g[flag].astype(bool)]
        if len(on) < MIN_SIDE or len(off) < MIN_SIDE:
            continue
        per[d] = off['excess'].mean() - on['excess'].mean()
        a, b = off['excess_long'].dropna(), on['excess_long'].dropna()
        if len(a) >= MIN_SIDE and len(b) >= MIN_SIDE:
            per_long[d] = a.mean() - b.mean()
    s = pd.Series(per, dtype=float)
    early, late = s[s.index < split], s[s.index >= split]
    on_all = known[known[flag].astype(bool)]
    r = dict(dates=int(len(s)), names_flagged=int(len(on_all)), names_known=int(len(known)),
             share_flagged=float(len(on_all) / len(known)) if len(known) else None,
             flagged_excess=_mean(on_all['excess']), unflagged_excess=_mean(known[~known[flag].astype(bool)]['excess']),
             spread=_mean(s), t=_t(s), early=_mean(early), late=_mean(late),
             years_positive=float((s.groupby(s.index.year).mean() > 0).mean()) if len(s) else None,
             spread_52w=_mean(pd.Series(per_long, dtype=float)), split=str(split.date()))
    r['checks'] = dict(a=bool(r['spread'] is not None and r['spread'] > 0 and (r['t'] or 0) >= T_PASS),
                       b=bool((r['early'] or 0) > 0 and (r['late'] or 0) > 0),
                       c=bool(r['dates'] >= MIN_DATES))
    r['passes'] = all(r['checks'].values())
    return r


def study(frames, cash, quarters, rpo, tickers, today=None):
    cik_of = {s: c for c, s in tickers.items()}
    rows = []
    for sym, f in frames.items():
        if sym not in cik_of:
            continue
        w = weekly_prices(f, today)
        if len(w) < 60:
            continue
        cik = cik_of[sym]
        rows += stock_rows(sym, w, cash_table(cash, cik), growth_table(quarters, rpo, cik))
    panel = pd.DataFrame(rows)
    if panel.empty:
        return dict(schema='knife-filter-v1', stocks=0)
    cheap = cheap_set(panel)
    r = dict(schema='knife-filter-v1', stocks=int(panel['sym'].nunique()), rows=int(len(panel)),
             dates=int(panel['date'].nunique()), first=str(panel['date'].min().date()),
             last=str(panel['date'].max().date()), cheap_rows=int(len(cheap)),
             cheap_excess=_mean(cheap['excess']),
             flags={k: flag_result(cheap, k, SPLIT_RPO if k.startswith('A2') else SPLIT) for k in FLAGS})
    r['passed'] = [k for k in TESTED if r['flags'][k]['passes']]
    return r


# ---------------------------------------------------------------- report
def _pp(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.2f}%'


def _f(x, d=1):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.{d}f}'


def report(r):
    if not r.get('stocks'):
        return '# Falling-knife filters for cheap stocks\n\nNo data.\n'
    passed = r['passed']
    verdict = (f"CONFIRMED for {', '.join(passed)}: a model penalty for these flags may be proposed."
               if passed else 'NOT CONFIRMED: no flag passes; the model keeps its current rules.')
    out = ['# Falling-knife filters for cheap stocks', '',
           f"{r['stocks']} US stocks, {r['dates']} sample dates {r['first']} to {r['last']}. Cheap set = top fifth by "
           f"FCF-after-SBC yield ({r['cheap_rows']} stock-dates, mean 13-week excess {_pp(r['cheap_excess'])}).", '',
           f'**{verdict}**', '',
           '| Flag | Share of cheap names flagged | Flagged excess | Unflagged excess | Spread (unflagged − flagged) '
           '| t | Halves | Years positive | 52-week spread | Dates | Passes |',
           '|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|']
    for k in FLAGS:
        x = r['flags'][k]
        tested = k in TESTED
        share = '—' if x['share_flagged'] is None else f"{100 * x['share_flagged']:.0f}%"
        years = '—' if x['years_positive'] is None else f"{100 * x['years_positive']:.0f}%"
        out.append(f"| {LABELS[k]} | {share} | {_pp(x['flagged_excess'])} | {_pp(x['unflagged_excess'])} | "
                   f"{_pp(x['spread'])} | {_f(x['t'])} | {_pp(x['early'])} / {_pp(x['late'])} (split {x['split']}) | "
                   f"{years} | {_pp(x['spread_52w'])} | {x['dates']} | "
                   f"{('yes' if x['passes'] else 'no') if tested else 'info'} |")
    out += ['', 'Pass rule (fixed before the run): spread > 0 with t ≥ 2, positive in both halves, ≥ 12 dates with '
            '≥ 3 names on each side. A2 uses RPO, disclosed broadly only since 2018.', '',
            'Research only. Survivorship: today\'s SEC ticker map; delisted companies are missing for every flag.']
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
    years = range(FIRST_YEAR, LAST_YEAR + 1)
    quarters, _ = pg.collect(get, years)
    cash = collect_cash(get, years)
    rpo = collect_rpo(get, range(2017, LAST_YEAR + 1))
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
                fr = raw[s][['Close', 'Adj Close', 'Volume', 'Stock Splits']].dropna(subset=['Close'])
                if len(fr) > 300:
                    frames[s] = fr
    r = study(frames, cash, quarters, rpo, tickers)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(frames))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
