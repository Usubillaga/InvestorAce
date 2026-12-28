"""InvestorAce™ study: does a combination of signs mark the floor? (owner, 27 Dec 2026: "algo que nos marque el suelo ...
volumen alto de venta 3 meses anteriores, directivos comprando, PEAD, tendencia alcista sobre la 36 SMA en el mes")

Signs, fixed before the run (point in time, every NYSE and Nasdaq stock with Yahoo prices, Apr 2006-now: Form 4 data):
  V  selling climax   in the last 13 completed weeks, a week that closed lower with volume >= 2x the median of the 52
                      weeks before it (the climax rule of pullback_uptrend_backtest.py, without its price rules)
  I  insiders         an officer or director open-market purchase of $25,000+ filed in the last 90 days
  P  earnings (PEAD)  the reaction of pead_hold_study.py: >= +5% above the S&P 500 with >= 2x volume
  up / down           last completed month's close above a 36-month SMA that is higher than 3 months earlier / below it
Decision day: the reaction session R for the P groups, the filing's session for the groups without P (I, VI). Entry at
the next open. Groups: P, VP, PI, VPI, I, VI, each in the monthly uptrend and below the 36-month SMA.

Two questions, both judged on VPI in the uptrend (the owner's full combination), stocks ever in the S&P 500:
  floor   the lowest low of the last 63 sessions is not broken in the next 126 sessions. A stock that already bounced
          is further from its low and holds it more often whatever the sign, so the rate is compared with sampled days of
          the same group, trend and half at the same distance from the low (in units of 126-session volatility).
          Passes: above the matched rate in 2006-2015 and in 2016-now, and Newey-West t >= 2.5 on monthly means
  return  excess vs the S&P 500 at 60 AND 126 sessions: mean and median above sampled days of the same group and trend
          in both halves, and t >= 2.5
Each half needs at least 30 events, otherwise the answer is "too few events". t >= 2.5, not 2.0, because this is one more
try after several failed floor studies. Every other group is explored only: a hit there is a hypothesis, not a result.
Survivors only (delisted stocks are missing, which flatters every floor), no costs. Research only: no rule reads this.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import hammer_volume_study as hv
import insider_study as ins
import pead_hold_study as ph
import sue_study as su
from weinstein_backtest import weekly

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'floor_combo.json'
OUT_MD = ROOT / 'backtests' / 'floor_combo.md'
START, SPLIT = ins.START, ins.SPLIT
CLIMAX_X, CLIMAX_WEEKS, INSIDER_DAYS = 2.0, 13, 90
SMA_M, SLOPE_M = 36, 3
LOW_N, HOLD_N = 63, 126
DIST = (0.1, 0.2, 0.35, 0.5, 0.75, 1.0)
EVERY, MIN_HALF, T_DECIDE = 10, 30, 2.5
LABELS = ('VPI', 'VP', 'PI', 'P', 'VI', 'I')
TRENDS = ('up', 'down')
SHOW = ('d20', 'd60', 'd126', 'd252')
JUDGE = ('d60', 'd126')


def monthly_trend(f):
    """Per session 'up', 'down' or None from the months completed before that session's month."""
    per = f.index.to_period('M')
    m = f['Close'].groupby(per).last().astype(float)
    m = m.reindex(pd.period_range(m.index[0], m.index[-1], freq='M')).ffill()
    sma = m.rolling(SMA_M, min_periods=SMA_M).mean()
    up = (m > sma) & (sma > sma.shift(SLOPE_M))
    state = pd.Series(np.where(up, 'up', np.where(m < sma, 'down', '')), index=m.index).shift(1)
    return np.array([s if s in TRENDS else None for s in state.reindex(per)], dtype=object)


def climax_days(f):
    """Per session: a selling climax in the last 13 weeks that ended before that session."""
    w = weekly(f, today=f.index[-1] + pd.Timedelta(days=7))
    c, v = w['Close'].astype(float), w['Volume'].astype(float)
    hit = (c < c.shift(1)) & (v >= CLIMAX_X * v.shift(1).rolling(52, min_periods=52).median())
    recent = hit.astype(float).rolling(CLIMAX_WEEKS, min_periods=1).max().to_numpy() > 0
    k = w.index.searchsorted(f.index, 'left') - 1
    return np.where(k >= 0, recent[np.maximum(k, 0)], False).astype(bool)


def floor_hold(h_low, c):
    """(low held 1/0 or nan, distance bucket or -1) per session."""
    low = pd.Series(h_low)
    past = low.rolling(LOW_N, min_periods=LOW_N).min().to_numpy()
    ahead = low[::-1].rolling(HOLD_N, min_periods=HOLD_N).min()[::-1].shift(-1).to_numpy()
    sd = np.log(pd.Series(c)).diff().rolling(60, min_periods=60).std().to_numpy()
    with np.errstate(invalid='ignore', divide='ignore'):
        dist = np.log(c / past) / (sd * math.sqrt(HOLD_N))
    ok = np.isfinite(past) & np.isfinite(ahead) & np.isfinite(dist)
    held = np.where(ok, (ahead >= past).astype(float), np.nan)
    return held, np.where(ok, np.digitize(np.nan_to_num(dist), DIST), -1)


def recent_buy(days, buys):
    """True where a purchase was filed on the day or in the 89 days before it."""
    if not len(buys):
        return np.zeros(len(days), bool)
    b = np.sort(np.asarray(pd.DatetimeIndex(buys), 'datetime64[D]'))
    d = np.asarray(days, 'datetime64[D]')
    return np.searchsorted(b, d, 'right') > np.searchsorted(b, d - np.timedelta64(INSIDER_DAYS, 'D'), 'right')


class Floors:
    """Rows of (label or 'base', group, trend, day, low held, distance bucket)."""

    def __init__(self):
        self.parts = []

    def add(self, lab, group, trend, days, held, bucket):
        self.parts.append(pd.DataFrame({'lab': lab, 'group': group, 'trend': trend,
                                        'date': np.asarray(days, 'datetime64[s]'), 'held': held, 'bucket': bucket}))

    def frame(self):
        if not self.parts:
            return pd.DataFrame(columns=['lab', 'group', 'trend', 'date', 'held', 'bucket', 'half'])
        d = pd.concat(self.parts, ignore_index=True).dropna(subset=['held'])
        d['half'] = np.where(d['date'] < SPLIT, 'early', 'late')
        return d


def scan(t, f, idx, group, e_days, buys, starts, ev, base, floors):
    """buys: every purchase filing day; starts: the thinned purchase events (one per 90 days) used as decision days."""
    f = ct.clean(f)
    if len(f) < 300:
        return
    ix = idx.reindex(f.index)
    o, low, c, v = (f[k].to_numpy(float) for k in ('Open', 'Low', 'Close', 'Volume'))
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    trend = monthly_trend(f)
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        ok = (f.index >= START) & (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
        below50 = c < pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
        below200 = c < pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    ok = np.asarray(ok) & np.array([s is not None for s in trend])
    if not ok.any():
        return
    held, bucket = floor_hold(low, c)
    days = f.index.to_numpy('datetime64[D]')

    def put(lab, pick):
        out = ph.outcomes(o, c, io, ic, below50, below200, pick)
        for s in TRENDS:
            m = trend[pick] == s
            if not m.any():
                continue
            p = pick[m]
            for name in SHOW:
                x, r, n = out[name]
                if lab == 'base':
                    base.add((group, s, name), days[p], x[m], r[m], n[m])
                else:
                    ev.add((lab, group, s, name), days[p], x[m], r[m], n[m])
            floors.add(lab, group, s, days[p], held[p], bucket[p])

    pick = np.flatnonzero(ok)
    pick = pick[pick % EVERY == sum(map(ord, t)) % EVERY]
    if len(pick):
        put('base', pick)
    V, bought = climax_days(f), recent_buy(days, buys)
    R = np.array([r for r, _, _ in ph.reactions(c, v, ic, et.session_index(f.index, e_days)) if ok[r]], int)
    D = et.session_index(f.index, starts)
    D = D[ok[D]] if len(D) else D
    for lab, sel in (('P', R), ('VP', R[V[R]]), ('PI', R[bought[R]]), ('VPI', R[V[R] & bought[R]]),
                     ('I', D), ('VI', D[V[D]] if len(D) else D)):
        if len(sel):
            put(lab, sel)


def judge_floor(d, lab, group, trend):
    q = d[(d['group'] == group) & (d['trend'] == trend)]
    rate = q[q['lab'] == 'base'].groupby(['half', 'bucket'])['held'].mean()
    e = q[q['lab'] == lab]
    want = pd.Series([rate.get((h, b), np.nan) for h, b in zip(e['half'], e['bucket'])], index=e.index, dtype=float)
    e = e.assign(want=want).dropna(subset=['want'])
    e = e.assign(x=e['held'] - e['want'])
    res = {'t': ph.nw_t(e['date'], e['x'], 6) if len(e) else None}
    for half, z in (('all', e), ('early', e[e['half'] == 'early']), ('late', e[e['half'] == 'late'])):
        res[half] = {'n': int(len(z))}
        if len(z):
            res[half].update(held=float(z['held'].mean()), matched=float(z['want'].mean()), x=float(z['x'].mean()))
    res['enough'] = min(res['early']['n'], res['late']['n']) >= MIN_HALF
    res['passes'] = bool(res['enough'] and res['t'] is not None and res['t'] >= T_DECIDE
                         and res['early']['x'] > 0 and res['late']['x'] > 0)
    return res


def judge_return(ev, base, lab, group, trend, name):
    r = su.judge(ev, base, lab, group, trend, name, split=SPLIT, t_pass=T_DECIDE)
    r['enough'] = min(r['early']['sig'].get('n', 0), r['late']['sig'].get('n', 0)) >= MIN_HALF
    r['passes'] = bool(r['passes'] and r['enough'])
    return r


def summarize(ev, base, floors, coverage):
    d = floors.frame()
    out = {'coverage': coverage, 'floor': {}, 'returns': {}}
    for lab in LABELS:
        for g in ('ever', 'never'):
            for s in TRENDS:
                key = f'{lab}|{g}|{s}'
                out['floor'][key] = judge_floor(d, lab, g, s)
                out['returns'][key] = {n: judge_return(ev, base, lab, g, s, n) for n in SHOW}
    key = 'VPI|ever|up'
    ret = [out['returns'][key][n] for n in JUDGE]
    out['verdict'] = {'floor': _verdict(out['floor'][key]['enough'], out['floor'][key]['passes']),
                      'return': _verdict(all(r['enough'] for r in ret), all(r['passes'] for r in ret))}
    out['hints'] = [f'{k} floor' for k, x in out['floor'].items() if k != key and x['passes']]
    out['hints'] += [f'{k} return' for k, x in out['returns'].items()
                     if k != key and all(x[n]['passes'] for n in JUDGE)]
    return out


def _verdict(enough, passes):
    return 'passes' if passes else 'does not pass' if enough else 'too few events'


def _pc(x):
    return '—' if x is None else f'{x * 100:.0f}%'


def _t(x):
    return '—' if x is None else f'{x:.1f}'


def _pp(x):
    return '—' if x is None else f'{x * 100:+.1f} pp'


def _yes(x):
    return 'yes' if x['passes'] else 'no' if x['enough'] else 'too few'


def report(r, meta):
    L = [f'# InvestorAce™ — what marks the floor? ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices, Apr 2006-now. V = selling climax in the last 13 '
         'weeks, P = earnings reaction >= +5% with 2x volume, I = insider purchase of $25k+ in the last 90 days; up = '
         'above a rising 36-month SMA, down = below it. Survivors only, no costs. Rules fixed before the run; research '
         'only.', '',
         f'**Verdict for V + P + I in the monthly uptrend, ever in the S&P 500 (t >= {T_DECIDE}): marks the floor: '
         f'{r["verdict"]["floor"]}; beats the market at 60 and 126 sessions: {r["verdict"]["return"]}.**', '',
         'Explored groups that reach the same bar (hypotheses only): ' + (', '.join(r['hints']) or 'none') + '.', '']
    for g, title in (('ever', 'ever in the S&P 500 (decides)'), ('never', 'never in the S&P 500')):
        for s in TRENDS:
            L += [f'## {title} — {"monthly uptrend" if s == "up" else "below the 36-month SMA"}', '',
                  'Floor: the 63-session low is not broken in the next 126 sessions.', '',
                  '| Signs | Events | Low held | Same distance, any day | Difference | 2006–15 | 2016– | t | Passes |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---|']
            for lab in LABELS:
                x = r['floor'][f'{lab}|{g}|{s}']
                a = x['all']
                L.append(f'| {lab} | {a["n"]:,} | {_pc(a.get("held"))} | {_pc(a.get("matched"))} | {_pp(a.get("x"))} | '
                         f'{_pp(x["early"].get("x"))} | {_pp(x["late"].get("x"))} | {_t(x["t"])} | {_yes(x)} |')
            L += ['', '| Signs | Exit | Events | Excess (mean) | Median | Any day: mean | Any day: median | '
                  '2016– median vs any day | t | Passes |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---|']
            for lab in LABELS:
                for n in SHOW:
                    x = r['returns'][f'{lab}|{g}|{s}'][n]
                    a, b, z = x['all']['sig'], x['all']['base'], x['late']
                    if not a.get('n'):
                        continue
                    late = z['sig']['median'] - z['base']['median'] if z['sig'].get('n') and z['base'].get('n') else None
                    L.append(f'| {lab} | {ph.EXIT_LABEL[n]} | {a["n"]:,} | {su._p(a["mean"])} | {su._p(a["median"])} | '
                             f'{su._p(b.get("mean"))} | {su._p(b.get("median"))} | {_pp(late)} | {_t(x["t"])} | '
                             f'{_yes(x)} |')
            L.append('')
    return '\n'.join(L) + '\n'


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    earn = {cik: ph.split_dates(v)[0] for cik, v in ph.load_filings([c for _, c in pairs]).items()}
    p = ins.load()
    big = p[p['value'] >= ins.MIN_VALUE].dropna(subset=['filed'])
    buys = {int(cik): sorted(set(g['filed'])) for cik, g in big.groupby('cik')}
    starts = {cik: ins._thin(d) for cik, d in buys.items()}
    cik_of = dict(pairs)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base, floors = ph.Store(), ph.Store(), Floors()
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            cik = cik_of[t]
            scan(t, f, idx, 'ever' if t in ever else 'never', earn.get(cik, []), buys.get(cik, []),
                 starts.get(cik, []), ev, base, floors)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    result = summarize(ev, base, floors, {'purchases': int(len(big)), 'companies': len(buys)})
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
