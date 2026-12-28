"""InvestorAce™ study: the two leads of floor_combo_study.py, checked without its index bias (owner, 28 Dec 2026:
"directivos más PEAD con SMA 36 se ve muy bien ... haz esa y PEAD").

The leads were seen in stocks "ever in the S&P 500", which includes the years before a stock joined, and many joined
because they had risen. The t there also tested the excess against zero, not against ordinary days. Here, fixed before
the run:
  sample    only stocks that were S&P 500 members on the event day (point-in-time lists), Apr 2006-now, last completed
            month above a 36-month SMA that is higher than 3 months earlier
  P         earnings reaction >= +5% vs the S&P 500 with >= 2x volume (pead_hold_study.py)
  PI        P with an insider purchase of $25,000+ filed in the last 90 days
  baseline  one member day in ten in the same monthly uptrend, entered and held alike
  edge      event excess minus the mean excess of the baseline days of the SAME calendar month
Entry at the open after the reaction session. Each lead passes on its own when, at 60 AND 126 sessions, the edge is
above zero with Newey-West t >= 2.5 on monthly means, and in both halves (2006-2015, 2016-now) the mean edge is
positive, the median excess is above the baseline median, and there are at least 30 events. The two leads were picked
after seeing results on overlapping data, so a pass is a candidate for the forward paper watch, not proof.
Members without Yahoo prices (mostly delisted later) are missing and counted. No costs. Research only.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import floor_combo_study as fc
import hammer_volume_study as hv
import insider_study as ins
import pead_hold_study as ph
import sue_study as su

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'pead_insider_members.json'
OUT_MD = ROOT / 'backtests' / 'pead_insider_members.md'
START, SPLIT = ins.START, ins.SPLIT
EXITS, JUDGE = ('d20', 'd60', 'd126', 'd252'), ('d60', 'd126')
LABELS = ('PI', 'P')
NAMES = {'PI': 'PEAD + insiders', 'P': 'PEAD alone'}
MIN_HALF, T_PASS, EVERY = 30, 2.5, 10


def membership(lists):
    """{ticker: bool per list} and the list dates; a list holds until the next one."""
    dates = pd.DatetimeIndex([d for d, _ in lists])
    out = {}
    for i, (_, mem) in enumerate(lists):
        for t in mem:
            out.setdefault(t, np.zeros(len(lists), bool))[i] = True
    return dates, out


def is_member(days, dates, flags):
    k = dates.searchsorted(days, 'right') - 1
    return (k >= 0) & flags[np.maximum(k, 0)]


def scan(t, f, idx, member, e_days, buys):
    """Rows of (label or 'base', date, excess per exit) for one stock."""
    f = ct.clean(f)
    if len(f) < 300:
        return None
    ix = idx.reindex(f.index)
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        ok = np.asarray(f.index >= START) & (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
    ok &= member(f.index) & (fc.monthly_trend(f) == 'up')
    pick = np.flatnonzero(ok)
    pick = pick[pick % EVERY == sum(map(ord, t)) % EVERY]
    R = np.array([r for r, _, _ in ph.reactions(c, v, ic, et.session_index(f.index, e_days)) if ok[r]], int)
    RI = R[fc.recent_buy(f.index.to_numpy('datetime64[D]')[R], buys)] if len(R) else R
    none = np.zeros(len(c), bool)
    parts = []
    for lab, days in (('base', pick), ('P', R), ('PI', RI)):
        if len(days):
            out = ph.outcomes(o, c, io, ic, none, none, days)
            parts.append(pd.DataFrame({'lab': lab, 'date': f.index[days], 't': t,
                                       **{n: out[n][0].astype(np.float32) for n in EXITS}}))
    return pd.concat(parts, ignore_index=True) if parts else None


def judge(d, lab, name):
    q = d[['lab', 'date', name]].dropna()
    q = q.assign(m=q['date'].dt.to_period('M'), early=q['date'] < SPLIT)
    b, e = q[q['lab'] == 'base'], q[q['lab'] == lab]
    e = e.assign(edge=e[name] - e['m'].map(b.groupby('m')[name].mean())).dropna(subset=['edge'])
    r = {'t': ph.nw_t(e['date'], e['edge'], max(1, math.ceil(int(name[1:]) / 21))) if len(e) else None}
    for half, x, y in (('all', e, b), ('early', e[e['early']], b[b['early']]), ('late', e[~e['early']], b[~b['early']])):
        r[half] = {'n': int(len(x))}
        if len(x) and len(y):
            r[half].update(mean=float(x[name].mean()), median=float(x[name].median()), edge=float(x['edge'].mean()),
                           hit=float((x[name] > 0).mean()), base_mean=float(y[name].mean()),
                           base_median=float(y[name].median()))
    halves = (r['early'], r['late'])
    r['enough'] = min(h['n'] for h in halves) >= MIN_HALF
    r['passes'] = bool(r['enough'] and r['t'] is not None and r['t'] >= T_PASS
                       and all(h['edge'] > 0 and h['median'] > h['base_median'] for h in halves))
    return r


def summarize(d, coverage):
    out = {'coverage': coverage, 'tables': {lab: {n: judge(d, lab, n) for n in EXITS} for lab in LABELS}}
    out['verdict'] = {}
    for lab in LABELS:
        x = [out['tables'][lab][n] for n in JUDGE]
        out['verdict'][lab] = ('passes' if all(r['passes'] for r in x) else
                               'does not pass' if all(r['enough'] for r in x) else 'too few events')
    return out


def _pp(x):
    return '—' if x is None else f'{x * 100:+.1f} pp'


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — PEAD and insider purchases, S&P 500 members on the day ({meta["asof"]})', '',
         f'Members since Apr 2006: {cov["members"]:,} tickers, {cov["priced"]:,} with prices. Monthly uptrend on the '
         '36-month SMA. P = earnings reaction >= +5% vs the S&P 500 with 2x volume; PI = P with an insider purchase of '
         '$25k+ in the last 90 days. Edge = excess vs the S&P 500 minus ordinary member days of the same month. Rules '
         'fixed before the run; the leads come from overlapping data; research only.', '',
         '**Verdict (60 and 126 sessions, t >= 2.5 against ordinary days): '
         + '; '.join(f'{NAMES[k]}: {r["verdict"][k]}' for k in LABELS) + '.**', '',
         '| Signal | Exit | Events | Excess (mean) | Median | Ordinary days: mean | median | Edge | 2006–15 | 2016– | '
         '2016– median vs ordinary | t | Passes |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for lab in LABELS:
        for n in EXITS:
            x = r['tables'][lab][n]
            a, z = x['all'], x['late']
            med = z['median'] - z['base_median'] if 'median' in z else None
            t = '—' if x['t'] is None else f'{x["t"]:.1f}'
            L.append(f'| {NAMES[lab]} | {ph.EXIT_LABEL[n]} | {a["n"]:,} | {su._p(a.get("mean"))} | '
                     f'{su._p(a.get("median"))} | {su._p(a.get("base_mean"))} | {su._p(a.get("base_median"))} | '
                     f'{_pp(a.get("edge"))} | {_pp(x["early"].get("edge"))} | {_pp(z.get("edge"))} | {_pp(med)} | {t} | '
                     f'{"yes" if x["passes"] else "no" if x["enough"] else "too few"} |')
    return '\n'.join(L) + '\n'


def main():
    import panic_backtest as pb
    dates, flags = membership([(d, {pb.yahoo(t) for t in m}) for d, m in pb.fetch_members()])
    since = max(0, dates.searchsorted(START, 'right') - 1)
    members = {t for t, x in flags.items() if x[since:].any()}
    pairs = [(t, c) for t, c in et.universe(et._get(et.TICKERS_URL)['data']) if t in members]
    earn = {cik: ph.split_dates(v)[0] for cik, v in ph.load_filings([c for _, c in pairs]).items()}
    p = ins.load()
    big = p[p['value'] >= ins.MIN_VALUE].dropna(subset=['filed'])
    buys = {int(cik): sorted(set(g['filed'])) for cik, g in big.groupby('cik')}
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    cik_of, tickers, parts, got = dict(pairs), [t for t, _ in pairs], [], 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            parts.append(scan(t, f, idx, lambda d, x=flags[t]: is_member(d, dates, x), earn.get(cik_of[t], []),
                              buys.get(cik_of[t], [])))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    d = pd.concat([x for x in parts if x is not None], ignore_index=True)
    result = summarize(d, {'members': len(members), 'priced': got})
    meta = {'asof': str(idx.index[-1].date()), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
