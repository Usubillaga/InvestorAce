import numpy as np
import pandas as pd

import crash_turn_study as ct
import pead_hold_study as ph


def frame(close, vol):
    idx = pd.bdate_range('2001-01-01', periods=len(close))
    c = pd.Series(close, index=idx)
    return pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * 0.99, 'Close': c, 'Volume': vol}, index=idx)


def series():
    """Up to 100, crash to 30, a 60-session base near 30-36, then a loud earnings gap."""
    up = np.linspace(60, 100, 300)
    down = np.linspace(100, 30, 250)
    base = 30 + 3 * np.sin(np.linspace(0, 6, 260)) + np.linspace(0, 6, 260)
    c = np.concatenate([up, down, base])
    v = np.full(len(c), 1e6)
    return c, v


def run(c, v, day):
    f = frame(c, v)
    ct._IDX['close'] = pd.Series(1000.0, index=f.index)
    return ct.events(f, [str(f.index[day].date())])


def test_the_whole_sequence_is_a_turn():
    c, v = series()
    d0 = len(c) - 30
    c[d0 + 1:] = c[d0] * 1.25           # +25% reaction that holds
    v[d0] = 5e6
    labs = [lab for _, lab in run(c, v, d0)]
    assert labs == ['crash', 'turn']


def test_two_x_volume_is_a_crash_reaction_but_not_a_turn():
    c, v = series()
    d0 = len(c) - 30
    c[d0 + 1:] = c[d0] * 1.25
    v[d0] = 2.5e6
    assert [lab for _, lab in run(c, v, d0)] == ['crash']


def test_no_crash_no_event():
    c = np.linspace(50, 80, 800)
    v = np.full(800, 1e6)
    c[771:] = c[770] * 1.2
    v[770] = 5e6
    assert run(c, v, 770) == []


def test_reaction_rule_is_pead_hold():
    assert ph.REACT == 0.05 and ct.VOL_X == 3.0


def test_scan_summarize_report_run():
    c, v = series()
    c = np.concatenate([c, np.linspace(c[-1], c[-1] * 1.3, 300)])
    v = np.concatenate([v, np.full(300, 1e6)])
    d0 = 800
    c[d0 + 1:] *= 1.25
    v[d0] = 5e6
    f = frame(c * 1.0, v * 10)
    idx = pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=f.index)
    ev, base = ph.Store(), ph.Store()
    n = ct.scan('TEST', f, idx, 'ever', [str(f.index[d0].date())], ev, base)
    assert n == 2
    r = ct.summarize(ev, base, {'crash': 1, 'turn': 1})
    assert r['decides'] is False
    assert 'turn after a crash' in ct.report(r, {'asof': '2026-12-24', 'stocks': 1})
