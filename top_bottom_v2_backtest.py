"""Follow-up to top_bottom_score_backtest.py (the user's request, 21 Dec 2026: "Reformula el de suelo y prueba el score
de techo como alarma de desplome"). Both are new hypotheses drawn from the first run, so each rule below was fixed
before this run and is judged in both halves.

A. Bottom score v2. v1 ranked returns (mean +10.7% at 26 weeks) but most signals lost (54.7% higher vs 58.7% base)
   and the 13-week crash rate doubled: it bought falling knives with lottery upside. v2 asks for a base that has
   already held instead of a deep, fresh fall. One point each (0-7), from that week's bar and earlier:
     V1 setup        weekly low at least 30% below the 52-week high within the last 26 weeks
     V2 base         confirmed stage 1 (substage_backtest.stages)
     V3 low is old   the 26-week low is at least 8 weeks old and the close is at least 15% above it
     V4 higher low   the lowest low of the last 8 weeks is at least 5% above the 26-week low
     V5 calmer       13-week volatility of weekly returns <= 0.8x the 26-week volatility 13 weeks earlier
     V6 accumulation 13-week up/down volume ratio >= 1.2
     V7 strength     13-week return above the median of all stocks that week
   Passes when, at 26 weeks with score >= 5: the tested rule of v1 (order, edge, timing) holds, AND the owner rule
   holds (hit = higher after 26 weeks, rate >= 65% and >= base + 10 points, excess > 0 in both halves), AND the
   13-week crash rate is not above that of all stock-weeks.

B. Top score as a crash alarm. v1's top score >= 5 saw 42.2% of signals fall 20%+ within 26 weeks vs 28.2%, but
   volatile stocks crash more anyway. Test: inside each weekly volatility tercile (26-week volatility, ranked across
   stocks each week), crash rate of top >= 5 minus crash rate of top < 5; per week the tercile differences are
   averaged weighted by signal count. Crash = worst close within 13 (judged) or 26 weeks at least 20% below.
   Passes when the mean difference is >= +5 points with t >= 2.0 (one week in 13, weeks with signals) and positive
   in 2006-2017 and 2018-now.

Same universe and data as top_bottom_score_backtest.py. Survivorship: listed stocks only. Research only.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

import substage_backtest as sb
import top_bottom_score_backtest as tb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'top_bottom_v2.json'
OUT_MD = ROOT / 'backtests' / 'top_bottom_v2.md'
HIGH = 5
ALARM_MIN_DIFF, T_PASS = 0.05, 2.0


def bottom_v2(w):
    """Frame with V1-V6 and the partial score (V7 needs the cross-section and is added in panel())."""
    c, h, lo, v = (w[k].astype(float) for k in ('Close', 'High', 'Low', 'Volume'))
    hi52 = h.rolling(52).max()
    lo26 = lo.rolling(26).min()
    lo26_age = lo.rolling(26).apply(lambda x: len(x) - 1 - int(np.argmin(x)), raw=True)
    r = np.log(c).diff()
    f = pd.DataFrame(index=w.index)
    f['V1'] = (lo <= hi52 * 0.7).astype(float).rolling(26).max() > 0
    f['V2'] = sb.stages(c)['stage'].to_numpy() == 1
    f['V3'] = (lo26_age >= 8) & (c >= lo26 * 1.15)
    f['V4'] = lo.rolling(8).min() >= lo26 * 1.05
    f['V5'] = r.rolling(13).std() <= 0.8 * r.rolling(26).std().shift(13)
    f['V6'] = sb.up_down(c, v) >= sb.ACC
    f['ret13'] = c / c.shift(13) - 1
    ready = c.rolling(sb.SMA_WEEKS).mean().shift(sb.SLOPE_WEEKS).notna() & hi52.notna()
    f['part'] = f[[f'V{i}' for i in range(1, 7)]].sum(axis=1).where(ready)
    return f


def panel(bars):
    rows = []
    for sym, w in bars.items():
        w = w.dropna(subset=['Close'])
        w = w[(w['Close'] > 0) & (w['Low'] > 0)]
        if len(w) < 120:
            continue
        s1 = tb.scores(w)
        s2 = bottom_v2(w)
        c = w['Close'].astype(float)
        near_low, _, known = tb.turns(w)
        a = c.to_numpy()
        worst13 = np.full(len(a), np.nan)
        worst26 = np.full(len(a), np.nan)
        for i in range(len(a) - 13):
            worst13[i] = a[i + 1:i + 14].min() / a[i] - 1
        for i in range(len(a) - 26):
            worst26[i] = a[i + 1:i + 27].min() / a[i] - 1
        f = pd.DataFrame({'date': w.index, 'sym': sym, 'part': s2['part'].to_numpy(), 'ret13': s2['ret13'].to_numpy(),
                          'top': s1['top'].to_numpy(), 'near_low': near_low.to_numpy(), 'known': known.to_numpy(),
                          'worst13': worst13, 'worst26': worst26, 'vol': sb.volatility(c).to_numpy()})
        for hz in tb.HORIZONS:
            f[f'fwd{hz}'] = (c.shift(-hz) / c - 1).replace([np.inf, -np.inf], np.nan).to_numpy()
        rows.append(f[f['part'].notna() & f['top'].notna() & (f['date'] >= tb.FIRST)])
    p = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if len(p):
        med = p.groupby('date')['ret13'].transform('median')
        p['bottom'] = p['part'] + (p['ret13'] > med).astype(float)
        for hz in tb.HORIZONS:
            p[f'ex{hz}'] = p[f'fwd{hz}'] - p.groupby('date')[f'fwd{hz}'].transform('mean')
        p['vb'] = p.groupby('date', group_keys=False)['vol'].apply(sb.terciles)
    return p


def bottom_judge(p):
    j = tb.judge(p, 'bottom')
    crash = (p['worst13'] <= tb.CRASH).astype(float).where(p['worst13'].notna())
    hi = p['bottom'] >= HIGH
    j['crash_v2'] = dict(all=tb._mean(crash), high=tb._mean(crash[hi]))
    j['crash_ok'] = j['crash_v2']['high'] is not None and j['crash_v2']['high'] <= j['crash_v2']['all']
    j['passes_v2'] = bool(j['passes'] and j['owner']['passes'] and j['crash_ok'])
    return j


def alarm(p, col):
    """Crash rate of top >= 5 minus top < 5 inside the same volatility tercile."""
    q = p[p[col].notna() & p['vb'].notna()].copy()
    q['crash'] = (q[col] <= tb.CRASH).astype(float)
    q['sig'] = q['top'] >= HIGH
    g = q.groupby(['date', 'vb', 'sig'])['crash'].agg(['mean', 'size']).unstack('sig')
    g = g.dropna(subset=[('mean', True), ('mean', False)])
    diff = g[('mean', True)] - g[('mean', False)]
    wgt = g[('size', True)]
    per_week = (diff * wgt).groupby(level='date').sum() / wgt.groupby(level='date').sum()
    keep = set(sorted(per_week.index)[::13])
    terc = {}
    for b in sb.BUCKETS:
        qb = q[q['vb'] == b]
        terc[b] = dict(sig_n=int(qb['sig'].sum()), sig=tb._mean(qb.loc[qb['sig'], 'crash']),
                       rest=tb._mean(qb.loc[~qb['sig'], 'crash']))
    halves = [tb._mean(per_week[per_week.index < tb.HALF]), tb._mean(per_week[per_week.index >= tb.HALF])]
    mean = tb._mean(per_week)
    t = tb._t([v for d, v in per_week.items() if d in keep])
    return dict(mean=mean, t=t, weeks=int(len(per_week)), halves=halves, terciles=terc,
                passes=bool(mean is not None and mean >= ALARM_MIN_DIFF and t is not None and t >= T_PASS
                            and all(h is not None and h > 0 for h in halves)))


def study(p):
    return dict(bottom_v2=bottom_judge(p), alarm13=alarm(p, 'worst13'), alarm26=alarm(p, 'worst26'),
                stock_weeks=int(len(p)), stocks=int(p['sym'].nunique()) if len(p) else 0)


def report(r):
    L = ['# Bottom score v2 and the top score as a crash alarm', '',
         'Rules fixed before the run (top_bottom_v2_backtest.py). Research only.', '',
         f"Stock-weeks: {r['stock_weeks']}, stocks: {r['stocks']}.", '', '## A. Bottom score v2', '',
         '| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |', '|---:|---:|---:|---:|---:|---:|']
    j = r['bottom_v2']
    for lvl in range(8):
        g = j['levels'][lvl]
        L.append(f"| {lvl} | {g['obs']} | {tb._p(g['ex13'])} | {tb._p(g['ex26'])} | {tb._p(g['ex52'])} | {tb._p(g['crash'])} |")
    L += ['', f'| Horizon | Spearman | score >= {HIGH}: weeks | excess | t | 2006-2017 | 2018-now |',
          '|---:|---:|---:|---:|---:|---:|---:|']
    for hz in tb.HORIZONS:
        h = j['horizons'][hz]
        L.append(f"| {hz}w | {tb._n(h['rho'])} | {h['high_obs']} | {tb._p(h['high_ex'])} | {tb._n(h['t'], 1)} | "
                 f"{tb._p(h['halves'][0])} | {tb._p(h['halves'][1])} |")
    t, o, c = j['timing'], j['owner'], j['crash_v2']
    L += ['', f"Timing: {tb._p(t['high'])} near a real bottom vs {tb._p(t['base'])} (ratio {tb._n(t['ratio'])}x).",
          f"Hit (higher after 26 weeks): {tb._p(o['rate'])} vs base {tb._p(o['base'])}; " +
          '; '.join(f"{k}: {tb._p(h['rate'])} vs {tb._p(h['base'])}" for k, h in o['halves'].items()) + '.',
          f"Crash within 13 weeks: score >= {HIGH} {tb._p(c['high'])} vs all {tb._p(c['all'])}.", '',
          f"Tested rule: {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in j['checks'].items())}; "
          f"owner rule {'✓' if o['passes'] else '✗'}; crash not higher {'✓' if j['crash_ok'] else '✗'} -> "
          f"**{'PASSES' if j['passes_v2'] else 'NOT CONFIRMED'}**", '',
          '## B. Top score >= 5 as a crash alarm, inside the same volatility tercile', '',
          '| Crash window | mean difference | t | weeks | 2006-2017 | 2018-now | result |', '|---|---:|---:|---:|---:|---:|---|']
    for key, name in (('alarm13', '13 weeks (judged)'), ('alarm26', '26 weeks')):
        a = r[key]
        L.append(f"| {name} | {tb._p(a['mean'])} | {tb._n(a['t'], 1)} | {a['weeks']} | {tb._p(a['halves'][0])} | "
                 f"{tb._p(a['halves'][1])} | {'PASSES' if a['passes'] else 'NOT CONFIRMED'} |")
    L += ['', '| Volatility tercile | signals | crash 13w with signal | without |', '|---|---:|---:|---:|']
    for b in sb.BUCKETS:
        g = r['alarm13']['terciles'][b]
        L.append(f"| {sb.BUCKET_NAMES[b]} | {g['sig_n']} | {tb._p(g['sig'])} | {tb._p(g['rest'])} |")
    L += ['', 'Survivorship: listed stocks only; bottoms that ended in delisting are missing.']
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
        raw = yf.download(part, start=tb.START, auto_adjust=True, progress=False, threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
                if len(fr) > 300:
                    bars[s] = weekly(fr)
    r = study(panel(bars))
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(bars))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
