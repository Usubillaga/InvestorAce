import numpy as np
import pandas as pd

import far_exit_study as fx
import far_high_risk_study as fr
import substage_backtest as sb


def test_buckets_confirm_the_exit_and_count_weeks():
    flags = [None, 'R', 'F', 'F', 'R', 'F', 'R', 'R'] + ['R'] * 30
    b = fx.buckets(flags)
    assert b[:6] == [None, 'R', 'F', 'F', 'F', 'F']     # one week outside is not an exit
    assert b[6] == 'F' and b[7] == 'X1'                 # second week outside = exit week, counted as week 1
    assert b[10] == 'X1' and b[11] == 'X2' and b[19] == 'X2' and b[20] == 'X3'
    assert b[32] == 'X3' and b[33] == 'R'


def test_study_runs():
    rng = np.random.default_rng(2)
    closes, nears = {}, {}
    idx = pd.date_range('2000-01-07', periods=1300, freq='W-FRI')
    for k in range(30):
        c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.001 * (k % 3 - 1), 0.05, 1300))), index=idx)
        closes[f'S{k}'], nears[f'S{k}'] = c, fr.nearness(c, c * 1.02)
    p = fx.with_buckets(fr.with_far(sb.panel(closes), nears))
    assert {'F', 'R'} <= set(p['bk'].dropna())
    r = fx.study(p)
    assert set(r['passes']) == {'X1', 'X2', 'X3'} and r['keep_weeks'] in (0, 4, 13, 26)
    assert 'when does the extra crash risk end' in fx.report(r)
