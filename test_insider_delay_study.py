import json
import math
import unittest

import numpy as np
import pandas as pd

import insider_delay_study as dl

DAY = pd.Timestamp


def test_purchases_need_a_timely_filing_and_are_thinned():
    p = pd.DataFrame({'cik': 1, 'value': [3e4, 3e4, 1e4, 3e4, 2e6],
                      'tdate': pd.to_datetime(['2020-01-02', '2020-01-06', '2020-03-02', '2020-04-01', '2020-06-01']),
                      'filed': pd.to_datetime(['2020-01-03', '2020-01-08', '2020-03-03', '2020-04-20', '2020-06-03'])})
    assert dl.purchases(p, 25_000) == {1: [(DAY('2020-01-02'), DAY('2020-01-03')), (DAY('2020-06-01'), DAY('2020-06-03'))]}
    assert dl.purchases(p, 1e6) == {1: [(DAY('2020-06-01'), DAY('2020-06-03'))]}


def frames(n=900):
    days = pd.bdate_range('2010-01-01', periods=n)
    c = np.full(n, 50.0)
    f = pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=days)
    return days, f, pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=days)


def test_legs_split_at_the_open_after_the_filing():
    days, f, idx = frames()
    i = 500                                   # bought on day i, filed on i+2, so the entry is the open of i+3
    f.iloc[i + 1:, :4] = 55.0                 # +10% before the filing is public
    f.iloc[i + 10:, :4] = 66.0                # +20% afterwards
    rows, base = dl.scan('T', f, idx, lambda d: np.ones(len(d), bool), {'any': [(days[i], days[i + 2])], 'big': []})
    r = rows[0]
    assert len(rows) == 1 and r['k'] == 3 and r['grp'] == 'member'
    assert math.isclose(r['lost'], 0.10) and math.isclose(r['d20'], 0.20)
    assert set(base.index.get_level_values(0)) == {'member'}


def test_weekend_trades_and_unfinished_windows_are_left_out():
    days, f, idx = frames()
    ev = [(DAY('2011-01-01'), DAY('2011-01-03')), (days[-5], days[-4])]
    rows, _ = dl.scan('T', f, idx, lambda d: np.zeros(len(d), bool), {'any': ev, 'big': []})
    assert len(rows) == 1 and rows[0]['grp'] == 'other' and rows[0]['lost'] == 0 and np.isnan(rows[0]['d20'])


def panel(lost, left):
    rng = np.random.default_rng(2)
    days = pd.bdate_range('2006-05-01', '2026-01-01')
    n = len(days)
    m = np.asarray(days.year * 12 + days.month - 1)
    d = pd.concat([pd.DataFrame({'lab': 'any', 'grp': g, 't': 'T', 'date': days, 'm': m, 'k': 3,
                                 'lost': 0.01 + lost + rng.normal(0, 0.03, n),
                                 **{f'd{h}': 0.02 + left + rng.normal(0, 0.1, n) for h in dl.HOLDS}})
                   for g in dl.GROUPS], ignore_index=True)
    idx = pd.MultiIndex.from_product([list(dl.GROUPS), sorted(set(m))], names=['grp', 'm'])
    cols = {(c, 'sum'): 0.01 if c[0] == 'k' else 0.02 for c in
            [f'k{k}' for k in range(1, dl.MAX_K + 1)] + [f'd{h}' for h in dl.HOLDS]}
    b = pd.DataFrame({**cols, **{(c, 'count'): 1 for c, _ in cols}}, index=idx)
    return d, b


def test_edges_are_measured_against_ordinary_days():
    none = dl.summarize(*panel(0, 0), {'events': 1})
    assert none['verdict'] == {g: {'lost': 'not shown', 'left': 'not shown'} for g in dl.GROUPS}
    r = dl.summarize(*panel(0.03, 0.01), {'events': 1})
    assert r['verdict']['other'] == {'lost': 'real', 'left': 'real'}
    s = r['shares']['any|other']['d60']
    assert abs(s['share'] - 0.75) < 0.08 and s['range'][0] < s['share'] < s['range'][1]
    json.dumps(r, allow_nan=False)
    text = dl.report(r, {'asof': 'x', 'stocks': 1})
    assert 'edge before publication: real' in text and 'too few events' in text


def load_tests(loader, tests, pattern):
    """CI runs unittest, which does not collect plain functions."""
    tests.addTests(unittest.FunctionTestCase(f) for name, f in sorted(globals().items()) if name.startswith('test_'))
    return tests


if __name__ == '__main__':
    unittest.main()
