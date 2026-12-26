"""InvestorAce™ study: the growth the price implies vs the company's own trend (Nasdaq-100 top 20 + SNDK).

Owner decision 26 Dec 2026, not tested in advance: show, per stock, the yearly FCF growth for 10 years (then 2.5%)
that the current price needs, next to the company's own trend from its 10-K filings, and the gap.

    Base FCF   = trailing twelve months operating cash flow - capex - stock pay (10-K + 10-Q year to date)
    implied    = growth g with  sum_{t=1..10} F(1+g)^t/(1+r)^t + F(1+g)^10 (1.025)/(r-0.025)/(1+r)^10 = market value
    FCF trend  = CAGR of the 3-year average FCF (after stock pay), latest 3 fiscal years vs the 3 years 5 years earlier
    Sales trend= 5-year revenue CAGR (last fiscal year vs five years earlier)
    verdict    = below / within / above the trend range, band 2 points
    contracted = remaining performance obligations / TTM revenue (years of revenue already under contract), when filed

Rate 8.5% for every stock (comparable across names), with 7.5% and 9.5% beside it. Cyclical names (memory,
chip equipment) are flagged: a 5-year trend across a cycle is not a forecast. Display only; no model rule changes.

Data: SEC company facts (data.sec.gov, declared User-Agent), SEC ticker list, Yahoo closes. Runs in CI.
Output: backtests/implied_growth.{json,md}.
"""
import json
import os
import sys
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'backtests'
UA = os.environ.get('SEC_USER_AGENT') or 'InvestorAce research bot research@example.com'
RATE, RATES, TERMINAL, YEARS, BAND = 0.085, (0.075, 0.085, 0.095), 0.025, 10, 0.02
EXTRA = ['SNDK', 'TEAM', 'BSX']  # SNDK by request; TEAM and BSX: insider buying in the last 180 days (owner question, Dec 26)
CYCLICAL = {'MU', 'SNDK', 'LRCX', 'AMAT', 'INTC', 'KLAC'}
TAGS = dict(
    ocf=['NetCashProvidedByUsedInOperatingActivities', 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'],
    capex=['PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets',
           'PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets'],
    sbc=['ShareBasedCompensation', 'AllocatedShareBasedCompensationExpense'],
    rev=['RevenueFromContractWithCustomerExcludingAssessedTax', 'Revenues', 'SalesRevenueNet',
         'RevenueFromContractWithCustomerIncludingAssessedTax'],
)
RPO = 'RevenueRemainingPerformanceObligation'


def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as exc:  # noqa: BLE001 - retried, then reported
            err = exc
            time.sleep(2 + 3 * attempt)
    raise RuntimeError(f'{url}: {err}')


def _d(s):
    return datetime.strptime(s, '%Y-%m-%d').date()


def durations(facts, tags):
    """USD duration facts merged over all listed tags (companies switch tags over the years; a tag listed earlier
    wins for the same window), de-duplicated by (start, end); the latest filing wins. Values carry their form."""
    gaap = facts.get('facts', {}).get('us-gaap', {})
    merged = {}
    for tag in reversed(tags):
        rows = (gaap.get(tag) or {}).get('units', {}).get('USD') or []
        rows = [r for r in rows if r.get('start') and r.get('form') in ('10-K', '10-Q', '10-K/A', '10-Q/A')]
        best = {}
        for r in sorted(rows, key=lambda r: r.get('filed', '')):
            prev = best.get((r['start'], r['end']))
            annual_form = r['form'].startswith('10-K') or (prev is not None and prev[1])
            best[(r['start'], r['end'])] = (r['val'], annual_form)
        merged.update(best)
    return {k: v for k, v in merged.items()}


def _v(x):
    return x[0] if isinstance(x, tuple) else x


def annual(series):
    """Fiscal-year values {end_date: value}: 12-month windows that a 10-K reported (10-Q trailing-twelve-month
    tables, as Amazon files them, are not fiscal years)."""
    out = {}
    for (s, e), v in series.items():
        is_10k = v[1] if isinstance(v, tuple) else True
        if is_10k and 350 <= (_d(e) - _d(s)).days <= 380:
            out[_d(e)] = _v(v)
    return dict(sorted(out.items()))


def ttm(series):
    """Trailing twelve months: the latest annual figure, or latest year-to-date + last annual - prior-year YTD."""
    ann = annual(series)
    if not ann:
        return None, None
    last_end = max(ann)
    best = (last_end, ann[last_end])
    for (s, e), v in series.items():
        v = _v(v)
        sd, ed = _d(s), _d(e)
        days = (ed - sd).days
        if ed <= last_end or days >= 350 or days < 80:
            continue
        prior = [_v(pv) for (ps, pe), pv in series.items()
                 if abs((_d(pe) - ed).days + 365) <= 10 and abs((_d(pe) - _d(ps)).days - days) <= 10]
        base = [av for ae, av in ann.items() if abs((ae - sd).days + 1) <= 10]
        if prior and base and ed > best[0]:
            best = (ed, base[0] + v - prior[0])
    return best


def fcf_years(facts):
    ocf, cap, sbc = (annual(durations(facts, TAGS[k])) for k in ('ocf', 'capex', 'sbc'))
    out = {}
    for e, v in ocf.items():
        c = next((cv for ce, cv in cap.items() if abs((ce - e).days) <= 10), 0.0)
        s = next((sv for se, sv in sbc.items() if abs((se - e).days) <= 10), 0.0)
        out[e] = v - c - s
    return out


def cagr(a, b, years):
    if a is None or b is None or a <= 0 or b <= 0 or years <= 0:
        return None
    return (b / a) ** (1 / years) - 1


def fcf_trend(years):
    ends = sorted(years)
    if len(ends) < 8:
        return None, f'{len(ends)} fiscal years of cash flow; 8 needed'
    vals = [years[e] for e in ends]
    late, early = sum(vals[-3:]) / 3, sum(vals[-8:-5]) / 3
    g = cagr(early, late, 5)
    return g, None if g is not None else f'3-year average FCF {early / 1e9:.2f}B -> {late / 1e9:.2f}B (not both positive)'


def rev_trend(facts):
    rev = annual(durations(facts, TAGS['rev']))
    ends = sorted(rev)
    if len(ends) < 6:
        return None
    return cagr(rev[ends[-6]], rev[ends[-1]], 5)


def shares_out(facts):
    """Common shares outstanding from the cover page, summed over share classes at the latest date."""
    rows = (facts.get('facts', {}).get('dei', {}).get('EntityCommonStockSharesOutstanding') or {}).get('units', {}).get('shares') or []
    if not rows:
        return None, None
    last = max(r['end'] for r in rows)
    per = {}
    for r in rows:
        if r['end'] == last:
            per[(r.get('frame'), r['val'])] = r['val']   # distinct classes, de-duplicated across filings
    return sum(per.values()), last


def rpo(facts):
    rows = (facts.get('facts', {}).get('us-gaap', {}).get(RPO) or {}).get('units', {}).get('USD') or []
    rows = [r for r in rows if r.get('form', '').startswith('10-')]
    if not rows:
        return None, None
    last = max(rows, key=lambda r: (r['end'], r.get('filed', '')))
    return last['val'], last['end']


def grown_value(fcf, g, rate, years=YEARS, terminal=TERMINAL):
    f, total = fcf, 0.0
    for t in range(1, years + 1):
        f *= 1 + g
        total += f / (1 + rate) ** t
    return total + f * (1 + terminal) / (rate - terminal) / (1 + rate) ** years


def implied_growth(mcap, fcf, rate):
    if fcf is None or fcf <= 0:
        return None
    lo, hi = -0.5, 1.0
    if grown_value(fcf, hi, rate) < mcap:
        return hi
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if grown_value(fcf, mid, rate) < mcap else (lo, mid)
    return (lo + hi) / 2


def verdict(g, trends):
    t = [x for x in trends if x is not None]
    if g is None or not t:
        return None
    return 'below' if g < min(t) - BAND else 'above' if g > max(t) + BAND else 'within'


def analyse(ticker, facts, price, mcap_quote=None):
    fy = fcf_years(facts)
    ends = {k: ttm(durations(facts, TAGS[k])) for k in ('ocf', 'capex', 'sbc', 'rev')}
    if not ends['ocf'][0]:
        return dict(ticker=ticker, problem='no 10-K cash flow in SEC company facts')
    base = ends['ocf'][1] - (ends['capex'][1] or 0) - (ends['sbc'][1] or 0)
    sh, sh_date = shares_out(facts)
    # market value from the quote service first (split-consistent, all share classes); SEC cover shares x price second
    mcap = mcap_quote or (price * sh if price and sh else None)
    ft, fnote = fcf_trend(fy)
    rt = rev_trend(facts)
    imp = {f'{r:.3f}': implied_growth(mcap, base, r) for r in RATES} if mcap else {}
    g = imp.get(f'{RATE:.3f}')
    rp, rp_end = rpo(facts)
    return dict(ticker=ticker, price=price, shares=sh, shares_date=sh_date, mcap=mcap,
                mcap_source='quote' if mcap_quote else 'SEC cover shares x close', ttm_end=str(ends['ocf'][0]),
                base_fcf=base, ttm_revenue=ends['rev'][1], fcf_yield=base / mcap if mcap else None,
                implied=g, implied_by_rate=imp, fcf_trend=ft, fcf_trend_note=fnote, sales_trend=rt,
                verdict=verdict(g, [ft, rt]), gap=(g - max(x for x in (ft, rt) if x is not None))
                if g is not None and (ft is not None or rt is not None) else None,
                contracted_years=rp / ends['rev'][1] if rp and ends['rev'][1] and rp_end >= '2025-06-01' else None, rpo=rp, rpo_end=rp_end,
                cyclical=ticker in CYCLICAL, fiscal_years=len(fy),
                fcf_history={str(k): v for k, v in fy.items()})


def universe():
    snaps = json.loads((ROOT / 'research' / 'nasdaq100_top20.json').read_text())['snapshots']
    last = max(snaps)
    seen, out = set(), []
    for t, _w in snaps[last]:
        key = 'GOOGL' if t in ('GOOG', 'GOOGL') else t
        if key not in seen and not key.startswith('X:'):
            seen.add(key)
            out.append(key)
    return last, out + [t for t in EXTRA if t not in seen]


def closes(tickers):
    import yfinance as yf
    data = yf.download(tickers, period='10d', auto_adjust=False, progress=False, threads=False)['Close']
    px = {t: float(data[t].dropna().iloc[-1]) for t in tickers if t in data and not data[t].dropna().empty}
    caps = {}
    for t in tickers:
        try:
            cap = yf.Ticker(t).fast_info['market_cap']
            if cap and cap > 0:
                caps[t] = float(cap)
        except Exception:  # noqa: BLE001 - falls back to SEC shares
            pass
    return px, caps, str(data.index[-1].date())


def pct(x, nd=1):
    return '—' if x is None else f'{x * 100:+.{nd}f}%'


def report(rows, asof, list_date, px_date):
    lines = [f'# InvestorAce™ — growth the price implies vs own trend ({asof})', '',
             f'Nasdaq-100 top 20 by weight on {list_date} (GOOG and GOOGL as one) plus {", ".join(EXTRA)}. Closes {px_date}. '
             'Base FCF = TTM operating cash flow − capex − stock pay (SEC filings). Implied = yearly FCF growth for 10 '
             'years, then 2.5%, at 8.5% (7.5% / 9.5% beside). Trends from 10-K data. Verdict band ±2 points. '
             'Display only, not tested in advance (owner decision 26 Dec 2026); no model rule changes.', '',
             '| Ticker | Market value | Base FCF | FCF yield | Implied 8.5% (7.5 / 9.5) | FCF trend | Sales trend | Verdict | Contracted | Note |',
             '|---|---|---|---|---|---|---|---|---|---|']
    order = sorted(rows, key=lambda r: (r.get('gap') is None, -(r.get('gap') or 0)))
    for r in order:
        if r.get('problem'):
            lines.append(f'| {r["ticker"]} | — | — | — | — | — | — | — | — | {r["problem"]} |')
            continue
        ib = r['implied_by_rate']
        note = '; '.join(x for x in (('cyclical: trend crosses a cycle' if r['cyclical'] else ''),
                                       (r['fcf_trend_note'] or ''),
                                       ('base FCF ≤ 0 after capex and stock pay: no implied growth' if r['base_fcf'] <= 0 else ''),
                                       ('no market value' if not r['mcap'] else ''),
                                       (f'TTM to {r["ttm_end"]}' if r['ttm_end'] < '2026-06-01' else '')) if x)
        cy = '—' if r['contracted_years'] is None else f'{r["contracted_years"]:.1f} yrs'
        mv = '—' if not r['mcap'] else f'${r["mcap"] / 1e9:,.0f}B'
        lines.append(f'| {r["ticker"]} | {mv} | ${r["base_fcf"] / 1e9:,.1f}B | {pct(r["fcf_yield"])} | '
                     f'{pct(r["implied"])} ({pct(ib.get("0.075"))} / {pct(ib.get("0.095"))}) | {pct(r["fcf_trend"])} | '
                     f'{pct(r["sales_trend"])} | {r["verdict"] or "—"} | '
                     f'{cy} | {note} |')
    counts = {v: sum(1 for r in rows if r.get('verdict') == v) for v in ('below', 'within', 'above')}
    lines += ['', f'Below trend: {counts["below"]}  •  within: {counts["within"]}  •  above: {counts["above"]}  •  '
              f'no verdict: {len(rows) - sum(counts.values())}.',
              '', 'Contracted = remaining performance obligations ÷ TTM revenue, where the company files it. '
              'Below trend means the price asks for less growth than the company delivered; it is not a forecast '
              'that the trend continues.']
    return '\n'.join(lines)


def main():
    list_date, tickers = universe()
    cik = {v['ticker'].upper(): int(v['cik_str'])
           for v in get_json('https://www.sec.gov/files/company_tickers.json').values()}
    prices, caps, px_date = closes(tickers)
    rows = []
    for t in tickers:
        if t not in cik:
            rows.append(dict(ticker=t, problem='not in the SEC ticker list'))
            continue
        try:
            facts = get_json(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik[t]:010d}.json')
            rows.append(analyse(t, facts, prices.get(t), caps.get(t)))
        except Exception as exc:  # noqa: BLE001 - one bad company must not stop the table
            rows.append(dict(ticker=t, problem=f'{type(exc).__name__}: {exc}'[:120]))
        time.sleep(0.2)
    asof = date.today().isoformat()
    OUT.mkdir(exist_ok=True)
    (OUT / 'implied_growth.json').write_text(json.dumps(dict(asof=asof, list_date=list_date, prices_date=px_date,
                                                             rate=RATE, terminal=TERMINAL, years=YEARS, band=BAND,
                                                             rows=rows), indent=1, default=str))
    md = report(rows, asof, list_date, px_date)
    (OUT / 'implied_growth.md').write_text(md + '\n')
    print(md)


if __name__ == '__main__':
    sys.exit(main())
