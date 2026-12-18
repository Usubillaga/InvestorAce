"""Hammer + volume confirmation (user's Pine "InvestorAce - Calmar diario desde 30m", 4 Dec 2026), back-tested on daily
bars of the watchlist "Blue" plus the 30 assets of light_ct_backtest.py (the same set as signal_lab.py).

The Pine rebuilds each regular session from 30-minute bars; TradingView keeps only a few years of 30-minute history
(the user's ADBE export starts in 2020 and has 2 trades). The rule itself is a daily rule, so it is tested here on
daily bars since 1993. Daily bars include the opening/closing auctions; the Pine's rebuilt day uses the regular
session's 30-minute bars, so a few borderline days can differ.

Rule as written in the Pine:
  body = close - open; green = body > 0
  hammer   green, lower wick (open - low) >= 2 * body, upper wick (high - close) <= body
  impulse  green, body >= 60% of the day's range, body >= 1.5 * median |body| of the previous 20 sessions
  signal   an impulse day 1-4 sessions after the latest hammer, closing above the hammer's high, on more volume than
           the hammer day; the signal clears the hammer
  entry    next session's open, one position per asset (pyramiding 0)

Exits compared, fixed before the run (0.1% cost per side, as in the Pine):
  pine       +30% limit only, no stop, no time limit (the Pine as it is; open trades marked at the last close)
  stop30     +30% limit, stop at the hammer's low (a gap through it fills at the open)
  stop30_60  stop30, and exit at the close after 60 sessions
  stop15_40  +15% limit, hammer-low stop, exit after 40 sessions
  time20     exit at the close after 20 sessions, no stop or target

Edge = mean return after the signal close minus the mean after any day in the same context (close above / below the
SMA 200), as in signal_lab.py. Judged only on 2010-now (before 2010 for reference). The signal passes with a positive
edge at 20 and 60 sessions on at least 60% of the assets and t >= 2.0 across assets (one signal). An exit passes when
its mean trade beats holding the same bars (t >= 2.0 across trades) on 2010-now. Research only: no rule in InvestorAce
reads this.
"""
import json
import math
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import light_ct_backtest as lc
import signal_lab as sl

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'hammer.json'
OUT_MD = ROOT / 'backtests' / 'hammer.md'
OOS = '2010-01-01'
HORIZONS = (5, 20, 60)
JUDGE = (20, 60)
T_PASS = 2.0
COST = 0.001
WINDOW = 4
EXITS = {'pine': (0.30, False, None), 'stop30': (0.30, True, None), 'stop30_60': (0.30, True, 60),
         'stop15_40': (0.15, True, 40), 'time20': (None, False, 20)}
LABELS = {'pine': '+30% only (Pine as is)', 'stop30': '+30%, stop hammer low', 'stop30_60': '+30%, stop, 60 sessions',
          'stop15_40': '+15%, stop, 40 sessions', 'time20': '20 sessions, no stop'}


def detect(f):
    """(signal flags, hammer low per signal, context frame) with no look-ahead: every value uses the day's close."""
    o, h, l, c, v = (f[k].to_numpy(dtype=float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    n = len(c)
    body = c - o
    med = pd.Series(np.abs(body)).rolling(20).median().shift(1).to_numpy()
    sig, stop = np.zeros(n, bool), np.full(n, np.nan)
    hday = None
    for t in range(n):
        if not (v[t] > 0) or any(x != x for x in (o[t], h[t], l[t], c[t])):
            hday = None                                      # an incomplete day clears the hammer, as in the Pine
            continue
        if hday is not None and t - hday > WINDOW:
            hday = None
        green = body[t] > 0
        hammer = green and round(o[t] - l[t], 9) >= round(2 * body[t], 9) and round(h[t] - c[t], 9) <= round(body[t], 9)
        impulse = (green and med[t] == med[t] and round(body[t], 9) >= round(0.6 * (h[t] - l[t]), 9)
                   and round(body[t], 9) >= round(1.5 * med[t], 9))
        if hday is not None and impulse and c[t] > h[hday] and v[t] > v[hday]:
            sig[t], stop[t] = True, l[hday]
            hday = None
        if hammer:
            hday = t
    s200 = f['Close'].rolling(200).mean()
    ctx = pd.DataFrame({'up': (f['Close'] > s200).to_numpy(), 'ok': s200.notna().to_numpy()}, index=f.index)
    return sig, stop, ctx


def edges(c, sig, ctx, lo, hi):
    out = {}
    span = (c.index >= lo) & (c.index < hi) & ctx['ok'].to_numpy()
    up = ctx['up'].to_numpy()
    for hz in HORIZONS:
        fwd = (c.shift(-hz) / c - 1).to_numpy()
        # A training observation includes its outcome, not only its signal date.
        valid = span & np.isfinite(fwd) & (c.index.to_series().shift(-hz) < hi).to_numpy()
        mask = valid & sig
        if not mask.any():
            continue
        same = np.full(len(c), np.nan)
        for group in (valid & up, valid & ~up):
            if group.any():
                same[group] = fwd[group].mean()
        out[hz] = (int(mask.sum()), float(np.mean(fwd[mask] - same[mask])))
    return out


def trades(f, sig, stop, lo, hi, exit_rule):
    """[(return after costs, sessions held, holding the same sessions, still open)] for one exit rule."""
    tgt_pct, use_stop, limit = exit_rule
    f = f.iloc[:f.index.searchsorted(pd.Timestamp(hi))]
    sig = sig[:len(f)]
    o, h, l, c = (f[k].to_numpy(dtype=float) for k in ('Open', 'High', 'Low', 'Close'))
    idx = f.index
    rows, free = [], 0
    for t in np.flatnonzero(sig & (idx >= lo) & (idx < hi)):
        if t + 1 >= len(c) or t + 1 < free:
            continue                                         # one position at a time
        entry = o[t + 1]
        if not np.isfinite(entry) or entry <= 0:
            continue
        tgt = entry * (1 + tgt_pct) if tgt_pct else None
        inv = stop[t] if use_stop else None
        exit_px, u, still = None, t + 1, False
        last = len(c) - 1 if limit is None else min(len(c) - 1, t + limit)
        for u in range(t + 1, last + 1):
            if inv is not None and l[u] <= inv:               # the stop first when both are touched
                exit_px = min(o[u], inv)
                break
            if tgt is not None and h[u] >= tgt:
                exit_px = max(o[u], tgt)
                break
        if exit_px is None:
            if limit is not None and t + limit > len(c) - 1:
                continue                                     # time exit not reached yet
            exit_px, still = c[last], limit is None
            u = last
        held = u - t
        net = (1 - COST) ** (1 if still else 2)
        rows.append((exit_px / entry * net - 1, held, c[u] / entry * net - 1, still))
        free = u + 1
    return rows


def summarize(per, period):
    out = {}
    row = {}
    for hz in HORIZONS:
        xs = [p[period][hz] for p in per.values() if hz in p[period]]
        if len(xs) < 3:
            row[hz] = dict(assets=len(xs))
            continue
        e = [x[1] for x in xs]
        sd = statistics.stdev(e)
        row[hz] = dict(assets=len(xs), signals=sum(x[0] for x in xs), edge=statistics.fmean(e),
                       positive=sum(x > 0 for x in e) / len(e), t=statistics.fmean(e) / (sd / math.sqrt(len(e))) if sd else None)
    row['passes'] = all(row[hz].get('assets', 0) >= 3 and row[hz]['edge'] > 0 and row[hz]['positive'] >= 0.6
                        and (row[hz]['t'] or 0) >= T_PASS for hz in JUDGE)
    out['signal'] = row
    for name in EXITS:
        tr = [x for p in per.values() for x in p[f'trades_{period}'][name]]
        if len(tr) < 2:
            out[name] = dict(n=len(tr), passes=False)
            continue
        d = [x[0] - x[2] for x in tr]
        sd = statistics.stdev(d)
        out[name] = dict(n=len(tr), mean=statistics.fmean(x[0] for x in tr), median=statistics.median(x[0] for x in tr),
                         win=sum(x[0] > 0 for x in tr) / len(tr), worst=min(x[0] for x in tr),
                         held=statistics.fmean(x[1] for x in tr), open=sum(x[3] for x in tr),
                         vs_hold=statistics.fmean(d), t=statistics.fmean(d) / (sd / math.sqrt(len(d))) if sd else None,
                         per_year=statistics.fmean(x[0] for x in tr) * 252 / max(1.0, statistics.fmean(x[1] for x in tr)))
        out[name]['passes'] = out[name]['vs_hold'] > 0 and (out[name]['t'] or 0) >= T_PASS
    return out


def study(frames):
    per = {}
    for sym, f in frames.items():
        f = f.dropna(subset=['Close'])
        if len(f) < 400 or not {'Open', 'High', 'Low', 'Volume'} <= set(f.columns):
            continue
        sig, stop, ctx = detect(f)
        per[sym] = dict(design=edges(f['Close'], sig, ctx, '1900-01-01', OOS), test=edges(f['Close'], sig, ctx, OOS, '2100-01-01'),
                        recent=[str(d.date()) for d in f.index[sig][-3:]])
        for period, lo, hi in (('design', '1900-01-01', OOS), ('test', OOS, '2100-01-01')):
            per[sym][f'trades_{period}'] = {k: trades(f, sig, stop, lo, hi, r) for k, r in EXITS.items()}
    week = str((pd.Timestamp.now() - pd.Timedelta(days=7)).date())
    return dict(schema='hammer-v1', assets=sorted(per), design=summarize(per, 'design'), test=summarize(per, 'test'),
                last_week={s: [d for d in p['recent'] if d >= week] for s, p in per.items()},
                per_asset={s: {'test': p['test'], 'recent': p['recent'],
                               'pine_test': p['trades_test']['pine']} for s, p in per.items()})


def _p(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


def report(r):
    t = lambda x: '—' if x is None else f'{x:.1f}'
    lines = ['# Hammer + volume confirmation ("Calmar diario"): back test', '',
             f"{len(r['assets'])} assets (watchlist Blue + the 30 of the Light CT test), daily bars since 1993. Signal at the "
             'close of the confirming day, entry at the next open, one position per asset, 0.1% per executed side for both legs. '
             'Open positions are marked without a sale. Edge = mean close-to-close return '
             'after the signal minus the mean after any day in the same context (above / below SMA 200). Judged on 2010-now.', '']
    for period, title in (('test', '2010-now (decides)'), ('design', 'Before 2010 (reference)')):
        s = r[period]['signal']
        lines += [f'## {title}', '', '| Horizon | Assets | Signals | Edge vs same context | Assets positive | t |',
                  '|---|---:|---:|---:|---:|---:|']
        for hz in HORIZONS:
            c = s[hz]
            if 'edge' not in c:
                lines.append(f'| {hz} d | {c.get("assets", 0)} | — | — | — | — |')
                continue
            lines.append(f"| {hz} d | {c['assets']} | {c['signals']} | {_p(c['edge'])} | {100 * c['positive']:.0f}% | {t(c['t'])} |")
        lines += ['', f"Signal passes: **{'yes' if s['passes'] else 'no'}**", '',
                  '| Exit | Trades | Mean | Median | Win rate | Worst | Sessions held | Still open | vs holding same bars | t | Passes |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for name in EXITS:
            x = r[period][name]
            if 'mean' not in x:
                lines.append(f"| {LABELS[name]} | {x['n']} | — | — | — | — | — | — | — | — | no |")
                continue
            lines.append(f"| {LABELS[name]} | {x['n']} | {_p(x['mean'])} | {_p(x['median'])} | {100 * x['win']:.0f}% | "
                         f"{_p(x['worst'])} | {x['held']:.0f} | {x['open']} | {_p(x['vs_hold'])} | {t(x['t'])} | "
                         f"{'yes' if x['passes'] else 'no'} |")
        lines.append('')
    ok = [LABELS[k] for k in EXITS if r['test'][k]['passes']]
    lines += ['**Verdict:** ' + ('signal passes; ' if r['test']['signal']['passes'] else 'the signal does not pass; ')
              + ('exits that beat holding: ' + '; '.join(ok) if ok else 'no exit beats holding the same bars.'), '']
    recent = {s: v for s, v in r['last_week'].items() if v}
    if recent:
        lines += ['## Signals in the last 7 days', ''] + [f'- {s}: {", ".join(v)}' for s, v in sorted(recent.items())]
    return '\n'.join(lines) + '\n'


def main():
    import yfinance as yf
    syms = sorted(set(sl.BLUE) | set(lc.ASSETS))
    raw = yf.download(syms, start='1993-01-01', auto_adjust=True, progress=False, threads=False, group_by='ticker')
    frames = {s: raw[s][['Open', 'High', 'Low', 'Close', 'Volume']] for s in syms if s in raw.columns.get_level_values(0)}
    r = study(frames)
    r['missing'] = [s for s in syms if s not in r['assets']]
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps({k: v for k, v in r.items() if k != 'per_asset'}, indent=1,
                                   default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
