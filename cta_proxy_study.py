"""Open CTA trend-follower proxy on the S&P 500, with a backtest of "CTAs maximally short" (the owner's request,
22 Dec 2026, after checking a Goldman CTA chart: positioning about -$48bn, pivots 7349 / 7466 / 7159).
Fixed before the run.

Model (public, simple, not Goldman's):
- Four lookbacks L = 21, 63, 126, 252 sessions. Signal_L = clip(r_L / (sigma * sqrt(L)), -1, 1), where r_L is the
  log return over L sessions and sigma the daily log-return volatility over the last 63 sessions.
- Trend = mean of the four signals (-1 to +1). Vol scaling = min(TARGET / annualised sigma, 2) / 2, TARGET = 10%.
- Position = trend x vol scaling, from -1 (maximally short) to +1. It is a share of a maximum, not dollars: the
  dollar size of the CTA industry is not public and is not estimated here.
- Pivot of lookback L = the close L sessions ago: above it Signal_L turns positive, below it negative.
- Scenarios like the chart: the position after 5 and 21 sessions if the index stays flat, or ends +/-1 and +/-2
  standard deviations (sigma x sqrt(horizon)) away on a straight path.

Backtest (S&P 500 price index ^GSPC from Yahoo, daily since 1950):
- Event: the position falls below the 5th percentile of its own history up to that day (expanding, at least five
  years), first day only, events at least 42 sessions apart.
- Outcome: S&P return over the next 21 and 63 sessions; worst point within 63 sessions.
- Controls: all days, and days with the index below its 200-session average ("B200").
- Permutation test: 10,000 draws of as many B200 days as events, at least 42 sessions apart; p = share of draws
  whose mean 63-session return is at least the events' mean.
- Halves: 1950-1987 and 1988-now.
Pass rule (63 sessions): the events' mean is above the B200 mean in both halves and p <= 0.05 against B200 days.
Passing makes it a context note on the site, never a trading rule. Research only.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from country_breadth_v2 import draw_means, path_worst

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'cta_proxy_study.json'
OUT_MD = ROOT / 'backtests' / 'cta_proxy_study.md'
TICKER = '^GSPC'
START = '1950-01-01'
LOOKBACKS = (21, 63, 126, 252)
VOL_WIN = 63
TARGET = 0.10
PCT = 0.05
MIN_HISTORY = 5 * 252
GAP = 42
HORIZONS = (21, 63)
DRAWS = 10_000
P_PASS = 0.05
SPLIT = pd.Timestamp('1988-01-01')
SEED = 20261222


def position(close):
    """DataFrame with sigma, the four signals, trend, scale and position from daily closes."""
    lg = np.log(close)
    ret = lg.diff()
    sigma = ret.rolling(VOL_WIN).std()
    out = pd.DataFrame({'close': close, 'sigma': sigma})
    for L in LOOKBACKS:
        out[f's{L}'] = ((lg - lg.shift(L)) / (sigma * np.sqrt(L))).clip(-1, 1)
    out['trend'] = out[[f's{L}' for L in LOOKBACKS]].mean(axis=1)
    out['scale'] = (TARGET / (sigma * np.sqrt(252))).clip(upper=2) / 2
    out['pos'] = out['trend'] * out['scale']
    return out


def events(pos, pct=PCT, min_history=MIN_HISTORY, gap=GAP):
    """Positions of first days below the expanding pct-quantile of the history before them, gap sessions apart."""
    p = pos.to_numpy()
    thr = pos.expanding(min_periods=min_history).quantile(pct).shift(1).to_numpy()
    below = np.isfinite(p) & np.isfinite(thr) & (p < thr)
    out, last = [], -10 ** 9
    for i in np.flatnonzero(below):
        if i - last >= gap and not (i > 0 and below[i - 1]):
            out.append(int(i))
            last = i
    return out


def scenario(close, steps, move):
    """Position after `steps` sessions if the index moves by `move` (log) on a straight path."""
    path = close.iloc[-1] * np.exp(move * np.arange(1, steps + 1) / steps)
    idx = pd.bdate_range(close.index[-1] + pd.Timedelta(days=1), periods=steps)
    return float(position(pd.concat([close, pd.Series(path, index=idx)]))['pos'].iloc[-1])


def today(close):
    """Current position, its percentile, pivots and flat / +-1 / +-2 sd scenarios for 5 and 21 sessions."""
    f = position(close)
    last = f.iloc[-1]
    hist = f['pos'].dropna()
    sig = float(last['sigma'])
    scen = {}
    for steps in (5, 21):
        scen[str(steps)] = {name: round(scenario(close, steps, k * sig * np.sqrt(steps)), 3)
                            for name, k in (('flat', 0), ('up1', 1), ('up2', 2), ('down1', -1), ('down2', -2))}
    return dict(date=f.index[-1].date().isoformat(), close=round(float(last['close']), 2),
                position=round(float(last['pos']), 3), percentile=round(float((hist < last['pos']).mean()), 3),
                trend=round(float(last['trend']), 3), scale=round(float(last['scale']), 3),
                vol_annual=round(sig * np.sqrt(252), 3),
                signals={str(L): round(float(last[f's{L}']), 3) for L in LOOKBACKS},
                pivots={str(L): round(float(close.iloc[-1 - L]), 2) for L in LOOKBACKS},
                scenarios=scen)


def measure(close, rng=None, draws=DRAWS):
    rng = rng or np.random.default_rng(SEED)
    f = position(close)
    idx = close.index
    sma200 = close.rolling(200).mean().to_numpy()
    worst = path_worst(close, 63).to_numpy()
    ev = events(f['pos'])
    res = dict(n=len(ev), dates=[idx[i].date().isoformat() for i in ev], horizons={})
    b200_all = np.isfinite(sma200) & (close.to_numpy() < sma200) & f['pos'].notna().to_numpy()
    early = idx < SPLIT
    for h in HORIZONS:
        fwd = (close.shift(-h) / close - 1).to_numpy()
        ok = np.isfinite(fwd) & f['pos'].notna().to_numpy()
        e = [i for i in ev if ok[i]]
        b200 = b200_all & ok
        if not e:
            res['horizons'][str(h)] = dict(n=0)
            continue
        m = float(np.mean(fwd[e]))
        r = dict(n=len(e), mean=m, median=float(np.median(fwd[e])), up=float(np.mean(fwd[e] >= 0)),
                 all_mean=float(np.mean(fwd[ok])), all_up=float(np.mean(fwd[ok] >= 0)),
                 b200_mean=float(np.mean(fwd[b200])), b200_up=float(np.mean(fwd[b200] >= 0)), b200_days=int(b200.sum()),
                 halves={})
        for name, mk in (('1950-1987', early), ('1988-now', ~early)):
            ei = [i for i in e if mk[i]]
            r['halves'][name] = dict(n=len(ei), mean=float(np.mean(fwd[ei])) if ei else None,
                                     b200_mean=float(np.mean(fwd[b200 & mk])) if (b200 & mk).any() else None)
        if h == 63:
            ww = [worst[i] for i in e if np.isfinite(worst[i])]
            r.update(worst=float(np.mean(ww)) if ww else None,
                     worst_10=float(np.mean(np.array(ww) <= -0.10)) if ww else None,
                     b200_worst=float(np.nanmean(worst[b200])))
            d = draw_means(np.flatnonzero(b200), fwd, len(e), rng, draws, gap=GAP)
            d = d[np.isfinite(d)]
            r['p_b200'] = float(np.mean(d >= m)) if len(d) else None
        res['horizons'][str(h)] = r
    h63 = res['horizons'].get('63') or {}
    halves = h63.get('halves') or {}
    res['passed'] = bool(h63.get('n') and all((v.get('mean') is not None and v.get('b200_mean') is not None
                                                and v['mean'] > v['b200_mean']) for v in halves.values())
                         and h63.get('p_b200') is not None and h63['p_b200'] <= P_PASS)
    return res


def study(close):
    close = close.dropna()
    close = close[close > 0]
    return dict(ticker=TICKER, start=close.index[0].date().isoformat(), end=close.index[-1].date().isoformat(),
                rules=dict(lookbacks=LOOKBACKS, vol_window=VOL_WIN, target=TARGET, percentile=PCT, gap=GAP,
                           pass_rule='63-session mean above B200 days in both halves and permutation p <= 0.05'),
                today=today(close), backtest=measure(close))


def _p(x):
    return '-' if x is None else f'{100 * x:+.1f}%'


def report(r):
    t, b = r['today'], r['backtest']
    lines = [f"# CTA proxy on the S&P 500 ({r['start']} to {r['end']})", '',
             f"Today ({t['date']}, close {t['close']}): position {t['position']:+.2f} of max "
             f"(percentile {100 * t['percentile']:.0f}), trend {t['trend']:+.2f}, vol scale {t['scale']:.2f}, "
             f"annual vol {100 * t['vol_annual']:.1f}%.", '',
             'Signals: ' + ', '.join(f"{L}d {v:+.2f}" for L, v in t['signals'].items()),
             'Pivots (close L sessions ago): ' + ', '.join(f"{L}d {v}" for L, v in t['pivots'].items()), '',
             '| scenario | 5 sessions | 21 sessions |', '|---|---|---|']
    for k in ('flat', 'up1', 'up2', 'down1', 'down2'):
        lines.append(f"| {k} | {t['scenarios']['5'][k]:+.2f} | {t['scenarios']['21'][k]:+.2f} |")
    lines += ['', f"Events (position below its 5th percentile, {b['n']}): " + ', '.join(b['dates']), '']
    for h, x in b['horizons'].items():
        if not x.get('n'):
            continue
        lines.append(f"{h} sessions: events {_p(x['mean'])} (up {100 * x['up']:.0f}%), all days {_p(x['all_mean'])}, "
                     f"below 200d {_p(x['b200_mean'])} (up {100 * x['b200_up']:.0f}%)")
        for name, v in x['halves'].items():
            lines.append(f"  {name}: n {v['n']}, events {_p(v['mean'])}, below 200d {_p(v['b200_mean'])}")
        if 'p_b200' in x:
            lines.append(f"  worst within 63: {_p(x['worst'])} (fell 10%+ in {_p(x['worst_10'])[1:]} of events), "
                         f"below-200d days {_p(x['b200_worst'])}; permutation p vs below-200d days {x['p_b200']:.3f}")
    lines += ['', f"Pass rule: {r['rules']['pass_rule']}. Result: {'PASSED' if b['passed'] else 'NOT PASSED'}.", '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    close = yf.download(TICKER, start=START, auto_adjust=True, progress=False)['Close']
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    r = study(close)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
