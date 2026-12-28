import json

import numpy as np
import pandas as pd

import high52_study as hs
import pead_hold_study as ph


def _frame(n=2600, seed=1, drift=0.0004):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2008-01-02', periods=n)
    c = 50 * np.exp(np.cumsum(rng.normal(drift, 0.015, n)))
    o = c * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) * 1.01, 'Low': np.minimum(o, c) * 0.99, 'Close': c,
                         'Volume': rng.uniform(1e5, 2e5, n) * 50}, index=d)


def test_nearness_and_month_ends():
    f = _frame(n=300)
    nr = hs.nearness(f)
    assert nr.iloc[:251].isna().all()
    assert (nr.dropna() <= 1 / 1.0 + 1e-12).all()
    pos = hs.month_ends(f.index)
    assert all(f.index[p].month != f.index[p + 1].month for p in pos[:-1])


def test_cross_section_labels():
    p = hs.Pending()
    out = {n: (np.zeros(20), np.zeros(20), np.ones(20)) for n in hs.su.EXITS}
    dates = np.array(['2015-01-30'] * 20, 'datetime64[D]')
    p.add('never', dates, np.linspace(0.5, 1.0, 20), np.full(20, 2.0), out)
    labs = p.label()[0]
    assert labs[0] == 'far' and labs[-1] == 'near' and (labs == 'mid').sum() >= 14


def test_end_to_end():
    idx = _frame(seed=9)
    ev, base, pend = ph.Store(), ph.Store(), hs.Pending()
    for i in range(30):
        f = _frame(seed=40 + i, drift=0.0002 * (i % 5))
        hs.scan(f'T{i}', f, idx, 'never' if i % 2 else 'ever', pend, base)
    pend.flush(ev)
    r = hs.summarize(ev, base, {'events': 10})
    assert r['tables']['near|never|all']['d60']['all']['sig']['n'] > 20
    text = hs.report(r, {'asof': 'x', 'stocks': 30})
    assert 'Verdict' in text and 'Near minus far' in text
    json.dumps(r, allow_nan=False, default=float)
