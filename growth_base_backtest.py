"""Growth + base screener (the user's "Strong Growth Investing" screen, 8 Dec 2026), back-tested on weekly bars.
Research only: no label, score or trading rule reads this.

The user's screen: liquid stocks forming a base, latest reported quarter with sales > +15% year over year and positive
EPS growing > 20%, at least two of four consolidation signs, price allowed somewhat below its moving averages. The post
does not name the four signs or the liquidity rule, so they are fixed here, before the run:

  liquidity  weekly close >= $10 and mean daily dollar volume over the last 10 weeks >= $20M
  C1 depth   10-week (high - low) / high <= 25%
  C2 tight   standard deviation of weekly returns over the last 5 weeks < over the last 20
  C3 dry-up  mean weekly volume over the last 5 weeks < 90% of the last 30 weeks
  C4 pivot   close within 10% of the 10-week high
  base       at least two of C1-C4

Variants:
  original   latest quarter: sales YoY > 15%, EPS > 0, prior-year EPS > 0, EPS growth > 20%;
             close >= 90% of the 30-week SMA (room below the average); base
  strict     the changes proposed to the user: sales YoY > 15% in each of the last two quarters, prior-year EPS
             >= $0.05; close >= 95% of the 30-week SMA and the SMA not lower than 4 weeks earlier; base
  growth     strict growth only (no price condition), reference
  price      strict price and base only (no growth condition), reference

Fundamentals, point in time as far as the source allows: SEC XBRL frames per calendar quarter (revenue tags, diluted
EPS), Q4 derived from the calendar year minus Q1-Q3 when no quarterly Q4 fact exists (EPS then approximate). A quarter
counts from 50 days after its end (Q4: 75 days), and data older than 200 days is not used.
Prices: Yahoo daily bars, adjusted, folded into weeks ending Friday.

Judged on 2012-now, like weinstein_backtest.py: edge = mean return 4/13/26 weeks after a signal week minus the mean
after ANY liquid week of the same stock. A variant passes with a positive edge at 13 and 26 weeks on at least 60% of
the stocks that signalled and t >= 2.0 across those stocks.

Survivorship: the ticker map is today's (SEC company_tickers_exchange), so delisted companies are missing; this
flatters absolute returns more than the edge.
"""
import json
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import owner_earnings_backtest as ob
import weinstein_backtest as wb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'growth_base.json'
OUT_MD = ROOT / 'backtests' / 'growth_base.md'
FIRST_YEAR, LAST_YEAR = 2009, 2026
START = '2012-01-01'
HORIZONS = (4, 13, 26)
JUDGE = (13, 26)
T_PASS, SHARE_PASS = 2.0, 0.6
MIN_QUARTER_REVENUE = 1e8           # stocks considered at all: some quarter with revenue >= $100M
LAG_DAYS, LAG_Q4_DAYS, STALE_DAYS = 50, 75, 200
VARIANTS = ('original', 'strict', 'growth', 'price')
LABELS = {'original': 'Original screen (1 quarter, price >= 90% of 30-week SMA)',
          'strict': 'Strict (2 quarters, prior EPS >= $0.05, price >= 95% of rising 30-week SMA)',
          'growth': 'Strict growth only (reference)', 'price': 'Strict price and base only (reference)'}
REVENUE = ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet',
           'RevenueFromContractWithCustomerIncludingAssessedTax')
EPS = ('EarningsPerShareDiluted',)


# ---------------------------------------------------------------- fundamentals
def collect(get_frame, years, fields=None):
    """{(year, q): {cik: {'rev': v, 'eps': v}}}, Q4 derived from the calendar year where missing. `fields` replaces
    the default (field, tags, unit) list, e.g. to add operating income."""
    out = {}
    fields = fields or (('rev', REVENUE, 'USD'), ('eps', EPS, 'USD-per-shares'))
    for y in years:
        annual = {}
        for field, tags, unit in fields:
            for q in (1, 2, 3, 4):
                for tag in tags:
                    for cik, v in ob.frame_values(get_frame(tag, unit, f'CY{y}Q{q}')).items():
                        out.setdefault((y, q), {}).setdefault(cik, {}).setdefault(field, v)
            for tag in tags:
                for cik, v in ob.frame_values(get_frame(tag, unit, f'CY{y}')).items():
                    annual.setdefault(cik, {}).setdefault(field, v)
        for cik, a in annual.items():
            q4 = out.setdefault((y, 4), {}).setdefault(cik, {})
            for field, v in a.items():
                if field in q4:
                    continue
                parts = [(out.get((y, q), {}).get(cik) or {}).get(field) for q in (1, 2, 3)]
                if all(p is not None for p in parts):
                    q4[field] = v - sum(parts)
                    q4[f'{field}_derived'] = True
    return out


def quarter_end(y, q):
    return pd.Timestamp(y, 3 * q, 1) + pd.offsets.MonthEnd(0)


def growth_table(quarters, cik):
    """Per-quarter growth facts of one company, indexed by the day they become usable."""
    rows = []
    for (y, q), by in sorted(quarters.items()):
        cur, prev = by.get(cik) or {}, (quarters.get((y - 1, q)) or {}).get(cik) or {}
        if cur.get('rev') is None or not prev.get('rev') or prev['rev'] <= 0:
            continue
        end = quarter_end(y, q)
        rows.append(dict(avail=end + pd.Timedelta(days=LAG_Q4_DAYS if q == 4 else LAG_DAYS), end=end,
                         rev_g=cur['rev'] / prev['rev'] - 1, eps=cur.get('eps'), eps_prev=prev.get('eps')))
    if not rows:
        return None
    t = pd.DataFrame(rows).sort_values('avail').drop_duplicates('avail', keep='last').set_index('avail')
    t['rev_g_prev'] = t['rev_g'].shift(1)
    t['prev_end'] = t['end'].shift(1)
    return t


def growth_flags(table, index):
    """(original, strict) boolean arrays on the weekly index, using only quarters usable by that week."""
    n = len(index)
    orig, strict = np.zeros(n, bool), np.zeros(n, bool)
    if table is None or table.empty:
        return orig, strict
    pos = np.searchsorted(table.index.values, index.values, side='right') - 1
    for i, p in enumerate(pos):
        if p < 0:
            continue
        r = table.iloc[p]
        if (index[i] - r['end']).days > STALE_DAYS + LAG_Q4_DAYS:
            continue
        eps, prev = r['eps'], r['eps_prev']
        if eps is None or prev is None or pd.isna(eps) or pd.isna(prev) or not (eps > 0 and prev > 0):
            continue
        eps_ok = eps / prev - 1 > 0.20
        orig[i] = r['rev_g'] > 0.15 and eps_ok
        two = (not pd.isna(r['rev_g_prev']) and r['rev_g_prev'] > 0.15
               and (r['end'] - r['prev_end']).days < 100)
        strict[i] = orig[i] and two and prev >= 0.05
    return orig, strict


# ---------------------------------------------------------------- price
def price_flags(w):
    """Liquidity, base count and the two price conditions on weekly bars; only data up to that week."""
    c, h, l, v = w['Close'], w['High'], w['Low'], w['Volume']
    sma = c.rolling(30).mean()
    liquid = (c >= 10) & ((c * v).rolling(10).mean() / 5 >= 20e6)
    hi10, lo10 = h.rolling(10).max(), l.rolling(10).min()
    r = c.pct_change()
    c1 = (hi10 - lo10) / hi10 <= 0.25
    c2 = r.rolling(5).std() < r.rolling(20).std()
    c3 = v.rolling(5).mean() < 0.9 * v.rolling(30).mean()
    c4 = c >= 0.9 * hi10
    base = (c1.astype(int) + c2.astype(int) + c3.astype(int) + c4.astype(int)) >= 2
    ok = sma.notna() & sma.shift(4).notna() & r.rolling(20).std().notna()
    loose = c >= 0.90 * sma
    tight = (c >= 0.95 * sma) & (sma >= sma.shift(4))
    f = lambda s: (s & ok).fillna(False).to_numpy(bool)
    return dict(liquid=f(liquid), base=f(base), loose=f(loose), tight=f(tight), ok=ok.to_numpy(bool))


def edges(c, sig, base, lo):
    """{horizon: (signals, mean forward return after signal weeks minus after any base week)} from lo on."""
    out = {}
    span = (c.index >= pd.Timestamp(lo))
    for hz in HORIZONS:
        fwd = (c.shift(-hz) / c - 1).to_numpy()
        valid = span & ~np.isnan(fwd)
        m, b = valid & sig, valid & base
        if m.any() and b.any():
            out[hz] = (int(m.sum()), float(np.mean(fwd[m]) - np.mean(fwd[b])), float(np.mean(fwd[m])))
    return out


def summarize(per, key):
    row = {}
    for hz in HORIZONS:
        xs = [p[key][hz] for p in per.values() if hz in p[key]]
        if len(xs) < 3:
            row[hz] = dict(assets=len(xs))
            continue
        e = [x[1] for x in xs]
        row[hz] = dict(assets=len(xs), signals=sum(x[0] for x in xs), edge=statistics.fmean(e),
                       raw=statistics.fmean(x[2] for x in xs), positive=sum(x > 0 for x in e) / len(e), t=wb._t(e))
    row['passes'] = all(row[hz].get('assets', 0) >= 3 and row[hz]['edge'] > 0 and row[hz]['positive'] >= SHARE_PASS
                        and (row[hz]['t'] or 0) >= T_PASS for hz in JUDGE)
    return row


def study(frames, quarters, tickers, today=None):
    cik_of = {s: c for c, s in tickers.items()}
    per, now, cache = {}, {}, {}
    last_week = None
    for sym, f in frames.items():
        w = wb.weekly(f, today)
        if len(w) < 60:
            continue
        p = price_flags(w)
        g_orig, g_strict = growth_flags(growth_table(quarters, cik_of.get(sym)), w.index)
        liquid = p['liquid']
        sig = dict(original=liquid & p['base'] & p['loose'] & g_orig,
                   strict=liquid & p['base'] & p['tight'] & g_strict,
                   growth=liquid & p['ok'] & g_strict,
                   price=liquid & p['base'] & p['tight'])
        if not liquid.any():
            continue
        per[sym] = {v: edges(w['Close'], sig[v], liquid, START) for v in VARIANTS}
        c = w['Close']
        keep = (w.index >= pd.Timestamp(START))
        cache[sym] = dict(index=w.index[keep], liquid=liquid[keep], sig={v: sig[v][keep] for v in VARIANTS},
                          fwd={hz: (c.shift(-hz) / c - 1).to_numpy()[keep] for hz in HORIZONS})
        week = w.index[-1]
        last_week = max(last_week, week) if last_week is not None else week
        now[sym] = (week, {v: bool(sig[v][-1]) for v in ('original', 'strict')})
    r = dict(schema='growth-base-v2', assets=len(per), last_week=None if last_week is None else str(last_week.date()))
    for v in VARIANTS:
        r[v] = summarize(per, v)
    r['current'] = {v: sorted(s for s, (wk, x) in now.items() if x[v] and wk == last_week) for v in ('original', 'strict')}
    r['verdict'] = {v: r[v]['passes'] for v in ('original', 'strict')}
    r['cross_section'] = cross_section(cache)
    return r


def cross_section(cache):
    """Post-hoc check (added after the first run, decides nothing): each signal week's forward return minus the mean
    forward return of every liquid stock in the SAME week, so a signal crowding into one year cannot pass for stock
    selection. Per variant: mean over stocks of their mean excess, t across stocks, and the 13-week excess by the year
    of the signal."""
    sums = {hz: {} for hz in HORIZONS}
    for x in cache.values():
        for hz in HORIZONS:
            f = x['fwd'][hz]
            ok = x['liquid'] & ~np.isnan(f)
            for d, v in zip(x['index'][ok], f[ok]):
                a = sums[hz].setdefault(d, [0.0, 0])
                a[0] += v
                a[1] += 1
    mean = {hz: {d: a[0] / a[1] for d, a in sums[hz].items() if a[1] >= 30} for hz in HORIZONS}
    out = {}
    for v in VARIANTS:
        row, years = {}, {}
        for hz in HORIZONS:
            per_stock = []
            for x in cache.values():
                f, m = x['fwd'][hz], x['sig'][v]
                ex = [f[i] - mean[hz][d] for i, d in enumerate(x['index'])
                      if m[i] and not np.isnan(f[i]) and d in mean[hz]]
                if ex:
                    per_stock.append(statistics.fmean(ex))
                if hz == 13:
                    for i, d in enumerate(x['index']):
                        if m[i] and not np.isnan(f[i]) and d in mean[hz]:
                            years.setdefault(d.year, []).append(f[i] - mean[hz][d])
            row[hz] = dict(stocks=len(per_stock), excess=statistics.fmean(per_stock) if per_stock else None,
                           t=wb._t(per_stock))
        total = sum(len(e) for e in years.values()) or 1
        row['by_year'] = {y: dict(n=len(e), share=len(e) / total, excess=statistics.fmean(e)) for y, e in sorted(years.items())}
        out[v] = row
    return out


def report(r):
    p = wb._p
    lines = ['# Growth + base screener: back test', '',
             f"{r['assets']} US stocks (SEC filers with a quarter of revenue >= $100M, today's ticker map), weekly bars. "
             'Edge = mean return after a signal week minus the mean after any liquid week of the same stock, '
             'averaged over stocks. Judged on 2012-now. Survivorship flatters raw returns more than the edge.', '']
    for v in VARIANTS:
        s = r[v]
        lines += [f'## {LABELS[v]}' + (' (decides)' if v in ('original', 'strict') else ''), '',
                  '| Horizon | Stocks | Signal weeks | Mean return after signal | Edge vs any liquid week | Stocks positive | t |',
                  '|---|---:|---:|---:|---:|---:|---:|']
        for hz in HORIZONS:
            c = s[hz]
            if 'edge' not in c:
                lines.append(f"| {hz} w | {c.get('assets', 0)} | — | — | — | — | — |")
                continue
            t = '—' if c['t'] is None else f"{c['t']:.1f}"
            lines.append(f"| {hz} w | {c['assets']} | {c['signals']} | {p(c['raw'])} | {p(c['edge'])} | "
                         f"{100 * c['positive']:.0f}% | {t} |")
        lines += ['', f"Passes: **{'yes' if s['passes'] else 'no'}**", '']
    v = r['verdict']
    xs = r.get('cross_section')
    if xs:
        lines += ['## Post-hoc check: excess over all liquid stocks in the same week (decides nothing)', '',
                  'Added after the first run, because every variant showed a large negative edge. The edge above '
                  "compares a stock only with its own other weeks, so signals that crowd into one year (for example "
                  "2021, when year-over-year growth was measured against the 2020 lockdown quarters) mix market timing "
                  'into the result. Here each signal week is compared with the mean of all liquid stocks that week.', '',
                  '| Variant | 4 w excess | t | 13 w excess | t | 26 w excess | t |', '|---|---:|---:|---:|---:|---:|---:|']
        for k in VARIANTS:
            cells = []
            for hz in HORIZONS:
                c = xs[k][hz]
                cells += [p(c['excess']), '—' if c['t'] is None else f"{c['t']:.1f}"]
            lines.append(f"| {LABELS[k]} | " + ' | '.join(cells) + ' |')
        lines += ['', '### 13-week excess by year of the signal', '',
                  '| Year | Original signals | Share | Original excess | Strict signals | Share | Strict excess |',
                  '|---|---:|---:|---:|---:|---:|---:|']
        yrs = sorted(set(xs['original']['by_year']) | set(xs['strict']['by_year']))
        for y in yrs:
            a, b = xs['original']['by_year'].get(y), xs['strict']['by_year'].get(y)
            fa = f"{a['n']} | {100 * a['share']:.0f}% | {p(a['excess'])}" if a else '0 | — | —'
            fb = f"{b['n']} | {100 * b['share']:.0f}% | {p(b['excess'])}" if b else '0 | — | —'
            lines.append(f'| {y} | {fa} | {fb} |')
        lines.append('')
    lines += ['**Verdict:** original screen ' + ('passes' if v['original'] else 'does not pass') + '; strict version '
              + ('passes' if v['strict'] else 'does not pass') + '.', '',
              f"## Stocks passing in the week ending {r['last_week']}", '',
              f"- Original: {', '.join(r['current']['original']) or 'none'}",
              f"- Strict: {', '.join(r['current']['strict']) or 'none'}", '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    quarters = collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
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
    r = study(frames, quarters, tickers)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(frames))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))
    print(f"coverage: {r['coverage']}")


if __name__ == '__main__':
    main()
