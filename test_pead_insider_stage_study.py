import json

import numpy as np
import pandas as pd

import insider_paper_watch as ipw
import pead_insider_stage_study as ps
from test_pead_insider_members_study import panel


def test_stages_match_the_card_method():
    c = pd.Series(50 * np.exp(np.cumsum(np.random.default_rng(2).normal(0, 0.02, 900))),
                  index=pd.bdate_range('2015-01-01', periods=900))
    st = ps.stages(c)
    assert st[100] == 0
    for i in range(300, 900, 23):
        assert st[i] == ipw.weekly_stage(c.iloc[:i + 1])[0]


def test_summary_and_report_by_stage():
    d = panel(0.03).assign(stage=lambda x: np.where(np.arange(len(x)) % 3 == 0, 1, 2))
    r = ps.summarize(d, {'members': 1, 'priced': 1})
    assert r['verdict']['P'] == 'passes'
    assert r['sets']['1']['tables']['P']['d60']['all']['n'] < r['sets']['12']['tables']['P']['d60']['all']['n']
    json.dumps(r, allow_nan=False, default=float)
    assert 'Stages 3 + 4 | PEAD alone' in ps.report(r, {'asof': 'x'})
