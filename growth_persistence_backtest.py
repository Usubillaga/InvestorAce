"""Does growth PERSISTENCE make the growth + base screen work? (user's request, 8 Dec 2026). Research only: no label,
score or trading rule reads this.

Origin: in growth_base_backtest.py the strict screen lost to the market when every stock counts once (-2.8% over 13
weeks, t -7.1) but beat it slightly when every signal week counts once (+0.5%). That suggested: stocks that pass the
screen many times (persistent growers) do better, stocks that pass rarely do worse. Counting passes over the whole
sample uses the future (a stock that kept growing passes often BECAUSE it did well), so here persistence is measured
only with quarters already usable at each date. The look-ahead version is reported separately to show its bias.

The user asked for a test from 2000. SEC XBRL quarterly data starts in 2009, so the first date with eight usable
quarters of history is 2012; earlier fundamentals would need a paid point-in-time database.

Definitions, fixed before the run:
  growth quarter  sales YoY > 15%, EPS > 0, prior-year EPS > 0 and EPS growth > 20% (the user's screen, one quarter)
  persistence     number of growth quarters among the last 8 usable quarters (a quarter counts 50 days after its
                  end, Q4 75 days; quarters older than two years are ignored)
  signal          the strict screen of growth_base_backtest.py (two growth quarters in a row with sales > 15%,
                  prior EPS >= $0.05, close >= 95% of a rising 30-week SMA, liquid, at least 2 of 4 base signs)
  buckets         HIGH persistence >= 5 of 8, MID 3-4, LOW <= 2
  sample dates    the last weekly close of February, May, August and November (after most reports), 2012 on;
                  forward return 13 weeks, so the samples do not overlap
  excess          forward return minus the mean forward return of every liquid stock on that date

Methods:
  1  signal excess by bucket: mean per sample date, t across dates, share of years positive
  2  rank IC: Spearman correlation of persistence with the forward return among ALL liquid stocks with at least
     4 usable quarters, per date; t across dates
  3  portfolios: equal-weight HIGH-bucket signals, LOW-bucket signals and all liquid stocks, rebalanced each sample
     date; compound return, CAGR, max drawdown; HIGH minus LOW spread t across dates
  4  look-ahead check: signals grouped by how often the stock signals over the WHOLE sample (top vs bottom third)
  5  robustness: method 1 in 2012-2018 and 2019-2026, and for stocks above and below the median dollar volume

Pass rule (the claim is confirmed only if all hold):
  a  HIGH-bucket excess > 0 with t >= 2.0 and positive in >= 60% of the years
  b  LOW-bucket excess < 0
  c  HIGH minus LOW portfolio spread > 0 with t >= 2.0
  d  HIGH-bucket excess positive in both sub-periods

Survivorship: today's ticker map, so companies that grew and then failed are missing; this flatters HIGH more than LOW.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import growth_base_backtest as gb
import weinstein_backtest as wb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'growth_persistence.json'
OUT_MD = ROOT / 'backtests' / 'growth_persistence.md'
START = '2012-01-01'
SPLIT = '2019-01-01'
HZ = 13
WINDOW = 8
HIGH, LOW = 5, 2
T_PASS, SHARE_PASS = 2.0, 0.6
MONTHS = (2, 5, 8, 11)
BUCKETS = ('HIGH', 'MID', 'LOW')


def growth_quarter(rev_g, eps, prev):
    if eps is None or prev is None or pd.isna(eps) or pd.isna(prev) or not (eps > 0 and prev > 0):
        return False
    return bool(rev_g > 0.15 and eps / prev - 1 > 0.20)


def persistence(table, index):
    """Growth quarters among the last WINDOW usable quarters at each date (-1 where fewer than 4 are usable)."""
    out = np.full(len(index), -1, int)
    if table is None or table.empty:
        return out
    flags = np.array([growth_quarter(r.rev_g, r.eps, r.eps_prev) for r in table.itertuples()])
    ends = table['end'].to_numpy()
    pos = np.searchsorted(table.index.values, index.values, side='right') - 1
    for i, p in enumerate(pos):
        if p < 0 or (index[i] - pd.Timestamp(ends[p])).days > gb.STALE_DAYS + gb.LAG_Q4_DAYS:
            continue
        lo = max(0, p - WINDOW + 1)
        recent = [k for k in range(lo, p + 1) if (pd.Timestamp(ends[p]) - pd.Timestamp(ends[k])).days <= 760]
        if len(recent) >= 4:
            out[i] = int(flags[recent].sum())
    return out


def bucket(n):
    return None if n < 0 else 'HIGH' if n >= HIGH else 'LOW' if n <= LOW else 'MID'


def sample_mask(index):
    """Last weekly close of February, May, August and November."""
    m = np.asarray(index.month)
    nxt = np.append(m[1:], -1)
    return np.isin(m, MONTHS) & (nxt != m)


def stock_rows(sym, w, table):
    """Rows (date, fwd, liquid, signal, persistence, dollar volume) at the sample dates of one stock."""
    p = gb.price_flags(w)
    _, strict = gb.growth_flags(table, w.index)
    signal = p['liquid'] & p['base'] & p['tight'] & strict
    pers = persistence(table, w.index)
    c = w['Close']
    fwd = (c.shift(-HZ) / c - 1).to_numpy()
    dv = (c * w['Volume']).rolling(10).mean().to_numpy()
    keep = sample_mask(w.index) & (w.index >= pd.Timestamp(START)) & ~np.isnan(fwd) & p['liquid']
    rows = [(w.index[i], float(fwd[i]), bool(signal[i]), int(pers[i]), float(dv[i])) for i in np.flatnonzero(keep)]
    total = int((signal & (w.index >= pd.Timestamp(START))).sum())
    return rows, total


def _t(xs):
    return wb._t(list(xs))


def _mean(xs):
    xs = list(xs)
    return statistics.fmean(xs) if xs else None


def excess_by_bucket(panel, select=None):
    """Method 1 on a panel DataFrame (date, sym, fwd, excess, signal, bucket, ...)."""
    s = panel[panel['signal']]
    if select is not None:
        s = s[select(s)]
    out = {}
    for b in BUCKETS:
        d = s[s['bucket'] == b].groupby('date')['excess'].mean()
        years = d.groupby(d.index.year).mean()
        out[b] = dict(dates=len(d), signals=int((s['bucket'] == b).sum()), excess=_mean(d), t=_t(d),
                      years_positive=float((years > 0).mean()) if len(years) else None)
    return out


def rank_ic(panel):
    ics = []
    for _, g in panel[panel['pers'] >= 0].groupby('date'):
        if len(g) >= 30 and g['pers'].nunique() > 1:
            ics.append(g['pers'].rank().corr(g['fwd'].rank()))
    return dict(dates=len(ics), ic=_mean(ics), t=_t(ics))


def portfolios(panel):
    rows = []
    for d, g in panel.groupby('date'):
        sig = g[g['signal']]
        hi, lo = sig[sig['bucket'] == 'HIGH']['fwd'], sig[sig['bucket'] == 'LOW']['fwd']
        rows.append(dict(date=d, ALL=g['fwd'].mean(), HIGH=hi.mean() if len(hi) >= 3 else np.nan,
                         LOW=lo.mean() if len(lo) >= 3 else np.nan, n_high=len(hi), n_low=len(lo)))
    f = pd.DataFrame(rows).set_index('date').sort_index()
    years = (f.index[-1] - f.index[0]).days / 365.25 + HZ / 52 if len(f) > 1 else None
    out = {}
    for k in ('HIGH', 'LOW', 'ALL'):
        r = f[k].fillna(0.0)                                 # no qualifying stocks that quarter: cash, 0%
        curve = (1 + r).cumprod()
        out[k] = dict(cagr=float(curve.iloc[-1] ** (1 / years) - 1) if years else None,
                      max_dd=float((curve / curve.cummax() - 1).min()), invested=float(f[k].notna().mean()),
                      mean_names=float(f['n_' + k.lower()].mean()) if k != 'ALL' else None)
    spread = (f['HIGH'] - f['LOW']).dropna()
    out['spread'] = dict(quarters=len(spread), mean=_mean(spread), t=_t(spread))
    return out


def lookahead(panel, totals):
    s = panel[panel['signal']].copy()
    counts = pd.Series({k: v for k, v in totals.items() if v > 0})
    if len(counts) < 3 or s.empty:
        return {}
    lo, hi = counts.quantile(1 / 3), counts.quantile(2 / 3)
    s['often'] = s['sym'].map(counts)
    out = {}
    for name, sel in (('often', s['often'] > hi), ('rarely', s['often'] <= lo)):
        d = s[sel].groupby('date')['excess'].mean()
        out[name] = dict(stocks=int(s[sel]['sym'].nunique()), excess=_mean(d), t=_t(d))
    return out


def study(frames, quarters, tickers, today=None):
    cik_of = {s: c for c, s in tickers.items()}
    rows, totals = [], {}
    for sym, f in frames.items():
        w = wb.weekly(f, today)
        if len(w) < 60:
            continue
        r, total = stock_rows(sym, w, gb.growth_table(quarters, cik_of.get(sym)))
        totals[sym] = total
        rows += [(d, sym, fwd, sig, pers, dv) for d, fwd, sig, pers, dv in r]
    panel = pd.DataFrame(rows, columns=['date', 'sym', 'fwd', 'signal', 'pers', 'dv'])
    if panel.empty:
        return dict(schema='growth-persistence-v1', stocks=0)
    panel['excess'] = panel['fwd'] - panel.groupby('date')['fwd'].transform('mean')
    panel['bucket'] = panel['pers'].map(bucket)
    med = panel.groupby('date')['dv'].transform('median')
    split = pd.Timestamp(SPLIT)
    r = dict(schema='growth-persistence-v1', stocks=int(panel['sym'].nunique()), dates=int(panel['date'].nunique()),
             first=str(panel['date'].min().date()), last=str(panel['date'].max().date()),
             method1=excess_by_bucket(panel), method2=rank_ic(panel),
             method2_signals=rank_ic(panel[panel['signal']]), method3=portfolios(panel),
             method4=lookahead(panel, totals),
             early=excess_by_bucket(panel, lambda s: s['date'] < split),
             late=excess_by_bucket(panel, lambda s: s['date'] >= split),
             large=excess_by_bucket(panel.assign(big=panel['dv'] >= med), lambda s: s['big']),
             small=excess_by_bucket(panel.assign(big=panel['dv'] >= med), lambda s: ~s['big']))
    m1, m3 = r['method1'], r['method3']
    hi = m1['HIGH']
    checks = dict(
        a=bool(hi['excess'] is not None and hi['excess'] > 0 and (hi['t'] or 0) >= T_PASS
               and (hi['years_positive'] or 0) >= SHARE_PASS),
        b=bool(m1['LOW']['excess'] is not None and m1['LOW']['excess'] < 0),
        c=bool(m3['spread']['mean'] is not None and m3['spread']['mean'] > 0 and (m3['spread']['t'] or 0) >= T_PASS),
        d=bool((r['early']['HIGH']['excess'] or 0) > 0 and (r['late']['HIGH']['excess'] or 0) > 0))
    r['checks'] = checks
    r['confirmed'] = all(checks.values())
    return r


def _p(x):
    return wb._p(x)


def _tt(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.1f}'


def _ic(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:+.3f}'


def _bucket_table(m):
    lines = ['| Persistence | Signals | Dates | Mean excess 13 w | t | Years positive |', '|---|---:|---:|---:|---:|---:|']
    for b in BUCKETS:
        x = m[b]
        yp = '—' if x['years_positive'] is None else f"{100 * x['years_positive']:.0f}%"
        lines.append(f"| {b} | {x['signals']} | {x['dates']} | {_p(x['excess'])} | {_tt(x['t'])} | {yp} |")
    return lines + ['']


def report(r):
    if not r.get('stocks'):
        return '# Growth persistence: back test\n\nNo data.\n'
    lines = ['# Growth persistence: back test', '',
             f"{r['stocks']} US stocks, {r['dates']} quarterly sample dates from {r['first']} to {r['last']}. "
             'Persistence = growth quarters among the last 8 usable ones (HIGH >= 5, MID 3-4, LOW <= 2). Excess = '
             '13-week return minus the mean of all liquid stocks on that date. SEC data starts in 2009, so the test '
             "cannot start in 2000. Survivorship: today's ticker map.", '',
             '## Method 1: strict-screen signals by persistence (decides a, b)', ''] + _bucket_table(r['method1'])
    m2, m2s = r['method2'], r['method2_signals']
    lines += ['## Method 2: rank correlation of persistence with the 13-week return', '',
              '| Population | Dates | Mean IC | t |', '|---|---:|---:|---:|',
              f"| All liquid stocks | {m2['dates']} | {_ic(m2['ic'])} | {_tt(m2['t'])} |",
              f"| Screen signals only | {m2s['dates']} | {_ic(m2s['ic'])} | {_tt(m2s['t'])} |", '']
    m3 = r['method3']
    lines += ['## Method 3: portfolios, equal weight, rebalanced quarterly (decides c)', '',
              '| Portfolio | CAGR | Max drawdown | Quarters invested | Mean names |', '|---|---:|---:|---:|---:|']
    for k, name in (('HIGH', 'HIGH-persistence signals'), ('LOW', 'LOW-persistence signals'), ('ALL', 'All liquid stocks')):
        x = m3[k]
        names = '—' if x['mean_names'] is None else f"{x['mean_names']:.0f}"
        lines.append(f"| {name} | {_p(x['cagr'])} | {_p(x['max_dd'])} | {100 * x['invested']:.0f}% | {names} |")
    sp = m3['spread']
    lines += ['', f"HIGH minus LOW per quarter: {_p(sp['mean'])}, t {_tt(sp['t'])}, {sp['quarters']} quarters.", '']
    m4 = r['method4']
    if m4:
        lines += ['## Method 4: the look-ahead version (biased, for comparison only)', '',
                  'Signals grouped by how often the stock signals over the WHOLE sample, as in the first reading.', '',
                  '| Group | Stocks | Mean excess 13 w | t |', '|---|---:|---:|---:|']
        for k, name in (('often', 'Signals often (top third)'), ('rarely', 'Signals rarely (bottom third)')):
            x = m4.get(k) or {}
            lines.append(f"| {name} | {x.get('stocks', 0)} | {_p(x.get('excess'))} | {_tt(x.get('t'))} |")
        lines.append('')
    for key, title in (('early', '2012-2018'), ('late', '2019-now'), ('large', 'above-median dollar volume'),
                       ('small', 'below-median dollar volume')):
        lines += [f'## Method 5: {title} (d uses the two periods)', ''] + _bucket_table(r[key])
    c = r['checks']
    names = dict(a='HIGH excess > 0, t >= 2, >= 60% of years', b='LOW excess < 0', c='HIGH-LOW spread > 0, t >= 2',
                 d='HIGH positive in both periods')
    lines += ['## Decision', '', '| Rule | Holds |', '|---|---|'] + [f"| {k}: {names[k]} | {'yes' if v else 'no'} |"
                                                                    for k, v in c.items()]
    lines += ['', '**Verdict:** ' + ('confirmed: persistent growers in the screen beat the market and the rare ones lose.'
                                     if r['confirmed'] else 'not confirmed with point-in-time persistence.'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    quarters = gb.collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
                          range(gb.FIRST_YEAR, gb.LAST_YEAR + 1))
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
