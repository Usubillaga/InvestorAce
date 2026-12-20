"""EPV growth-capex deduction: back test (owner question, 20 Dec 2026, from the SSD review). Research only: EPV is a
diagnostic and never enters the score; this study decides only how epv.py should treat capex.

Question: epv.py subtracts the average (capex - D&A) of up to five years from after-tax EBIT, so every dollar of capex
above D&A is treated as a cost of standing still. Greenwald's EPV subtracts only MAINTENANCE capex; growth capex is
an investment, not a cost of today's earnings. Would an EPV that deducts less have ranked stocks better?

Data (same sources and point-in-time rules as owner_earnings_backtest.py):
  - SEC XBRL frames per tag and calendar year: operating income, capex, D&A, revenue, diluted shares; at year end
    net PP&E, long-term debt and cash. US filers with revenue >= $2bn in the scoring year.
  - Yahoo prices with splits; rebalance on the first trading day of July of the following year; hold 12 months.

Earnings power, each as a yield on enterprise value (market value + long-term debt - cash; a missing debt or cash
figure counts as 0 for every variant alike). Tax is a flat 25% for all companies, so only the capex treatment
differs between variants:
  now        0.75 x avg EBIT (3 years) - avg(capex - D&A) (5 years)     (epv.py today: all capex is maintenance)
  none       0.75 x avg EBIT                                             (D&A stands in for maintenance capex)
  greenwald  0.75 x avg EBIT - avg(maintenance capex - D&A), maintenance = capex - (prior PP&E / prior revenue) x
             revenue growth, kept within [0, capex]

Pass rules, fixed before the run (rebalances July 2012 - July 2025): a variant replaces 'now' only if
  (1) its yearly Spearman IC minus the 'now' IC has mean > 0 with t >= 2.0,
  (2) its top fifth beats the 'now' top fifth in at least 60% of the years, and
  (3) the mean IC difference is positive in both halves (2012-2018 and 2019-2025).
Caveats: today's ticker map (survivorship, equal for all variants); mostly December fiscal years; flat tax.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np

import owner_earnings_backtest as ob

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'epv_capex.json'
OUT_MD = ROOT / 'backtests' / 'epv_capex.md'
FIRST_YEAR, LAST_YEAR = 2011, 2024           # scoring years; rebalance in July of the next year
HISTORY = 5                                  # years of capex history, as epv.py
EBIT_YEARS = 3
TAX = 0.25
MIN_REVENUE = 2e9
T_PASS, SHARE_PASS, QUINTILE = 2.0, 0.6, 0.2
SPLIT = 2018                                 # first half: rebalances up to July 2018
VARIANTS = ('now', 'none', 'greenwald')
LABELS = {'now': 'EBIT - all capex above D&A (epv.py today)', 'none': 'EBIT, no growth-capex deduction',
          'greenwald': 'EBIT - maintenance capex above D&A (Greenwald)'}
TAGS = {
    'ebit': ('OperatingIncomeLoss',),
    'capex': ('PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets'),
    'dda': ('DepreciationDepletionAndAmortization', 'DepreciationAndAmortization',
            'DepreciationAmortizationAndAccretionNet', 'Depreciation'),
    'revenue': ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet'),
    'shares': ('WeightedAverageNumberOfDilutedSharesOutstanding',),
}
INSTANT = {'ppe': ('PropertyPlantAndEquipmentNet',), 'debt': ('LongTermDebt', 'LongTermDebtNoncurrent'),
           'cash': ('CashAndCashEquivalentsAtCarryingValue',)}


def collect(get_frame, years):
    """{year: {cik: {field: value}}}; earlier tags take priority."""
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


def earnings_power(fund, cik, year):
    """{variant: normalised after-tax earnings} for one company-year, or None when the history is too thin."""
    rows = [fund.get(year - k, {}).get(cik) or {} for k in range(HISTORY + 1)]    # newest first, plus one prior year
    ebits = [r['ebit'] for r in rows[:EBIT_YEARS] if r.get('ebit') is not None]
    if len(ebits) < 2 or rows[0].get('ebit') is None:
        return None
    all_cap, maint_cap = [], []
    for k in range(HISTORY):
        r, p = rows[k], rows[k + 1]
        if r.get('capex') is None or r.get('dda') is None:
            continue
        capex, dda = abs(r['capex']), r['dda']
        all_cap.append(capex - dda)
        rev, rev0, ppe0 = r.get('revenue'), p.get('revenue'), p.get('ppe')
        if rev and rev0 and rev0 > 0 and ppe0 is not None and ppe0 >= 0:
            growth = ppe0 / rev0 * max(0.0, rev - rev0)
            maint_cap.append(min(capex, max(0.0, capex - growth)) - dda)
    if len(all_cap) < 3 or len(maint_cap) < 3:
        return None
    after_tax = (1 - TAX) * statistics.fmean(ebits)
    return dict(now=after_tax - statistics.fmean(all_cap), none=after_tax,
                greenwald=after_tax - statistics.fmean(maint_cap))


def year_result(rows):
    fwd = np.array([r[1] for r in rows])
    out = dict(n=len(rows), mean=float(fwd.mean()))
    k = max(1, int(len(rows) * QUINTILE))
    for v in VARIANTS:
        y = np.array([r[0][v] for r in rows])
        top = np.argsort(-y)[:k]
        out[v] = dict(ic=ob.spearman(y, fwd), top=float(fwd[top].mean() - fwd.mean()))
    return out


def _t(xs):
    if len(xs) < 3 or statistics.stdev(xs) == 0:
        return None
    return statistics.fmean(xs) / (statistics.stdev(xs) / math.sqrt(len(xs)))


def study(fundamentals, prices, tickers, years=None):
    years_out = {}
    for y in (years or range(FIRST_YEAR, LAST_YEAR + 1)):
        rows = []
        for cik, row in (fundamentals.get(y) or {}).items():
            f = prices.get(tickers.get(cik))
            if f is None or (row.get('revenue') or 0) < MIN_REVENUE or not row.get('shares'):
                continue
            ep = earnings_power(fundamentals, cik, y)
            if ep is None:
                continue
            idx = f['Adj Close'].dropna().index
            d0, d1 = ob.rebalance_day(idx, y + 1), ob.rebalance_day(idx, y + 2)
            if d0 is None or d1 is None or (d1 - d0).days > 380:
                continue
            mcap = ob.raw_price(f['Close'], f['Stock Splits'], d0) * row['shares']
            ev = mcap + (row.get('debt') or 0.0) - (row.get('cash') or 0.0)
            if not (mcap > 0 and ev > 0):
                continue
            fwd = f['Adj Close'].loc[d1] / f['Adj Close'].loc[d0] - 1
            if not math.isfinite(fwd):
                continue
            rows.append(({v: ep[v] / ev for v in VARIANTS}, float(fwd), ep))
        if len(rows) >= 30:
            r = year_result([(a, b) for a, b, _ in rows])
            r['now_below_none'] = sum(e['now'] < e['none'] for _, _, e in rows) / len(rows)
            years_out[y + 1] = r
    summary = {}
    for v in VARIANTS[1:]:
        pairs = [(yr, r[v]['ic'] - r['now']['ic']) for yr, r in sorted(years_out.items())
                 if r[v]['ic'] is not None and r['now']['ic'] is not None]
        diff = [d for _, d in pairs]
        h1 = [d for yr, d in pairs if yr <= SPLIT]
        h2 = [d for yr, d in pairs if yr > SPLIT]
        tops = [r[v]['top'] > r['now']['top'] for r in years_out.values()]
        s = dict(years=len(diff), ic_diff=statistics.fmean(diff) if diff else None, t=_t(diff),
                 h1=statistics.fmean(h1) if h1 else None, h2=statistics.fmean(h2) if h2 else None,
                 top_better=sum(tops) / len(tops) if tops else None)
        s['passes'] = bool(diff and s['ic_diff'] > 0 and (s['t'] or 0) >= T_PASS and s['top_better'] >= SHARE_PASS
                           and (s['h1'] or 0) > 0 and (s['h2'] or 0) > 0)
        summary[v] = s
    means = {v: dict(ic=statistics.fmean([r[v]['ic'] for r in years_out.values() if r[v]['ic'] is not None]
                                         or [float('nan')]),
                     top=statistics.fmean([r[v]['top'] for r in years_out.values()] or [float('nan')]))
             for v in VARIANTS}
    return dict(schema='epv-capex-v1', years=years_out, summary=summary, means=means)


def _p(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.2f}%'


def _f(x, d=3):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:+.{d}f}'


def report(r):
    lines = ['# EPV growth-capex deduction: back test', '',
             'US filers with revenue >= $2bn, SEC XBRL frames, rebalance each July on the previous calendar year, '
             '12-month total return. Earnings power / enterprise value; flat 25% tax. IC = Spearman rank correlation '
             "with the return; top fifth = mean return of the highest fifth minus the year's average. "
             "Survivorship: today's ticker map.", '',
             '## Averages over all rebalances', '', '| Earnings power | Mean IC | Top fifth vs average |', '|---|---:|---:|']
    for v in VARIANTS:
        lines.append(f"| {LABELS[v]} | {_f(r['means'][v]['ic'])} | {_p(r['means'][v]['top'])} |")
    lines += ['', '## Decision (against epv.py today)', '',
              f'| Variant | Years | IC minus today | t | up to {SPLIT} | after {SPLIT} | Top fifth beats today | Passes |',
              '|---|---:|---:|---:|---:|---:|---:|---|']
    for v, s in r['summary'].items():
        better = '—' if s['top_better'] is None else f"{100 * s['top_better']:.0f}%"
        lines.append(f"| {LABELS[v]} | {s['years']} | {_f(s['ic_diff'])} | {_f(s['t'], 1)} | {_f(s['h1'])} | "
                     f"{_f(s['h2'])} | {better} | {'yes' if s['passes'] else 'no'} |")
    lines += ['', '## By year', '', '| Rebalance | Stocks | Today below none | Today IC | None IC | Greenwald IC | '
              'Today top | None top | Greenwald top |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for y, x in sorted(r['years'].items()):
        lines.append(f"| {y} | {x['n']} | {100 * x['now_below_none']:.0f}% | {_f(x['now']['ic'])} | "
                     f"{_f(x['none']['ic'])} | {_f(x['greenwald']['ic'])} | {_p(x['now']['top'])} | "
                     f"{_p(x['none']['top'])} | {_p(x['greenwald']['top'])} |")
    ok = [LABELS[v] for v, s in r['summary'].items() if s['passes']]
    lines += ['', '**Verdict:** ' + ('passes: ' + '; '.join(ok) + '. epv.py may switch to it.' if ok else
                                     'no variant beats the current deduction; epv.py keeps it.'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    years = range(FIRST_YEAR - HISTORY, LAST_YEAR + 1)
    fundamentals = collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2), years)
    wanted = sorted({tickers[c] for y in range(FIRST_YEAR, LAST_YEAR + 1) for c, row in fundamentals[y].items()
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
