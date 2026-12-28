import json

import numpy as np
import pandas as pd

import pead_hold_study as ph


def test_filing_dates_and_split():
    block = {'form': ['8-K', '10-Q', '10-Q', '8-K', '10-K'],
             'filingDate': ['2020-01-30', '2020-02-05', '2020-05-10', '2020-03-01', '2021-03-01'],
             'items': ['2.02,9.01', '', '', '5.02', '']}
    tagged = ph.filing_dates(block)
    assert tagged == ['E:2020-01-30', 'P:2020-02-05', 'P:2020-05-10', 'P:2021-03-01']
    e, lone = ph.split_dates(tagged)
    assert e == ['2020-01-30'] and lone == ['2020-05-10', '2021-03-01']
    assert ph.split_dates(['P:2020-01-01']) == ([], ['2020-01-01'])


def test_reactions_and_confirmation():
    c = np.full(60, 10.0)
    v = np.full(60, 100.0)
    c[41:] = 11.0                          # +10% on R = 41, held
    c[51:] = 11.0
    v[41] = 500.0
    ic = np.full(60, 100.0)
    out = ph.reactions(c, v, ic, [40])
    assert out[0][0] == 41 and abs(out[0][1] - 0.10) < 1e-9 and abs(out[0][2] - 0.10) < 1e-9
    c2 = c.copy()
    c2[42:] = 10.2                         # gives it back the next day
    assert ph.reactions(c2, v, ic, [40])[0][2] < ph.REACT
    v2 = v.copy()
    v2[41] = 150.0                         # not loud
    assert ph.reactions(c, v2, ic, [40]) == []


def test_outcomes_fixed_and_trend_exit():
    n = 400
    c = np.linspace(100, 140, n)
    c[300:] = 90.0                         # falls below both averages at 300
    o = c.copy()
    io = ic = np.full(n, 1000.0)
    s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
    s200 = pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        out = ph.outcomes(o, c, io, ic, c < s50, c < s200, [250])
    x, r, held = out['d20']
    assert abs(r[0] - (c[270] / o[251] - 1)) < 1e-12 and held[0] == 20
    x, r, held = out['sma200']
    assert held[0] == 50 and abs(r[0] - (90 / o[251] - 1)) < 1e-12
    assert np.isnan(out['d252'][0][0])     # data end first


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
    ev, base, curves = ph.Store(), ph.Store(), ph.Store()
    for i in range(30):
        f = _frame(seed=50 + i)
        e_days = []
        for k in range(300, 1500, 63):     # an earnings jump every quarter
            f.iloc[k + 1:, :4] *= 1.08
            f.iloc[k + 1, 4] *= 5
            e_days.append(str(f.index[k].date()))
        ph.scan(f'T{i}', f, idx, 'never' if i % 2 else 'ever', e_days, [str(f.index[1550].date())],
                ev, base, curves)
    r = ph.summarize(ev, base, curves, {'8k': 30, 'periodic': 30})
    tab = r['tables']['8k|react|never|all']
    assert tab['d20']['all']['sig']['n'] > 50 and tab['sma50']['all']['sig']['n'] > 0
    text = ph.report(r, {'asof': '2006-02-01', 'stocks': 30})
    assert 'until close < SMA 200' in text and 'Largest gap' in text
    json.dumps(r, allow_nan=False, default=float)


def test_nw_t():
    d = pd.date_range('2001-01-31', periods=60, freq='ME')
    x = np.r_[np.full(30, 0.02), np.full(30, 0.0)] + np.tile([0.01, -0.01], 30)
    assert ph.nw_t(d, x, 1) > 2 and ph.nw_t(d[:3], x[:3], 1) is None
