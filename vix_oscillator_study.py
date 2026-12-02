"""VIX 1/10 price oscillator as an S&P 500 buy signal (user's request, 2 Dec 2026, after an Optuma chart that circles
"buy signals" when the oscillator spikes above +3 and when it falls below -3).

Oscillator = VIX close minus its 10-day simple mean, in VIX points (the chart's scale: +10 at a spike, -3.12 on
1 Dec 2026). Signals, fixed before the run, each the first day of a cross:
  spike      the oscillator crosses above +3 (fear jumps)
  relief     the oscillator crosses below -3 (fear falls fast)
  relief_after_spike  relief within 20 sessions after a spike (the chart's current setup)
Each signal enters the S&P 500 at that day's close. Forward returns over 5, 10, 20 and 60 sessions and the worst fall
within 20 sessions are compared with every day of the same period; one event per 10 sessions for the t-statistic.
Thresholds 2 and 4 points are shown for robustness.

The rule, fixed before the run: a signal passes only if its 20- and 60-session edge over the average day is positive
in all three periods (1990-2004, 2005-2014, 2015-now) and the 20-session edge over all events has t >= 2.4
(Bonferroni for three signals at 5%). Research only; nothing in the accounts changes.
"""
import json
import math
import statistics
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'vix_oscillator.json'
OUT_MD = ROOT / 'backtests' / 'vix_oscillator.md'
HORIZONS = (5, 10, 20, 60)
GAP = 10
LEVEL = 3.0
AFTER = 20
T_PASS = 2.4
PERIODS = (('1990-2004', '1990-01-01', '2004-12-31'), ('2005-2014', '2005-01-01', '2014-12-31'),
           ('2015-now', '2015-01-01', '2100-01-01'))
SIGNALS = ('spike', 'relief', 'relief_after_spike')


def oscillator(vix):
    return vix - vix.rolling(10).mean()


def signals(osc, level=LEVEL, after=AFTER):
    up = (osc > level) & (osc.shift() <= level)
    down = (osc < -level) & (osc.shift() >= -level)
    recent = up.astype(int).rolling(after, min_periods=1).max().shift().fillna(0).astype(bool)
    return pd.DataFrame({'spike': up, 'relief': down, 'relief_after_spike': down & recent})


def outcomes(spx):
    out = {h: spx.shift(-h) / spx - 1 for h in HORIZONS}
    low = spx[::-1].rolling(20, min_periods=20).min()[::-1].shift(-1)
    out['fall20'] = (low / spx - 1).clip(upper=0)
    return pd.DataFrame(out)


def thin(days, gap=GAP):
    out, last = [], None
    for i, d in days:
        if last is None or i - last >= gap:
            out.append(d)
            last = i
    return out


def study(vix, spx):
    idx = vix.index.intersection(spx.index)
    vix, spx = vix.reindex(idx), spx.reindex(idx)
    osc = oscillator(vix)
    out = outcomes(spx)
    pos = {d: i for i, d in enumerate(idx)}
    result = dict(periods=[p[0] for p in PERIODS], signals={}, robustness={})
    for level in (2.0, LEVEL, 4.0):
        sig = signals(osc, level)
        for name in SIGNALS:
            days = idx[sig[name].to_numpy()]
            row = dict(days=len(days), periods={})
            ok = True
            for pname, lo, hi in PERIODS:
                span = (idx >= lo) & (idx <= hi)
                base = out[span].mean()
                sel = out.loc[days[(days >= lo) & (days <= hi)]].dropna()
                if not len(sel):
                    row['periods'][pname] = dict(n=0)
                    ok = False
                    continue
                cell = dict(n=len(sel), **{f'r{h}': float(sel[h].mean()) for h in HORIZONS},
                            **{f'e{h}': float(sel[h].mean() - base[h]) for h in HORIZONS},
                            win20=float((sel[20] > 0).mean()), fall20=float(sel['fall20'].mean()))
                row['periods'][pname] = cell
                ok = ok and cell['e20'] > 0 and cell['e60'] > 0
            ev = [d for d in thin([(pos[d], d) for d in days]) if not math.isnan(out.loc[d, 20])]
            base_all = out[20].mean()
            xs = [float(out.loc[d, 20]) - base_all for d in ev]
            t = (statistics.fmean(xs) / (statistics.stdev(xs) / math.sqrt(len(xs)))) if len(xs) > 2 and statistics.stdev(xs) else None
            row.update(events=len(ev), edge20_events=statistics.fmean(xs) if xs else None, t=t,
                       passes=bool(ok and t is not None and t >= T_PASS),
                       recent=[str(d.date()) for d in days[-6:]])
            if level == LEVEL:
                result['signals'][name] = row
            else:
                result['robustness'][f'{name}@{level:g}'] = dict(events=row['events'], edge20=row['edge20_events'], t=t,
                                                                 passes=row['passes'])
    last = idx[-1]
    sig = signals(osc)
    result['now'] = dict(date=str(last.date()), vix=float(vix[last]), oscillator=float(osc[last]),
                         spx=float(spx[last]), signal_today=[k for k in SIGNALS if bool(sig[k].iloc[-1])],
                         last_spike=str(idx[sig['spike'].to_numpy()][-1].date()) if sig['spike'].any() else None)
    result['passed'] = [k for k, v in result['signals'].items() if v['passes']]
    return result


def tfmt(t):
    return '—' if t is None else f'{t:.2f}'


def pct(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


def report(r):
    lines = ['# VIX 1/10 oscillator as an S&P 500 buy signal', '',
             'Oscillator = VIX minus its 10-day mean (points). Entry at the signal close; edge = forward return minus the '
             'average day of the same period. t from one event per 10 sessions.', '']
    for name, row in r['signals'].items():
        lines += [f"## {name} (±3 points) · {row['days']} signal days · {row['events']} events · "
                  f"20-day edge {pct(row['edge20_events'])}, t {tfmt(row['t'])} · "
                  f"{'PASSES' if row['passes'] else 'does not pass'}", '',
                  '| Period | n | 5 d | 10 d | 20 d | 60 d | edge 20 d | edge 60 d | 20 d positive | worst fall 20 d |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for p in r['periods']:
            c = row['periods'][p]
            if not c['n']:
                lines.append(f'| {p} | 0 | | | | | | | | |')
                continue
            lines.append(f"| {p} | {c['n']} | {pct(c['r5'])} | {pct(c['r10'])} | {pct(c['r20'])} | {pct(c['r60'])} | "
                         f"{pct(c['e20'])} | {pct(c['e60'])} | {100 * c['win20']:.0f}% | {pct(c['fall20'])} |")
        lines += ['', 'Latest signal days: ' + ', '.join(row['recent']), '']
    lines += ['## Other thresholds', '', '| Signal @ level | Events | 20-day edge | t | Passes |', '|---|---:|---:|---:|---|']
    for k, v in r['robustness'].items():
        lines.append(f"| {k} | {v['events']} | {pct(v['edge20'])} | {tfmt(v['t'])} | "
                     f"{'yes' if v['passes'] else 'no'} |")
    n = r['now']
    lines += ['', f"Now ({n['date']}): VIX {n['vix']:.2f}, oscillator {n['oscillator']:+.2f}, S&P 500 {n['spx']:.2f}; "
              f"signal today: {', '.join(n['signal_today']) or 'none'}; last spike {n['last_spike']}.", '',
              '**Verdict:** ' + (('passes: ' + ', '.join(r['passed'])) if r['passed'] else
                                 'no signal passes the rule fixed before the run; research only.'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    raw = yf.download(['^VIX', '^GSPC'], start='1990-01-01', auto_adjust=False, progress=False, threads=False)['Close']
    raw.index = raw.index.tz_localize(None) if raw.index.tz is not None else raw.index
    r = study(raw['^VIX'].dropna(), raw['^GSPC'].dropna())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
