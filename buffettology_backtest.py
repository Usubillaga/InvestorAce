"""Buffettology evaluator as a ranking signal (user's request, 8 Dec 2026, from a 'Buffettology Stock Evaluator'
spreadsheet). Research only: no label, score or trading rule reads this.

The sheet's model, ported exactly (see `expected_return`):
  retained growth g = average ROE x (1 - payout)
  net income year k = ROE x equity x (1 + g)^(k-1), k = 1..10
  after-tax dividends = net income x payout x (1 - income tax), compounded to year 10 at a short rate
  year-10 market value = year-10 net income x average of the low and high P/E, capital-gains tax on the gain
  answer = after-tax annual compound return of today's market value over 10 years

Question: would ranking stocks on that expected return have picked better stocks than InvestorAce's free-cash-flow
yield, alone or combined with it?

Data, point in time as far as the sources allow (same pipeline as owner_earnings_backtest.py):
  - SEC XBRL frames per calendar year: net income, common dividends paid, revenue, diluted shares, operating cash flow,
    capex; stockholders' equity at the year end. US filers with revenue >= $2bn.
  - ROE of a year = net income / equity at the start of that year; "10 yr avg ROE" = mean over the last up to 10 years
    (at least 5), payout = dividends / net income of the latest year, clipped to [0, 1]; a missing dividend tag
    counts as no dividend.
  - P/E band: market value at each past July rebalance / that year's net income, positive values only, last up to 10
    (at least 3); low = minimum, high = maximum.
  - Prices: Yahoo daily closes with splits, first trading day of July of the following year, hold 12 months.
  - Sheet parameters: income tax 28%, capital gains 20% (the sheet's), short rate 3%.
  - A company with equity <= 0 or average ROE <= 0 has no answer (the sheet breaks there) and is left out for every
    variant alike; the share left out is reported.

Variants ranked each year (higher = better):
  fcf        (OCF - capex) / market value              (InvestorAce today)
  buffett    the sheet's after-tax 10-year return
  combo      mean of the two percentile ranks

Pass rules, fixed before the run (rebalances July 2013 - July 2025), the same as the owner-earnings test:
  a variant is added to the model only if (1) its yearly Spearman IC with the next 12 months' return beats FCF's
  with mean difference > 0 and t >= 2.0, AND (2) its top fifth beats FCF's top fifth in >= 60% of the years.
  The 36-month IC is reported too, but it decides nothing (overlapping windows overstate t).

Caveats: survivorship (today's ticker map), mostly December fiscal years, P/E band from at most the years since 2010.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import owner_earnings_backtest as ob

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'buffettology.json'
OUT_MD = ROOT / 'backtests' / 'buffettology.md'
FIRST_YEAR, LAST_YEAR = 2009, 2024
MIN_REVENUE = 2e9
T_PASS, SHARE_PASS, QUINTILE = 2.0, 0.6, 0.2
MIN_ROE_YEARS, MIN_PE_YEARS, LOOKBACK = 5, 3, 10
TAX, CGT, SHORT_RATE = 0.28, 0.20, 0.03
VARIANTS = ('fcf', 'buffett', 'combo')
LABELS = {'fcf': 'FCF yield (InvestorAce today)', 'buffett': 'Buffettology 10-yr after-tax return',
          'combo': 'Mean rank of FCF yield and Buffettology'}
TAGS = {
    'ni': ('NetIncomeLoss', 'ProfitLoss'),
    'div': ('PaymentsOfDividendsCommonStock', 'PaymentsOfDividends'),
    'ocf': ('NetCashProvidedByUsedInOperatingActivities',),
    'capex': ('PaymentsToAcquirePropertyPlantAndEquipment',),
    'revenue': ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet'),
    'shares': ('WeightedAverageNumberOfDilutedSharesOutstanding',),
}
INSTANT = {'equity': ('StockholdersEquity',)}


def expected_return(roe, payout, equity, mcap, pe_low, pe_high, rate=SHORT_RATE, tax=TAX, cgt=CGT, years=10):
    """The spreadsheet's 'After-Tax Annual Compound Rate of Return' at the average P/E (cell D31)."""
    if not (equity > 0 and mcap > 0 and roe > 0 and pe_low > 0 and pe_high > 0):
        return None
    payout = min(1.0, max(0.0, payout))
    g = roe * (1 - payout)
    ni = [roe * equity * (1 + g) ** k for k in range(years)]
    pool = sum(n * payout * (1 - tax) * (1 + rate) ** (years - 1 - k) for k, n in enumerate(ni))
    future = ni[-1] * (pe_low + pe_high) / 2
    total = pool + (future - mcap) * (1 - cgt) + mcap
    return (total / mcap) ** (1 / years) - 1 if total > 0 else None


def collect(get_frame, years):
    data = {}
    for y in years:
        rows = {}
        for field, tags in TAGS.items():
            unit = 'shares' if field == 'shares' else 'USD'
            for tag in tags:
                for cik, v in ob.frame_values(get_frame(tag, unit, f'CY{y}')).items():
                    rows.setdefault(cik, {}).setdefault(field, v)
        for field, tags in INSTANT.items():
            for tag in tags:
                for cik, v in ob.frame_values(get_frame(tag, 'USD', f'CY{y}Q4I')).items():
                    rows.setdefault(cik, {}).setdefault(field, v)
        data[y] = rows
    return data


def inputs(fundamentals, cik, year, pe_history):
    """Sheet inputs known at the July rebalance after `year`, or None."""
    row = fundamentals.get(year, {}).get(cik) or {}
    equity, ni = row.get('equity'), row.get('ni')
    if equity is None or ni is None:
        return None
    roes = []
    for y in range(year - LOOKBACK + 1, year + 1):
        r, start = fundamentals.get(y, {}).get(cik) or {}, (fundamentals.get(y - 1, {}).get(cik) or {}).get('equity')
        if r.get('ni') is not None and start and start > 0:
            roes.append(r['ni'] / start)
    pes = [p for y, p in sorted(pe_history.items()) if year - LOOKBACK < y <= year and p > 0]
    if len(roes) < MIN_ROE_YEARS or len(pes) < MIN_PE_YEARS:
        return None
    payout = abs(row.get('div') or 0.0) / ni if ni > 0 else 1.0
    return dict(roe=statistics.fmean(roes), payout=payout, equity=equity, pe_low=min(pes), pe_high=max(pes))


def study(fundamentals, prices, tickers):
    years, left_out = {}, {}
    pe = {}                                                    # {cik: {year: P/E at the rebalance after it}}
    for y in sorted(fundamentals):
        rows, eligible, broken = [], 0, 0
        for cik, row in fundamentals[y].items():
            sym = tickers.get(cik)
            f = prices.get(sym)
            if f is None or (row.get('revenue') or 0) < MIN_REVENUE or not row.get('shares'):
                continue
            idx = f['Adj Close'].dropna().index
            d0, d1, d3 = ob.rebalance_day(idx, y + 1), ob.rebalance_day(idx, y + 2), ob.rebalance_day(idx, y + 4)
            if d0 is None:
                continue
            mcap = ob.raw_price(f['Close'], f['Stock Splits'], d0) * row['shares']
            if not mcap > 0:
                continue
            if row.get('ni') and row['ni'] > 0:
                pe.setdefault(cik, {})[y] = mcap / row['ni']
            if d1 is None or (d1 - d0).days > 380 or row.get('ocf') is None or row.get('capex') is None:
                continue
            fwd = f['Adj Close'].loc[d1] / f['Adj Close'].loc[d0] - 1
            if not math.isfinite(fwd):
                continue
            x = inputs(fundamentals, cik, y, pe.get(cik, {}))
            if x is None:
                continue
            eligible += 1
            b = expected_return(mcap=mcap, **x)
            if b is None:
                broken += 1
                continue
            fwd3 = None
            if d3 is not None and (d3 - d0).days < 1110:
                fwd3 = float(f['Adj Close'].loc[d3] / f['Adj Close'].loc[d0] - 1)
            rows.append(dict(fcf=(row['ocf'] - abs(row['capex'])) / mcap, buffett=b, fwd=float(fwd), fwd3=fwd3))
        if len(rows) >= 30:
            df = pd.DataFrame(rows)
            df['combo'] = (df['fcf'].rank(pct=True) + df['buffett'].rank(pct=True)) / 2
            k = max(1, int(len(df) * QUINTILE))
            r = dict(n=len(df), mean=float(df['fwd'].mean()))
            three = df.dropna(subset=['fwd3'])
            for v in VARIANTS:
                top = df.nlargest(k, v)
                r[v] = dict(ic=ob.spearman(df[v], df['fwd']), top=float(top['fwd'].mean() - df['fwd'].mean()),
                            ic36=ob.spearman(three[v], three['fwd3']) if len(three) >= 30 else None)
            r['median_buffett'] = float(df['buffett'].median())
            years[y + 1] = r
            left_out[y + 1] = broken / eligible if eligible else None
    summary = {}
    for v in VARIANTS[1:]:
        diff = [r[v]['ic'] - r['fcf']['ic'] for r in years.values() if r[v]['ic'] is not None and r['fcf']['ic'] is not None]
        tops = [r[v]['top'] > r['fcf']['top'] for r in years.values()]
        t = None
        if len(diff) >= 3 and statistics.stdev(diff) > 0:
            t = statistics.fmean(diff) / (statistics.stdev(diff) / math.sqrt(len(diff)))
        s = dict(years=len(diff), ic_diff=statistics.fmean(diff) if diff else None, t=t,
                 top_better=sum(tops) / len(tops) if tops else None)
        s['passes'] = bool(diff and s['ic_diff'] > 0 and (t or 0) >= T_PASS and s['top_better'] >= SHARE_PASS)
        summary[v] = s

    def avg(v, key):
        xs = [r[v][key] for r in years.values() if r[v][key] is not None]
        return statistics.fmean(xs) if xs else None
    means = {v: dict(ic=avg(v, 'ic'), top=avg(v, 'top'), ic36=avg(v, 'ic36')) for v in VARIANTS}
    return dict(schema='buffettology-v1', years=years, summary=summary, means=means, left_out=left_out)


def report(r):
    f, p = ob._f, ob._p
    lines = ['# Buffettology evaluator vs free-cash-flow yield: back test', '',
             'US filers with revenue >= $2bn, SEC XBRL frames, rebalance each July on the previous calendar year. '
             'IC = Spearman rank correlation with the next 12 months (36 months shown, not decisive); top fifth = '
             "mean 12-month return of the best-ranked fifth minus the year's average. Survivorship: today's ticker map.",
             '', '## Averages over all rebalances', '', '| Ranking | Mean IC 12m | Top fifth vs average | Mean IC 36m |',
             '|---|---:|---:|---:|']
    for v in VARIANTS:
        m = r['means'][v]
        lines.append(f"| {LABELS[v]} | {f(m['ic'])} | {p(m['top'])} | {f(m['ic36'])} |")
    lines += ['', '## Decision (against FCF yield)', '',
              '| Variant | Years | IC minus FCF IC | t | Top fifth beats FCF top fifth | Passes |', '|---|---:|---:|---:|---:|---|']
    for v, s in r['summary'].items():
        better = '—' if s['top_better'] is None else f"{100 * s['top_better']:.0f}%"
        lines.append(f"| {LABELS[v]} | {s['years']} | {f(s['ic_diff'])} | {f(s['t'], 1)} | {better} | "
                     f"{'yes' if s['passes'] else 'no'} |")
    lines += ['', '## By year', '', '| Rebalance | Stocks | Left out (equity or ROE <= 0) | Median Buffett return | '
              'FCF IC | Buffett IC | Combo IC | FCF top | Buffett top | Combo top |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for y, x in sorted(r['years'].items()):
        lo = r['left_out'].get(y)
        lines.append(f"| {y} | {x['n']} | {'—' if lo is None else f'{100 * lo:.0f}%'} | {p(x['median_buffett'])} | "
                     f"{f(x['fcf']['ic'])} | {f(x['buffett']['ic'])} | {f(x['combo']['ic'])} | {p(x['fcf']['top'])} | "
                     f"{p(x['buffett']['top'])} | {p(x['combo']['top'])} |")
    ok = [LABELS[v] for v, s in r['summary'].items() if s['passes']]
    lines += ['', '**Verdict:** ' + ('passes: ' + '; '.join(ok) + '. A shadow field in the build is the next step.'
                                     if ok else 'the Buffettology return does not beat the FCF yield, alone or combined; '
                                     'InvestorAce does not add it.'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    fundamentals = collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
                           range(FIRST_YEAR - 1, LAST_YEAR + 1))
    wanted = sorted({tickers[c] for rows in fundamentals.values() for c, row in rows.items()
                     if c in tickers and (row.get('revenue') or 0) >= MIN_REVENUE})
    prices = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start=f'{FIRST_YEAR + 1}-06-01', auto_adjust=False, actions=True, progress=False,
                          threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Close', 'Adj Close', 'Stock Splits']].copy()
                fr['Stock Splits'] = fr['Stock Splits'].fillna(0.0)
                if fr['Adj Close'].notna().sum() > 250:
                    prices[s] = fr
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
