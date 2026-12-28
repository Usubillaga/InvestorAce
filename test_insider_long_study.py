import json

import numpy as np
import pandas as pd

import insider_long_study as il
import pead_hold_study as ph


def test_holds():
    n = 1200
    o = np.full(n, 100.0)
    c = np.linspace(100, 200, n)
    io = np.full(n, 100.0)
    ic = np.full(n, 100.0)
    res = il.holds(o, c, io, ic, [0, 500])
    x, r, ri = res[252]
    assert abs(r[0] - (c[252] / 100 - 1)) < 1e-12 and ri[0] == 0
    assert np.isnan(res[1008][0][1])                  # 500 + 1008 is past the data end


def test_big_events():
    p = pd.DataFrame({'cik': [1, 1, 1], 'filed': pd.to_datetime(['2015-01-02', '2015-02-01', '2015-06-01']),
                      'owner': [5, 6, 7], 'tdate': pd.NaT, 'value': [2e6, 3e6, 5e5]})
    assert il.big_events(p) == {1: [('2015-01-02', 'big')]}


def _frame(n=3000, seed=1):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2005-01-03', periods=n)
    c = 50 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, n)))
    o = c * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({'Open': o, 'High': o, 'Low': o, 'Close': c, 'Volume': rng.uniform(1e5, 2e5, n) * 50},
                        index=d)


def test_end_to_end():
    idx = _frame(seed=9)
    ev, base = ph.Store(), ph.Store()
    for i in range(16):
        f = _frame(seed=30 + i)
        events = [(str(f.index[k].date()), il.LABELS[k % 4]) for k in range(300, 2000, 23)]
        il.scan(f'T{i}', f, idx, ['all', 'sp'] if i % 2 else ['all', 'nyse'], events, ev, base)
    r = il.summarize(ev, base, {'purchases': 1})
    v = r['tables']['opp|sp|all']['756']
    assert v['all']['sig']['n'] > 10 and 'gap' in v
    text = il.report(r, {'asof': 'x', 'stocks': 16, 'examples': ['OXY filed 2020-03-10: 1 year +1.0%']})
    assert 'Verdict' in text and 'OXY' in text
    json.dumps(r, allow_nan=False, default=float)
