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
Period: from the first list to today: Oct 2004 for the Nasdaq-100, S&P 500 and Dow (before Sep 2019 the funds'
annual / semi-annual reports, after it N-PORT), Dec 2019 for the DAX (EWG's N-PORT lists only). Each index is also
reported for 2004-2019 and 2019-today on their own, because in the Nasdaq-100 F lost in the first and won in the second.
Extension to 2004 for the S&P 500 and Dow asked for by the user on 25 Dec 2026.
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
CUT = pd.Timestamp('2019-10-01')


def load(key):
    if key is None:
        return ns.load_snapshots()
    d = json.loads((ROOT / 'research' / 'index_top20.json').read_text())['indices'][key]
    return {pd.Timestamp(k): {t: w for t, w in v} for k, v in sorted(d.items())}


def run_one(close, cash, snaps, bench):
    ns.BENCH = bench
    close = ns.with_proxies(close, snaps)
    start = min(snaps) + pd.Timedelta(days=1)
    res = ns.simulate(close, cash, snaps, start, variants=VARS)
    parts = {}
    if start < CUT:
        parts['2004-2019'] = ns.simulate(close, cash, snaps, start, CUT, variants=VARS)
        parts['2019-today'] = ns.simulate(close, cash, snaps, CUT, variants=VARS)
    return res, parts, ns.today_picks(close, snaps), str(close.loc[start:].index[0].date())


def g_log(close, snaps, since='2025-12-01'):
    """Check asked for by the user on 26 Dec 2026 (G lost 32% on the S&P 500 in 2026): G's picks at each month start,
    each pick's return to the next month start, and any one-day price move beyond +-35% (a sign of a data error)."""
    days = close.loc[since:].index
    starts = [d for i, d in enumerate(days) if i == 0 or d.month != days[i - 1].month]
    rows = []
    for a, b in zip(starts, starts[1:] + [days[-1]]):
        cur = [s for s in sorted(snaps) if s < a][-1]
        snap = snaps[cur]
        st = ns.stage2_flags(close[[t for t in snap if t in close.columns]], a)
        pick = ns.targets('G', a, snap, None, close, dict(st), snap_day=cur)
        rows.append(dict(month=str(a.date())[:7], picks={t: round(float(close.at[b, t] / close.at[a, t] - 1), 3) for t in pick}))
    held = sorted({t for r in rows for t in r['picks']})
    ret = close[held].loc[since:].pct_change()
    jumps = [(str(d.date()), t, round(float(v), 2)) for d, row in ret.iterrows() for t, v in row.items() if abs(v) > 0.35]
    return dict(months=rows, jumps=jumps)


def report(r):
    out = ['# The 5 strongest leaders in stage 2, four indices (point-in-time top 20, out of sample)', '',
           f"To {r['end']}. Lists: the index fund's 20 largest holdings (SEC: annual / semi-annual reports, then N-PORT).", '',
           '| Index, period | A index | B top 20 | F 5 strongest, stage 2 | G F + above 200-day | H G held 6 months |',
           '|---|---|---|---|---|---|']
    for name, x in r['indices'].items():
        for lab, res in [(f"whole, from {x['start']}", x['res'])] + list(x['parts'].items()):
            out.append(f'| {name}, {lab} | ' + ' | '.join(
                f"x{res[v]['multiple']:.2f}, {res[v]['cagr']*100:.1f}% / {res[v]['mdd']*100:.0f}%" for v in VARS) + ' |')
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
    for name, x in r['indices'].items():
        if 'g_log' not in x:
            continue
        out += ['', f'## Check: G on the {name} month by month since Dec 2025', '', '| Month | Picks and return to the next month start | G |', '|---|---|---|']
        for m in x['g_log']['months']:
            pk = m['picks']
            out.append(f"| {m['month']} | " + ', '.join(f'{t} {v*100:+.0f}%' for t, v in pk.items())
                       + f" | {sum(pk.values()) / max(1, len(pk)) * 100:+.1f}% |")
        out += ['', 'One-day moves beyond 35% in these names: ' + (', '.join(f'{d} {t} {v*100:+.0f}%' for d, t, v in x['g_log']['jumps']) or 'none')]
    out += ['', 'Names without price history (trade as the benchmark): ' + ', '.join(
        f"{n}: {', '.join(x['missing']) or 'none'}" for n, x in r['indices'].items()),
            '', 'Paper research only; no InvestorAce rule reads this.']
    return '\n'.join(out) + '\n'


def main():
    import yfinance as yf
    r = dict(indices={})
    irx = yf.download(['^IRX'], start='2003-06-01', auto_adjust=False, progress=False)['Adj Close']
    irx = irx['^IRX'] if isinstance(irx, pd.DataFrame) else irx
    for name, bench, key in INDICES:
        snaps = load(key)
        tickers = sorted({t for s in snaps.values() for t in s})
        real = [t for t in tickers if not t.startswith('X:')] + [bench]
        adj = yf.download(real, start='2003-06-01', auto_adjust=False, progress=False, threads=True)['Adj Close']
        close = adj[[t for t in real if t in adj.columns]].dropna(subset=[bench]).ffill(limit=5)
        missing = sorted(t for t in tickers if t not in close.columns or close[t].isna().all())
        cash = irx.reindex(close.index).ffill().bfill()
        res, parts, today, first = run_one(close, cash, snaps, bench)
        r['indices'][name] = dict(benchmark=bench, start=first, res=res, parts=parts, today=today, missing=missing)
        if key in ('SPY', None):
            r['indices'][name]['g_log'] = g_log(ns.with_proxies(close, snaps), snaps)
        r['end'] = str(close.index[-1].date())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=str))
    OUT_MD.write_text(report(r))
    print(report(r))


if __name__ == '__main__':
    main()
