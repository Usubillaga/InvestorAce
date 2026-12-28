import numpy as np
import pandas as pd

import floor_combo_18_study as f18
import floor_combo_study as fc


def test_configure_uses_18_months_and_its_own_files(monkeypatch):
    for k in ('SMA_M', 'T_DECIDE', 'OUT_JSON', 'OUT_MD', 'report'):
        monkeypatch.setattr(fc, k, getattr(fc, k))          # restored after the test
    c = np.linspace(50, 100, 520)                           # two years: too short for 36 months, enough for 18
    f = pd.DataFrame({'Close': c}, index=pd.bdate_range('2010-01-01', periods=520))
    assert fc.monthly_trend(f)[-1] is None
    f18.configure()
    assert fc.monthly_trend(f)[-1] == 'up'
    assert fc.OUT_MD.name == 'floor_combo_18.md' and fc.T_DECIDE == 2.75
    r = fc.summarize(fc.ph.Store(), fc.ph.Store(), fc.Floors(), {})
    text = fc.report(r, {'asof': 'x', 'stocks': 0})
    assert '18-month' in text and '36-month' not in text and '2.75' in text
