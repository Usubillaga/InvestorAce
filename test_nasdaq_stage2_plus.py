import numpy as np
import pandas as pd

import nasdaq_stage2_backtest as nb
import nasdaq_stage2_plus as npl


def _close(n=900, seed=3, crash=False):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2010-01-01', periods=n)
    cols = {f'S{i}': 50 * np.exp(np.cumsum(rng.normal(0.0005 + i * 1e-4, 0.01 + i * 0.002, n))) for i in range(8)}
    q = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n)))
    if crash:
        q[600:] = q[600] * np.exp(np.cumsum(np.full(n - 600, -0.004)))
    cols['QQQ'] = q
    return pd.DataFrame(cols, index=d)


def test_market_filter_and_inverse_vol():
    close = _close(crash=True)
    snap = {f'S{i}': 1.0 for i in range(8)}
    day = close.index[-1]
    st = {t: True for t in snap}
    assert not nb.risk_on(close.loc[:day])
    assert nb.targets('FM', day, snap, None, close, st) == {}
    w = nb.targets('FV', day, snap, None, close, st)
    f = nb.targets('F', day, snap, None, close, st)
    assert set(w) == set(f) and abs(sum(w.values()) - 1) < 1e-9
    lo = min(w, key=lambda t: close[t].pct_change().iloc[-60:].std())
    assert w[lo] == max(w.values())


def test_simulate_and_report():
    close = _close(crash=True)
    snaps = {close.index[0]: {f'S{i}': 1.0 for i in range(8)}}
    cash = pd.Series(2.0, index=close.index)
    r = nb.simulate(close, cash, snaps, close.index[1], variants=npl.VARIANTS)
    assert r['FM']['invested'] < r['F']['invested']
    res = dict(start='a', end='b', whole=r, new=r, seen=r, verdict=npl.verdict(r, r, r), risk_on=False)
    assert 'Verdict' in npl.report(res)
