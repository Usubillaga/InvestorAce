"""InvestorAce™ study: hammer candle on high volume in an uptrend, on daily, weekly and monthly candles, in the
S&P 500, the Nasdaq-100 and the DAX (owner, 26 Dec 2026: "check it on the Nasdaq-100 and DAX, but look for a
hammer candle in the week and month").

Confirmation question, fixed before the run: hammer_volume_sma200.md found one variant that passed on S&P 500 daily
bars, a green hammer with volume >= 2x its 20-session average after a 10-session fall, close above the SMA 200
(403 signals, +1.26% vs the S&P 500 after 20 sessions, against +0.23% after any uptrend day). It was one of 11
variant tests and the SMA 200 filter was chosen after the first run, so it counts only if the Nasdaq-100 and the
DAX show it too: on daily bars, mean and median 20-session excess above the uptrend baseline in both.

Candles, the same rule in each timeframe's own periods (built from daily bars; the period in progress is dropped):
  day     SMA 200 days,   volume vs 20 days,   fall vs 10 days,   returns after 5, 20, 60 days,    rise cap 60
  week    SMA 40 weeks,   volume vs 20 weeks,  fall vs 10 weeks,  returns after 1, 4, 13, 26 weeks, cap 26
  month   SMA 10 months,  volume vs 20 months, fall vs 10 months, returns after 1, 3, 6, 12 months, cap 12
  (40 weeks and 10 months are the usual equivalents of 200 days.) Entry at the next period's open; excess = return
  minus the index (^GSPC, ^NDX, ^GDAXI, the last in euro) over the same window; baseline = every period of the same
  stocks with the close above the SMA. Judged at 20 days, 4 weeks and 3 months: mean and median excess above the
  baseline and t >= 2.0 on monthly means.

Universes:
  S&P 500     members on the signal day (point in time, fja05680/sp500), from 2000, as hammer_volume_study.py
  Nasdaq-100  every stock that was among QQQ's 20 largest holdings at any quarter end since Sep 2004
              (research/nasdaq100_top20.json), all their bars from 2004
  DAX         every stock that was among EWG's 20 largest holdings at any quarter end since Nov 2019
              (research/index_top20.json), all their bars from 2000
  The Nasdaq-100 and DAX lists hold today's survivors and winners more than a point-in-time list would. Signal and
  baseline use the same stocks and days, so the comparison between them is affected less than the returns are.

Looser rule (owner, 26 Dec 2026, after the first run): the same without the fall filter, green hammers only or
red ones too; a new test, judged the same way.

Research only: no rule in InvestorAce reads this.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_volume_study as hv

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'hammer_timeframes.json'
OUT_MD = ROOT / 'backtests' / 'hammer_timeframes.md'
T_PASS = 2.0
FRAMES = {
    'day': {'rule': None, 'sma': 200, 'horizons': (5, 20, 60), 'judge': 20, 'cap': 60, 'unit': 'days'},
    'week': {'rule': 'W-FRI', 'sma': 40, 'horizons': (1, 4, 13, 26), 'judge': 4, 'cap': 26, 'unit': 'weeks'},
    'month': {'rule': 'ME', 'sma': 10, 'horizons': (1, 3, 6, 12), 'judge': 3, 'cap': 12, 'unit': 'months'},
}
VARIANTS = {'main': 'Green hammer, volume >= 1.5x, after a fall, above the SMA',
            'main_vol2': 'Same, volume >= 2x (the variant to confirm)',
            # looser rule (owner, 26 Dec 2026: the fall filter left a few hundred weekly signals at most); fixed
            # before its run, judged like the others, a new test and not a confirmation
            'green_vol': 'Green hammer, volume >= 1.5x, above the SMA (no fall filter)',
            'hammer_vol': 'Any hammer, volume >= 1.5x, above the SMA (no fall filter, red too)'}
SHORT = {'main': '1.5×', 'main_vol2': '2×', 'green_vol': 'green, 1.5×, no fall', 'hammer_vol': 'any, 1.5×, no fall'}
UNIVERSES = {'sp500': ('S&P 500', '^GSPC', '2000-01-01'), 'ndx': ('Nasdaq-100', '^NDX', '2004-10-01'),
             'dax': ('DAX', '^GDAXI', '2000-01-01')}


def resample(f, rule, today=None):
    """OHLCV bars of `rule` from daily bars; a last period labelled after the last daily bar (still in progress) is
    dropped."""
    if rule is None or f.empty:
        return f
    g = f.resample(rule)
    out = pd.DataFrame({'Open': g['Open'].first(), 'High': g['High'].max(), 'Low': g['Low'].min(),
                        'Close': g['Close'].last(), 'Volume': g['Volume'].sum()}).dropna(subset=['Close'])
    last = f.index[-1] if today is None else today
    if len(out) and out.index[-1] > last:
        out = out.iloc[:-1]
    return out


def run(frames, idx, members, start, spec):
    """{variant: rows} and the baseline for one universe and one timeframe."""
    hs = spec['horizons']
    idx_b = resample(idx, spec['rule'])
    events = {k: [] for k in VARIANTS}
    base = {k: [] for k in hs}
    for t, f in frames.items():
        f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
        f = f[(f['Open'] > 0) & (f['Close'] > 0)]
        b = resample(f, spec['rule'])
        if len(b) < spec['sma'] + 30:
            continue
        ix = idx_b.reindex(b.index)
        o, h, l, c = (b[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close'))
        v = b['Volume'].to_numpy(float)
        flags = hv.features(o, h, l, c, v, sma_window=spec['sma'])
        fw = hv.forward(o, c, ix['Open'].to_numpy(float), ix['Close'].to_numpy(float), horizons=hs)
        ok = (b.index >= pd.Timestamp(start)) & flags['above']
        if members is not None:
            if t not in members.columns:
                continue
            ok = ok & members[t].reindex(b.index, method='ffill').fillna(False).to_numpy(bool)
        for k in hs:
            ex = fw[k][1]
            base[k].append(ex[ok & ~np.isnan(ex)])
        for name in VARIANTS:
            for i in np.flatnonzero(flags[name] & ok):
                row = {'ticker': t, 'date': str(b.index[i].date())}
                for k in hs:
                    r, ex = fw[k][0][i], fw[k][1][i]
                    row[f'r{k}'] = None if math.isnan(r) else float(r)
                    row[f'x{k}'] = None if math.isnan(ex) else float(ex)
                rr = hv.rise(o, l, c, i, cap=spec['cap'])
                if rr:
                    row['rise'], row['peak'], row['held'], row['stopped'] = rr
                events[name].append(row)
    baseline = {}
    for k in hs:
        arr = np.concatenate(base[k]) if base[k] else np.array([])
        baseline[k] = {'n': int(arr.size), 'mean': float(arr.mean()) if arr.size else None,
                       'median': float(np.median(arr)) if arr.size else None}
    return events, baseline


def summarize(events, baseline, spec):
    hs, j = spec['horizons'], spec['judge']
    out = {'baseline': {str(k): v for k, v in baseline.items()}, 'variants': {}}
    for name, rows in events.items():
        res = {'label': VARIANTS[name], 'n': len(rows), 'stocks': len({r['ticker'] for r in rows})}
        for k in hs:
            res[f'r{k}'] = hv._stats([r[f'r{k}'] for r in rows])
            res[f'x{k}'] = hv._stats([r[f'x{k}'] for r in rows])
        sel = [r for r in rows if r[f'x{j}'] is not None]
        res['t'] = hv.monthly_t([r['date'] for r in sel], [r[f'x{j}'] for r in sel])
        rs = [r for r in rows if 'rise' in r]
        res['rise'] = {'n': len(rs), 'gain': hv._stats([r['rise'] for r in rs]),
                       'peak': hv._stats([r['peak'] for r in rs]),
                       'stopped': (sum(r['stopped'] for r in rs) / len(rs)) if rs else None}
        x, b = res[f'x{j}'], baseline[j]
        res['above_base'] = bool(x.get('n') and b['mean'] is not None and x['mean'] > b['mean']
                                 and x['median'] > b['median'])
        res['passes'] = res['above_base'] and res['t'] is not None and res['t'] >= T_PASS
        res['recent'] = [f'{r["ticker"]} {r["date"]}' for r in sorted(rows, key=lambda r: r['date'])[-5:]]
        out['variants'][name] = res
    return out


def study(universes):
    """universes: {key: (frames, idx, members or None, start)} -> results by universe and timeframe."""
    out = {}
    for key, (frames, idx, members, start) in universes.items():
        out[key] = {}
        for tf, spec in FRAMES.items():
            events, baseline = run(frames, idx, members, start, spec)
            out[key][tf] = summarize(events, baseline, spec)
            out[key][tf]['stocks'] = len(frames)
    conf = [out[k]['day']['variants']['main_vol2']['above_base'] for k in ('ndx', 'dax') if k in out]
    out['confirmed'] = bool(conf) and all(conf)
    return out


def _p(x):
    return '—' if x is None else f'{x * 100:+.2f}%'


def report(r, asof):
    lines = [f'# InvestorAce™ — hammer on high volume in an uptrend: day, week, month; S&P 500, Nasdaq-100, DAX '
             f'({asof})', '',
             'Green hammer after a fall of 10 periods, close above the SMA (200 days / 40 weeks / 10 months), volume '
             'vs its 20-period average. Entry at the next period\'s open. Excess = return minus the index over the '
             'same window; baseline = every period of the same stocks above their SMA. Nasdaq-100 and DAX: every '
             'stock that was among the 20 largest at any quarter end (QQQ since 2004, EWG since 2019), so today\'s '
             'winners weigh more than in a point-in-time list. Rules fixed before the run; research only.', '',
             'Looser rule (asked after the first run, judged the same way): no fall filter, green hammers only '
             '("green, 1.5×, no fall") or red ones too ("any, 1.5×, no fall").', '',
             '## Confirmation of the S&P 500 result (daily, volume ≥ 2×, 20 days)', '',
             '| Index | Signals | Mean vs index | Median vs index | Baseline mean / median | t | Above baseline |',
             '|---|---:|---:|---:|---:|---:|---|']
    for key, (name, _, _) in UNIVERSES.items():
        if key not in r:
            continue
        v, b = r[key]['day']['variants']['main_vol2'], r[key]['day']['baseline']['20']
        x = v['x20']
        t = '—' if v['t'] is None else f'{v["t"]:.1f}'
        lines.append(f'| {name} | {v["n"]:,} | {_p(x.get("mean"))} | {_p(x.get("median"))} | '
                     f'{_p(b["mean"])} / {_p(b["median"])} | {t} | {"yes" if v["above_base"] else "no"} |')
    lines += ['', f'**Confirmed in the Nasdaq-100 and the DAX: {"yes" if r["confirmed"] else "no"}.**', '']
    for tf, spec in FRAMES.items():
        u, j = spec['unit'], spec['judge']
        lines += [f'## {tf.capitalize()} candles', '',
                  '| Index | Variant | Signals | Stocks | ' + ' | '.join(f'{k} {u} vs index' for k in spec['horizons'])
                  + f' | Baseline {j} {u} | t ({j} {u}) | Peak gain (median) | Peak after (median) | Stop hit | Passes |',
                  '|---|---|---:|---:|' + '---:|' * len(spec['horizons']) + '---:|---:|---:|---:|---:|---|']
        for key, (name, _, _) in UNIVERSES.items():
            if key not in r:
                continue
            res = r[key][tf]
            for vn, v in res['variants'].items():
                cells = ' | '.join(_p(v[f'x{k}'].get('mean')) for k in spec['horizons'])
                rs = v['rise']
                peak = '—' if not rs['n'] else f'{rs["peak"]["median"]:.0f} {u}'
                stop = '—' if rs['stopped'] is None else f'{rs["stopped"] * 100:.0f}%'
                t = '—' if v['t'] is None else f'{v["t"]:.1f}'
                lines.append(f'| {name} | {SHORT[vn]} | {v["n"]:,} | {v["stocks"]} | {cells} | '
                             f'{_p(res["baseline"][str(j)]["mean"])} | {t} | {_p(rs["gain"].get("median"))} | {peak} | '
                             f'{stop} | {"yes" if v["passes"] else "no"} |')
        lines += ['', 'Means. Peak gain = highest close after the entry until the first close below the hammer\'s low '
                  f'(at most {spec["cap"]} {u}); stop hit = share where that close came.', '']
    recent = []
    for key, (name, _, _) in UNIVERSES.items():
        if key in r:
            for tf in ('week', 'month'):
                rec = r[key][tf]['variants']['main']['recent']
                if rec:
                    recent.append(f'- {name}, {tf}: ' + ', '.join(rec))
    if recent:
        lines += ['## Latest weekly and monthly signals (volume ≥ 1.5×)', ''] + recent + ['']
    return '\n'.join(lines)


def main():
    import nasdaq_stage2_backtest as ns
    import panic_backtest as pb
    import panic_history as ph
    rows = pb.fetch_members()
    sp_tickers = sorted({pb.yahoo(t) for d, m in rows if d >= pd.Timestamp('1999-01-01') for t in m})
    ndx = sorted({t for s in ns.load_snapshots().values() for t in s if not t.startswith('X:')})
    ewg = json.loads((ROOT / 'research' / 'index_top20.json').read_text())['indices']['EWG']
    dax = sorted({t for v in ewg.values() for t, _ in v if not t.startswith('X:')})
    frames = hv.download(sorted(set(sp_tickers) | set(ndx) | set(dax)) + ['^GSPC', '^NDX', '^GDAXI'])
    idx = {k: frames.pop(k) for k in ('^GSPC', '^NDX', '^GDAXI') if k in frames}
    members = ph.membership(rows, idx['^GSPC'].index, [t for t in sp_tickers if t in frames])
    universes = {
        'sp500': ({t: frames[t] for t in sp_tickers if t in frames}, idx['^GSPC'], members, UNIVERSES['sp500'][2]),
        'ndx': ({t: frames[t] for t in ndx if t in frames}, idx['^NDX'], None, UNIVERSES['ndx'][2]),
        'dax': ({t: frames[t] for t in dax if t in frames}, idx['^GDAXI'], None, UNIVERSES['dax'][2]),
    }
    result = study(universes)
    asof = str(idx['^GSPC'].index[-1].date())
    result['meta'] = {'asof': asof, 'stocks': {k: len(u[0]) for k, u in universes.items()},
                      'missing': {'ndx': sorted(set(ndx) - set(frames)), 'dax': sorted(set(dax) - set(frames))}}
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(result, asof), encoding='utf-8')
    print(report(result, asof))


if __name__ == '__main__':
    main()
