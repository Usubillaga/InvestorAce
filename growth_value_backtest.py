"""Steady growth score + InvestorAce-style valuation (user's request, 8 Dec 2026: combine the clean-growth score with
"the InvestorAce buy price reached"). Research only: no label, score or trading rule reads this.

The InvestorAce buy price exists only since autumn 2026 and only for the universe, so it cannot be rebuilt for 2012-2026.
Its core is the valuation cash flow of AGENTS.md: free cash flow minus stock-based compensation, over market value.
This study uses that yield, point in time, as the stand-in; an unreported SBC is not estimated (nothing deducted).

Population and score: as growth_quality_backtest.py (liquid US stocks, quarterly dates from 2012, the seven-component
steady-growth score). Valuation: (operating cash flow - capex - SBC) of the latest usable calendar year (90 days after
year end) / market value (split-undone close x diluted shares of that year). Returns: dividend-adjusted, 13 weeks,
minus the mean of all liquid stocks on the date.

Groups per date, fixed before the run:
  VALUE   cash yield > 0 and in the top third of the scored stocks
  GROWTH  score in the top fifth
  COMBO   both
Pass rules (the combination is called useful only if all hold):
  a  COMBO excess > 0 with t >= 2.0 across dates, positive in >= 60% of the years
  b  COMBO excess positive in 2012-2018 and in 2019-now
  c  COMBO minus VALUE per date > 0 (the growth score adds something to cheapness), t reported
Survivorship: today's ticker map.
"""
import json
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import growth_base_backtest as gb
import growth_persistence_backtest as gp
import growth_quality_backtest as gq
import owner_earnings_backtest as ob
import weinstein_backtest as wb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'growth_value.json'
OUT_MD = ROOT / 'backtests' / 'growth_value.md'
VALUE_SHARE = 1 / 3
GROUPS = ('COMBO', 'VALUE', 'GROWTH')
EXTRA_ANNUAL = {'capex': ('PaymentsToAcquirePropertyPlantAndEquipment',),
                'sbc': ('ShareBasedCompensation', 'AllocatedShareBasedCompensationExpense')}


def collect_annual(get_frame, years):
    out = gq.collect_annual(get_frame, years)
    for y in years:
        for field, tags in EXTRA_ANNUAL.items():
            for tag in tags:
                for cik, v in ob.frame_values(get_frame(tag, 'USD', f'CY{y}')).items():
                    out.setdefault(cik, {}).setdefault(y, {}).setdefault(field, v)
    return out


def cash_yield(annual, day, raw_close):
    """(FCF - SBC) / market value from the latest calendar year usable at `day`; None if inputs are missing."""
    years = [y for y in sorted(annual or {}) if pd.Timestamp(y, 12, 31) + pd.Timedelta(days=gq.ANNUAL_LAG_DAYS) <= day]
    if not years or (day - pd.Timestamp(years[-1], 12, 31)).days > 500:
        return None
    a = annual[years[-1]]
    if a.get('ocf') is None or a.get('capex') is None or not a.get('shares') or not raw_close > 0:
        return None
    return (a['ocf'] - abs(a['capex']) - abs(a.get('sbc') or 0.0)) / (raw_close * a['shares'])


def panel_rows(sym, f, rows, annual, today=None):
    """f: daily Close (split-adjusted), Adj Close, Volume, Stock Splits."""
    w = wb.weekly(f.assign(Open=f['Close'], High=f['Close'], Low=f['Close'])[
        ['Open', 'High', 'Low', 'Close', 'Volume']], today)
    if len(w) < 60:
        return []
    adj = f['Adj Close'].resample('W-FRI').last().reindex(w.index)
    p = gb.price_flags(w)
    fwd = (adj.shift(-gq.HZ) / adj - 1).to_numpy()
    mask = gp.sample_mask(w.index) & (w.index >= pd.Timestamp(gq.START)) & p['liquid'] & ~np.isnan(fwd)
    out = []
    for i in np.flatnonzero(mask):
        day = w.index[i]
        x = gq.components(rows, annual, day)
        if x is None:
            continue
        last = f.index[f.index <= day][-1]
        raw = ob.raw_price(f['Close'], f['Stock Splits'], last)
        out.append(dict(date=day, sym=sym, fwd=float(fwd[i]), cy=cash_yield(annual, day, raw), **x))
    return out


def groups(g):
    """Boolean masks of the three groups on one date's scored frame."""
    k = max(1, int(len(g) * gq.QUINTILE))
    growth = g.index.isin(g.nlargest(k, 'score').index)
    cy = g['cy']
    cut = cy.quantile(1 - VALUE_SHARE) if cy.notna().sum() >= 30 else np.inf
    value = (cy > 0) & (cy >= cut)
    return dict(GROWTH=growth, VALUE=value.to_numpy(), COMBO=growth & value.to_numpy())


def evaluate(panel):
    per = {k: [] for k in GROUPS}
    names = {k: [] for k in GROUPS}
    diff = []
    for d, g in panel.groupby('date'):
        g = g.dropna(subset=['score'])
        if len(g) < 30:
            continue
        base = g['fwd'].mean()
        m = groups(g)
        vals = {}
        for k in GROUPS:
            sel = g[m[k]]
            names[k].append(len(sel))
            if len(sel) >= 3:
                vals[k] = sel['fwd'].mean() - base
                per[k].append((d, vals[k]))
        if 'COMBO' in vals and 'VALUE' in vals:
            diff.append(vals['COMBO'] - vals['VALUE'])
    out = {}
    split = pd.Timestamp(gq.SPLIT)
    for k in GROUPS:
        xs = [x for _, x in per[k]]
        years = {}
        for d, x in per[k]:
            years.setdefault(d.year, []).append(x)
        yearly = {y: statistics.fmean(v) for y, v in sorted(years.items())}
        out[k] = dict(dates=len(xs), names=statistics.fmean(names[k]) if names[k] else 0, excess=gq._mean(xs),
                      t=gq._t(xs), early=gq._mean([x for d, x in per[k] if d < split]),
                      late=gq._mean([x for d, x in per[k] if d >= split]),
                      years_positive=sum(v > 0 for v in yearly.values()) / len(yearly) if yearly else None,
                      by_year=yearly)
    out['combo_minus_value'] = dict(dates=len(diff), mean=gq._mean(diff), t=gq._t(diff))
    c = out['COMBO']
    checks = dict(a=bool(c['excess'] is not None and c['excess'] > 0 and (c['t'] or 0) >= gq.T_PASS
                         and (c['years_positive'] or 0) >= gq.SHARE_PASS),
                  b=bool((c['early'] or 0) > 0 and (c['late'] or 0) > 0),
                  c=bool((out['combo_minus_value']['mean'] or 0) > 0))
    out['checks'] = checks
    out['useful'] = all(checks.values())
    return out


def study(frames, quarters, annual, tickers, today=None):
    cik_of = {s: c for c, s in tickers.items()}
    rows = []
    for sym, f in frames.items():
        cik = cik_of.get(sym)
        rows += panel_rows(sym, f, gq.quarter_rows(quarters, cik), annual.get(cik), today)
    panel = pd.DataFrame(rows)
    if panel.empty:
        return dict(schema='growth-value-v1', stocks=0)
    for c in gq.COMPONENTS:
        if c not in panel:
            panel[c] = np.nan
    panel['score'] = panel.groupby('date', group_keys=False).apply(lambda g: gq.score(g[list(gq.COMPONENTS)]))
    r = dict(schema='growth-value-v1', stocks=int(panel['sym'].nunique()), dates=int(panel['date'].nunique()),
             first=str(panel['date'].min().date()), last=str(panel['date'].max().date()),
             yield_coverage=float(panel['cy'].notna().mean()), **evaluate(panel))
    return r


def report(r):
    if not r.get('stocks'):
        return '# Steady growth + valuation: back test\n\nNo data.\n'
    p, tt = wb._p, gq._tt
    pct = lambda x: '—' if x is None else f'{100 * x:.0f}%'
    lines = ['# Steady growth + valuation: back test', '',
             f"{r['stocks']} US stocks, {r['dates']} quarterly dates {r['first']} to {r['last']}. VALUE = (FCF - SBC) / "
             'market value in the top third and positive (the InvestorAce valuation cash flow, as a stand-in for the '
             "buy price, which cannot be rebuilt historically); GROWTH = steady-growth score in the top fifth; COMBO = "
             f"both. Excess = 13-week return minus all liquid stocks on the date. Cash yield available for "
             f"{pct(r['yield_coverage'])} of stock-dates. Survivorship: today's ticker map.", '',
             '| Group | Mean names | Excess 13 w | t | 2012-2018 | 2019-now | Years positive |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for k in GROUPS:
        x = r[k]
        lines.append(f"| {k} | {x['names']:.0f} | {p(x['excess'])} | {tt(x['t'])} | {p(x['early'])} | {p(x['late'])} | "
                     f"{pct(x['years_positive'])} |")
    cm = r['combo_minus_value']
    lines += ['', f"COMBO minus VALUE per date: {p(cm['mean'])}, t {tt(cm['t'])}, {cm['dates']} dates.", '',
              '| Year | COMBO | VALUE | GROWTH |', '|---|---:|---:|---:|']
    for y in sorted(set(r['COMBO']['by_year']) | set(r['VALUE']['by_year'])):
        lines.append(f"| {y} | {p(r['COMBO']['by_year'].get(y))} | {p(r['VALUE']['by_year'].get(y))} | "
                     f"{p(r['GROWTH']['by_year'].get(y))} |")
    names = dict(a='COMBO excess > 0, t >= 2, >= 60% of years', b='COMBO positive in both periods',
                 c='COMBO beats VALUE alone')
    lines += ['', '## Decision', '', '| Rule | Holds |', '|---|---|'] + [
        f"| {k}: {names[k]} | {'yes' if v else 'no'} |" for k, v in r['checks'].items()]
    lines += ['', '**Verdict:** ' + ('the combination is useful.' if r['useful'] else 'the combination does not pass.'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    get = lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2)
    quarters = gb.collect(get, range(gb.FIRST_YEAR, gb.LAST_YEAR + 1), fields=gq.QUARTER_FIELDS)
    annual = collect_annual(get, range(gb.FIRST_YEAR, gb.LAST_YEAR + 1))
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= gb.MIN_QUARTER_REVENUE})
    frames = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start='2010-06-01', auto_adjust=False, actions=True, progress=False, threads=True,
                          group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Close', 'Adj Close', 'Volume', 'Stock Splits']].dropna(subset=['Close', 'Adj Close']).copy()
                fr['Stock Splits'] = fr['Stock Splits'].fillna(0.0)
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
