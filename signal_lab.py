"""Signal lab: RSI, MACD, volume and context combinations as BUY signals (user's request, 29 Nov 2026), on the
stocks of the user's TradingView watchlist "Blue" plus the 30 assets of light_ct_backtest.py.

Earlier tests showed that technical SELL signals lose against holding; buying weakness (the panic thermometer) is
what has held up, so every signal here is a buy signal. Fixed before the run, all on daily closes:
  rsi30          RSI 14 crosses below 30
  rsi30_vol      the same day with volume above 1.5x its 20-day mean
  rsi30_up       RSI 14 crosses below 30 while the close is above the SMA 200 (a dip in an uptrend)
  rsi30_down     RSI 14 crosses below 30 while the close is below the SMA 200 (a falling knife)
  rsi_week30     weekly RSI 14 crosses below 30 (Friday close)
  rsi2_up        RSI 2 crosses below 10 while above the SMA 200 (short-term pullback in an uptrend)
  macd_below0    MACD 12/26/9 crosses above its signal while both are below zero
  macd_up        MACD crosses above its signal while the close is above the SMA 200
For each signal and asset: mean return 20 and 60 sessions after the signal minus the mean after any day, and minus
the mean after any day in the same context (above / below the SMA 200). Judged only on 2010-now (1993-2009 shown for
reference). A signal passes when, in 2010-now, the mean edge over the same-context day is positive at 20 and 60
sessions, positive on at least 60% of the assets, and the t-value across assets is at least 2.7 (Bonferroni for
eight signals at 5%). Research only.
"""
import json
import math
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import light_ct_backtest as lc

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'signal_lab.json'
OUT_MD = ROOT / 'backtests' / 'signal_lab.md'
OOS = '2010-01-01'
HORIZONS = (20, 60)
T_PASS = 2.7
# TradingView watchlist "Blue" (29 Nov 2026, NVDA added the same day at the user's request), stocks only, as Yahoo symbols; macro rows (gold, oil, FX, futures) left out
BLUE = ('NVDA', 'UBER', 'SOFI', 'PYPL', 'ORCL', 'MSFT', 'META', 'GRAB', 'GOOGL', 'FISV', 'DT', 'CSCO', 'CRM', 'CMCSA', 'AVGO',
        'AMZN', 'ADBE', 'AAPL', 'SNAP', 'NOW', 'ETOR', 'RKLB', 'RCAT', 'PL', 'LUNR', 'BA', 'ASTS', 'MP', 'IREN', 'FSLR',
        'DVN', 'CVX', 'CEG', 'CDE', 'VG', 'OXY', 'BATL', 'ZTS', 'PFE', 'GEHC', 'BSX', 'ABT', 'UNH', 'PTON', 'ONON', 'MCD',
        'KO', 'INGR', 'AWR', 'PEP', 'WKL.AS', 'RHM.DE', 'NOVO-B.CO', 'MC.PA', 'ENG.MC', 'SZU.DE')
BATCH1 = ('rsi30', 'rsi30_vol', 'rsi30_up', 'rsi30_down', 'rsi_week30', 'rsi2_up', 'macd_below0', 'macd_up')
# Batch 2 (user's request the same day): Ichimoku, weekly confirmation, hammer with a confirmation candle. Fixed before
# its run; its own Bonferroni threshold for six signals is about 2.6, the stricter 2.7 is kept.
BATCH2 = ('ichi_cloud', 'ichi_tk', 'ichi_week', 'hammer_conf', 'hammer_week', 'rsi_week30_conf')
SIGNALS = BATCH1 + BATCH2


def ichimoku(h, l, c):
    """Tenkan 9, Kijun 26, cloud top/bottom from spans A and B (52) plotted 26 ahead, so today's cloud uses data
    from 26 sessions ago (no look-ahead)."""
    mid = lambda n: (h.rolling(n).max() + l.rolling(n).min()) / 2
    tenkan, kijun = mid(9), mid(26)
    a, b = ((tenkan + kijun) / 2).shift(26), mid(52).shift(26)
    return tenkan, kijun, pd.concat([a, b], axis=1).max(axis=1), pd.concat([a, b], axis=1).min(axis=1)


def hammer_confirmed(o, h, l, c, trend_len=50):
    """Confirmation day of a hammer in a downtrend: hammer = lower shadow >= 2x body, upper shadow <= body, close
    below its SMA trend_len and below the close 10 bars back; the next bar closes above the hammer's high."""
    body = (c - o).abs().clip(lower=1e-9 * c)
    lower = pd.concat([o, c], axis=1).min(axis=1) - l
    upper = h - pd.concat([o, c], axis=1).max(axis=1)
    down = (c < c.rolling(trend_len).mean()) & (c < c.shift(10))
    ham = (lower >= 2 * body) & (upper <= body) & down
    return ham.shift().fillna(False).astype(bool) & (c > h.shift())


def weekly_ohlc(o, h, l, c):
    w = pd.DataFrame(dict(o=o, h=h, l=l, c=c)).resample('W-FRI').agg(dict(o='first', h='max', l='min', c='last')).dropna()
    return w


def on_days(flags, index):
    out = pd.Series(False, index=index)
    out[out.index.isin(flags[flags].index)] = True
    return out


def rsi(c, n):
    d = c.diff()
    up, dn = lc.rma(d.clip(lower=0), n), lc.rma(-d.clip(upper=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def crosses_below(x, level):
    return (x < level) & (x.shift() >= level)


def signals(c, v, o=None, h=None, l=None):
    """DataFrame of boolean signal columns and the 'up' context (close above SMA 200)."""
    s200 = c.rolling(200).mean()
    up = c > s200
    ok = s200.notna()
    r14, r2 = rsi(c, 14), rsi(c, 2)
    x30 = crosses_below(r14, 30) & ok
    vol = v > 1.5 * v.rolling(20).mean().shift() if v is not None else pd.Series(False, index=c.index)
    w = c.resample('W-FRI').last().dropna()
    wk = crosses_below(rsi(w, 14), 30)
    week = pd.Series(False, index=c.index)
    week[week.index.isin(wk[wk].index)] = True
    m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sig = m.ewm(span=9, adjust=False).mean()
    mx = (m > sig) & (m.shift() <= sig.shift()) & ok
    out = dict(rsi30=x30, rsi30_vol=x30 & vol, rsi30_up=x30 & up, rsi30_down=x30 & ~up,
               rsi_week30=week & ok, rsi2_up=crosses_below(r2, 10) & up & ok,
               macd_below0=mx & (m < 0) & (sig < 0), macd_up=mx & up, up=up, ok=ok)
    if o is not None and h is not None and l is not None:
        tk, kj, top, _ = ichimoku(h, l, c)
        out['ichi_cloud'] = (c > top) & (c.shift() <= top.shift()) & (tk > kj) & ok
        out['ichi_tk'] = (tk > kj) & (tk.shift() <= kj.shift()) & (c > top) & ok
        w = weekly_ohlc(o, h, l, c)
        wtk, wkj, wtop, _ = ichimoku(w['h'], w['l'], w['c'])
        out['ichi_week'] = on_days((w['c'] > wtop) & (w['c'].shift() <= wtop.shift()) & (wtk > wkj), c.index) & ok
        out['hammer_conf'] = hammer_confirmed(o, h, l, c) & ok
        out['hammer_week'] = on_days(hammer_confirmed(w['o'], w['h'], w['l'], w['c'], trend_len=10), c.index) & ok
        wr = rsi(w['c'], 14)
        conf = (wr.shift() < 30) & (wr.shift(2) >= 30) & (w['c'] > w['c'].shift())   # oversold week, next week up
        out['rsi_week30_conf'] = on_days(conf, c.index) & ok
    else:
        for k in BATCH2:
            out[k] = pd.Series(False, index=c.index)
    return pd.DataFrame(out, index=c.index)


def edges(c, sig, lo, hi):
    """{signal: {h: (n, edge vs any day, edge vs same-context day)}} for signal days in [lo, hi)."""
    out = {}
    span = (c.index >= lo) & (c.index < hi) & sig['ok'].to_numpy()
    for h in HORIZONS:
        fwd = c.shift(-h) / c - 1
        valid = span & fwd.notna().to_numpy()
        base = fwd[valid].mean()
        ctx = {True: fwd[valid & sig['up'].to_numpy()].mean(), False: fwd[valid & ~sig['up'].to_numpy()].mean()}
        for name in SIGNALS:
            mask = valid & sig[name].to_numpy()
            if not mask.any():
                continue
            r = fwd[mask]
            same = np.where(sig['up'][mask], ctx[True], ctx[False])
            out.setdefault(name, {})[h] = (int(mask.sum()), float(r.mean() - base), float((r - same).mean()))
    return out


def summarize(per, period):
    s = {}
    for name in SIGNALS:
        row = {}
        for h in HORIZONS:
            xs = [p[period][name][h] for p in per.values() if name in p[period] and h in p[period][name]]
            if len(xs) < 3:
                row[h] = dict(assets=len(xs))
                continue
            e = [x[2] for x in xs]
            sd = statistics.stdev(e)
            row[h] = dict(assets=len(xs), signals=sum(x[0] for x in xs), edge_any=statistics.fmean(x[1] for x in xs),
                          edge_ctx=statistics.fmean(e), positive=sum(x > 0 for x in e) / len(e),
                          t=statistics.fmean(e) / (sd / math.sqrt(len(e))) if sd > 0 else None)
        ok = all(row[h].get('assets', 0) >= 3 and row[h]['edge_ctx'] > 0 and row[h]['positive'] >= 0.6
                 and (row[h]['t'] or 0) >= T_PASS for h in HORIZONS)
        s[name] = dict(row, passes=ok)
    return s


def study(frames):
    per = {}
    for sym, f in frames.items():
        f = f.dropna(subset=['Close'])
        if len(f) < 400:
            continue
        sig = signals(f['Close'], f.get('Volume'), f.get('Open'), f.get('High'), f.get('Low'))
        per[sym] = dict(design=edges(f['Close'], sig, '1900-01-01', OOS), test=edges(f['Close'], sig, OOS, '2100-01-01'),
                        today={k: bool(sig[k].iloc[-1]) for k in SIGNALS}, last=str(f.index[-1].date()))
    return dict(schema='signal-lab-v1', assets=sorted(per), design=summarize(per, 'design'), test=summarize(per, 'test'),
                today={s: [k for k, v in p['today'].items() if v] for s, p in per.items() if any(p['today'].values())},
                per_asset=per)


def _p(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


LABELS = dict(rsi30='RSI 14 below 30', rsi30_vol='RSI 14 below 30 + volume > 1.5x', rsi30_up='RSI 14 below 30, above SMA 200',
              rsi30_down='RSI 14 below 30, below SMA 200', rsi_week30='Weekly RSI 14 below 30',
              rsi2_up='RSI 2 below 10, above SMA 200', macd_below0='MACD cross up below zero',
              macd_up='MACD cross up, above SMA 200', ichi_cloud='Ichimoku: close breaks above the cloud, Tenkan > Kijun',
              ichi_tk='Ichimoku: Tenkan crosses above Kijun, above the cloud',
              ichi_week='Weekly Ichimoku: close breaks above the weekly cloud',
              hammer_conf='Hammer in a downtrend + confirmation close above its high',
              hammer_week='Weekly hammer + confirming week', rsi_week30_conf='Weekly RSI < 30 + next week up (confirmation)')


def report(r):
    lines = ['# Signal lab: RSI, MACD, volume and context as buy signals', '',
             f"{len(r['assets'])} assets (watchlist Blue + the 30 of the Light CT test). Edge = mean return after the signal "
             'minus the mean after any day in the same context (above / below SMA 200). Judged on 2010-now; passes with a '
             f'positive edge at 20 and 60 sessions on 60%+ of assets and t >= {T_PASS} across assets.', '']
    for period, title in (('test', '2010-now (decides)'), ('design', 'Before 2010 (reference)')):
        lines += [f'## {title}', '', 'Batch 1 (RSI, MACD, volume) above the line, batch 2 (Ichimoku, hammers, weekly '
                  'confirmation) below it.', '', '| Signal | Assets | Signals | 20 d edge vs same context | positive | t | '
                  '60 d edge vs same context | positive | t | Passes |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for name in SIGNALS:
            if name == BATCH2[0]:
                lines.append('| **batch 2** | | | | | | | | | |')
            c = r[period][name]
            a, b = c[20], c[60]
            if 'edge_ctx' not in a or 'edge_ctx' not in b:
                lines.append(f'| {LABELS[name]} | {a.get("assets", 0)} | — | — | — | — | — | — | — | no |')
                continue
            t = lambda x: '—' if x is None else f'{x:.1f}'
            lines.append(f"| {LABELS[name]} | {a['assets']} | {a['signals']} | {_p(a['edge_ctx'])} | {100 * a['positive']:.0f}% | "
                         f"{t(a['t'])} | {_p(b['edge_ctx'])} | {100 * b['positive']:.0f}% | {t(b['t'])} | "
                         f"{'yes' if c['passes'] else 'no'} |")
        lines.append('')
    if r['today']:
        lines += ['## Signals on the last close', '']
        lines += [f"- {s}: " + ', '.join(LABELS[k] for k in v) for s, v in sorted(r['today'].items())]
    return '\n'.join(lines) + '\n'


def main():
    import yfinance as yf
    syms = sorted(set(BLUE) | set(lc.ASSETS))
    raw = yf.download(syms, start='1993-01-01', auto_adjust=True, progress=False, threads=True, group_by='ticker')
    frames = {s: raw[s][['Open', 'High', 'Low', 'Close', 'Volume']] for s in syms if s in raw.columns.get_level_values(0)}
    r = study(frames)
    r['missing'] = [s for s in syms if s not in r['assets']]
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps({k: v for k, v in r.items() if k != 'per_asset'}, indent=1, allow_nan=False,
                                   default=lambda o: o.item()) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
