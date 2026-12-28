import json
import unittest

import numpy as np
import pandas as pd

import investor_copy_study as cs


def frame(n=400, start='2023-01-02', jump_at=None, jump=0.0):
    d = pd.bdate_range(start, periods=n)
    c = np.full(n, 100.0)
    if jump_at is not None:
        c[jump_at + 1:] *= 1 + jump
    v = np.full(n, 1e6)
    if jump_at is not None:
        v[jump_at + 1] = 2e6
    return pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': v}, index=d)


def test_window_separates_the_jump_from_what_a_follower_gets():
    f, idx = frame(jump_at=100, jump=0.05), frame()
    r = cs.window(f, idx, f.index[100])
    assert abs(r['react'] - 0.05) < 1e-9 and abs(r['a5']) < 1e-9 and r['before'] == 0
    assert abs(r['vol'] - np.log(2)) < 1e-9
    assert cs.window(f, idx, f.index[5]) is None                       # too little history
    assert cs.window(f.assign(Volume=10.0), idx, f.index[100]) is None  # not liquid


def test_weekend_filing_uses_the_session_before():
    f, idx = frame(), frame()
    sat = next(d + pd.Timedelta(days=1) for d in f.index[100:] if d.weekday() == 4)
    assert cs.window(f, idx, sat) is not None


def test_filed_day_ignores_new_holdings_amendments():
    q = pd.Timestamp('2024-06-30')
    t = pd.DataFrame({'cik': [1, 1, 1], 'period': [q] * 3, 'AMENDMENTTYPE': ['NEW HOLDINGS', np.nan, 'RESTATEMENT'],
                      'filed': pd.to_datetime(['2024-08-01', '2024-08-10', '2024-08-12'])})
    assert cs.filed_days(t)[(1, q)] == pd.Timestamp('2024-08-10')


def fake(effect, seed=0):
    rng, rows = np.random.default_rng(seed), []
    for p in pd.date_range('2013-09-30', '2026-06-30', freq='QE'):
        for k in range(8):
            for named in (True, False):
                x = rng.normal(effect if named else 0, 0.02)
                rows.append({'who': 'Buffett (Berkshire)' if named else str(k), 'period': p, 't': f'{named}{k}', 'named': named,
                             'new': True, **{c: x for c in cs.COLS}})
    return pd.DataFrame(rows)


def test_verdict_needs_a_gap_to_the_control():
    cov = {'events': 1, 'control': 1, 'quarters': 52, 'named': 30}
    r = cs.summarize(fake(0.02), cov)
    assert r['verdict'] == {'shows': 'yes', 'pays': 'yes'}
    both = fake(0.02)
    both.loc[~both['named'], list(cs.COLS)] = both.loc[both['named'], list(cs.COLS)].to_numpy()
    r = cs.summarize(both, cov)
    assert r['verdict']['shows'] == 'no'
    json.dumps(r, allow_nan=False, default=float)
    assert 'Famous minus control' in cs.report(r, '2026-12-28')


def test_events_end_to_end():
    q = [pd.Timestamp('2024-03-31'), pd.Timestamp('2024-06-30')]
    t = pd.DataFrame([{'cik': 1067983, 'period': p, 'cusip': 'x', 'value': 100.0 * s, 'shares': float(s), 't': k}
                      for p, k, s in ((q[0], 'A', 10), (q[1], 'A', 20), (q[1], 'B', 5))])
    days = pd.Series([pd.Timestamp('2024-05-15'), pd.Timestamp('2024-08-14')],
                     index=pd.MultiIndex.from_tuples([(1067983, q[0]), (1067983, q[1])], names=['cik', 'period']), name='filed')
    ev = cs.events(t, days, {'A': frame(700), 'B': frame(700)}, frame(700))
    assert sorted(ev['t']) == ['A', 'B'] and ev['named'].all()
    assert ev.set_index('t')['new'].to_dict() == {'A': False, 'B': True}


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(f) for n, f in sorted(globals().items()) if n.startswith('test_'))
