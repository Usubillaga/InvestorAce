"""Clean, steady growth score and screen (user's request, 8 Dec 2026: "a score and screening of clean, constant growth
with a good prognosis, the kind that usually keeps delivering"). Research only: no label, score or trading rule reads
this.

Two separate questions, because a company can keep growing while its share price already prices that in:
  1 PROGNOSIS  do high-score companies keep growing sales over the next four reported quarters?
  2 RETURNS    do their shares beat the market over the next 13 weeks?

Score, fixed before the run. Each component is ranked across the liquid stocks of a date (0-1); the score is the mean
of the available ranks, at least 5 of 7 (all from data usable at that date: a quarter 50 days after its end, Q4 75
days, a calendar year 90 days):
  g_med     median sales growth year over year, last 8 quarters                  (higher is better)
  g_stab    standard deviation of those 8 growth rates                           (lower is better)
  g_hits    quarters among the 8 with sales growth > 10%                          (higher)
  eps_pos   quarters among the last 8 with positive diluted EPS                   (higher)
  cash      operating cash flow / net income, latest calendar year; a loss ranks last (higher, capped at 3)
  dilution  change in diluted shares, latest calendar year                        (lower)
  margin    operating margin of the last 4 quarters minus the 4 before            (higher)

Population: SEC filers in today's ticker map with a quarter of revenue >= $100M, liquid on the date (close >= $10,
mean daily dollar volume >= $20M over 10 weeks), with 8 usable quarters spanning at most 2.5 years. Dates: the last
weekly close of February, May, August and November, 2012 on (non-overlapping 13-week returns).

Tests and pass rules, fixed before the run:
  P1  per date, Spearman correlation of the score with the median sales growth of the next 4 reported quarters;
      the prognosis holds if the mean > 0.10 with t >= 2.0 across dates
  P2  share of top-fifth and bottom-fifth companies still growing sales > 10% over those quarters (descriptive)
  R1  top fifth by score: mean 13-week return minus all liquid stocks on the date; holds if > 0 with t >= 2.0, positive
      in >= 60% of the years and positive in 2012-2018 and 2019-now
  R2  top fifth minus bottom fifth per date, t across dates (descriptive)
  R3  rank IC of the score with the 13-week return (descriptive)
The screen is called useful for returns only if R1 holds.

Survivorship: today's ticker map leaves out companies that failed, which flatters the steady growers most.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import growth_base_backtest as gb
import growth_persistence_backtest as gp
import owner_earnings_backtest as ob
import weinstein_backtest as wb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'growth_quality.json'
OUT_MD = ROOT / 'backtests' / 'growth_quality.md'
START, SPLIT = '2012-01-01', '2019-01-01'
HZ = 13
QUINTILE = 0.2
MIN_COMPONENTS = 5
ANNUAL_LAG_DAYS = 90
T_PASS, SHARE_PASS, IC_PASS = 2.0, 0.6, 0.10
COMPONENTS = ('g_med', 'g_stab', 'g_hits', 'eps_pos', 'cash', 'dilution', 'margin')
LOWER_IS_BETTER = {'g_stab', 'dilution'}
QUARTER_FIELDS = (('rev', gb.REVENUE, 'USD'), ('eps', gb.EPS, 'USD-per-shares'), ('op', ('OperatingIncomeLoss',), 'USD'))
ANNUAL = {'ocf': ('NetCashProvidedByUsedInOperatingActivities',), 'ni': ('NetIncomeLoss', 'ProfitLoss'),
          'shares': ('WeightedAverageNumberOfDilutedSharesOutstanding',)}


# ---------------------------------------------------------------- data
def collect_annual(get_frame, years):
    out = {}
    for y in years:
        for field, tags in ANNUAL.items():
            unit = 'shares' if field == 'shares' else 'USD'
            for tag in tags:
                for cik, v in ob.frame_values(get_frame(tag, unit, f'CY{y}')).items():
                    out.setdefault(cik, {}).setdefault(y, {}).setdefault(field, v)
    return out


def quarter_rows(quarters, cik):
    """Sorted list of dicts: end, avail, rev, eps, op, yoy (sales growth vs the same quarter a year earlier)."""
    rows = []
    for (y, q), by in sorted(quarters.items()):
        cur = by.get(cik)
        if not cur or cur.get('rev') is None:
            continue
        prev = (quarters.get((y - 1, q)) or {}).get(cik) or {}
        end = gb.quarter_end(y, q)
        yoy = cur['rev'] / prev['rev'] - 1 if prev.get('rev') and prev['rev'] > 0 else None
        rows.append(dict(end=end, avail=end + pd.Timedelta(days=gb.LAG_Q4_DAYS if q == 4 else gb.LAG_DAYS),
                         rev=cur['rev'], eps=cur.get('eps'), op=cur.get('op'), yoy=yoy))
    return rows


def components(rows, annual, day):
    """Raw component values at `day` from usable data, plus the prognosis target; None without 8 usable quarters."""
    usable = [r for r in rows if r['avail'] <= day and r['yoy'] is not None]
    if len(usable) < 8:
        return None
    last8 = usable[-8:]
    if (day - last8[-1]['end']).days > gb.STALE_DAYS + gb.LAG_Q4_DAYS or (last8[-1]['end'] - last8[0]['end']).days > 915:
        return None
    g = [r['yoy'] for r in last8]
    out = dict(g_med=float(np.median(g)), g_stab=float(np.std(g)), g_hits=sum(x > 0.10 for x in g),
               eps_pos=sum(1 for r in last8 if r['eps'] is not None and r['eps'] > 0))
    a, b = last8[-4:], last8[:4]
    if all(r['op'] is not None for r in last8) and sum(r['rev'] for r in a) > 0 and sum(r['rev'] for r in b) > 0:
        out['margin'] = sum(r['op'] for r in a) / sum(r['rev'] for r in a) - sum(r['op'] for r in b) / sum(r['rev'] for r in b)
    years = [y for y in sorted(annual or {}) if pd.Timestamp(y, 12, 31) + pd.Timedelta(days=ANNUAL_LAG_DAYS) <= day]
    if years and (day - pd.Timestamp(years[-1], 12, 31)).days <= 500:
        cur = annual[years[-1]]
        if cur.get('ocf') is not None and cur.get('ni') is not None:
            out['cash'] = -1.0 if cur['ni'] <= 0 else min(3.0, cur['ocf'] / cur['ni'])
        prev = annual.get(years[-1] - 1) or {}
        if cur.get('shares') and prev.get('shares'):
            out['dilution'] = cur['shares'] / prev['shares'] - 1
    future = [r['yoy'] for r in rows if r['end'] > last8[-1]['end'] and r['yoy'] is not None][:4]
    out['future_g'] = float(np.median(future)) if len(future) >= 3 else None
    return out


def score(frame):
    """Mean percentile rank of the available components (higher = better), at least MIN_COMPONENTS."""
    ranks = []
    for c in COMPONENTS:
        if c not in frame:
            continue
        r = frame[c].rank(pct=True, ascending=c not in LOWER_IS_BETTER)
        ranks.append(r.rename(c))
    if not ranks:
        return pd.Series(np.nan, index=frame.index)
    m = pd.concat(ranks, axis=1)
    return m.mean(axis=1).where(m.notna().sum(axis=1) >= MIN_COMPONENTS)


# ---------------------------------------------------------------- study
def panel_rows(sym, w, rows, annual, latest=False):
    p = gb.price_flags(w)
    c = w['Close']
    fwd = (c.shift(-HZ) / c - 1).to_numpy()
    mask = gp.sample_mask(w.index) & (w.index >= pd.Timestamp(START)) & p['liquid']
    idx = list(np.flatnonzero(mask))
    if latest and p['liquid'][-1] and (len(idx) == 0 or idx[-1] != len(w) - 1):
        idx.append(len(w) - 1)                                # today's screen, no forward return yet
    out = []
    for i in idx:
        x = components(rows, annual, w.index[i])
        if x is None:
            continue
        out.append(dict(date=w.index[i], sym=sym, fwd=None if np.isnan(fwd[i]) else float(fwd[i]),
                        close=float(c.iloc[i]), **x))
    return out


def _t(xs):
    return wb._t(list(xs))


def _mean(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return statistics.fmean(xs) if xs else None


def evaluate(panel):
    """P1, P2, R1-R3 on a scored panel (date, sym, fwd, future_g, score)."""
    p1, hits_top, hits_bot, r1, r2, r3, years = [], [], [], [], [], [], {}
    for d, g in panel.groupby('date'):
        g = g.dropna(subset=['score'])
        if len(g) < 30:
            continue
        k = max(1, int(len(g) * QUINTILE))
        top, bot = g.nlargest(k, 'score'), g.nsmallest(k, 'score')
        f = g.dropna(subset=['future_g'])
        if len(f) >= 30:
            p1.append(f['score'].rank().corr(f['future_g'].rank()))
            ft, fb = top.dropna(subset=['future_g']), bot.dropna(subset=['future_g'])
            if len(ft) and len(fb):
                hits_top.append(float((ft['future_g'] > 0.10).mean()))
                hits_bot.append(float((fb['future_g'] > 0.10).mean()))
        rr = g.dropna(subset=['fwd'])
        if len(rr) >= 30:
            kt, kb = rr.nlargest(k, 'score'), rr.nsmallest(k, 'score')
            ex = kt['fwd'].mean() - rr['fwd'].mean()
            r1.append((d, ex))
            years.setdefault(d.year, []).append(ex)
            r2.append(kt['fwd'].mean() - kb['fwd'].mean())
            r3.append(rr['score'].rank().corr(rr['fwd'].rank()))
    ex = [x for _, x in r1]
    early = [x for d, x in r1 if d < pd.Timestamp(SPLIT)]
    late = [x for d, x in r1 if d >= pd.Timestamp(SPLIT)]
    yearly = {y: statistics.fmean(v) for y, v in sorted(years.items())}
    r = dict(P1=dict(dates=len(p1), ic=_mean(p1), t=_t(p1)),
             P2=dict(top=_mean(hits_top), bottom=_mean(hits_bot)),
             R1=dict(dates=len(ex), excess=_mean(ex), t=_t(ex), early=_mean(early), late=_mean(late),
                     years_positive=sum(v > 0 for v in yearly.values()) / len(yearly) if yearly else None, by_year=yearly),
             R2=dict(spread=_mean(r2), t=_t(r2)), R3=dict(ic=_mean(r3), t=_t(r3)))
    r['prognosis_holds'] = bool(r['P1']['ic'] is not None and r['P1']['ic'] > IC_PASS and (r['P1']['t'] or 0) >= T_PASS)
    R1 = r['R1']
    r['returns_hold'] = bool(R1['excess'] is not None and R1['excess'] > 0 and (R1['t'] or 0) >= T_PASS
                             and (R1['years_positive'] or 0) >= SHARE_PASS and (R1['early'] or 0) > 0
                             and (R1['late'] or 0) > 0)
    return r


def study(frames, quarters, annual, tickers, today=None):
    cik_of = {s: c for c, s in tickers.items()}
    rows = []
    for sym, f in frames.items():
        w = wb.weekly(f, today)
        if len(w) < 60:
            continue
        cik = cik_of.get(sym)
        rows += panel_rows(sym, w, quarter_rows(quarters, cik), annual.get(cik), latest=True)
    panel = pd.DataFrame(rows)
    if panel.empty:
        return dict(schema='growth-quality-v1', stocks=0)
    for c in COMPONENTS:
        if c not in panel:
            panel[c] = np.nan
    panel['score'] = panel.groupby('date', group_keys=False).apply(lambda g: score(g[list(COMPONENTS)]))
    last = panel['date'].max()
    hist = panel[panel['date'] < last] if panel[panel['date'] == last]['fwd'].isna().all() else panel
    r = dict(schema='growth-quality-v1', stocks=int(panel['sym'].nunique()), dates=int(hist['date'].nunique()),
             first=str(hist['date'].min().date()), last=str(hist['date'].max().date()), **evaluate(hist))
    now = panel[panel['date'] == last].dropna(subset=['score']).sort_values('score', ascending=False)
    r['screen_date'] = str(last.date())
    r['screen'] = [dict(sym=x.sym, score=round(float(x.score), 3), close=x.close, g_med=x.g_med, g_hits=int(x.g_hits),
                        eps_pos=int(x.eps_pos), cash=None if pd.isna(x.cash) else float(x.cash),
                        dilution=None if pd.isna(x.dilution) else float(x.dilution),
                        margin=None if pd.isna(x.margin) else float(x.margin))
                   for x in now.head(40).itertuples()]
    r['screen_size'] = len(now)
    return r


# ---------------------------------------------------------------- report
def _p(x):
    return wb._p(x)


def _f(x, d=3):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:+.{d}f}'


def _tt(x):
    return '—' if x is None else f'{x:.1f}'


def report(r):
    if not r.get('stocks'):
        return '# Clean, steady growth score: back test\n\nNo data.\n'
    P1, P2, R1, R2, R3 = r['P1'], r['P2'], r['R1'], r['R2'], r['R3']
    pct = lambda x: '—' if x is None else f'{100 * x:.0f}%'
    lines = ['# Clean, steady growth score: back test', '',
             f"{r['stocks']} US stocks, {r['dates']} quarterly dates {r['first']} to {r['last']}. Score = mean rank of "
             'median sales growth, growth stability, quarters > 10%, quarters with positive EPS, cash conversion, '
             "dilution and operating-margin trend (all point in time). Survivorship: today's ticker map.", '',
             '## 1. Prognosis: does the company keep growing?', '',
             '| Test | Value | t | Rule | Holds |', '|---|---:|---:|---|---|',
             f"| P1 rank correlation with median sales growth of the next 4 quarters | {_f(P1['ic'])} | {_tt(P1['t'])} | "
             f"> {IC_PASS:.2f}, t >= 2 | {'yes' if r['prognosis_holds'] else 'no'} |", '',
             f"P2: still growing sales > 10% over the next four quarters: top fifth {pct(P2['top'])}, bottom fifth "
             f"{pct(P2['bottom'])}.", '',
             '## 2. Returns: do the shares beat the market? (13 weeks, vs all liquid stocks on the date)', '',
             '| Test | Value | t |', '|---|---:|---:|',
             f"| R1 top fifth excess | {_p(R1['excess'])} | {_tt(R1['t'])} |",
             f"| R2 top fifth minus bottom fifth | {_p(R2['spread'])} | {_tt(R2['t'])} |",
             f"| R3 rank correlation with the return | {_f(R3['ic'])} | {_tt(R3['t'])} |", '',
             f"R1 by period: 2012-2018 {_p(R1['early'])}, 2019-now {_p(R1['late'])}; years positive "
             f"{pct(R1['years_positive'])}. Returns rule (R1 > 0, t >= 2, >= 60% of years, both periods): "
             f"**{'holds' if r['returns_hold'] else 'does not hold'}**.", '',
             '| Year | R1 top-fifth excess |', '|---|---:|']
    lines += [f'| {y} | {_p(v)} |' for y, v in R1['by_year'].items()]
    lines += ['', '**Verdict:** prognosis ' + ('holds' if r['prognosis_holds'] else 'does not hold') + '; returns '
              + ('hold' if r['returns_hold'] else 'do not hold') + '.', '',
              f"## Screen on {r['screen_date']}: top 40 of {r['screen_size']} scored liquid stocks", '',
              '| # | Ticker | Score | Median sales growth (8 q) | Quarters > 10% | Quarters EPS > 0 | OCF / NI | '
              'Share change | Margin trend |', '|---:|---|---:|---:|---:|---:|---:|---:|---:|']
    for i, x in enumerate(r['screen'], 1):
        cash = '—' if x['cash'] is None else f"{x['cash']:.2f}"
        lines.append(f"| {i} | {x['sym']} | {x['score']:.3f} | {_p(x['g_med'])} | {x['g_hits']}/8 | {x['eps_pos']}/8 | "
                     f"{cash} | {_p(x['dilution'])} | {_p(x['margin'])} |")
    lines.append('')
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    get = lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2)
    quarters = gb.collect(get, range(gb.FIRST_YEAR, gb.LAST_YEAR + 1), fields=QUARTER_FIELDS)
    annual = collect_annual(get, range(gb.FIRST_YEAR, gb.LAST_YEAR + 1))
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= gb.MIN_QUARTER_REVENUE})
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
    print(f"coverage: {r['coverage']}")


if __name__ == '__main__':
    main()
