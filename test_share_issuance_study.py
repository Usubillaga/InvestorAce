import json

import numpy as np
import pandas as pd

import pead_hold_study as ph
import share_issuance_study as si
import sue_study as su


def _fact(accn, end, val, filed, form='10-K'):
    return {'accn': accn, 'end': end, 'val': val, 'filed': filed, 'form': form}


def test_changes_sum_classes_and_drop_splits():
    facts = [_fact('a', '2014-02-01', 60, '2014-02-20'), _fact('a', '2014-02-01', 40, '2014-02-20'),
             _fact('b', '2015-02-01', 95, '2015-02-20'), _fact('b', '2014-02-01', 100, '2015-02-20'),
             _fact('c', '2016-02-01', 190, '2016-02-20'),                 # 2-for-1 split: dropped
             _fact('d', '2017-02-01', 200, '2017-02-20'),
             _fact('q', '2016-08-01', 500, '2016-08-20', form='10-Q')]    # 10-Q ignored
    out = si.changes(facts)
    assert [d for d, _ in out] == ['2015-02-20', '2017-02-20']
    assert abs(out[0][1] + 0.05) < 1e-12
    assert si.split_like(2.01) and si.split_like(0.1) and si.split_like(5.0) and not si.split_like(1.2)


def test_label_maps_deciles():
    rng = np.random.default_rng(1)
    rows = [(c, f'2015-{1 + k % 12:02d}-15', float(rng.normal(0.02, 0.05))) for c in range(300) for k in range(24)]
    lab = si.label(rows)
    assert set(lab['label']) == {'buyback', 'issue', 'mid'}
    assert lab.loc[lab['label'] == 'buyback', 'sue'].max() < lab.loc[lab['label'] == 'issue', 'sue'].min()


def _frame(n=2200, seed=1):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2009-01-02', periods=n)
    c = 50 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, n)))
    o = c * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) * 1.01, 'Low': np.minimum(o, c) * 0.99, 'Close': c,
                         'Volume': rng.uniform(1e5, 2e5, n) * 50}, index=d)


def test_end_to_end():
    idx = _frame(seed=9)
    ev, base = ph.Store(), ph.Store()
    for i in range(20):
        f = _frame(seed=30 + i)
        events = [(str(f.index[k].date()), si.LABELS[k % 3]) for k in range(300, 2000, 41)]
        su.scan(f'T{i}', f, idx, 'never' if i % 2 else 'ever', events, ev, base, labels=si.LABELS)
    r = si.summarize(ev, base, {'companies': 20, 'events': 100})
    assert r['tables']['buyback|never|all']['d60']['all']['sig']['n'] > 20
    text = si.report(r, {'asof': 'x', 'stocks': 20})
    assert 'Verdict' in text and 'Buyback minus issue' in text
    json.dumps(r, allow_nan=False, default=float)
