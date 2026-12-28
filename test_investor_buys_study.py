import io
import json
import math
import unittest
import zipfile

import numpy as np
import pandas as pd

import investor_buys_study as iv

Q1, Q2 = pd.Timestamp('2024-03-31'), pd.Timestamp('2024-06-30')


def tsv(rows):
    return pd.DataFrame(rows).to_csv(sep='\t', index=False)


def dataset():
    sub, cover, summary, info = [], [], [], []

    def add(acc, cik, filed, holdings, kind='13F-HR', amend='', put=''):
        sub.append({'ACCESSION_NUMBER': acc, 'FILING_DATE': filed, 'SUBMISSIONTYPE': kind, 'CIK': cik,
                    'PERIODOFREPORT': '30-JUN-2024'})
        cover.append({'ACCESSION_NUMBER': acc, 'AMENDMENTTYPE': amend})
        summary.append({'ACCESSION_NUMBER': acc, 'TABLEENTRYTOTAL': 1, 'TABLEVALUETOTAL': sum(v for _, v, _ in holdings)})
        for c, v, s in holdings:
            info.append({'ACCESSION_NUMBER': acc, 'CUSIP': c, 'VALUE': v, 'SSHPRNAMT': s, 'SSHPRNAMTTYPE': 'SH',
                         'PUTCALL': put})
    add('a1', '1067983', '10-AUG-2024', [('037833100', 100, 1)])
    add('a2', '1067983', '12-AUG-2024', [('037833100', 200, 2)], '13F-HR/A', 'RESTATEMENT')
    add('a3', '1067983', '13-AUG-2024', [('594918104', 300, 3)], '13F-HR/A', 'NEW HOLDINGS')
    add('a4', '1067983', '20-DEC-2024', [('594918104', 999, 9)], '13F-HR/A', 'RESTATEMENT')      # after the entry
    add('b1', '42', '10-AUG-2024', [('037833100', 100, 1)])                                      # small and unknown
    add('c1', '1656456', '10-AUG-2024', [('037833100', 100, 1)], put='Put')
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n, r in (('SUBMISSION', sub), ('COVERPAGE', cover), ('SUMMARYPAGE', summary), ('INFOTABLE', info)):
            z.writestr(f'x/{n}.tsv', tsv(r))
    return b.getvalue()


def test_lists_use_what_was_public_at_the_entry():
    t = iv.final_lists(iv.lists(dataset()))
    assert t[['cik', 'cusip', 'value']].values.tolist() == [[1067983, '037833100', 200], [1067983, '594918104', 300]]


def test_a_quarter_without_lists_is_empty():
    t = iv.lists(dataset())
    assert len(iv.final_lists(t[t['cik'] == 0])) == 0


def ftd(rows):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr('f.txt', 'SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE\n'
                   + ''.join(f'20200101|{c}|{s}|1|{d}|1\n' for c, s, d in rows))
    return b.getvalue()


def test_reused_symbols_are_not_mapped():
    data = [[1, 'Alpha Corp', 'AL', 'NYSE'], [2, 'New Co', 'OLD', 'NYSE'], [3, 'Berk Inc', 'BRK-B', 'NYSE']]
    files = [ftd([('111111111', 'OLD', 'OLD INDUSTRIES INC'), ('222222222', 'AL', 'ALPHA CORP COM')])] + [
        ftd([('333333333', 'BRKB', 'BERK INC')])] * 9
    assert iv.cusip_map(files, data) == {'222222222': 'AL', '333333333': 'BRK-B'}


def test_quarter_rows_enter_after_the_lists_are_public():
    days = pd.bdate_range('2023-10-02', '2025-12-31')
    c = np.full(len(days), 100.0)
    e = days.searchsorted(iv.entry_day(Q1), 'right')
    c[e - 5:e] = 90.0
    c[e:] = 120.0
    f = pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=days)
    idx = pd.DataFrame({'Open': 10.0, 'Close': 10.0}, index=days)
    r = iv.quarter_rows('T', f, idx, [Q1, pd.Timestamp('2025-12-31')])
    assert len(r) == 2 and np.isnan(r[1]['d63'])              # the second entry is still to come
    assert math.isclose(r[0]['gain'], -0.1) and r[0]['d126'] == 0 and r[0]['liquid']


def test_purchases_ignore_splits_and_small_positions():
    rows = [(Q1, 'A', 1000, 10), (Q2, 'A', 1000, 20),                    # a 2:1 split is not a purchase
            (Q1, 'B', 1000, 10), (Q2, 'B', 1500, 15), (Q2, 'C', 800, 8), (Q2, 'D', 1, 1)]
    t = pd.DataFrame(rows, columns=['period', 't', 'value', 'shares']).assign(cik=1067983)
    t['cusip'] = t['t']
    px = pd.DataFrame([(q, s, 50.0 if s == 'A' else 100.0) for q in (Q1, Q2) for s in 'ABCD'],
                      columns=['period', 't', 'close'])
    b = iv.purchases(t, px)
    assert b[['t', 'grew']].values.tolist() == [['B', 1.5], ['C', np.inf]]


def world(up):
    rng = np.random.default_rng(3)
    prices, buys = [], []
    for p in pd.date_range('2013-09-30', '2025-06-30', freq='QE'):
        gain = rng.normal(0, 0.1, 80)
        for i in range(80):
            liked = i < 12
            prices.append({'t': f'S{i}', 'period': p, 'close': 1.0, 'avg': 1.0, 'gain': gain[i], 'now': 0.0, 'liquid': True,
                           **{f'd{h}': rng.normal(0, 0.2) + up * liked for h in iv.HOLDS}})
            buys += [{'who': w, 'period': p, 't': f'S{i}', 'weight': 0.05, 'focused': True, 'grew': np.inf}
                     for w in iv.THREE if liked]
    return pd.DataFrame(buys), pd.DataFrame(prices)


def test_only_a_real_edge_passes():
    cov = {'quarters': 1, 'first': 'a', 'last': 'b', 'named': 3, 'focused': 3.0, 'mapped': 1.0}
    assert iv.summarize(*world(0), cov)['verdict'] == {'named': 'does not pass', 'focused': 'does not pass'}
    r = iv.summarize(*world(0.12), cov)
    assert r['verdict'] == {'named': 'passes', 'focused': 'passes'}
    assert len(r['latest']['three']) == 36 and r['latest']['most'][0]['buyers'] == 3
    json.dumps(r, allow_nan=False)
    assert '30 well-known investors: passes' in iv.report(r, {'asof': 'x'})


def load_tests(loader, tests, pattern):
    """CI runs unittest, which does not collect plain functions."""
    tests.addTests(unittest.FunctionTestCase(f) for name, f in sorted(globals().items()) if name.startswith('test_'))
    return tests


if __name__ == '__main__':
    unittest.main()
