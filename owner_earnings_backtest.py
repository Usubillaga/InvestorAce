"""Owner earnings vs free cash flow as a valuation input (user's request, 6 Dec 2026, from a Hershey DCF that subtracts
only maintenance capex). Research only: no label, score or trading rule reads this.

Question: InvestorAce values a company on free cash flow = operating cash flow minus ALL capex, which treats growth
investment as a cost. Would ranking on owner earnings (operating cash flow minus MAINTENANCE capex only) have
picked better stocks?

Data, all point in time as far as the sources allow:
  - SEC XBRL frames (one call per tag and calendar year; annual periods aligned to the calendar year, so mostly
    December fiscal years): operating cash flow, capex, depreciation (or D&A minus intangible amortisation),
    revenue, net PP&E and diluted shares. US filers with revenue >= $2bn that year.
  - Yahoo daily prices with splits: market value at the rebalance = split-adjusted close x the splits after that day
    x the SEC share count; returns from dividend-adjusted closes.
  - Rebalance on the first trading day of July of the following year, after every 10-K for a December year is due
    (large filers 60 days, others 90); hold 12 months.

Yields compared, each = cash flow / market value:
  fcf        operating cash flow - capex                            (what InvestorAce uses)
  owner_dep  operating cash flow - min(capex, depreciation)         (the Hershey sheet's method; depreciation only,
                                                                     because amortisation of acquired intangibles is
                                                                     not capex)
  owner_gw   operating cash flow - maintenance capex, where growth capex = (PP&E / revenue of the prior year) x
             revenue growth (Greenwald), maintenance kept within [0, capex]

Pass rules, fixed before the run (rebalances July 2010 - July 2025):
  An owner variant replaces FCF only if (1) its rank correlation with the next 12 months' return (Spearman IC)
  beats FCF's: mean yearly difference > 0 with t >= 2.0 across years, AND (2) its top fifth beats FCF's top fifth in
  at least 60% of the years.

Caveats: the ticker map is today's (SEC company_tickers_exchange), so companies that were delisted or acquired have no
price and drop out (survivorship), for all three yields alike; non-December fiscal years are mostly missing.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'owner_earnings.json'
OUT_MD = ROOT / 'backtests' / 'owner_earnings.md'
FIRST_YEAR, LAST_YEAR = 2009, 2024           # fiscal (calendar) years; rebalance in July of the next year
MIN_REVENUE = 2e9
T_PASS = 2.0
SHARE_PASS = 0.6
QUINTILE = 0.2
VARIANTS = ('fcf', 'owner_dep', 'owner_gw')
LABELS = {'fcf': 'FCF = OCF - all capex (InvestorAce today)', 'owner_dep': 'OCF - min(capex, depreciation)',
          'owner_gw': 'OCF - maintenance capex (Greenwald)'}
TAGS = {
    'ocf': ('NetCashProvidedByUsedInOperatingActivities', 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'),
    'capex': ('PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets'),
    'dep': ('Depreciation',),
    'dda': ('DepreciationDepletionAndAmortization', 'DepreciationAndAmortization', 'DepreciationAmortizationAndAccretionNet'),
    'amort': ('AmortizationOfIntangibleAssets',),
    'revenue': ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet'),
    'shares': ('WeightedAverageNumberOfDilutedSharesOutstanding',),
}
INSTANT = {'ppe': ('PropertyPlantAndEquipmentNet',)}


# ---------------------------------------------------------------- fundamentals
def frame_values(payload):
    """SEC frame -> {cik: value}; the first fact per CIK wins (frames hold one per company)."""
    out = {}
    for item in (payload or {}).get('data') or []:
        try:
            cik, val = int(item['cik']), float(item['val'])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(val):
            out.setdefault(cik, val)
    return out


def collect(get_frame, years):
    """{year: {cik: {field: value}}} from frames; get_frame(tag, unit, period) -> payload or None."""
    data = {}
    for y in years:
        rows = {}
        for field, tags in TAGS.items():
            unit = 'shares' if field == 'shares' else 'USD'
            for tag in tags:                                  # earlier tags take priority
                for cik, v in frame_values(get_frame(tag, unit, f'CY{y}')).items():
                    rows.setdefault(cik, {}).setdefault(field, v)
        for field, tags in INSTANT.items():
            for tag in tags:
                for cik, v in frame_values(get_frame(tag, 'USD', f'CY{y}Q4I')).items():
                    rows.setdefault(cik, {}).setdefault(field, v)
        data[y] = rows
    return data


def depreciation(row):
    if row.get('dep') is not None:
        return row['dep']
    if row.get('dda') is not None:
        return row['dda'] - (row.get('amort') or 0.0)
    return None


def cash_flows(row, prior):
    """{variant: cash flow} for one company-year, or None when an input is missing."""
    ocf, capex, rev = row.get('ocf'), row.get('capex'), row.get('revenue')
    dep = depreciation(row)
    if ocf is None or capex is None or rev is None or dep is None or not prior:
        return None
    capex = abs(capex)
    rev0, ppe0 = prior.get('revenue'), prior.get('ppe')
    if not rev0 or rev0 <= 0 or ppe0 is None or ppe0 < 0:
        return None
    growth_capex = ppe0 / rev0 * max(0.0, rev - rev0)
    maint_gw = min(capex, max(0.0, capex - growth_capex))
    return dict(fcf=ocf - capex, owner_dep=ocf - min(capex, max(0.0, dep)), owner_gw=ocf - maint_gw)


# ---------------------------------------------------------------- prices
def rebalance_day(index, year):
    after = index[index >= pd.Timestamp(year, 7, 1)]
    return after[0] if len(after) else None


def raw_price(close, splits, day):
    """Price as traded that day: split-adjusted close x every split ratio after it."""
    later = splits[(splits.index > day) & (splits > 0)]
    return float(close.loc[day] * later.prod()) if len(later) else float(close.loc[day])


# ---------------------------------------------------------------- study
def spearman(a, b):
    ra, rb = pd.Series(a).rank(), pd.Series(b).rank()
    return float(np.corrcoef(ra, rb)[0, 1]) if len(ra) > 2 and ra.std() > 0 and rb.std() > 0 else None


def year_result(rows):
    """rows: [(yields{variant: y}, forward return)] -> per-variant IC and top-fifth excess over the year's mean."""
    fwd = np.array([r[1] for r in rows])
    out = dict(n=len(rows), mean=float(fwd.mean()))
    k = max(1, int(len(rows) * QUINTILE))
    for v in VARIANTS:
        y = np.array([r[0][v] for r in rows])
        top = np.argsort(-y)[:k]
        out[v] = dict(ic=spearman(y, fwd), top=float(fwd[top].mean() - fwd.mean()))
    return out


def study(fundamentals, prices, tickers):
    """fundamentals {year: {cik: row}}, prices {symbol: DataFrame(Close, Adj Close, Stock Splits)},
    tickers {cik: symbol}."""
    years = {}
    for y in sorted(fundamentals):
        if y - 1 not in fundamentals:
            continue
        rows = []
        for cik, row in fundamentals[y].items():
            sym = tickers.get(cik)
            f = prices.get(sym)
            if f is None or (row.get('revenue') or 0) < MIN_REVENUE or not row.get('shares'):
                continue
            cf = cash_flows(row, fundamentals[y - 1].get(cik))
            if cf is None:
                continue
            idx = f['Adj Close'].dropna().index
            d0 = rebalance_day(idx, y + 1)
            d1 = rebalance_day(idx, y + 2)
            if d0 is None or d1 is None or (d1 - d0).days > 380:
                continue
            mcap = raw_price(f['Close'], f['Stock Splits'], d0) * row['shares']
            if not mcap > 0:
                continue
            fwd = f['Adj Close'].loc[d1] / f['Adj Close'].loc[d0] - 1
            if not math.isfinite(fwd):
                continue
            rows.append(({v: cf[v] / mcap for v in VARIANTS}, float(fwd), cf))
        if len(rows) >= 30:
            r = year_result([(a, b) for a, b, _ in rows])
            r['changed'] = sum(c['owner_gw'] != c['fcf'] for _, _, c in rows) / len(rows)
            years[y + 1] = r
    summary = {}
    for v in VARIANTS[1:]:
        diff = [r[v]['ic'] - r['fcf']['ic'] for r in years.values() if r[v]['ic'] is not None and r['fcf']['ic'] is not None]
        tops = [r[v]['top'] > r['fcf']['top'] for r in years.values()]
        t = None
        if len(diff) >= 3 and statistics.stdev(diff) > 0:
            t = statistics.fmean(diff) / (statistics.stdev(diff) / math.sqrt(len(diff)))
        summary[v] = dict(years=len(diff), ic_diff=statistics.fmean(diff) if diff else None, t=t,
                          top_better=sum(tops) / len(tops) if tops else None)
        summary[v]['passes'] = bool(diff and summary[v]['ic_diff'] > 0 and (t or 0) >= T_PASS
                                    and summary[v]['top_better'] >= SHARE_PASS)
    means = {v: dict(ic=statistics.fmean([r[v]['ic'] for r in years.values() if r[v]['ic'] is not None] or [float('nan')]),
                     top=statistics.fmean([r[v]['top'] for r in years.values()] or [float('nan')])) for v in VARIANTS}
    return dict(schema='owner-earnings-v1', years=years, summary=summary, means=means)


def _p(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.2f}%'


def _f(x, d=3):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:+.{d}f}'


def report(r):
    lines = ['# Owner earnings vs free cash flow: back test', '',
             'US filers with revenue >= $2bn, SEC XBRL frames, rebalance each July on the previous calendar year, '
             '12-month total return. IC = Spearman rank correlation of the yield with that return; top fifth = '
             "mean return of the highest-yield fifth minus the year's average. Survivorship: today's ticker map.", '',
             '## Averages over all rebalances', '', '| Yield | Mean IC | Top fifth vs average |', '|---|---:|---:|']
    for v in VARIANTS:
        lines.append(f"| {LABELS[v]} | {_f(r['means'][v]['ic'])} | {_p(r['means'][v]['top'])} |")
    lines += ['', '## Decision (against FCF)', '',
              '| Variant | Years | IC minus FCF IC | t | Top fifth beats FCF top fifth | Passes |', '|---|---:|---:|---:|---:|---|']
    for v, s in r['summary'].items():
        better = '—' if s['top_better'] is None else f"{100 * s['top_better']:.0f}%"
        lines.append(f"| {LABELS[v]} | {s['years']} | {_f(s['ic_diff'])} | {_f(s['t'], 1)} | {better} | "
                     f"{'yes' if s['passes'] else 'no'} |")
    lines += ['', '## By year', '', '| Rebalance | Stocks | Changed by Greenwald | FCF IC | Dep IC | Greenwald IC | '
              'FCF top | Dep top | Greenwald top |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for y, x in sorted(r['years'].items()):
        lines.append(f"| {y} | {x['n']} | {100 * x['changed']:.0f}% | {_f(x['fcf']['ic'])} | {_f(x['owner_dep']['ic'])} | "
                     f"{_f(x['owner_gw']['ic'])} | {_p(x['fcf']['top'])} | {_p(x['owner_dep']['top'])} | "
                     f"{_p(x['owner_gw']['top'])} |")
    ok = [LABELS[v] for v, s in r['summary'].items() if s['passes']]
    lines += ['', '**Verdict:** ' + ('passes: ' + '; '.join(ok) + '. A shadow valuation in the build is the next step.'
                                     if ok else 'no owner-earnings variant beats free cash flow; InvestorAce keeps FCF.'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    years = range(FIRST_YEAR - 1, LAST_YEAR + 1)
    fundamentals = collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2), years)
    wanted = sorted({tickers[c] for y, rows in fundamentals.items() for c, row in rows.items()
                     if c in tickers and (row.get('revenue') or 0) >= MIN_REVENUE})
    prices = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start=f'{FIRST_YEAR + 1}-06-01', auto_adjust=False, actions=True, progress=False,
                          threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                f = raw[s][['Close', 'Adj Close', 'Stock Splits']].copy()
                f['Stock Splits'] = f['Stock Splits'].fillna(0.0)
                if f['Adj Close'].notna().sum() > 250:
                    prices[s] = f
    r = study(fundamentals, prices, tickers)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(prices))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))
    print(f"coverage: {r['coverage']}")


if __name__ == '__main__':
    main()
