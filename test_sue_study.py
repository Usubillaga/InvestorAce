import json

import numpy as np
import pandas as pd

import pead_hold_study as ph
import sue_study as su


def _facts(vals, start_year=2008):
    """Quarterly facts plus 10-K years (Q4 left implicit)."""
    out = []
    for i, v in enumerate(vals):
        y, q = start_year + i // 4, i % 4
        s = pd.Timestamp(y, 1 + 3 * q, 1)
        e = s + pd.offsets.QuarterEnd(0)
        filed = (e + pd.Timedelta(days=35)).strftime('%Y-%m-%d')
        if q < 3:
            out.append({'start': str(s.date()), 'end': str(e.date()), 'val': v, 'form': '10-Q', 'filed': filed})
            out.append({'start': str(s.date()), 'end': str(e.date()), 'val': v * 9, 'form': '10-Q',
                        'filed': (e + pd.Timedelta(days=400)).strftime('%Y-%m-%d')})   # later restatement ignored
        else:
            out.append({'start': f'{y}-01-01', 'end': str(e.date()), 'val': sum(vals[i - 3:i + 1]), 'form': '10-K',
                        'filed': filed})
    return out


def test_quarters_derive_q4_and_first_reported():
    vals = [10.0, 11, 12, 13, 14, 15, 16, 17]
    q = su.quarters(_facts(vals))
    assert len(q) == 8
    assert [round(v[0], 6) for v in q.values()] == vals


def test_surprises_and_label():
    rng = np.random.default_rng(1)
    vals = list(100 + np.cumsum(rng.normal(0, 5, 40)))
    vals[-1] += 200
    ev = su.surprises(su.quarters(_facts(vals)))
    assert ev and ev[-1][2] == max(e[2] for e in ev)
    rows = [(c, f'2015-{1 + (k % 12):02d}-15', float(rng.normal())) for c in range(300) for k in range(24)]
    lab = su.label(pd.DataFrame(rows, columns=['cik', 'filed', 'sue']))
    share = (lab['label'] == 'top').mean()
    assert 0.05 < share < 0.15


def test_fetch_uses_fallback_tag():
    calls = []

    def get(url):
        calls.append(url)
        if 'NetIncomeLoss' in url:
            raise OSError('404')
        rng = np.random.default_rng(2)
        return {'units': {'USD': _facts(list(100 + np.cumsum(rng.normal(0, 5, 24))))}}
    got = su.fetch_net_income([5], get=get, sleep=lambda s: None)
    assert 5 in got and len(calls) == 2 and 'ProfitLoss' in calls[1]


def _frame(n=2200, seed=1):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2009-01-02', periods=n)
    c = 50 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, n)))
    o = c * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) * 1.01, 'Low': np.minimum(o, c) * 0.99, 'Close': c,
                         'Volume': rng.uniform(1e5, 2e5, n) * 50}, index=d)


def test_end_to_end():
    idx = _frame(seed=9)
    ev, base = ph.Store(), ph.Store()
    for i in range(20):
        f = _frame(seed=30 + i)
        events = [(str(f.index[k].date()), ('top', 'bottom', 'mid')[k % 3]) for k in range(300, 2000, 61)]
        su.scan(f'T{i}', f, idx, 'never' if i % 2 else 'ever', events, ev, base)
    r = su.summarize(ev, base, {'companies': 20, 'events': 500})
    assert r['tables']['top|never|all']['d60']['all']['sig']['n'] > 20
    text = su.report(r, {'asof': '2017-06-01', 'stocks': 20})
    assert 'Verdict' in text and 'Top minus bottom' in text
    json.dumps(r, allow_nan=False, default=float)


def test_quarters_with_52_53_week_years():
    """Fiscal years ending on a Friday (52/53 weeks): the derived Q4 must not break the next year (CI, 27 Dec 2026)."""
    facts, val = [], 10.0
    end = pd.Timestamp('2012-09-28')
    for y in range(4):
        fy_start = end + pd.Timedelta(days=1)
        qs = []
        s = fy_start
        for k in range(3):
            e = s + pd.Timedelta(days=90)
            facts.append({'start': str(s.date()), 'end': str(e.date()), 'val': val, 'form': '10-Q',
                          'filed': str((e + pd.Timedelta(days=30)).date())})
            qs.append(val)
            s = e + pd.Timedelta(days=1)
        end = fy_start + pd.Timedelta(days=363)
        facts.append({'start': str(fy_start.date()), 'end': str(end.date()), 'val': sum(qs) + val, 'form': '10-K',
                      'filed': str((end + pd.Timedelta(days=60)).date())})
        val += 1
    q = su.quarters(facts)
    assert len(q) == 16
