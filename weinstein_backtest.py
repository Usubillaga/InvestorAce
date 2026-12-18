"""Weinstein Stage 2 breakout (the user's StageAnalysis screen, 5 Dec 2026), back-tested on weekly bars.

Universe: every InvestorAce universe member (engine.DATA yf symbols), the watchlist "Blue" (signal_lab.BLUE) and the
six names of the user's screen (PANW, NET, NOC, NBIX, CELH, RAL). Daily bars since 1993 from Yahoo, folded into weeks
ending Friday; the week still in progress is dropped. Benchmark for relative strength: S&P 500 (^GSPC) for every asset,
also the non-US ones (currency effects are left in).

Rule, fixed before the run (the screen's filters plus Weinstein's relative-strength rule):
  stage 2   weekly close above the 30-week SMA, and the SMA higher than 4 weeks earlier
  breakout  weekly close above the highest high of the previous 13 weeks ("13W Breakout")
  range     close in the upper quarter of the week's range ("Closing Range: Upper Quarter")
  RS        Mansfield RS > 0: (close / S&P 500) over its 52-week mean, minus 1
  entry     next week's open, one position per asset

Judged on 2010-now (before 2010 for reference), like hammer_backtest.py:
  1. The signal: mean return 4/13/26 weeks after the signal close minus the mean after ANY stage-2 week of the same
     asset. This asks whether the breakout adds anything to simply being in stage 2. Passes with a positive edge at 13
     and 26 weeks on at least 60% of the assets and t >= 2.0 across assets.
  2. The exit Weinstein uses (sell at the next open after a weekly close below the 30-week SMA), traded asset by asset
     against buy-and-hold of the same asset over 2010-now, both open to open, 0.1% per side: passes when its return per
     unit of max drawdown (CAGR / |max DD|) beats buy-and-hold on at least 60% of the assets.
Reference only: the rule without the RS filter, with a volume filter (week's volume >= 2x the previous 10 weeks'
mean), and the primary signals split by distance above the 30-week SMA (<= 25% vs > 25%, "extended").

Survivorship: the universe is today's list, chosen partly because these companies did well, so absolute returns are
too high for strategy and buy-and-hold alike; the edge against the same asset's stage-2 weeks is the fairer number.
Research only: no rule in InvestorAce reads this.
"""
import json
import math
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'weinstein.json'
OUT_MD = ROOT / 'backtests' / 'weinstein.md'
OOS = '2010-01-01'
HORIZONS = (4, 13, 26)
JUDGE = (13, 26)
T_PASS = 2.0
SHARE_PASS = 0.6
COST = 0.001
EXTENDED = 0.25
BENCH = '^GSPC'
SCREEN = ('PANW', 'NET', 'NOC', 'NBIX', 'CELH', 'RAL')
VARIANTS = ('primary', 'no_rs', 'volume')
LABELS = {'primary': 'Stage 2 + 13W breakout + upper quarter + RS > 0', 'no_rs': 'same without the RS filter',
          'volume': 'primary + volume >= 2x 10-week mean'}


def weekly(f, today=None):
    """Weeks ending Friday from daily OHLCV; the week that has not ended yet is dropped."""
    f = f.dropna(subset=['Close'])
    w = f.resample('W-FRI').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'})
    # A Friday label can fall in January even though the weekly open was in December.
    w['open_date'] = f.index.to_series().resample('W-FRI').first()
    w = w.dropna(subset=['Close'])
    today = pd.Timestamp(today or pd.Timestamp.now(tz='UTC').date())
    if len(w) and w.index[-1] >= today:
        w = w.iloc[:-1]
    return w


def indicators(w, bench_close):
    """Frame of weekly signals and context; every value uses only that week's close and earlier."""
    c, h, l, v = w['Close'], w['High'], w['Low'], w['Volume']
    sma = c.rolling(30).mean()
    stage2 = (c > sma) & (sma > sma.shift(4))
    b = bench_close.reindex(w.index).ffill()
    rs = c / b
    mrs = rs / rs.rolling(52).mean() - 1
    breakout = c > h.shift(1).rolling(13).max()
    rng = h - l
    upper = (rng > 0) & (c - l >= 0.75 * rng)
    volx = v >= 2 * v.shift(1).rolling(10).mean()
    base = stage2 & breakout & upper
    out = pd.DataFrame({'sma': sma, 'stage2': stage2.fillna(False), 'mrs': mrs, 'ext': c / sma - 1,
                        'ok': sma.notna() & sma.shift(4).notna()}, index=w.index)
    out['primary'] = (base & (mrs > 0)).fillna(False)
    out['no_rs'] = base.fillna(False)
    out['volume'] = (base & (mrs > 0) & volx).fillna(False)
    out['stop13'] = l.shift(1).rolling(13).min()
    return out


def edges(c, sig, ctx, lo, hi):
    """{horizon: (signals, mean edge vs any stage-2 week of the asset)} inside [lo, hi)."""
    out = {}
    span = (c.index >= lo) & (c.index < hi) & ctx['ok'].to_numpy()
    s2 = ctx['stage2'].to_numpy()
    for hz in HORIZONS:
        fwd = (c.shift(-hz) / c - 1).to_numpy()
        # A training observation includes its outcome, not only its signal date.
        valid = span & np.isfinite(fwd) & (c.index.to_series().shift(-hz) < hi).to_numpy()
        mask = valid & sig
        base = valid & s2
        if not mask.any() or not base.any():
            continue
        out[hz] = (int(mask.sum()), float(np.mean(fwd[mask]) - np.mean(fwd[base])))
    return out


def run_trades(w, ind, sig, lo, hi):
    """Trades with the 30-week SMA exit: [(return after costs, weeks held, still open, entry index, exit index)]."""
    end = w.index.searchsorted(pd.Timestamp(hi))
    w, ind, sig = w.iloc[:end], ind.iloc[:end], sig[:end]
    o, c = w['Open'].to_numpy(float), w['Close'].to_numpy(float)
    sma = ind['sma'].to_numpy(float)
    idx = w.index
    rows, free = [], 0
    for t in np.flatnonzero(sig & (idx >= lo) & (idx < hi)):
        if t + 1 >= len(c) or t + 1 < free or not np.isfinite(o[t + 1]) or o[t + 1] <= 0:
            continue
        entry = o[t + 1]
        u, still = None, False
        for k in range(t + 1, len(c)):
            if c[k] < sma[k]:
                u = k + 1                                    # sell at the next week's open
                break
        if u is None or u >= len(c):
            u, still = len(c) - 1, True
            px = c[u]
        else:
            px = o[u]
        rows.append((px / entry * (1 - COST) ** (1 if still else 2) - 1, u - (t + 1), still, t + 1, u))
        free = u + 1 if not still else len(c)
    return rows


def equity_vs_hold(w, trades, lo):
    """(strategy CAGR, strategy max DD, buy-and-hold CAGR, buy-and-hold max DD, share of weeks invested) from lo on,
    open to open; None when there are fewer than 2 years."""
    o = w['Open'].to_numpy(float)
    dates = pd.DatetimeIndex(w.get('open_date', w.index))
    start = dates.searchsorted(pd.Timestamp(lo))
    n = len(o)
    if n - start < 104 or not np.isfinite(o[start:]).all() or (o[start:] <= 0).any():
        return None
    years = (dates[-1] - dates[start]).days / 365.2425
    if years <= 0:
        return None
    gross = np.ones(n)
    gross[start + 1:] = o[start + 1:] / o[start:-1]
    pos = np.zeros(n, bool)
    fees = np.ones(n)
    for _, _, still, a, b in trades:
        if a < start:
            continue
        end = n - 1 if still else b
        pos[a + 1:end + 1] = True
        fees[a] *= 1 - COST
        if not still:
            fees[b] *= 1 - COST
    # Start with one unit before fees. Both accounts mark unsold positions at the last open.
    strat = np.cumprod((np.where(pos, gross, 1.) * fees)[start:])
    hold = np.cumprod(gross[start:]) * (1 - COST)

    def stats(curve):
        cagr = curve[-1] ** (1 / years) - 1 if curve[-1] > 0 else -1.0
        dd = float(np.min(curve / np.maximum.accumulate(np.r_[1., curve])[1:] - 1))
        return cagr, dd
    s, h = stats(strat), stats(hold)
    return s[0], s[1], h[0], h[1], float(pos[start:].mean())


def _t(xs):
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd else None


def summarize_edges(per, key):
    row = {}
    for hz in HORIZONS:
        xs = [p[key][hz] for p in per.values() if hz in p[key]]
        if len(xs) < 3:
            row[hz] = dict(assets=len(xs))
            continue
        e = [x[1] for x in xs]
        row[hz] = dict(assets=len(xs), signals=sum(x[0] for x in xs), edge=statistics.fmean(e),
                       positive=sum(x > 0 for x in e) / len(e), t=_t(e))
    row['passes'] = all(row[hz].get('assets', 0) >= 3 and row[hz]['edge'] > 0 and row[hz]['positive'] >= SHARE_PASS
                        and (row[hz]['t'] or 0) >= T_PASS for hz in JUDGE)
    return row


def summarize_trades(rows):
    if len(rows) < 2:
        return dict(n=len(rows))
    r = [x[0] for x in rows]
    return dict(n=len(rows), mean=statistics.fmean(r), median=statistics.median(r), win=sum(x > 0 for x in r) / len(r),
                worst=min(r), best=max(r), held=statistics.fmean(x[1] for x in rows), open=sum(x[2] for x in rows))


def summarize_equity(eq):
    xs = [e for e in eq.values() if e]
    if len(xs) < 3:
        return dict(assets=len(xs), passes=False)
    mar = lambda cagr, dd: cagr / abs(dd) if dd < 0 else (float('inf') if cagr > 0 else 0.)
    better = [mar(e[0], e[1]) > mar(e[2], e[3]) for e in xs]
    out = dict(assets=len(xs), strat_cagr=statistics.median(e[0] for e in xs), strat_dd=statistics.median(e[1] for e in xs),
               hold_cagr=statistics.median(e[2] for e in xs), hold_dd=statistics.median(e[3] for e in xs),
               invested=statistics.median(e[4] for e in xs), mar_better=sum(better) / len(better),
               cagr_better=sum(e[0] > e[2] for e in xs) / len(xs))
    out['passes'] = out['mar_better'] >= SHARE_PASS
    return out


def study(frames, bench, today=None):
    bench_w = weekly(bench, today)['Close']
    per, eq, status = {}, {}, {}
    for sym, f in frames.items():
        if not {'Open', 'High', 'Low', 'Close', 'Volume'} <= set(f.columns):
            continue
        w = weekly(f, today)
        if len(w) < 90:
            continue
        ind = indicators(w, bench_w)
        c = w['Close']
        p = {}
        for v in VARIANTS:
            sig = ind[v].to_numpy()
            p[f'{v}_design'] = edges(c, sig, ind, '1900-01-01', OOS)
            p[f'{v}_test'] = edges(c, sig, ind, OOS, '2100-01-01')
        prim = ind['primary'].to_numpy()
        ext = (ind['ext'] > EXTENDED).to_numpy()
        p['near_test'] = edges(c, prim & ~ext, ind, OOS, '2100-01-01')
        p['far_test'] = edges(c, prim & ext, ind, OOS, '2100-01-01')
        p['trades_test'] = run_trades(w, ind, prim, OOS, '2100-01-01')
        p['trades_design'] = run_trades(w, ind, prim, '1900-01-01', OOS)
        p['recent'] = [str(d.date()) for d in w.index[prim][-3:]]
        per[sym] = p
        eq[sym] = equity_vs_hold(w, p['trades_test'], OOS)
        last = ind.iloc[-1]
        status[sym] = dict(week=str(w.index[-1].date()), close=float(c.iloc[-1]),
                           sma30=None if pd.isna(last['sma']) else float(last['sma']),
                           stage2=bool(last['stage2']), mrs=None if pd.isna(last['mrs']) else float(last['mrs']),
                           ext=None if pd.isna(last['ext']) else float(last['ext']), signal=bool(last['primary']),
                           in_trade=bool(p['trades_test'] and p['trades_test'][-1][2]))
    last_week = max((s['week'] for s in status.values()), default=None)
    r = dict(schema='weinstein-v1', assets=sorted(per), last_week=last_week,
             signals_last_week=sorted(s for s, x in status.items() if x['signal'] and x['week'] == last_week),
             screen={s: status.get(s) for s in SCREEN})
    for v in VARIANTS:
        r[v] = dict(test=summarize_edges(per, f'{v}_test'), design=summarize_edges(per, f'{v}_design'))
    r['near'] = summarize_edges(per, 'near_test')
    r['far'] = summarize_edges(per, 'far_test')
    r['trades'] = dict(test=summarize_trades([x for p in per.values() for x in p['trades_test']]),
                       design=summarize_trades([x for p in per.values() for x in p['trades_design']]))
    r['equity'] = summarize_equity(eq)
    r['verdict'] = dict(signal=r['primary']['test']['passes'], exit=r['equity']['passes'])
    return r


def _p(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


def _edge_table(s):
    t = lambda x: '—' if x is None else f'{x:.1f}'
    lines = ['| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |', '|---|---:|---:|---:|---:|---:|']
    for hz in HORIZONS:
        c = s[hz]
        if 'edge' not in c:
            lines.append(f'| {hz} w | {c.get("assets", 0)} | — | — | — | — |')
            continue
        lines.append(f"| {hz} w | {c['assets']} | {c['signals']} | {_p(c['edge'])} | {100 * c['positive']:.0f}% | {t(c['t'])} |")
    return lines + ['', f"Passes: **{'yes' if s['passes'] else 'no'}**", '']


def report(r):
    lines = ['# Weinstein Stage 2 breakout: back test', '',
             f"{len(r['assets'])} assets (InvestorAce universe + watchlist Blue + the six of the screen), weekly bars from "
             'daily data since 1993. Signal at the weekly close, entry at the next week\'s open. Edge = mean close-to-close return after '
             'the signal minus the mean after any stage-2 week of the same asset. Judged on 2010-now. The universe is '
             "today's list (survivorship risk). Equity starts at the first in-period open. Both accounts pay "
             "0.1% per execution with zero cash yield and no sale fee on open marks.", '']
    for v in VARIANTS:
        for period, title in (('test', '2010-now'), ('design', 'before 2010')):
            lines += [f'## {LABELS[v]} · {title}' + (' (decides)' if v == 'primary' and period == 'test' else ''), '']
            lines += _edge_table(r[v][period])
    lines += ['## Primary signal by distance above the 30-week SMA · 2010-now (reference)', '',
              f'### Within {100 * EXTENDED:.0f}%', ''] + _edge_table(r['near'])
    lines += [f'### More than {100 * EXTENDED:.0f}% ("extended")', ''] + _edge_table(r['far'])
    lines += ['## Trades with the 30-week SMA exit (sell at the next open after a weekly close below it)', '',
              '| Period | Trades | Mean | Median | Win rate | Worst | Best | Weeks held | Still open |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for period, title in (('test', '2010-now'), ('design', 'before 2010')):
        x = r['trades'][period]
        if 'mean' not in x:
            lines.append(f"| {title} | {x['n']} | — | — | — | — | — | — | — |")
            continue
        lines.append(f"| {title} | {x['n']} | {_p(x['mean'])} | {_p(x['median'])} | {100 * x['win']:.0f}% | {_p(x['worst'])} | "
                     f"{_p(x['best'])} | {x['held']:.0f} | {x['open']} |")
    e = r['equity']
    lines += ['', '## Strategy vs buy-and-hold of the same asset · 2010-now (decides the exit)', '']
    if 'strat_cagr' in e:
        lines += ['| | Median CAGR | Median max drawdown |', '|---|---:|---:|',
                  f"| Breakout + 30-week exit | {_p(e['strat_cagr'])} | {_p(e['strat_dd'])} |",
                  f"| Buy and hold | {_p(e['hold_cagr'])} | {_p(e['hold_dd'])} |", '',
                  f"{e['assets']} assets; median time invested {100 * e['invested']:.0f}%. Better return per unit of drawdown "
                  f"than buy-and-hold on {100 * e['mar_better']:.0f}% of the assets (pass: {100 * SHARE_PASS:.0f}%); higher "
                  f"CAGR on {100 * e['cagr_better']:.0f}%.", '', f"Passes: **{'yes' if e['passes'] else 'no'}**", '']
    else:
        lines += ['Not enough assets.', '']
    v = r['verdict']
    lines += ['**Verdict:** ' + ('the signal adds to being in stage 2' if v['signal'] else
                                 'the signal does not add to simply being in stage 2') + '; '
              + ('the 30-week exit beats buy-and-hold per unit of drawdown.' if v['exit'] else
                 'the 30-week exit does not beat buy-and-hold per unit of drawdown.'), '']
    lines += [f"## The six names of the screen (week ending {r['last_week']})", '',
              '| Ticker | Close | 30-week SMA | Above SMA | Stage 2 | Mansfield RS | Signal this week | Open trade |',
              '|---|---:|---:|---:|---|---:|---|---|']
    for s, x in r['screen'].items():
        if not x:
            lines.append(f'| {s} | no data | | | | | | |')
            continue
        sma = '—' if x['sma30'] is None else f"{x['sma30']:.2f}"
        lines.append(f"| {s} | {x['close']:.2f} | {sma} | "
                     f"{_p(x['ext'])} | {'yes' if x['stage2'] else 'no'} | {_p(x['mrs'])} | "
                     f"{'yes' if x['signal'] else 'no'} | {'yes' if x['in_trade'] else 'no'} |")
    lines += ['', f"Signals in the week ending {r['last_week']}: " + (', '.join(r['signals_last_week']) or 'none'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import engine
    import signal_lab as sl
    syms = sorted({d['yf'] for d in engine.DATA.values() if d.get('yf')} | set(sl.BLUE) | set(SCREEN))
    raw = yf.download(syms + [BENCH], start='1993-01-01', auto_adjust=True, progress=False, threads=False, group_by='ticker')
    have = set(raw.columns.get_level_values(0))
    frames = {s: raw[s][['Open', 'High', 'Low', 'Close', 'Volume']] for s in syms if s in have}
    r = study(frames, raw[BENCH][['Open', 'High', 'Low', 'Close', 'Volume']])
    r['missing'] = [s for s in syms if s not in r['assets']]
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
