import numpy as np
import pandas as pd

import crash_turn_weekly_study as cw
import pead_hold_study as ph

CUT = {'low_mid': 0.24, 'mid_high': 0.36}
BT = {'vol_passes': True, 'rule': {'min_cell': 1}, 'test13': {'subs': {}},
      'risk': {'grid': {c: {b: {'crash': 0.1, 'obs': 500} for b in 'LMH'} for c in
                        ('1e', '1l', '2e', '2l', '3e', '3l', '4e', '4l', '5e', '5l')}},
      'far_high': {'passes': True, 'test': {'classes': {'F': {'lift': 0.05}}}}}


def daily():
    """Up 3 years, crash 65% in a year, a long base, then a loud earnings gap above the 40-week line."""
    up = np.linspace(50, 100, 750)
    down = np.linspace(100, 35, 250)
    base = 35 + 1.5 * np.sin(np.linspace(0, 12, 300)) + np.linspace(0, 12, 300)
    c = np.concatenate([up, down, base])
    idx = pd.bdate_range('2001-01-01', periods=len(c))
    f = pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * 0.99, 'Close': c, 'Volume': 1e7}, index=idx)
    return f


def test_weekly_turn_is_found_and_labelled():
    f = daily()
    d0 = len(f) - 40
    f.iloc[d0 + 1:, :4] *= 1.25
    f.iloc[d0, 4] = 5e7
    idx = pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=f.index)
    ev, base, pend = ph.Store(), ph.Store(), cw.Pending()
    cw.scan('TEST', f, idx, 'ever', [str(f.index[d0].date())], [str(f.index[d0 - 30].date())], pend, base, CUT)
    assert len(pend.rows) == 1 and pend.rows[0]['ins'] is True
    assert pend.flush(ev, BT) == 1
    keys = {k[0] for k in ev.parts}
    assert {'turn', 'safe', 'ins', 'safe_ins'} <= keys and 'risky' not in keys
    r = cw.summarize(ev, base, {'turns': 1})
    assert r['decides'] is False
    assert 'weekly bars' in cw.report(r, {'asof': '2026-12-24', 'stocks': 1})


def test_two_x_volume_is_not_a_turn():
    f = daily()
    d0 = len(f) - 40
    f.iloc[d0 + 1:, :4] *= 1.25
    f.iloc[d0, 4] = 2.5e7
    idx = pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=f.index)
    pend = cw.Pending()
    cw.scan('TEST', f, idx, 'ever', [str(f.index[d0].date())], [], pend, ph.Store(), CUT)
    assert pend.rows == []


def test_vol_bucket():
    assert [cw.vol_bucket(v, CUT) for v in (0.2, 0.3, 0.5, float('nan'))] == ['L', 'M', 'H', None]
