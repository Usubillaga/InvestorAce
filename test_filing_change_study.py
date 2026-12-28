import json
import math
import unittest

import numpy as np
import pandas as pd

import filing_change_study as fc


def near(x, y):
    return math.isclose(x, y, rel_tol=1e-9)


def page(risk, body, extra=''):
    return (f'<html><ix:header><p>{"hiddenword " * 50}</p></ix:header><p>Item 1A. Risk Factors 12 Item 1B 20</p>'
            f'<p>{body}</p><h2>Item&#160;1A. Risk Factors</h2><p>{risk}</p><h2>Item 1B. Unresolved</h2>{extra}</html>')


def test_text_features_ignore_tags_numbers_and_the_hidden_header():
    whole, risk = fc.features(page('supply risk ' * 200, 'we sell 12,000 widgets ' * 800))
    assert 'hiddenword' not in whole and 'item' in whole and not any(w.isdigit() for w in whole)
    assert risk['supply'] == 200 and 'widgets' not in risk
    assert fc.features('<p>see exhibit thirteen</p>') is None


def test_similarity():
    a, b = fc.words('alpha beta beta'), fc.words('alpha beta gamma')
    assert near(fc.cosine(a, a), 1) and near(fc.cosine(a, b), 3 / 15 ** 0.5)
    assert near(fc.jaccard(a, b), 2 / 3) and fc.cosine(a, None) is None


def test_company_compares_each_report_with_the_year_before():
    docs = {'a': 'we sell widgets ' * 900, 'b': 'we sell widgets ' * 900, 'c': 'we face lawsuits ' * 900}
    sub = {'filings': {'recent': {'form': ['10-K', '10-K', '8-K', '10-K'],
                                  'filingDate': ['2010-02-20', '2009-02-20', '2009-01-01', '2008-02-20'],
                                  'accessionNumber': ['1-1', '1-2', '1-3', '1-4'],
                                  'primaryDocument': ['c', 'b', 'x', 'a']}, 'files': []}}
    seen = []

    def get(url):
        seen.append(url)
        return json.dumps(sub) if 'submissions' in url else page('risk supply ' * 200, docs[url.rsplit('/', 1)[1]])
    rows, failed = fc.company(7, get=get, gap=0)
    assert [r[0] for r in rows] == ['2009-02-20', '2010-02-20'] and failed == 0 and len(seen) == 4
    assert near(rows[0][1], 1) and rows[1][1] < 0.9 and near(rows[1][3], 1)


def test_outcomes_start_at_the_open_after_the_filing():
    days = pd.bdate_range('2010-01-01', periods=700)
    c = np.full(700, 100.0) + np.tile([0, 0.1], 350)
    c[350:360] = 75
    f = pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=days)
    idx = pd.DataFrame({'Open': 1000.0, 'Close': 1000.0}, index=days)
    r = fc.outcomes(f, idx, [days[300], days[400], days[650]])
    assert [x['crash'] for x in r[:2]] == [1.0, 0.0] and np.isnan(r[2]['crash'])
    assert fc.outcomes(f, idx, [days[349]])[0]['crash'] == 0.0       # entry is already at the low


def panel(crash_edge, ret_edge, vol_only=False):
    rng = np.random.default_rng(5)
    n = 400 * 20
    date = pd.to_datetime([f'{y}-{m:02d}-15' for y in range(2006, 2026) for m in rng.integers(1, 13, 400)])
    cos, vol = rng.uniform(0.8, 1, n), rng.uniform(0.01, 0.04, n)
    if vol_only:
        vol = 0.05 - 0.2 * (cos - 0.8) + rng.normal(0, 0.001, n)     # changers are simply the volatile ones
    low = cos < 0.84
    p = 0.1 + (6 * (vol - vol.min()) if vol_only else crash_edge * low)
    return pd.DataFrame({'date': date, 'cos': cos, 'jac': cos, 'risk': np.where(rng.random(n) < 0.5, cos, np.nan),
                         'vol': vol, 'crash': (rng.random(n) < p).astype(float),
                         'd126': rng.normal(0, 0.2, n) + ret_edge * low, 'd252': rng.normal(0, 0.3, n) + ret_edge * low})


COV = {'companies': 1, 'asked': 1, 'failed_filings': 0, 'priced': 1}


def test_only_real_edges_pass():
    none, both = (fc.summarize(panel(*e), COV) for e in ((0, 0), (0.12, -0.08)))
    assert none['verdict'] == {'risk': 'does not pass', 'lag': 'does not pass'}
    assert both['verdict'] == {'risk': 'passes', 'lag': 'passes'}
    json.dumps(both, allow_nan=False)
    assert 'crash warning: passes; lower returns: passes' in fc.report(both, {'asof': 'x', 'events': 8000})


def test_volatility_is_not_counted_as_information():
    r = fc.summarize(panel(0, 0, vol_only=True), COV)['tables']['cos']['crash']
    assert r['changer_mean'] - r['rest_mean'] > 2 * r['gap']


def test_changers_use_only_earlier_quarters():
    d = pd.DataFrame({'date': pd.to_datetime(['2010-02-01'] * 150 + ['2011-02-01'] * 3),
                      'cos': list(np.linspace(0.5, 1, 150)) + [0.55, 0.9, None]})
    x = fc.changers(d, 'cos')
    assert x[:150].isna().all() and list(x[150:152]) == [1.0, 0.0] and np.isnan(x[152])


def load_tests(loader, tests, pattern):
    """CI runs unittest, which does not collect plain functions."""
    tests.addTests(unittest.FunctionTestCase(f) for name, f in sorted(globals().items()) if name.startswith('test_'))
    return tests


if __name__ == '__main__':
    unittest.main()
