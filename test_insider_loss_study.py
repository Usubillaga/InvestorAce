import json
import math
import unittest

import numpy as np
import pandas as pd

import insider_loss_study as il


def frames(n=1500):
    days = pd.bdate_range('2010-01-01', periods=n)
    c = np.full(n, 50.0)
    f = pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=days)
    return days, f, pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=days)


def test_fall_recovery_and_later_loss():
    days, f, idx = frames()
    i = 400                                   # bought at 50 on day i, reported on i+2 at 45, back at 50 on i+12, then 40
    f.iloc[i + 1:i + 12, :4] = 45.0
    f.iloc[i + 100:, :4] = 40.0
    p = pd.DataFrame({'tdate': [days[i], days[i + 5]], 'filed': [days[i + 2], days[i + 6]], 'owner': [1, 1],
                      'value': [3e4, 3e4], 'cik': 1})
    buys, trades, base = il.scan('T', f, idx, lambda d: np.zeros(len(d), bool), p)
    assert len(buys) == 1 and len(base) > 50                   # the second purchase is within 30 days
    b = buys.iloc[0]
    assert math.isclose(b['gain'], -0.1) and b['back'] == 10 and math.isclose(b['r252'], -0.2)
    first, back = trades[trades['kind'] == 'first'].iloc[0], trades[trades['kind'] == 'back'].iloc[0]
    assert math.isclose(first['d20'], 50 / 45 - 1) and math.isclose(back['d20'], 0) and math.isclose(back['d126'], -0.2)
    assert back['date'] == days[i + 13]


def test_never_back_and_too_recent():
    c = np.array([10.0] * 5 + [8.0] * 900)
    x = il.fate(c, np.array([4, 850]), np.array([5, 852]))
    assert np.isinf(x['back'][0]) and x['left'][0] >= il.FAR and math.isclose(x['r756'][0], -0.2)
    assert x['back'][1] == 1 and np.isnan(x['r252'][1]) and x['left'][1] < il.FAR


def panel(edge):
    rng = np.random.default_rng(4)
    days = pd.bdate_range('2006-05-01', '2025-01-01')
    n = len(days)

    def rows(up, kind=None):
        d = pd.DataFrame({'grp': np.where(np.arange(n) % 2, 'member', 'other'), 'date': days, 'left': 800,
                          'm': np.asarray(days.year * 12 + days.month - 1), 'gain': rng.normal(0, 0.03, n),
                          'back': rng.integers(1, 900, n).astype(float), 'owner': np.arange(n) % 700, 'value': 5e4,
                          **{f'r{h}': rng.normal(0, 0.3, n) for h in il.FATE},
                          **{f'd{h}': rng.normal(0.002 + up, 0.1, n) for h in il.HOLDS}})
        return d.assign(kind=kind) if kind else d
    return rows(0), pd.concat([rows(edge, 'first'), rows(0, 'back')]), rows(0)


def test_only_a_real_edge_passes():
    cov = {'used': 1, 'owners': 1, 'stocks': 1, 'timely': 2, 'no_price': 1}
    none, real = (il.summarize(*panel(e), cov) for e in (0, 0.05))
    assert set(none['verdict'].values()) == {'does not pass'} and set(real['verdict'].values()) == {'passes'}
    assert 0.4 < real['insiders'][252]['lost'] < 0.6 and 0.4 < real['describe']['other']['neg_share'] < 0.6
    json.dumps(real, allow_nan=False)
    assert 'Other NYSE and Nasdaq stocks: passes' in il.report(real, {'asof': 'x'})


def load_tests(loader, tests, pattern):
    """CI runs unittest, which does not collect plain functions."""
    tests.addTests(unittest.FunctionTestCase(f) for name, f in sorted(globals().items()) if name.startswith('test_'))
    return tests


if __name__ == '__main__':
    unittest.main()
