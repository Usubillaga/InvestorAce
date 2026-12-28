"""InvestorAce™ study: the 2x-volume hammer in an uptrend on all US stocks (owner, 26 Dec 2026: "test the 2x volume
hammer with all US stocks").

Why: on S&P 500 members (hammer_volume_sma200.md) a green hammer with volume >= 2x its 20-day average, after a
10-day fall, close above the SMA 200 beat any uptrend day by about one point over 20 sessions (403 signals, t 3.4).
It was one of 11 variant tests and the SMA 200 filter came after the first run; the Nasdaq-100 and DAX checks had
only 40 signals each. Stocks that were never in the S&P 500 are data that study never saw.

Universe: every company listed on the NYSE or Nasdaq in the SEC's company_tickers_exchange.json today (one ticker
per company, the first the SEC lists; funds, ETFs and ETNs by name left out), daily Yahoo bars adjusted for splits
and dividends, signals 2000-now. Only companies that still exist: delisted and bankrupt stocks are missing, which
flatters every return; signals and baseline come from the same stocks and days, so the comparison between them is
affected less. Liquidity, for signals and baseline alike: close >= $5 and 20-day average dollar volume >= $1M.

Fixed before the run:
  signal     the S&P 500 rule as is (hammer_volume_study.features): green hammer, volume >= 2x (and, beside it,
             1.5x), close below the close 10 sessions earlier, close above the SMA 200
  entry      next session's open; excess = return minus the S&P 500 (^GSPC) to the close 5, 20, 60 sessions later
  baseline   every liquid uptrend day (close above the SMA 200) of the same stocks
  groups     never in the S&P 500 since 1996 (new data, decides), ever in it (as before), all
  passes     the 2x signal in the never-in-S&P group: mean and median 20-session excess above that group's
             baseline in 2000-2012 and in 2013-now, and t >= 2.0 on monthly means

Research only: no rule in InvestorAce reads this.
"""
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_volume_study as hv

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'hammer_allus.json'
OUT_MD = ROOT / 'backtests' / 'hammer_allus.md'
TICKERS_URL = 'https://www.sec.gov/files/company_tickers_exchange.json'
START = pd.Timestamp('2000-01-01')
SPLIT = pd.Timestamp('2013-01-01')
HORIZONS = (5, 20, 60)
JUDGE = 20
MIN_PRICE, MIN_DOLLAR_VOL = 5.0, 1e6
T_PASS = 2.0
SAMPLE = 150                      # baseline days kept per stock, horizon and half for the median (the mean uses all)
VARIANTS = {'main_vol2': 'Green hammer, volume >= 2x, after a 10-day fall, above the SMA 200',
            'main': 'Same, volume >= 1.5x'}
GROUPS = {'never': 'Never in the S&P 500 (new data, decides)', 'ever': 'Ever in the S&P 500', 'all': 'All'}
FUND = re.compile(r'\b(ETF|ETN|ETFS|FUND|PROSHARES|ISHARES|SPDR|INVESCO DB)\b', re.I)


def universe(data):
    """Tickers from the SEC file's rows [cik, name, ticker, exchange]: NYSE and Nasdaq, one per company, no funds."""
    seen, out = set(), []
    for cik, name, ticker, exchange in data:
        if exchange not in ('NYSE', 'Nasdaq') or cik in seen or not ticker:
            continue
        if not re.fullmatch(r'[A-Z]{1,5}(-[A-Z])?', ticker) or FUND.search(name or ''):
            continue
        seen.add(cik)
        out.append(ticker)
    return out


def fetch_universe(url=TICKERS_URL):
    import urllib.request
    agent = os.environ.get('SEC_USER_AGENT') or 'InvestorAce research bot research@example.com'
    req = urllib.request.Request(url, headers={'User-Agent': agent})
    with urllib.request.urlopen(req, timeout=60) as r:
        return universe(json.loads(r.read().decode('utf-8'))['data'])


class Acc:
    """Baseline excess returns: exact mean from sums, median from a per-stock random sample."""

    def __init__(self, seed=11):
        self.sum, self.n, self.sample = {}, {}, {}
        self.rng = np.random.default_rng(seed)

    def add(self, key, values):
        values = values[~np.isnan(values)]
        if not values.size:
            return
        self.sum[key] = self.sum.get(key, 0.0) + float(values.sum())
        self.n[key] = self.n.get(key, 0) + int(values.size)
        pick = values if values.size <= SAMPLE else self.rng.choice(values, SAMPLE, replace=False)
        self.sample.setdefault(key, []).append(pick)

    def stats(self, key):
        n = self.n.get(key, 0)
        if not n:
            return {'n': 0, 'mean': None, 'median': None}
        return {'n': n, 'mean': self.sum[key] / n, 'median': float(np.median(np.concatenate(self.sample[key])))}


def scan(t, f, idx, group, acc, events, start=START, split=SPLIT):
    """Add one stock's baseline days and signals (rows go to events[variant])."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 260:
        return
    ix = idx.reindex(f.index)
    o, h, l, c = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close'))
    v = f['Volume'].to_numpy(float)
    flags = hv.features(o, h, l, c, v)
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        liquid = (c >= MIN_PRICE) & (dollar >= MIN_DOLLAR_VOL)
    dates = f.index
    ok = (dates >= start) & flags['above'] & liquid
    late = dates >= split
    fw = hv.forward(o, c, ix['Open'].to_numpy(float), ix['Close'].to_numpy(float), horizons=HORIZONS)
    for k in HORIZONS:
        ex = fw[k][1]
        for g in (group, 'all'):
            acc.add((g, 'early', k), ex[ok & ~late])
            acc.add((g, 'late', k), ex[ok & late])
    for name in VARIANTS:
        for i in np.flatnonzero(flags[name] & ok):
            row = {'ticker': t, 'date': str(dates[i].date()), 'group': group}
            for k in HORIZONS:
                x = fw[k][1][i]
                row[f'x{k}'] = None if math.isnan(x) else float(x)
            rr = hv.rise(o, l, c, i)
            if rr:
                row['rise'], row['peak'] = rr[0], rr[1]
            events[name].append(row)


def combine(acc, g, k, part):
    if part != 'all':
        return acc.stats((g, part, k))
    a, b = acc.stats((g, 'early', k)), acc.stats((g, 'late', k))
    n = a['n'] + b['n']
    if not n:
        return {'n': 0, 'mean': None, 'median': None}
    mean = ((a['mean'] or 0) * a['n'] + (b['mean'] or 0) * b['n']) / n
    samples = acc.sample.get((g, 'early', k), []) + acc.sample.get((g, 'late', k), [])
    return {'n': n, 'mean': mean, 'median': float(np.median(np.concatenate(samples)))}


def summarize(events, acc, split=SPLIT):
    out = {'baseline': {}, 'variants': {}}
    for g in GROUPS:
        out['baseline'][g] = {part: {str(k): combine(acc, g, k, part) for k in HORIZONS}
                              for part in ('all', 'early', 'late')}
    for name, rows in events.items():
        out['variants'][name] = {}
        for g in GROUPS:
            sel = rows if g == 'all' else [r for r in rows if r['group'] == g]
            res = {'n': len(sel), 'stocks': len({r['ticker'] for r in sel})}
            for part, ps in (('all', sel), ('early', [r for r in sel if pd.Timestamp(r['date']) < split]),
                             ('late', [r for r in sel if pd.Timestamp(r['date']) >= split])):
                res[part] = {f'x{k}': hv._stats([r[f'x{k}'] for r in ps]) for k in HORIZONS}
                res[part]['n'] = len(ps)
            j = [r for r in sel if r[f'x{JUDGE}'] is not None]
            res['t'] = hv.monthly_t([r['date'] for r in j], [r[f'x{JUDGE}'] for r in j])
            rs = [r for r in sel if 'rise' in r]
            res['rise'] = {'gain': hv._stats([r['rise'] for r in rs]), 'peak': hv._stats([r['peak'] for r in rs])}
            res['passes'] = passes(res, out['baseline'][g])
            out['variants'][name][g] = res
    out['decides'] = out['variants']['main_vol2']['never']['passes']
    last = sorted(events['main_vol2'], key=lambda r: r['date'])[-15:]
    out['recent'] = [f'{r["ticker"]} {r["date"]}' for r in last]
    return out


def passes(res, base):
    for part in ('early', 'late'):
        x, b = res[part][f'x{JUDGE}'], base[part][str(JUDGE)]
        if not x.get('n') or b['mean'] is None:
            return False
        if not (x['mean'] > b['mean'] and x['median'] > b['median']):
            return False
    return res['t'] is not None and res['t'] >= T_PASS


def _p(x):
    return '—' if x is None else f'{x * 100:+.2f}%'


def report(r, meta):
    lines = [f'# InvestorAce™ — 2×-volume hammer in an uptrend, all US stocks ({meta["asof"]})', '',
             f'NYSE and Nasdaq companies listed today (SEC ticker file, one ticker per company, funds left out): '
             f'{meta["stocks"]:,} with Yahoo prices of {meta["tickers"]:,}; {meta["never"]:,} never in the S&P 500 '
             f'since 1996. Signals 2000–{meta["asof"][:4]}, close ≥ ${MIN_PRICE:.0f} and 20-day dollar volume ≥ '
             '$1M. Only companies that still exist (survivorship: returns are flattered, the comparison with the '
             'baseline less so). Entry at the next open; excess vs the S&P 500; baseline = every liquid day above '
             'the SMA 200 of the same group. Rules fixed before the run; research only.', '']
    for name, label in VARIANTS.items():
        lines += [f'## {label}', '',
                  '| Group | Signals | Stocks | 5 d | 20 d | 60 d | Median 20 d | Baseline 20 d (mean / median) | '
                  '2000–12 vs base | 2013–now vs base | t | Peak gain (median) | Peak after (median) | Passes |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for g, glabel in GROUPS.items():
            v, b = r['variants'][name][g], r['baseline'][g]
            a = v['all']
            e = [_p(None if v[p][f'x{JUDGE}'].get('mean') is None else
                    v[p][f'x{JUDGE}']['mean'] - (b[p][str(JUDGE)]['mean'] or 0)) for p in ('early', 'late')]
            t = '—' if v['t'] is None else f'{v["t"]:.1f}'
            peak = '—' if v['rise']['peak'].get('median') is None else f'{v["rise"]["peak"]["median"]:.0f} d'
            lines.append(f'| {glabel} | {v["n"]:,} | {v["stocks"]:,} | {_p(a["x5"].get("mean"))} | '
                         f'{_p(a["x20"].get("mean"))} | {_p(a["x60"].get("mean"))} | {_p(a["x20"].get("median"))} | '
                         f'{_p(b["all"]["20"]["mean"])} / {_p(b["all"]["20"]["median"])} | {e[0]} | {e[1]} | {t} | '
                         f'{_p(v["rise"]["gain"].get("median"))} | {peak} | {"yes" if v["passes"] else "no"} |')
        lines.append('')
    lines += ['Columns 5 d / 20 d / 60 d: mean excess vs the S&P 500. "vs base" = signal mean minus baseline mean in '
              'that half. Peak gain = highest close after the entry until the first close below the hammer\'s low '
              '(at most 60 sessions).', '',
              f'**Verdict (2× volume, never in the S&P 500): {"passes" if r["decides"] else "does not pass"}.**', '']
    if r['recent']:
        lines += ['## Latest 2× signals', '', ', '.join(r['recent']), '']
    return '\n'.join(lines)


def main():
    import panic_backtest as pb
    tickers = fetch_universe()
    rows = pb.fetch_members()
    ever = {pb.yahoo(t) for _, m in rows for t in m}
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    acc, events = Acc(), {k: [] for k in VARIANTS}
    got = 0
    step = hv.CHUNK
    for i in range(0, len(tickers), step):                    # one chunk in memory at a time
        frames = hv.download(tickers[i:i + step])
        got += len(frames)
        for t, f in frames.items():
            scan(t, f, idx, 'ever' if t in ever else 'never', acc, events)
        print(f'{min(i + step, len(tickers))}/{len(tickers)} tickers, {got} with prices, '
              f'{len(events["main_vol2"])} 2x signals', file=sys.stderr, flush=True)
    result = summarize(events, acc)
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got,
            'never': sum(1 for t in tickers if t not in ever)}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
