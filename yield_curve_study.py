"""Yield-curve study: does another Treasury spread warn better than the 10y−5y leg macro.py uses?

Research only. macro.py keeps its 10y−5y credit-stress leg (^TNX − ^FVX inverted → +35); nothing here
changes a trading rule. A variant would need to pass the repo's tests first ("nicht getestet" until then).

Data (both in data/, fetched 2026-12-12):
    h15-monthly.csv   Fed H.15 constant-maturity yields, month-end (3m from 1981-09, 2y/5y/10y from 1976-06)
    spx-monthly.json  S&P 500 monthly closes since 1976-01 (TradingView SP:SPX)

For every month with a reading: is the spread inverted (< 0)? Then the S&P 500 return over the next
12 months and the deepest drop below that month's close within the next 18 months. A signal is useful
when inverted months are followed by more large drops than normal months. Episode = first inverted
month after at least 3 non-inverted months.

Usage: python yield_curve_study.py [--out research/yield-curve-study-<date>.md]
"""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CURVES = {  # name: (long leg, short leg)
    '10y−5y (macro.py today)': ('y10', 'y5'),
    '2s5s (5y−2y)': ('y5', 'y2'),
    '2s10s (10y−2y)': ('y10', 'y2'),
    '3m10y (10y−3m)': ('y10', 'y3m'),
}
DROP = 0.15          # a "large drop": 15% or more below the signal month's close
HORIZON_RET, HORIZON_DD = 12, 18


def load_yields(path=ROOT / 'data' / 'h15-monthly.csv'):
    lines = [ln for ln in Path(path).read_text().splitlines() if not ln.startswith('#')]
    out = {}
    for row in csv.DictReader(lines):
        out[row['month']] = {k: float(row[k]) for k in ('y3m', 'y2', 'y5', 'y10') if row[k]}
    return out


def load_spx(path=ROOT / 'data' / 'spx-monthly.json'):
    return json.loads(Path(path).read_text())['closes']


def forward(months, closes, i):
    """12-month return and 18-month max drawdown from month i; None where the window is incomplete.
    The last month is treated as still forming and never used as an end point."""
    done = len(months) - 1
    ret = closes[months[i + HORIZON_RET]] / closes[months[i]] - 1 if i + HORIZON_RET < done else None
    dd = None
    if i + HORIZON_DD < done:
        low = min(closes[m] for m in months[i + 1:i + HORIZON_DD + 1])
        dd = low / closes[months[i]] - 1
    return ret, dd


def spread_series(yields, long_leg, short_leg):
    return {m: y[long_leg] - y[short_leg] for m, y in sorted(yields.items()) if long_leg in y and short_leg in y}


def episodes(spread, gap=3):
    starts, calm = [], gap
    for m in sorted(spread):
        if spread[m] < 0:
            if calm >= gap:
                starts.append(m)
            calm = 0
        else:
            calm += 1
    return starts


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def study(yields, closes):
    months = sorted(closes)
    pos = {m: i for i, m in enumerate(months)}
    results = {}
    for name, (lo, sh) in CURVES.items():
        s = spread_series(yields, lo, sh)
        inv = {'ret': [], 'dd': []}
        norm = {'ret': [], 'dd': []}
        for m, v in s.items():
            if m not in pos:
                continue
            ret, dd = forward(months, closes, pos[m])
            bucket = inv if v < 0 else norm
            if ret is not None:
                bucket['ret'].append(ret)
            if dd is not None:
                bucket['dd'].append(dd)
        eps = episodes(s)
        ep_rows = []
        for m in eps:
            ret, dd = forward(months, closes, pos[m]) if m in pos else (None, None)
            ep_rows.append({'start': m, 'ret12': ret, 'dd18': dd})
        hit = lambda b: _mean([1.0 if d <= -DROP else 0.0 for d in b['dd']])
        last = max(s)
        results[name] = {
            'first': min(s), 'months': len(s), 'inverted_share': _mean([1.0 if v < 0 else 0.0 for v in s.values()]),
            'ret12_inverted': _mean(inv['ret']), 'ret12_normal': _mean(norm['ret']),
            'drop_rate_inverted': hit(inv), 'drop_rate_normal': hit(norm),
            'n_inverted_dd': len(inv['dd']), 'n_normal_dd': len(norm['dd']),
            'episodes': ep_rows, 'latest': (last, s[last]),
        }
    return results


def _p(x, nd=1):
    return '—' if x is None else f'{x * 100:+.{nd}f}%'


def report(results):
    out = ['# Yield-curve study: 10y−5y vs 2s5s, 2s10s and 3m10y', '',
           'Status: **research only, nicht getestet**. `macro.py` keeps its 10y−5y leg; no rule changed.', '',
           f'Large drop = S&P 500 at least {DROP:.0%} below the signal month close within {HORIZON_DD} months. '
           'Monthly data; overlapping windows, so months are not independent observations.', '',
           '| Curve | Since | Inverted months | 12m return inverted / normal | Large-drop rate inverted / normal | Latest |',
           '|---|---|---|---|---|---|']
    for name, r in results.items():
        lift = ''
        if r['drop_rate_inverted'] is not None and r['drop_rate_normal']:
            lift = f' (×{r["drop_rate_inverted"] / r["drop_rate_normal"]:.1f})'
        out.append(f'| {name} | {r["first"]} | {r["inverted_share"]:.0%} | {_p(r["ret12_inverted"])} / {_p(r["ret12_normal"])} | '
                   f'{_p(r["drop_rate_inverted"], 0).lstrip("+")} / {_p(r["drop_rate_normal"], 0).lstrip("+")}{lift} | '
                   f'{r["latest"][0]}: {r["latest"][1]:+.2f} pp |')
    out += ['', '## Inversion episodes', '']
    for name, r in results.items():
        eps = ', '.join(f'{e["start"]} (12m {_p(e["ret12"], 0)}, max drop {_p(e["dd18"], 0)})' for e in r['episodes'])
        out.append(f'- **{name}**: {eps or "none"}')
    lifts = {n: r['drop_rate_inverted'] / r['drop_rate_normal'] for n, r in results.items()
             if r['drop_rate_inverted'] is not None and r['drop_rate_normal']}
    best = max(lifts, key=lifts.get) if lifts else None
    out += ['', '## Reading', '',
            f'- Highest large-drop lift: **{best}** (×{lifts[best]:.1f}).' if best else '- No curve has enough data.',
            '- Inversions are rare events (a handful of episodes since 1976), so every rate above rests on few cycles.',
            '- A curve only earns a place in `macro.py` if a variant passes the repo tests and a point-in-time backtest; '
            'until then this file is evidence, not a rule.',
            '', 'Sources: Federal Reserve H.15 (data/h15-monthly.csv), S&P 500 monthly closes (data/spx-monthly.json).', '']
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', default=str(ROOT / 'research' / 'yield-curve-study-2026-12-12.md'))
    args = ap.parse_args(argv)
    text = report(study(load_yields(), load_spx()))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
