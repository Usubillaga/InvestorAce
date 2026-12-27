import io
import json
import zipfile

import numpy as np
import pandas as pd

import insider_study as ins
import pead_hold_study as ph
import sue_study as su


def _zip(rows):
    """rows: (accession, filed, doc, issuer, owner, relationship, code, shares, price, acq)."""
    sub = ['ACCESSION_NUMBER\tFILING_DATE\tDOCUMENT_TYPE\tISSUERCIK']
    own = ['ACCESSION_NUMBER\tRPTOWNERCIK\tRPTOWNER_RELATIONSHIP']
    tr = ['ACCESSION_NUMBER\tTRANS_DATE\tTRANS_CODE\tTRANS_SHARES\tTRANS_PRICEPERSHARE\tTRANS_ACQUIRED_DISP_CD']
    for a, filed, doc, iss, o, rel, code, sh, px, acq in rows:
        sub.append(f'{a}\t{filed}\t{doc}\t{iss}')
        own.append(f'{a}\t{o}\t{rel}')
        tr.append(f'{a}\t{filed}\t{code}\t{sh}\t{px}\t{acq}')
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for name, lines in (('SUBMISSION.tsv', sub), ('REPORTINGOWNER.tsv', own), ('NONDERIV_TRANS.tsv', tr)):
            z.writestr(name, '\n'.join(lines) + '\n')
    return b.getvalue()


def test_parse_keeps_officer_director_open_market_buys():
    blob = _zip([('a1', '02-JAN-2015', '4', '100', '1', 'Director', 'P', '1000', '30', 'A'),
                 ('a2', '02-JAN-2015', '4', '100', '2', 'TenPercentOwner', 'P', '1000', '30', 'A'),
                 ('a3', '02-JAN-2015', '4', '100', '3', 'Officer', 'S', '1000', '30', 'D'),
                 ('a4', '02-JAN-2015', '4/A', '100', '4', 'Officer', 'P', '1000', '30', 'A'),
                 ('a5', '05-JAN-2015', '4', '100', '5', 'Director,Officer', 'P', '10', '30', 'A')])
    p = ins.parse_quarter(blob)
    assert sorted(p['owner']) == [1, 5]
    assert p.loc[p['owner'] == 1, 'value'].iloc[0] == 30000


def test_events_cluster_opportunistic_and_gap():
    rows = []
    for o, d in ((1, '2015-03-02'), (2, '2015-03-10'), (3, '2015-03-20'), (4, '2015-03-25'), (1, '2015-09-01')):
        rows.append({'cik': 7, 'filed': pd.Timestamp(d), 'owner': o, 'tdate': pd.Timestamp(d), 'value': 50000.0})
    for y in (2012, 2013, 2014):          # owner 9 buys every March: routine
        rows.append({'cik': 8, 'filed': pd.Timestamp(f'{y}-03-05'), 'owner': 9, 'tdate': pd.Timestamp(f'{y}-03-05'),
                     'value': 50000.0})
    rows.append({'cik': 8, 'filed': pd.Timestamp('2015-03-05'), 'owner': 9, 'tdate': pd.Timestamp('2015-03-05'),
                 'value': 50000.0})
    e = ins.events(pd.DataFrame(rows))
    assert [d for d, lab in e[7] if lab == 'cluster'] == ['2015-03-20']
    assert [d for d, lab in e[7] if lab == 'any'] == ['2015-03-02', '2015-09-01']
    assert '2015-03-05' not in [d for d, lab in e[8] if lab == 'opp']
    assert '2015-03-05' in [d for d, lab in e[8] if lab == 'any']


def test_fetch_skips_missing_quarters():
    blob = _zip([('a1', '02-JAN-2007', '4', '100', '1', 'Director', 'P', '1000', '30', 'A')])

    def get(url):
        if '2006q' in url:
            raise OSError('404')
        return blob
    df = ins.fetch(get=get, today=pd.Timestamp('2007-05-01'), sleep=lambda s: None)
    assert len(df) == 2                    # 2007 q1 and q2


def _frame(n=2600, seed=1):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range('2005-01-03', periods=n)
    c = 50 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, n)))
    o = c * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({'Open': o, 'High': np.maximum(o, c) * 1.01, 'Low': np.minimum(o, c) * 0.99, 'Close': c,
                         'Volume': rng.uniform(1e5, 2e5, n) * 50}, index=d)


def test_end_to_end():
    idx = _frame(seed=9)
    ev, base = ph.Store(), ph.Store()
    for i in range(20):
        f = _frame(seed=30 + i)
        events = [(str(f.index[k].date()), ins.LABELS[k % 3]) for k in range(400, 2400, 41)]
        su.scan(f'T{i}', f, idx, 'never' if i % 2 else 'ever', events, ev, base, start=ins.START, labels=ins.LABELS)
    r = ins.summarize(ev, base, {'purchases': 1, 'companies': 1, 'events': {}})
    assert r['tables']['cluster|never|all']['d60']['all']['sig']['n'] > 20
    assert 'Verdict' in ins.report(r, {'asof': 'x', 'stocks': 20})
    json.dumps(r, allow_nan=False, default=float)


def test_parse_nets_same_filing_sales_and_joint_filers():
    rows = [('b1', '02-JAN-2015', '4', '100', '1', 'Officer', 'S', '1000', '30', 'D'),
            ('b1', '02-JAN-2015', '4', '100', '1', 'Officer', 'P', '1000', '30', 'A'),     # sale and buy-back
            ('b2', '02-JAN-2015', '4', '100', '2', 'Director', 'S', '250', '30', 'D'),
            ('b2', '02-JAN-2015', '4', '100', '2', 'Director', 'P', '1000', '30', 'A'),    # net 750 shares
            ('b3', '02-JAN-2015', '4', '100', '3', 'Director', 'P', '1000', '30', 'A'),
            ('b3', '02-JAN-2015', '4', '100', '4', 'Director', 'P', '1000', '30', 'A')]    # joint filing
    blob = _zip(rows)
    p = ins.parse_quarter(blob).sort_values('owner')
    assert list(p['owner']) == [2, 3]
    assert list(p['value']) == [22500.0, 60000.0]
