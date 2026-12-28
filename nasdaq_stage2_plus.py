"""InvestorAce™ study: can the Nasdaq-100 stage-2 rule F be improved? (owner, 27 Dec 2026: "both" - improve the
Nasdaq bot next to the earnings-surprise study).

F = the 5 strongest of QQQ's top 20 in stage 2 (6-month return skipping the last month), equal weight, monthly
(nasdaq_stage2_backtest.py; the paper bot follows it). Three changes, fixed before the run, nothing else tried:
  FM   all cash (13-week T-bill) while QQQ closes below its 200-day average; checked daily, acts at that close
  FV   inverse-volatility weights: 1 / standard deviation of the last 60 daily returns
  FMV  both
Same universe, costs (0.1% per side), proxies and rebalance dates as F.
Passes (fixed before the run): CAGR / |max drawdown| above F's in 2004-2019 (data F was not built on) and in
2019-2026, and CAGR over the whole period at most 1 point below F's. Paper research only: the bot changes only if one
passes and the owner decides.
"""
import json
from pathlib import Path

import pandas as pd

import nasdaq_stage2_backtest as nb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'nasdaq_stage2_plus.json'
OUT_MD = ROOT / 'backtests' / 'nasdaq_stage2_plus.md'
CUT = pd.Timestamp('2019-10-01')
VARIANTS = ['A', 'B', 'F'] + nb.PLUS


def verdict(whole, new, seen):
    out = {}
    for v in nb.PLUS:
        ok = all(p[v]['ratio'] is not None and p['F']['ratio'] is not None and p[v]['ratio'] > p['F']['ratio']
                 for p in (new, seen)) and whole[v]['cagr'] >= whole['F']['cagr'] - 0.01
        out[v] = bool(ok)
    return out


def _row(v, r):
    return (f"| {v} {r['name']} | x{r['multiple']:.1f} | {r['cagr'] * 100:.1f}% | {r['mdd'] * 100:.0f}% | "
            f"{r['ratio']:.2f} | {r['invested'] * 100:.0f}% | {r['turnover']:.1f}x |")


def report(res):
    L = [f"# InvestorAce™ — improving the Nasdaq-100 stage-2 rule F ({res['end']})", '',
         f"Period {res['start']} to {res['end']}. F = 5 strongest of QQQ's top 20 in stage 2. Rules fixed before the "
         'run; paper research only.', '']
    for key, title in (('whole', 'Whole period'), ('new', '2004–2019 (not used to build F)'), ('seen', '2019–2026')):
        L += [f'## {title}', '', '| Variant | Growth of 1 | CAGR | Max drawdown | CAGR / maxDD | Avg invested | '
              'Turnover / yr |', '|---|---:|---:|---:|---:|---:|---:|']
        L += [_row(v, res[key][v]) for v in VARIANTS]
        L.append('')
    years = sorted(res['whole']['F']['yearly'])
    L += ['## Calendar years', '', '| Year | ' + ' | '.join(VARIANTS) + ' |', '|---|' + '---:|' * len(VARIANTS)]
    for y in years:
        L.append(f'| {y} | ' + ' | '.join(f"{res['whole'][v]['yearly'].get(y, 0) * 100:+.1f}%" for v in VARIANTS)
                 + ' |')
    L += ['', '## Verdict (beats F on CAGR / max drawdown in both periods, CAGR at most 1 point below F)', '']
    L += [f"- {v} {nb.NAMES[v]}: {'passes' if ok else 'does not pass'}" for v, ok in res['verdict'].items()]
    L += ['', f"Market filter today: QQQ {'above' if res['risk_on'] else 'below'} its 200-day average.", '']
    return '\n'.join(L)


def main():
    import yfinance as yf
    snaps = nb.load_snapshots()
    tickers = sorted({t for s in snaps.values() for t in s}) + ['QQQ']
    real = [t for t in tickers if not t.startswith('X:')]
    raw = yf.download(real + ['^IRX'], start='2003-06-01', auto_adjust=False, progress=False, threads=True)
    adj = raw['Adj Close']
    close = adj[[t for t in real if t in adj.columns]].dropna(how='all')
    cash = adj['^IRX'].ffill()
    close = nb.with_proxies(close, snaps)
    start = min(snaps) + pd.Timedelta(days=1)
    whole = nb.simulate(close, cash, snaps, start, variants=VARIANTS)
    new = nb.simulate(close, cash, snaps, start, CUT, variants=VARIANTS)
    seen = nb.simulate(close, cash, snaps, CUT, variants=VARIANTS)
    res = dict(start=str(close.loc[start:].index[0].date()), end=str(close.index[-1].date()), whole=whole, new=new,
               seen=seen, verdict=verdict(whole, new, seen), risk_on=nb.risk_on(close))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(res, indent=1, default=str) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(res), encoding='utf-8')
    print(report(res))


if __name__ == '__main__':
    main()
