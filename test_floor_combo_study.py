import json

import numpy as np
import pandas as pd

import floor_combo_study as fc
import pead_hold_study as ph


def frame(c, v=1e7, start='2004-01-01'):
    c = np.asarray(c, float)
    return pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * 0.99, 'Close': c, 'Volume': v},
                        index=pd.bdate_range(start, periods=len(c)))


def test_monthly_trend_uses_completed_months_only():
    f = frame(np.linspace(50, 150, 1300))
    tr = fc.monthly_trend(f)
    assert tr[0] is None and tr[-1] == 'up'
    g = f.copy()
    last = g.index.to_period('M') == g.index[-1].to_period('M')
    g.loc[last, 'Close'] = 1.0                      # the current month must not change its own state
    assert fc.monthly_trend(g)[-1] == 'up'
    assert fc.monthly_trend(frame(np.linspace(150, 50, 1300)))[-1] == 'down'


def test_climax_is_seen_after_its_week_and_expires():
    f = frame(100 + 0.01 * np.arange(600))
    wk = np.flatnonzero(f.index.to_period('W-FRI') == f.index[400].to_period('W-FRI'))
    f.iloc[wk, 4] = 5e7
    f.iloc[wk, 3] = 90.0
    hit = fc.climax_days(f)
    assert not hit[wk].any() and hit[wk[-1] + 1]
    assert hit[wk[-1] + 60] and not hit[wk[-1] + 70]


def test_floor_hold():
    c = np.r_[np.full(100, 100.0) + np.tile([0, 1], 50), np.full(200, 110.0)]
    held, b = fc.floor_hold(c * 0.99, c)
    assert held[99] == 1 and b[99] >= 0 and np.isnan(held[-1]) and b[-1] == -1
    c[150] = 50
    assert fc.floor_hold(c * 0.99, c)[0][99] == 0


def test_recent_buy_window():
    d = pd.to_datetime(['2020-01-01', '2020-01-02', '2020-03-31', '2020-04-01']).to_numpy('datetime64[D]')
    assert list(fc.recent_buy(d, [pd.Timestamp('2020-01-02')])) == [False, True, True, False]
    assert not fc.recent_buy(d, []).any()


def test_scan_labels_and_report():
    rng = np.random.default_rng(1)
    c = 50 * np.exp(np.cumsum(rng.normal(0.0006, 0.01, 2200)))
    f = frame(c)
    R = 1500
    while fc.monthly_trend(f)[R] != 'up':
        R += 1
    d0 = R - 1
    f.iloc[d0 + 1:, :4] *= 1.15
    f.iloc[d0, 4] = 5e7
    wk = np.flatnonzero(f.index.to_period('W-FRI') == f.index[d0 - 20].to_period('W-FRI'))
    f.iloc[wk, 4] = 5e7
    f.iloc[wk[-1], :4] = f.iloc[wk[0] - 1, 3] * 0.9
    buy = f.index[d0 - 10]
    idx = pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=f.index)
    ev, base, fl = ph.Store(), ph.Store(), fc.Floors()
    fc.scan('T', f, idx, 'ever', [str(f.index[d0].date())], [buy], [buy], ev, base, fl)
    d = fl.frame()
    assert set(d['lab']) == {'base', *fc.LABELS}
    assert ev.frame(('VPI', 'ever', 'up', 'd60'))['date'].iloc[0] == f.index[R]
    r = fc.summarize(ev, base, fl, {})
    assert r['verdict'] == {'floor': 'too few events', 'return': 'too few events'}
    json.dumps(r, allow_nan=False, default=float)
    assert 'too few events' in fc.report(r, {'asof': 'x', 'stocks': 1})


def test_floor_judge_matches_distance_and_passes_only_with_an_edge():
    rng = np.random.default_rng(2)
    days = pd.date_range('2006-05-01', '2025-12-01', freq='W').to_numpy('datetime64[D]')
    fl = fc.Floors()
    for b, rate in ((0, 0.2), (5, 0.9)):
        n = len(days) * 5
        fl.add('base', 'ever', 'up', np.tile(days, 5), (rng.random(n) < rate).astype(float), np.full(n, b))
    n = len(days)
    fl.add('VPI', 'ever', 'up', days, (rng.random(n) < 0.9).astype(float), np.full(n, 5))    # far from the low: no edge
    fl.add('VP', 'ever', 'up', days, (rng.random(n) < 0.5).astype(float), np.full(n, 0))     # real edge
    d = fl.frame()
    assert not fc.judge_floor(d, 'VPI', 'ever', 'up')['passes']
    assert fc.judge_floor(d, 'VP', 'ever', 'up')['passes']
