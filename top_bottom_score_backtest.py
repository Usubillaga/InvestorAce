"""Top and bottom score per stock and week, and whether it forecasts tops and bottoms (the user's request, 21 Dec 2026:
"Make a score checking for tops and bottoms and make a backtest; if it forecasts them, make a bot that detects them
automatically in a site"). The site page is built only if this test passes.

Everything below was fixed before the first run. Each score adds one point per condition (0-7), from that week's
weekly bar and earlier only.

Bottom score
  B1 depth       weekly low at least 40% below the 52-week high
  B2 stretch     close at least 20% below the 40-week SMA within the last 8 weeks
  B3 climax      a week in the last 3 with volume >= 2x the median of the 52 weeks before it
  B4 no new low  the 26-week low is at least 4 weeks old and the close is at least 10% above it
  B5 RSI turn    weekly RSI(14) below 30 within the last 8 weeks and now above 40
  B6 accumulate  13-week up/down volume ratio >= 1.2 (substage_backtest.up_down)
  B7 flattening  40-week SMA 4-week change above -1% while the close was below the SMA within the last 13 weeks
Top score
  T1 run-up      close at least 2x the 52-week low
  T2 stretch     close at least 40% above the 40-week SMA within the last 8 weeks
  T3 climax      a week in the last 3 with volume >= 2x the 52-week median that closed in the lower half of its range
  T4 no new high the 26-week high is at least 4 weeks old and the close is at least 10% below it
  T5 RSI turn    weekly RSI(14) above 70 within the last 8 weeks and now below 60
  T6 distribute  13-week up/down volume ratio <= 1/1.2
  T7 flattening  40-week SMA 4-week change below +1% while the close was above the SMA within the last 13 weeks

Pass rule, per score and judged at 26 weeks (13 and 52 reported):
  1. order    Spearman(score 0-7, mean excess return) >= +0.6 for the bottom score, <= -0.6 for the top score
  2. edge     high bucket (score >= 5) mean excess vs all stock-weeks: right sign (bottom +, top -) with |t| >= 2.0,
              t from one week in 26 (no overlapping windows), and the same sign in 2006-2017 and 2018-now
  3. timing   share of high-bucket weeks within 8 weeks of a real turn (bottom: the lowest weekly low of the 53 weeks
              around it; top: the highest high) at least 2x the share among all stock-weeks
A score passes when 1, 2 and 3 all hold. Excess = forward return minus the mean of all stocks that week. Crash
(worst close within 13 weeks at least 20% below) is reported, not judged.

Universe: US SEC filers with a quarter of revenue >= $100M, Yahoo prices from 2005 (as stage4_bottom_study.py).
Survivorship: today's listed stocks only, so failed bottoms that ended in delisting are missing (bottom score too
kind). Research only: no trading rule reads this.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import substage_backtest as sb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'top_bottom_score.json'
OUT_MD = ROOT / 'backtests' / 'top_bottom_score.md'
START = '2005-01-01'
HALF = pd.Timestamp('2018-01-01')
FIRST = pd.Timestamp('2006-01-01')
HORIZONS = (13, 26, 52)
JUDGE = 26
HIGH = 5
RHO_PASS, T_PASS, TIMING_PASS = 0.6, 2.0, 2.0
TURN_HALF, TURN_NEAR = 26, 8
CRASH = -0.20


def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    down = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / down
    out = 100 - 100 / (1 + rs)
    out[(down == 0) & (up > 0)] = 100.0
    return out


def scores(w):
    """Frame with bottom, top (0-7, NaN until 53 weeks of history) and the 14 conditions, from weekly OHLCV."""
    c, h, lo, v = (w[k].astype(float) for k in ('Close', 'High', 'Low', 'Volume'))
    sma = c.rolling(sb.SMA_WEEKS).mean()
    slope = sma / sma.shift(sb.SLOPE_WEEKS) - 1
    ext = c / sma - 1
    hi52, lo52 = h.rolling(52).max(), lo.rolling(52).min()
    med = v.shift(1).rolling(52, min_periods=26).median()
    spike = v >= 2 * med
    rng = (h - lo).replace(0, np.nan)
    weak = (c - lo) / rng < 0.5
    r = rsi(c)
    ud = sb.up_down(c, v)
    lo26, hi26 = lo.rolling(26).min(), h.rolling(26).max()
    lo26_age = lo.rolling(26).apply(lambda x: len(x) - 1 - int(np.argmin(x)), raw=True)
    hi26_age = h.rolling(26).apply(lambda x: len(x) - 1 - int(np.argmax(x)), raw=True)
    f = pd.DataFrame(index=w.index)
    f['B1'] = lo <= hi52 * 0.6
    f['B2'] = (ext <= -0.20).astype(float).rolling(8).max() > 0
    f['B3'] = spike.astype(float).rolling(3).max() > 0
    f['B4'] = (lo26_age >= 4) & (c >= lo26 * 1.10)
    f['B5'] = ((r < 30).astype(float).rolling(8).max() > 0) & (r > 40)
    f['B6'] = ud >= sb.ACC
    f['B7'] = (slope > -0.01) & ((c < sma).astype(float).rolling(13).max() > 0)
    f['T1'] = c >= 2 * lo52
    f['T2'] = (ext >= 0.40).astype(float).rolling(8).max() > 0
    f['T3'] = (spike & weak).astype(float).rolling(3).max() > 0
    f['T4'] = (hi26_age >= 4) & (c <= hi26 * 0.90)
    f['T5'] = ((r > 70).astype(float).rolling(8).max() > 0) & (r < 60)
    f['T6'] = ud <= sb.DIST
    f['T7'] = (slope < 0.01) & ((c > sma).astype(float).rolling(13).max() > 0)
    ready = sma.shift(sb.SLOPE_WEEKS).notna() & hi52.notna()
    f['bottom'] = f[[f'B{i}' for i in range(1, 8)]].sum(axis=1).where(ready)
    f['top'] = f[[f'T{i}' for i in range(1, 8)]].sum(axis=1).where(ready)
    return f


def turns(w):
    """Booleans: within TURN_NEAR weeks of a real bottom / top (lowest low / highest high of the 53 weeks around it).
    Uses future bars: labels only, never an input."""
    lo, h = w['Low'].astype(float), w['High'].astype(float)
    win = 2 * TURN_HALF + 1
    is_low = lo == lo.rolling(win, center=True).min()
    is_high = h == h.rolling(win, center=True).max()
    near = 2 * TURN_NEAR + 1
    return (is_low.astype(float).rolling(near, center=True, min_periods=1).max() > 0,
            is_high.astype(float).rolling(near, center=True, min_periods=1).max() > 0,
            lo.rolling(win, center=True).min().notna())


def panel(bars):
    rows = []
    for sym, w in bars.items():
        w = w.dropna(subset=['Close'])
        w = w[(w['Close'] > 0) & (w['Low'] > 0)]          # Yahoo has zero prices for some symbols: no return there
        if len(w) < 120:
            continue
        s = scores(w)
        c = w['Close'].astype(float)
        near_low, near_high, known = turns(w)
        a = c.to_numpy()
        worst = np.full(len(a), np.nan)
        worst26 = np.full(len(a), np.nan)
        for i in range(len(a) - 13):
            worst[i] = a[i + 1:i + 14].min() / a[i] - 1
        for i in range(len(a) - 26):
            worst26[i] = a[i + 1:i + 27].min() / a[i] - 1
        f = pd.DataFrame({'date': w.index, 'sym': sym, 'bottom': s['bottom'].to_numpy(),
                          'top': s['top'].to_numpy(), 'near_low': near_low.to_numpy(),
                          'near_high': near_high.to_numpy(), 'known': known.to_numpy(), 'worst13': worst,
                          'worst26': worst26})
        for hz in HORIZONS:
            f[f'fwd{hz}'] = (c.shift(-hz) / c - 1).replace([np.inf, -np.inf], np.nan).to_numpy()
        f = f[f['bottom'].notna() & (f['date'] >= FIRST)]
        rows.append(f)
    p = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if len(p):
        for hz in HORIZONS:
            p[f'ex{hz}'] = p[f'fwd{hz}'] - p.groupby('date')[f'fwd{hz}'].transform('mean')
    return p


def _t(xs):
    xs = [x for x in xs if x is not None and np.isfinite(x)]
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd else None


def _mean(s):
    s = s.dropna()
    return float(s.mean()) if len(s) else None


def judge(p, key):
    """Statistics and the pass rule for one score ('bottom' or 'top')."""
    sign = 1 if key == 'bottom' else -1
    out = dict(levels={}, horizons={})
    turn = 'near_low' if key == 'bottom' else 'near_high'
    for lvl in range(8):
        g = p[p[key] == lvl]
        out['levels'][lvl] = dict(obs=int(len(g)), **{f'ex{hz}': _mean(g[f'ex{hz}']) for hz in HORIZONS},
                                  crash=_mean((g['worst13'] <= CRASH).astype(float).where(g['worst13'].notna())))
    for hz in HORIZONS:
        q = p[p[f'ex{hz}'].notna()]
        lv = [lvl for lvl in range(8) if out['levels'][lvl]['obs'] >= 200]
        ex = [out['levels'][lvl][f'ex{hz}'] for lvl in lv]
        rho = sb.spearman(lv, ex) if len(lv) >= 3 else None
        hi = q[q[key] >= HIGH]
        per_week = hi.groupby('date')[f'ex{hz}'].mean()
        keep = set(sorted(q['date'].unique())[::hz])
        halves = [_mean(hi[hi['date'] < HALF][f'ex{hz}']), _mean(hi[hi['date'] >= HALF][f'ex{hz}'])]
        out['horizons'][hz] = dict(rho=rho, high_obs=int(len(hi)), high_ex=_mean(hi[f'ex{hz}']),
                                   t=_t([v for d, v in per_week.items() if d in keep]), halves=halves)
    k = p[p['known']]
    base = float(k[turn].mean()) if len(k) else None
    hk = k[k[key] >= HIGH]
    hit = float(hk[turn].mean()) if len(hk) else None
    out['timing'] = dict(base=base, high=hit, ratio=(hit / base) if base and hit is not None else None,
                         high_obs=int(len(hk)))
    crash_all = _mean((p['worst13'] <= CRASH).astype(float).where(p['worst13'].notna()))
    hc = p[p[key] >= HIGH]
    out['crash'] = dict(all=crash_all, high=_mean((hc['worst13'] <= CRASH).astype(float).where(hc['worst13'].notna())))
    j = out['horizons'][JUDGE]
    checks = dict(
        order=j['rho'] is not None and sign * j['rho'] >= RHO_PASS,
        edge=(j['t'] is not None and sign * j['t'] >= T_PASS
              and all(h is not None and sign * h > 0 for h in j['halves'])),
        timing=out['timing']['ratio'] is not None and out['timing']['ratio'] >= TIMING_PASS)
    out['checks'] = checks
    out['passes'] = all(checks.values())
    out['owner'] = owner_rule(p, key)
    return out


def owner_rule(p, key):
    """Owner decision of 21 Dec 2026 (not a tested rule: "nicht getestet / manuelle Entscheidung"). A hit for the
    bottom score is a higher close after 26 weeks; for the top score a close at least 20% below the signal within 26
    weeks. Bottom: hit rate >= 65% and >= base + 10 points, mean 26-week excess > 0 in both halves. Top: hit rate >=
    base + 10 points, mean 26-week excess < 0 in both halves."""
    col = 'fwd26' if key == 'bottom' else 'worst26'
    q = p[p[col].notna()]
    hit = (q[col] > 0) if key == 'bottom' else (q[col] <= CRASH)
    high = q[key] >= HIGH
    base, rate = float(hit.mean()), float(hit[high].mean()) if high.any() else None
    halves = {}
    for name, m in (('2006-2017', q['date'] < HALF), ('2018-now', q['date'] >= HALF)):
        hh = high & m
        halves[name] = dict(base=float(hit[m].mean()) if m.any() else None,
                            rate=float(hit[hh].mean()) if hh.any() else None,
                            ex26=_mean(q.loc[hh, 'ex26']))
    sign = 1 if key == 'bottom' else -1
    ok = (rate is not None and rate >= base + 0.10 and (key == 'top' or rate >= 0.65)
          and all(h['ex26'] is not None and sign * h['ex26'] > 0 for h in halves.values()))
    return dict(base=base, rate=rate, n=int(high.sum()), halves=halves, passes=bool(ok))


def study(p):
    return dict(bottom=judge(p, 'bottom'), top=judge(p, 'top'), stock_weeks=int(len(p)),
                stocks=int(p['sym'].nunique()) if len(p) else 0)


def latest(bars, today_scores=None):
    """Today's scores per symbol (last bar), for the site page if the test passes."""
    out = {}
    for sym, w in bars.items():
        s = scores(w.dropna(subset=['Close']))
        if len(s) and pd.notna(s['bottom'].iloc[-1]):
            last = s.iloc[-1]
            out[sym] = dict(date=s.index[-1].date().isoformat(), bottom=int(last['bottom']), top=int(last['top']),
                            hits=[k for k in s.columns if k[:1] in 'BT' and len(k) == 2 and bool(last[k])])
    return out


def _p(x, d=1):
    return '–' if x is None else f'{100 * x:+.{d}f}%'


def _n(x, d=2):
    return '–' if x is None else f'{x:+.{d}f}'


def report(r):
    L = ['# Top and bottom score: does it forecast turns?', '',
         'Fixed before the run (top_bottom_score_backtest.py). Research only.', '',
         f"Stock-weeks: {r['stock_weeks']}, stocks: {r['stocks']}.", '']
    for key in ('bottom', 'top'):
        j = r[key]
        L += [f'## {key.capitalize()} score', '',
              '| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |', '|---:|---:|---:|---:|---:|---:|']
        for lvl in range(8):
            g = j['levels'][lvl]
            L.append(f"| {lvl} | {g['obs']} | {_p(g['ex13'])} | {_p(g['ex26'])} | {_p(g['ex52'])} | {_p(g['crash'])} |")
        L += ['', f'| Horizon | Spearman | score >= {HIGH}: weeks | excess | t | 2006-2017 | 2018-now |',
              '|---:|---:|---:|---:|---:|---:|---:|']
        for hz in HORIZONS:
            h = j['horizons'][hz]
            L.append(f"| {hz}w | {_n(h['rho'])} | {h['high_obs']} | {_p(h['high_ex'])} | {_n(h['t'], 1)} | "
                     f"{_p(h['halves'][0])} | {_p(h['halves'][1])} |")
        t = j['timing']
        L += ['', f"Timing: {_p(t['high'])} of score >= {HIGH} weeks lie within {TURN_NEAR} weeks of a real "
                  f"{'bottom' if key == 'bottom' else 'top'}, vs {_p(t['base'])} of all weeks (ratio {_n(t['ratio'])}x).",
              f"Crash within 13 weeks: score >= {HIGH} {_p(j['crash']['high'])}, all {_p(j['crash']['all'])}.", '',
              f"Checks: {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in j['checks'].items())} -> "
              f"**{'PASSES' if j['passes'] else 'NOT CONFIRMED'}**", '']
        o = j['owner']
        hit = 'higher after 26 weeks' if key == 'bottom' else '20%+ below within 26 weeks'
        L += [f"Owner rule (manual decision, not a tested rule): hit = {hit}. Score >= {HIGH}: {_p(o['rate'])} "
              f"(n {o['n']}) vs base {_p(o['base'])}; " +
              '; '.join(f"{k}: {_p(h['rate'])} vs {_p(h['base'])}, excess 26w {_p(h['ex26'])}" for k, h in o['halves'].items())
              + f" -> **{'MEETS' if o['passes'] else 'DOES NOT MEET'} the owner rule**", '']
    L += ['Survivorship: listed stocks only; bottoms that ended in delisting are missing.']
    if r.get('coverage'):
        L += ['', f"Coverage: {r['coverage']}"]
    return '\n'.join(L) + '\n'


def main():
    import yfinance as yf
    import market_universe as mu
    import growth_base_backtest as gb
    from weinstein_backtest import weekly
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    quarters = gb.collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
                          range(gb.FIRST_YEAR, gb.LAST_YEAR + 1), fields=(('rev', gb.REVENUE, 'USD'),))
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= gb.MIN_QUARTER_REVENUE})
    bars = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start=START, auto_adjust=True, progress=False, threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
                if len(fr) > 300:
                    bars[s] = weekly(fr)
    r = study(panel(bars))
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(bars))
    if any(r[k]['passes'] or r[k]['owner']['passes'] for k in ('bottom', 'top')):
        r['latest'] = latest(bars)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
