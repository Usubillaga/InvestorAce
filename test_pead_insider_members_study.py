import json

import numpy as np
import pandas as pd

import pead_insider_members_study as pm


def test_membership_is_point_in_time():
    lists = [(pd.Timestamp('2010-01-01'), {'A'}), (pd.Timestamp('2012-01-01'), {'A', 'B'}),
             (pd.Timestamp('2014-01-01'), {'B'})]
    dates, fl = pm.membership(lists)
    d = pd.to_datetime(['2009-12-31', '2010-01-01', '2011-12-30', '2012-01-01', '2015-01-01'])
    assert list(pm.is_member(d, dates, fl['A'])) == [False, True, True, True, False]
    assert list(pm.is_member(d, dates, fl['B'])) == [False, False, False, True, True]


def test_scan_keeps_member_uptrend_reactions():
    c = 50 * np.exp(np.cumsum(np.random.default_rng(1).normal(0.0008, 0.005, 2200)))
    f = pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e7},
                     index=pd.bdate_range('2004-01-01', periods=2200))
    d0 = 1600
    f.iloc[d0 + 1:, :4] *= 1.15
    f.iloc[d0, 4] = 5e7
    idx = pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=f.index)
    args = ([str(f.index[d0].date())], [f.index[d0 - 10]])
    d = pm.scan('T', f, idx, lambda x: np.ones(len(x), bool), *args)
    assert set(d['lab']) == {'base', 'P', 'PI'} and (d[d['lab'] != 'base']['date'] == f.index[d0 + 1]).all()
    assert pm.scan('T', f, idx, lambda x: np.zeros(len(x), bool), *args) is None


def panel(edge):
    rng = np.random.default_rng(3)
    days = pd.bdate_range('2006-05-01', '2025-12-01')
    month = pd.Series(rng.normal(0.03, 0.05, 12 * 21 + 12)).to_numpy()     # a common monthly move, not an edge
    shift = month[(days.year - 2006) * 12 + days.month - 1]
    out = []
    for lab, n, e in (('base', len(days), 0.0), ('P', len(days), edge), ('PI', 40, edge)):
        k = np.arange(len(days)) if n == len(days) else np.linspace(0, len(days) - 1, n).astype(int)
        x = shift[k] + e + rng.normal(0, 0.05, n)
        out.append(pd.DataFrame({'lab': lab, 'date': days[k], **{h: x for h in pm.EXITS}}))
    return pd.concat(out, ignore_index=True)


def test_only_an_edge_over_the_same_month_passes():
    r0, r1 = (pm.summarize(panel(e), {'members': 1, 'priced': 1}) for e in (0.0, 0.03))
    assert r0['verdict'] == {'PI': 'too few events', 'P': 'does not pass'}
    assert r1['verdict']['P'] == 'passes'
    json.dumps(r1, allow_nan=False, default=float)
    assert 'PEAD alone: passes' in pm.report(r1, {'asof': 'x'})
