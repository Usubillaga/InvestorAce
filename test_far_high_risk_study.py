import numpy as np
import pandas as pd

import far_high_risk_study as fr
import substage_backtest as sb


def _weeks(n, seed, drift):
    rng = np.random.default_rng(seed)
    idx = pd.date_range('2000-01-07', periods=n, freq='W-FRI')
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(drift, 0.05, n))), index=idx)
    return c, c * 1.02


def test_nearness():
    c, h = _weeks(60, 1, 0.0)
    nr = fr.nearness(c, h)
    assert nr.iloc[:51].isna().all() and (nr.dropna() < 1).all()


def test_study_runs_and_reports():
    closes, nears = {}, {}
    for k in range(30):
        c, h = _weeks(1300, k, 0.002 * (k % 3 - 1))
        closes[f'S{k}'], nears[f'S{k}'] = c, fr.nearness(c, h)
    p = fr.with_far(sb.panel(closes), nears)
    assert set(p['far'].dropna()) == {'F', 'R'}
    assert (p['far'] == 'F').mean() < 0.2
    r = fr.study(p)
    assert r['test']['obs'] > 0 and 'passes' in r
    assert 'Far below the 52-week high' in fr.report(r)
