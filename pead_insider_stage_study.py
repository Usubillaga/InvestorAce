"""InvestorAce™ study: PEAD and PEAD + insiders by weekly Weinstein stage (owner, 28 Dec 2026: "did you consider
Weinstein stages 1 and 2?").

pead_insider_members_study.py read the trend from the 36-month SMA only. Here its events and its ordinary days (S&P 500
members on the day, monthly uptrend) are both split by the weekly stage on the event day, from completed weeks: 1 above
a falling 40-week SMA, 2 above a rising one, 3 below a rising one, 4 below a falling one (slope over 4 weeks). An event
in stage 1 or 2 is compared with ordinary days in stage 1 or 2 of the same calendar month.
Fixed before the run: each signal is decided on stages 1 and 2 together, at 60 AND 126 sessions, with the members
study's rule and t >= 2.75 (a further attempt on the same data). Stage 1, stage 2 and stages 3-4 alone are hypotheses.
Research only.
"""
import numpy as np
import pandas as pd

import crash_turn_study as ct
import pead_insider_members_study as pm

T_PASS = 2.75
SETS = {'12': (1, 2), '1': (1,), '2': (2,), '34': (3, 4)}
SET_NAME = {'12': 'Stages 1 + 2 (decides)', '1': 'Stage 1', '2': 'Stage 2', '34': 'Stages 3 + 4'}
OUT_JSON = pm.ROOT / 'backtests' / 'pead_insider_stage.json'
OUT_MD = pm.ROOT / 'backtests' / 'pead_insider_stage.md'
_scan, _summarize = pm.scan, pm.summarize


def stages(close):
    """Weekly Weinstein stage per session (0 = no history); a week counts from its Friday."""
    wk = close.resample('W-FRI').last().dropna()
    sma = wk.rolling(40, min_periods=40).mean()
    rising = sma > sma.shift(4)
    st = pd.Series(np.where(wk > sma, np.where(rising, 2, 1), np.where(rising, 3, 4)), index=wk.index)
    st[sma.shift(4).isna()] = 0
    k = wk.index.searchsorted(close.index, 'right') - 1
    return np.where(k >= 0, st.to_numpy()[np.maximum(k, 0)], 0)


def scan(t, f, *args):
    d = _scan(t, f, *args)
    if d is None:
        return None
    c = ct.clean(f)['Close']
    d['stage'] = pd.Series(stages(c), index=c.index).reindex(d['date']).to_numpy()
    return d


def summarize(d, coverage):
    sets = {k: _summarize(d[d['stage'].isin(v)], coverage) for k, v in SETS.items()}
    return {'coverage': coverage, 'verdict': sets['12']['verdict'], 'sets': sets}


def report(r, meta):
    L = [f'# InvestorAce™ — PEAD and insider purchases by Weinstein stage ({meta["asof"]})', '',
         f'S&P 500 members on the day ({r["coverage"]["priced"]:,} of {r["coverage"]["members"]:,} tickers with prices), '
         'above a rising 36-month SMA, split by the weekly stage (40-week SMA). Edge = excess vs the S&P 500 minus '
         'ordinary member days in the same stages and month. Rules fixed before the run; research only.', '',
         f'**Verdict in stages 1 + 2 (60 and 126 sessions, t >= {T_PASS}): '
         + '; '.join(f'{pm.NAMES[k]}: {r["verdict"][k]}' for k in pm.LABELS) + '.**', '',
         '| Stages | Signal | Exit | Events | Excess (mean) | Median | Hit | Ordinary: mean | median | Edge | 2006–15 | '
         '2016– | t | Passes |', '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for s in SETS:
        for lab in pm.LABELS:
            for n in pm.EXITS:
                x = r['sets'][s]['tables'][lab][n]
                a = x['all']
                hit = '—' if 'hit' not in a else f'{a["hit"]:.0%}'
                t = '—' if x['t'] is None else f'{x["t"]:.1f}'
                L.append(f'| {SET_NAME[s]} | {pm.NAMES[lab]} | {pm.ph.EXIT_LABEL[n]} | {a["n"]:,} | '
                         f'{pm.su._p(a.get("mean"))} | {pm.su._p(a.get("median"))} | {hit} | '
                         f'{pm.su._p(a.get("base_mean"))} | {pm.su._p(a.get("base_median"))} | {pm._pp(a.get("edge"))} | '
                         f'{pm._pp(x["early"].get("edge"))} | {pm._pp(x["late"].get("edge"))} | {t} | '
                         f'{"yes" if x["passes"] else "no" if x["enough"] else "too few"} |')
    return '\n'.join(L) + '\n'


def configure():
    pm.scan, pm.summarize, pm.report = scan, summarize, report
    pm.T_PASS, pm.OUT_JSON, pm.OUT_MD = T_PASS, OUT_JSON, OUT_MD


if __name__ == '__main__':
    configure()
    pm.main()
