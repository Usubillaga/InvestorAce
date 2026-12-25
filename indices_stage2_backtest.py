"""The 5 strongest leaders in stage 2, compared across four indices (25 Dec 2026, the user: "compare the indices,
the 5 of the Nasdaq, S&P, Dow, DAX").

Same rules and code as nasdaq_stage2_backtest.py; only the universe and the benchmark change.
Universe, point in time: the 20 largest holdings at each quarter end of the index fund, from its N-PORT-P filings
at the SEC (research/index_top20.json), used from the first session after the date:
  Nasdaq-100  QQQ          (research/nasdaq100_top20.json, the quarterly lists since Sep 2019)
  S&P 500     SPY
  Dow Jones   DIA          (price-weighted, as the Dow)
  DAX         EWG's lists  (MSCI Germany; its top 20 are DAX members). Benchmark ^GDAXI, a total-return index,
                           prices in euro.
Period: Oct 2019 - today for all four, the only span with quarterly lists for every fund. For the Nasdaq-100 this
is the span in which F did best; 2004-2019, where F lost to B, is in backtests/nasdaq_stage2.md.
Variants (fixed in nasdaq_stage2_backtest.py): A the index, B the top 20 by index weight, F the 5 strongest in
stage 2 (6-month return skipping the last month, monthly), G F plus close above the 200-day average (the user's
rule), H G held 6 months (January and July).
Cash earns the US 13-week T-bill for all four (a simplification for the DAX). Paper research only; no InvestorAce
rule reads this.
"""
import json
from pathlib import Path

import pandas as pd

import nasdaq_stage2_backtest as ns

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'indices_stage2.json'
OUT_MD = ROOT / 'backtests' / 'indices_stage2.md'
VARS = ['A', 'B', 'F', 'G', 'H']
INDICES = [('Nasdaq-100', 'QQQ', None), ('S&P 500', 'SPY', 'SPY'), ('Dow Jones', 'DIA', 'DIA'),
           ('DAX', '^GDAXI', 'EWG')]
START = pd.Timestamp('2019-10-01')


def load(key):
    if key is None:
        return {k: v for k, v in ns.load_snapshots().items() if k >= pd.Timestamp('2019-09-01')}
    d = json.loads((ROOT / 'research' / 'index_top20.json').read_text())['indices'][key]
    return {pd.Timestamp(k): {t: w for t, w in v} for k, v in sorted(d.items())}


def run_one(close, cash, snaps, bench):
    ns.BENCH = bench
    close = ns.with_proxies(close, snaps)
    res = ns.simulate(close, cash, snaps, max(START, min(snaps) + pd.Timedelta(days=1)), variants=VARS)
    return res, ns.today_picks(close, snaps)


def report(r):
    out = ['# The 5 strongest leaders in stage 2, four indices (point-in-time top 20, out of sample)', '',
           f"Period {r['start']} to {r['end']}. Lists: the index fund's 20 largest holdings each quarter end (SEC N-PORT).", '',
           '| Index | A index | B top 20 | F 5 strongest, stage 2 | G F + above 200-day | H G held 6 months |',
           '|---|---|---|---|---|---|']
    for name, x in r['indices'].items():
        out.append(f'| {name} | ' + ' | '.join(
            f"x{x['res'][v]['multiple']:.2f}, {x['res'][v]['cagr']*100:.1f}% / {x['res'][v]['mdd']*100:.0f}%" for v in VARS) + ' |')
    out += ['', 'Each cell: growth of 1 (compounded), CAGR / max drawdown.', '', 'Calendar years (A / B / G):', '']
    for name, x in r['indices'].items():
        ys = sorted(x['res']['A']['yearly'])
        out.append(f'- {name}: ' + '; '.join(
            f"{y} {x['res']['A']['yearly'][y]*100:+.0f}/{x['res']['B']['yearly'].get(y, 0)*100:+.0f}/{x['res']['G']['yearly'].get(y, 0)*100:+.0f}"
            for y in ys))
    out += ['', 'G today (5 strongest in stage 2 and above the 200-day average, latest list):', '']
    for name, x in r['indices'].items():
        t = x['today']
        out.append(f"- {name} (list of {t['snapshot']}): {', '.join(t['G']) or 'none'}; 6-month return skipping the last month: "
                   + ', '.join(f'{k} {v*100:+.0f}%' for k, v in sorted(t['momentum'].items(), key=lambda kv: -kv[1])[:8]))
    out += ['', 'Names without price history (trade as the benchmark): ' + ', '.join(
        f"{n}: {', '.join(x['missing']) or 'none'}" for n, x in r['indices'].items()),
            '', 'Paper research only; no InvestorAce rule reads this.']
    return '\n'.join(out) + '\n'


def main():
    import yfinance as yf
    r = dict(indices={})
    irx = yf.download(['^IRX'], start='2018-06-01', auto_adjust=False, progress=False)['Adj Close']
    irx = irx['^IRX'] if isinstance(irx, pd.DataFrame) else irx
    for name, bench, key in INDICES:
        snaps = load(key)
        tickers = sorted({t for s in snaps.values() for t in s})
        real = [t for t in tickers if not t.startswith('X:')] + [bench]
        adj = yf.download(real, start='2018-06-01', auto_adjust=False, progress=False, threads=True)['Adj Close']
        close = adj[[t for t in real if t in adj.columns]].dropna(subset=[bench]).ffill(limit=5)
        missing = sorted(t for t in tickers if t not in close.columns or close[t].isna().all())
        cash = irx.reindex(close.index).ffill().bfill()
        res, today = run_one(close, cash, snaps, bench)
        r['indices'][name] = dict(benchmark=bench, res=res, today=today, missing=missing)
        r['start'], r['end'] = str(START.date()), str(close.index[-1].date())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=str))
    OUT_MD.write_text(report(r))
    print(report(r))


if __name__ == '__main__':
    main()
