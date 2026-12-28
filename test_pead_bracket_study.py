import json

import numpy as np
import pandas as pd

import pead_bracket_study as pb_


def _bars(n=40):
    o = np.full(n, 100.0)
    return o.copy(), o * 1.01, o * 0.99, o.copy(), np.full(n, 1000.0), np.full(n, 1000.0)


def test_take_profit_stop_gap_and_both():
    o, h, l, c, io, ic = _bars()
    h[5] = 116.0                                         # take profit on day 5 (entry day 1)
    x, r, held, k = pb_.bracket(o, h, l, c, io, ic, [0])
    assert k[0] == 1 and abs(r[0] - 0.15) < 1e-12 and held[0] == 5
    o, h, l, c, io, ic = _bars()
    o[3], h[3], l[3], c[3] = 90.0, 91.0, 89.0, 90.0      # gap below the stop: filled at the open
    x, r, held, k = pb_.bracket(o, h, l, c, io, ic, [0])
    assert k[0] == -1 and abs(r[0] + 0.10) < 1e-12
    o, h, l, c, io, ic = _bars()
    h[4], l[4] = 120.0, 90.0                             # both touched: stop first
    x, r, held, k = pb_.bracket(o, h, l, c, io, ic, [0])
    assert k[0] == -1 and abs(r[0] + 0.05) < 1e-12
    o, h, l, c, io, ic = _bars()
    x, r, held, k = pb_.bracket(o, h, l, c, io, ic, [0, 39])  # open at the data end, and no entry bar
    assert np.isnan(x).all()
    x, r, held, k = pb_.bracket(o, h, l, c, io, ic, [0], cap=10)
    assert k[0] == 0 and held[0] == 10 and abs(x[0]) < 1e-12


def _frame(n=1600, seed=1):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2000-01-03', periods=n)
    c = 50 * np.exp(np.cumsum(rng.normal(0.0006, 0.015, n)))
    v = rng.uniform(1e5, 2e5, n) * 50
    o = c * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) * 1.01, 'Low': np.minimum(o, c) * 0.99, 'Close': c,
                         'Volume': v}, index=d)


def test_end_to_end():
    idx = _frame(seed=9)
    ev, base = pb_.Rows(), pb_.Rows()
    for i in range(30):
        f = _frame(seed=50 + i)
        e_days = []
        for k in range(300, 1500, 63):
            f.iloc[k + 1:, :4] *= 1.08
            f.iloc[k + 1, 4] *= 5
            e_days.append(str(f.index[k].date()))
        pb_.scan(f'T{i}', f, idx, 'never' if i % 2 else 'ever', e_days, [], ev, base)
    r = pb_.summarize(ev, base, {'8k': 30, 'periodic': 0})
    a = r['tables']['8k|confirm|never|all']['all']['sig']
    assert a['n'] > 50 and abs(a['tp'] + a['sl'] + a['time'] - 1) < 1e-9
    text = pb_.report(r, {'asof': '2006-02-01', 'stocks': 30})
    assert 'Take profit' in text and 'Verdict' in text
    json.dumps(r, allow_nan=False, default=float)
