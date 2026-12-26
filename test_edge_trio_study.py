import numpy as np
import pandas as pd

import edge_trio_study as et


def test_universe_and_earnings_items():
    rows = [[1, 'Alpha Inc', 'AAA', 'NYSE'], [1, 'Alpha Inc', 'AAB', 'NYSE'], [2, 'Beta ETF', 'BBB', 'Nasdaq'],
            [3, 'Gamma', 'CCC', 'OTC'], [4, 'Delta', 'DD-A', 'Nasdaq']]
    assert et.universe(rows) == [('AAA', 1), ('DD-A', 4)]
    block = {'form': ['8-K', '10-Q', '8-K', '8-K'], 'filingDate': ['2020-01-30', '2020-02-01', '2003-04-20', '2020-03-01'],
             'items': ['2.02,9.01', '', '12,7', '5.02']}
    assert et.earnings_dates(block) == ['2020-01-30', '2003-04-20']


def test_fetch_earnings_reads_extra_files_and_survives_failures():
    pages = {'CIK0000000001.json': {'filings': {'recent': {'form': ['8-K'], 'filingDate': ['2021-01-01'],
                                                           'items': ['2.02']}, 'files': [{'name': 'x-001.json'}]}},
             'x-001.json': {'form': ['8-K'], 'filingDate': ['2005-01-01'], 'items': ['2.02']}}

    def get(url):
        return pages[url.rsplit('/', 1)[1]]
    out = et.fetch_earnings([1, 2], get=get, sleep=lambda s: None)
    assert out == {1: ['2005-01-01', '2021-01-01']}


def test_first_events_and_stage():
    raw = np.array([0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1], bool)
    assert et._first_events(raw).tolist() == [1, 23]
    c = np.r_[np.linspace(100, 200, 260), np.linspace(200, 100, 260)]
    st = et.stage_of(c)
    assert np.isnan(st[100]) and st[250] == 2 and st[515] == 4


def _frame(n=700, seed=1):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2000-01-03', periods=n)
    c = 50 * np.exp(np.cumsum(rng.normal(0.0005, 0.015, n)))
    v = rng.uniform(1e5, 2e5, n)
    v[400:405] = 1e6                                      # a loud flat week
    c[400:405] = c[399]
    o = c * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) * 1.01, 'Low': np.minimum(o, c) * 0.99, 'Close': c,
                         'Volume': v}, index=d)


def test_features_find_each_signal():
    f = _frame()
    o, h, l, c, v = (f[k].to_numpy() for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    c = c.copy()
    c[501:] *= 1.12                                        # earnings jump on sessions 500-501
    v = v.copy()
    v[501] = 2e6
    ic = np.full(len(c), 1000.0)
    sig, x = et.features(o, h, l, c, v, ic, np.array([500]))
    assert 400 <= sig['vol'][0] <= 404 or any(400 <= i <= 404 for i in sig['vol'])
    assert sig['pead'].tolist() == [501] and not len(sig['pead_down'])
    assert x['pead_up'][501] == 1 and x['pead_up'][521] == 1 and x['pead_up'][522] == 0
    assert len(sig['high52'])


def test_logit_and_auc():
    rng = np.random.default_rng(3)
    X = rng.normal(size=(5000, 2))
    y = (rng.random(5000) < 1 / (1 + np.exp(-(0.5 + 1.5 * X[:, 0])))).astype(float)
    b, se = et.logit_fit(X, y)
    assert abs(b[1] - 1.5) < 0.2 and abs(b[2]) < 0.15 and se[1] > 0
    assert et.auc(np.array([0.1, 0.4, 0.35, 0.8]), np.array([0, 0, 1, 1])) == 0.75
    p = et.posterior(7, 10)
    assert 0.6 < p['p'] < 0.75 and p['lo'] < p['p'] < p['hi']


def test_end_to_end_report(tmp_path):
    idx = _frame(seed=9)
    sma = idx['Close'].rolling(200, min_periods=200).mean()
    idx['mkt_up'] = np.where(sma.isna(), np.nan, (idx['Close'] > sma).astype(float))
    base, events, panel = et.Base(), {k: [] for k in et.SIGNALS}, []
    for i in range(40):
        f = _frame(seed=100 + i) * [1, 1, 1, 1, 50]
        group = 'never' if i % 2 else 'ever'
        days = [str(f.index[k].date()) for k in (300, 450, 600)]
        et.scan(f'T{i}', f, idx, group, days, base, events, panel, start=pd.Timestamp('2000-06-01'),
                split=pd.Timestamp('2001-06-01'))
    ev = et.collect(events)
    assert len(ev['vol']) and len(ev['high52'])
    r = et.summarize(ev, base, panel, 40)
    text = et.report(r, {'asof': '2002-09-01', 'tickers': 40, 'stocks': 40, 'never': 20})
    assert 'Verdicts' in text and 'Stage 2' in text
    import json
    json.dumps(r, allow_nan=False, default=float)
