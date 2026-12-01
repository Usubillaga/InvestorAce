"""Divergence Stack Scanner (user's Pine indicator "Freiheit Opt", 30 Nov 2026) and RSI divergence alone, back-tested on
daily bars of the TradingView watchlist "Blue" plus the 30 assets of light_ct_backtest.py (the same set as signal_lab.py).

The indicator as written, with its default inputs: pivots 5/5 on high and low; a regular divergence when the new
pivot makes a lower low (higher high) and the oscillator a higher (lower) value than at the previous pivot of the same
kind, at most 60 bars earlier; oscillators RSI 14, MACD 12/26/9 histogram, CCI 20, MFI 14 (hlc3) and OBV; a stack is
at least 3 of the 5 on the same pivot; score and tiers as f_score / f_tier (Balanced, minimum 68, close
confirmation: a close beyond the pivot candle's high/low); invalidation 0.18 ATR beyond the pivot; target the last
opposite pivot or 1.35 ATR (more with a larger swing); expiry 34 bars.

No look-ahead: a pivot is only known 5 bars after it (the chart draws the label back at the pivot), so every signal is
taken at the close of the bar on which the indicator could first show it.

Signals, fixed before the run (bear signals mirror the bull ones and should be followed by LOWER returns):
  dss_bull        stack of 3+ with a score of at least 54 (the indicator shows it as WATCH or better)
  dss_bull_ready  READY or PRIME on the bar it appears (score 68+ and already confirmed)
  dss_bull_conf   READY on appearance, or the later close that confirms it within 34 bars before invalidation
  rsi_bull        RSI divergence alone on the bar it appears
  rsi_bull_conf   RSI divergence alone, entered at the first confirming close within 34 bars before invalidation
  and dss_bear, dss_bear_ready, dss_bear_conf, rsi_bear, rsi_bear_conf.

Edge = mean return after the signal minus the mean after any day in the same context (close above / below the SMA
200), as in signal_lab.py. Judged only on 2010-now (before 2010 shown for reference). A bull signal passes when the
edge is positive at 20 and 60 sessions, positive on at least 60% of the assets, with t >= 2.8 across assets
(Bonferroni for ten signals at 5%); a bear signal passes the mirror (negative edge, at most 40% positive, t <= -2.8).
The bull signals are also traded as the panel says: stop at the invalidation level (also on a gap through it), target
as drawn, exit at the close after 34 bars; 0.1% cost per side. Research only.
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
OUT_JSON = ROOT / 'backtests' / 'divergence.json'
OUT_MD = ROOT / 'backtests' / 'divergence.md'
OOS = '2010-01-01'
HORIZONS = (10, 20, 60)
JUDGE = (20, 60)
T_PASS = 2.8
PIVOT, MAXGAP, MINSTACK, MINSCORE, EXPIRY = 5, 60, 3, 68, 34
COST = 0.001
BULL = ('dss_bull', 'dss_bull_ready', 'dss_bull_conf', 'rsi_bull', 'rsi_bull_conf')
BEAR = tuple(s.replace('bull', 'bear') for s in BULL)
SIGNALS = BULL + BEAR
LABELS = {'dss_bull': 'Stack 3+ (WATCH or better)', 'dss_bull_ready': 'Stack READY on appearance',
          'dss_bull_conf': 'Stack READY incl. later confirmation', 'rsi_bull': 'RSI divergence alone',
          'rsi_bull_conf': 'RSI divergence, confirmed close'}
LABELS.update({k.replace('bull', 'bear'): v + ' (bear)' for k, v in list(LABELS.items())})


# ------------------------------------------------------------------ indicators as in Pine
def oscillators(o, h, l, c, v):
    rsi = sl.rsi(c, 14)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    hist = macd - macd.ewm(span=9, adjust=False).mean()
    sma = c.rolling(20).mean()
    mad = c.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    cci = (c - sma) / (0.015 * mad)
    tp = (h + l + c) / 3
    vol = v if v is not None else pd.Series(np.nan, index=c.index)
    flow = vol * tp
    chg = tp.diff()
    up = flow.where(chg > 0, 0.).rolling(14).sum()
    dn = flow.where(chg < 0, 0.).rolling(14).sum()
    mfi = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    obv = (np.sign(c.diff()).fillna(0) * vol.fillna(0)).cumsum()
    if v is None or not (vol.fillna(0) > 0).any():
        mfi = obv = pd.Series(np.nan, index=c.index)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = lc.rma(tr, 14)
    return dict(rsi=rsi, macd=hist, cci=cci, mfi=mfi, obv=obv), atr


def pivots(x, n, high=True):
    """Pivot flags at the pivot bar: the strict extreme of the 2n+1 bars around it (Pine pivothigh / pivotlow)."""
    win = x.rolling(2 * n + 1, center=True)
    ext = win.max() if high else win.min()
    flag = (x == ext)
    # equal neighbours: Pine keeps the left-most extreme; drop a flag if one of the previous n bars was the same value
    for k in range(1, n + 1):
        flag &= x.shift(k) != x
    return flag.fillna(False).to_numpy()


def score(stack, swing_atr, trend, confirmed, dist_atr):
    norm = lambda v, lo, hi: min(1., max(0., (v - lo) / (hi - lo)))
    raw = (stack * 20. * 0.34 + norm(swing_atr, 0.25, 1.80) * 100 * 0.20 + trend * 0.15
           + (100. if confirmed else 38.) * 0.20 + (100 - norm(dist_atr, 0.35, 2.70) * 100) * 0.11)
    return int(round(min(100., max(0., raw))))


def detect(f):
    """Boolean frame of the ten signals (at the entry bar), the stop and target of each bull entry, and the context."""
    o, h, l, c = (f[k] for k in ('Open', 'High', 'Low', 'Close'))
    v = f['Volume'] if 'Volume' in f else None
    osc, atr = oscillators(o, h, l, c, v)
    s36, s200 = c.rolling(36).mean(), c.rolling(200).mean()
    n = len(c)
    H, L, C, A = h.to_numpy(), l.to_numpy(), c.to_numpy(), atr.to_numpy()
    S36, S200 = s36.to_numpy(), s200.to_numpy()
    O = {k: x.to_numpy() for k, x in osc.items()}
    ph, pl = pivots(h, PIVOT, True), pivots(l, PIVOT, False)
    flags = {k: np.zeros(n, bool) for k in SIGNALS}
    stop = {k: np.full(n, np.nan) for k in BULL}
    target = {k: np.full(n, np.nan) for k in BULL}
    last = {'high': None, 'low': None}           # previous pivot: (bar, price, {osc: value})

    def mark(name, t, inv, tgt):
        flags[name][t] = True
        if name in stop:
            stop[name][t], target[name][t] = inv, tgt

    def confirm_later(t, p, bull, inv, tgt, names):
        """First close within EXPIRY bars after appearance that confirms, unless invalidated first."""
        lvl = H[p] if bull else L[p]
        for u in range(t + 1, min(n, p + EXPIRY + 1)):
            if (L[u] <= inv) if bull else (H[u] >= inv):
                return
            if (C[u] > lvl) if bull else (C[u] < lvl):
                for name in names:
                    mark(name, u, inv, tgt)
                return

    for t in range(2 * PIVOT, n):
        p = t - PIVOT
        a = max(A[p] if A[p] == A[p] else 0., 1e-9)
        for bull, kind, side in ((True, 'low', pl), (False, 'high', ph)):
            if not side[p]:
                continue
            price = L[p] if bull else H[p]
            vals = {k: O[k][p] for k in O}
            prev = last[kind]
            if prev is not None and p - prev[0] <= MAXGAP:
                divs = {k: (price < prev[1] and vals[k] > prev[2][k]) if bull else (price > prev[1] and vals[k] < prev[2][k])
                        for k in O if vals[k] == vals[k] and prev[2][k] == prev[2][k]}
                stack = sum(divs.values())
                other = last['high' if bull else 'low']
                inv = price - a * 0.18 if bull else price + a * 0.18
                swing = abs(price - prev[1]) / a
                confirmed = C[t] > H[p] if bull else C[t] < L[p]
                if other is not None and ((other[1] > C[t]) if bull else (other[1] < C[t])):
                    tgt = other[1]
                else:
                    tgt = C[t] + a * max(1.35, swing * 1.10) * (1 if bull else -1)
                tag = 'bull' if bull else 'bear'
                if divs.get('rsi'):
                    mark(f'rsi_{tag}', t, inv, tgt)
                    if confirmed:
                        mark(f'rsi_{tag}_conf', t, inv, tgt)
                    else:
                        confirm_later(t, p, bull, inv, tgt, [f'rsi_{tag}_conf'])
                if stack >= MINSTACK:
                    if bull:
                        trend = 100. if S36[t] < S200[t] else 68. if C[t] < S36[t] else 42.
                    else:
                        trend = 100. if S36[t] > S200[t] else 68. if C[t] > S36[t] else 42.
                    dist = abs(C[t] - price) / max(A[t], 1e-9)
                    sc = score(stack, swing, trend, confirmed, dist)
                    sc_conf = score(stack, swing, trend, True, dist)
                    if sc >= MINSCORE - 14:
                        mark(f'dss_{tag}', t, inv, tgt)
                    if confirmed and sc >= MINSCORE:
                        mark(f'dss_{tag}_ready', t, inv, tgt)
                        mark(f'dss_{tag}_conf', t, inv, tgt)
                    elif not confirmed and sc_conf >= MINSCORE:
                        confirm_later(t, p, bull, inv, tgt, [f'dss_{tag}_conf'])
            last[kind] = (p, price, vals)
    sig = pd.DataFrame(flags, index=c.index)
    sig['up'] = (c > s200).to_numpy()
    sig['ok'] = s200.notna().to_numpy()
    return sig, stop, target


# ------------------------------------------------------------------ evaluation
def edges(c, sig, lo, hi):
    out = {}
    span = (c.index >= lo) & (c.index < hi) & sig['ok'].to_numpy()
    for hz in HORIZONS:
        fwd = c.shift(-hz) / c - 1
        valid = span & fwd.notna().to_numpy()
        if not valid.any():
            continue
        base = fwd[valid].mean()
        ctx = {True: fwd[valid & sig['up'].to_numpy()].mean(), False: fwd[valid & ~sig['up'].to_numpy()].mean()}
        for name in SIGNALS:
            mask = valid & sig[name].to_numpy()
            if not mask.any():
                continue
            r = fwd[mask]
            same = np.where(sig['up'][mask], ctx[True], ctx[False])
            out.setdefault(name, {})[hz] = (int(mask.sum()), float(r.mean() - base), float(np.nanmean(r - same)))
    return out


def trades(f, sig, stop, target, lo, hi):
    """{signal: [(return after costs, bars held, drift over the same bars)]} for the bull signals, traded as drawn."""
    o, h, l, c = (f[k].to_numpy() for k in ('Open', 'High', 'Low', 'Close'))
    idx = f.index
    drift = np.log(f['Close']).diff().mean()
    out = {}
    for name in BULL:
        rows = []
        for t in np.flatnonzero(sig[name].to_numpy() & (idx >= lo) & (idx < hi)):
            inv, tgt = stop[name][t], target[name][t]
            if t + 1 >= len(c) or inv != inv:
                continue
            exit_px, held = None, 0
            for u in range(t + 1, min(len(c), t + EXPIRY + 1)):
                held = u - t
                if l[u] <= inv:                            # the stop first when both are touched
                    exit_px = min(o[u], inv)
                    break
                if h[u] >= tgt:
                    exit_px = max(o[u], tgt)
                    break
            if exit_px is None:
                if t + EXPIRY >= len(c):
                    continue                               # still open at the end of the data
                exit_px, held = c[t + EXPIRY], EXPIRY
            rows.append((exit_px / c[t] * (1 - COST) ** 2 - 1, held, float(math.exp(drift * held) - 1)))
        out[name] = rows
    return out


def summarize(per, period):
    s = {}
    for name in SIGNALS:
        bull = name in BULL
        row = {}
        for hz in HORIZONS:
            xs = [p[period][name][hz] for p in per.values() if name in p[period] and hz in p[period][name]]
            if len(xs) < 3:
                row[hz] = dict(assets=len(xs))
                continue
            e = [x[2] for x in xs]
            sd = statistics.stdev(e)
            row[hz] = dict(assets=len(xs), signals=sum(x[0] for x in xs), edge_any=statistics.fmean(x[1] for x in xs),
                           edge_ctx=statistics.fmean(e), positive=sum(x > 0 for x in e) / len(e),
                           t=statistics.fmean(e) / (sd / math.sqrt(len(e))) if sd > 0 else None)
        if bull:
            ok = all(row[hz].get('assets', 0) >= 3 and row[hz]['edge_ctx'] > 0 and row[hz]['positive'] >= 0.6
                     and (row[hz]['t'] or 0) >= T_PASS for hz in JUDGE)
        else:
            ok = all(row[hz].get('assets', 0) >= 3 and row[hz]['edge_ctx'] < 0 and row[hz]['positive'] <= 0.4
                     and (row[hz]['t'] or 0) <= -T_PASS for hz in JUDGE)
        tr = [x for p in per.values() for x in p[f'trades_{period}'].get(name, [])] if bull else []
        if tr:
            s_tr = dict(n=len(tr), mean=statistics.fmean(x[0] for x in tr), win=sum(x[0] > 0 for x in tr) / len(tr),
                        held=statistics.fmean(x[1] for x in tr), edge=statistics.fmean(x[0] - x[2] for x in tr))
            row['trades'] = s_tr
        s[name] = dict(row, passes=ok)
    return s


def study(frames):
    per = {}
    for sym, f in frames.items():
        f = f.dropna(subset=['Close'])
        if len(f) < 400 or not {'Open', 'High', 'Low'} <= set(f.columns):
            continue
        sig, stop, target = detect(f)
        per[sym] = dict(design=edges(f['Close'], sig, '1900-01-01', OOS), test=edges(f['Close'], sig, OOS, '2100-01-01'),
                        trades_design=trades(f, sig, stop, target, '1900-01-01', OOS),
                        trades_test=trades(f, sig, stop, target, OOS, '2100-01-01'),
                        recent={k: str(sig.index[sig[k].to_numpy()][-1].date()) for k in SIGNALS if sig[k].any()})
    return dict(schema='divergence-v1', assets=sorted(per), design=summarize(per, 'design'),
                test=summarize(per, 'test'),
                last_week={s: [k for k, d in p['recent'].items() if d >= str((pd.Timestamp.now() - pd.Timedelta(days=7)).date())]
                           for s, p in per.items()},
                per_asset={s: {k: v for k, v in p.items() if not k.startswith('trades')} for s, p in per.items()})


def _p(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


def report(r):
    t = lambda x: '—' if x is None else f'{x:.1f}'
    lines = ['# Divergence Stack Scanner and RSI divergence: back test', '',
             f"{len(r['assets'])} assets (watchlist Blue + the 30 of the Light CT test), daily bars. Entry at the close of the "
             'bar on which the signal first shows (the pivot needs 5 bars). Edge = mean return after the signal minus the '
             'mean after any day in the same context (above / below SMA 200). Judged on 2010-now; a bull signal passes with '
             f'a positive edge at 20 and 60 sessions on 60%+ of the assets and t >= {T_PASS}; a bear signal with the mirror.', '']
    for period, title in (('test', '2010-now (decides)'), ('design', 'Before 2010 (reference)')):
        lines += [f'## {title}', '', '| Signal | Assets | Signals | 10 d edge | 20 d edge | positive | t | 60 d edge | '
                  'positive | t | Passes |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for name in SIGNALS:
            c = r[period][name]
            a, b, k = c[20], c[60], c[10]
            if 'edge_ctx' not in a or 'edge_ctx' not in b:
                lines.append(f'| {LABELS[name]} | {a.get("assets", 0)} | — | — | — | — | — | — | — | — | no |')
                continue
            lines.append(f"| {LABELS[name]} | {a['assets']} | {a['signals']} | {_p(k.get('edge_ctx'))} | {_p(a['edge_ctx'])} | "
                         f"{100 * a['positive']:.0f}% | {t(a['t'])} | {_p(b['edge_ctx'])} | {100 * b['positive']:.0f}% | "
                         f"{t(b['t'])} | {'yes' if c['passes'] else 'no'} |")
        lines += ['', 'Bull signals traded as the panel draws them (stop at invalidation, target, at most 34 bars, 0.1% per side):', '',
                  '| Signal | Trades | Mean per trade | Win rate | Bars held | vs holding the same bars |', '|---|---:|---:|---:|---:|---:|']
        for name in BULL:
            tr = r[period][name].get('trades')
            if tr:
                lines.append(f"| {LABELS[name]} | {tr['n']} | {_p(tr['mean'])} | {100 * tr['win']:.0f}% | {tr['held']:.1f} | "
                             f"{_p(tr['edge'])} |")
        lines.append('')
    passed = [LABELS[k] for k in SIGNALS if r['test'][k]['passes']]
    lines += ['**Verdict:** ' + ('passes: ' + '; '.join(passed) if passed else
                                 'no signal passes the rule fixed before the run; research only.'), '']
    recent = {s: v for s, v in r['last_week'].items() if v}
    if recent:
        lines += ['## Signals in the last 7 days', '']
        lines += [f"- {s}: " + ', '.join(LABELS[k] for k in v) for s, v in sorted(recent.items())]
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
