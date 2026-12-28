import json

import numpy as np
import pandas as pd

import insider_paper_watch as w

DOC = """<SEC-DOCUMENT>
<XML>
<ownershipDocument>
<documentType>4</documentType>
<issuer><issuerCik>0000000797</issuerCik></issuer>
<reportingOwner><reportingOwnerId><rptOwnerCik>0000001001</rptOwnerCik></reportingOwnerId>
<reportingOwnerRelationship><isDirector>1</isDirector></reportingOwnerRelationship></reportingOwner>
<reportingOwner><reportingOwnerId><rptOwnerCik>0000001002</rptOwnerCik></reportingOwnerId>
<reportingOwnerRelationship><isTenPercentOwner>1</isTenPercentOwner></reportingOwnerRelationship></reportingOwner>
<nonDerivativeTable>
<nonDerivativeTransaction><transactionDate><value>2026-12-18</value></transactionDate>
<transactionCoding><transactionCode>P</transactionCode></transactionCoding>
<transactionAmounts><transactionShares><value>2000</value></transactionShares>
<transactionPricePerShare><value>40.5</value></transactionPricePerShare>
<transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
</nonDerivativeTransaction>
<nonDerivativeTransaction><transactionDate><value>2026-12-18</value></transactionDate>
<transactionCoding><transactionCode>S</transactionCode></transactionCoding>
<transactionAmounts><transactionShares><value>500</value></transactionShares>
<transactionPricePerShare><value>41</value></transactionPricePerShare>
<transactionAcquiredDisposedCode><value>D</value></transactionAcquiredDisposedCode></transactionAmounts>
</nonDerivativeTransaction>
</nonDerivativeTable>
</ownershipDocument>
</XML>
</SEC-DOCUMENT>"""


def test_parse_form4_keeps_director_purchase_only():
    issuer, buys = w.parse_form4(DOC)
    assert issuer == 797 and buys == [(1001, 60750.0, '2026-12-18')]   # 2000 bought, 500 sold
    assert w.parse_form4(DOC.replace('<documentType>4<', '<documentType>4/A<'))[1] == []


def test_routine_and_history_dump():
    hist = {'5': ['2023-03', '2024-03', '2025-03']}
    assert w.routine(hist, 5, '2026-03') and not w.routine(hist, 5, '2026-04') and not w.routine({}, 5, '2026-03')
    d = json.loads(w.dump_history({'quarters': ['2025q1'], 'owners': hist}))
    assert d['owners'] == hist and json.loads(w.dump_history({}))['owners'] == {}


def test_form4_paths():
    idx = ('4                ACME CORP                                 797       20261222    '
           'edgar/data/797/0000001001-26-000001.txt\n'
           '4                SMITH JOHN                                1001      20261222    '
           'edgar/data/797/0000001001-26-000001.txt\n'
           '8-K              ACME CORP                                 797       20261222    edgar/data/797/x.txt\n')
    out = w.form4_paths(pd.Timestamp('2026-12-22').date(), text=lambda url: idx)
    assert out == {'edgar/data/797/0000001001-26-000001.txt': {797, 1001}}


def _px(n=520, seed=1, start='2025-01-02'):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range(start, periods=n)
    c = 40 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, n)))
    return pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=d)


def test_run_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(w, 'DIR', tmp_path)
    monkeypatch.setattr(w, 'LOG', tmp_path / 'log.json')
    monkeypatch.setattr(w, 'HISTORY', tmp_path / 'history.json')
    monkeypatch.setattr(w, 'README', tmp_path / 'README.md')
    monkeypatch.setattr(w.time, 'sleep', lambda s: None)
    idx_line = ('4                ACME CORP                                 797       20261222    '
                'edgar/data/797/0000001001-26-000001.txt\n')

    def text(url):
        if 'daily-index' in url:
            if 'form.20261222' not in url:
                raise OSError('no index')
            return idx_line
        return DOC
    tickers = {'data': [[797, 'Acme Corp', 'ACME', 'NYSE'], [798, 'Other', 'OTH', 'Nasdaq']]}
    log = w.run(today=pd.Timestamp('2026-12-23').date(), get=lambda url: tickers, text=text,
                fetch_prices=lambda t, s: {'ACME': _px(seed=2), '^GSPC': _px(seed=3)},
                members=[(None, ['ACME'])], get_bytes=lambda url: (_ for _ in ()).throw(OSError('404')))
    assert len(log['entries']) == 1
    e = log['entries'][0]
    assert e['ticker'] == 'ACME' and e['groups'] == ['sp', 'nyse'] and e['value'] == 60750.0
    assert 'entry_open' in e and 'verdict' in log
    log2 = w.run(today=pd.Timestamp('2026-12-23').date(), get=lambda url: tickers, text=text,
                 fetch_prices=lambda t, s: {'ACME': _px(seed=2), '^GSPC': _px(seed=3)},
                 members=[(None, ['ACME'])], get_bytes=lambda url: (_ for _ in ()).throw(OSError('404')))
    assert len(log2['entries']) == 1                 # the same filing is not read twice
    assert 'ACME' in (tmp_path / 'README.md').read_text()


def test_weekly_stage():
    d = pd.bdate_range('2025-01-06', periods=300)
    up = pd.Series(np.linspace(10, 30, 300), index=d)
    st, px, sma, wk = w.weekly_stage(up)
    assert st == 2 and px > sma and pd.Timestamp(wk).weekday() == 4
    assert w.weekly_stage(up[::-1].set_axis(d))[0] == 4
    assert w.weekly_stage(up.iloc[:100]) is None


def test_run_retries_the_index(tmp_path, monkeypatch):
    for name, f in (('DIR', tmp_path), ('LOG', tmp_path / 'log.json'), ('HISTORY', tmp_path / 'history.json'),
                    ('README', tmp_path / 'README.md')):
        monkeypatch.setattr(w, name, f)
    monkeypatch.setattr(w.time, 'sleep', lambda s: None)
    idx_line = ('4                ACME CORP                                 797       20261222    '
                'edgar/data/797/0000001001-26-000001.txt\n')

    def text(url):
        if 'daily-index' in url:
            if 'form.20261222' not in url:
                raise OSError('no index')
            return idx_line
        return DOC
    calls = []

    def prices(t, s):
        calls.append(set(t))
        return {'ACME': _px(seed=2)} if len(calls) == 1 else {'^GSPC': _px(seed=3)}
    log = w.run(today=pd.Timestamp('2026-12-23').date(), get=lambda url: {'data': [[797, 'Acme', 'ACME', 'NYSE']]},
                text=text, fetch_prices=prices, members=[], get_bytes=lambda url: (_ for _ in ()).throw(OSError('x')))
    assert len(calls) == 2 and 'entry_open' in log['entries'][0]


def test_sale_and_buy_back_is_not_a_purchase():
    sale = DOC.replace('<transactionShares><value>500</value>', '<transactionShares><value>2000</value>')
    assert w.parse_form4(sale)[1] == []                       # sold 2000, bought 2000: ownership unchanged


def test_only_common_stock_counts():
    def titled(*titles):
        head, *rest = DOC.split('<nonDerivativeTransaction>')
        return head + ''.join(f'<nonDerivativeTransaction><securityTitle><value>{x}</value></securityTitle>{r}'
                              for x, r in zip(titles, rest))
    pref = 'Bluerock Homes Trust, Inc. Series B Preferred Stock'
    assert w.parse_form4(titled(pref, pref)) == (797, [])
    assert w.parse_form4(titled('Depositary Shares for Series B Pfd', 'Common Stock')) == (797, [])
    assert w.parse_form4(titled('Common Stock', pref))[1] == [(1001, 81000.0, '2026-12-18')]   # preferred sold: no netting
    for name in ('Class A ordinary shares', 'American Depositary Shares (TSM)', 'Common Units'):
        assert w.parse_form4(titled(name, name))[1] == [(1001, 60750.0, '2026-12-18')]


def test_joint_filing_counts_the_shares_once(tmp_path, monkeypatch):
    for name, f in (('DIR', tmp_path), ('LOG', tmp_path / 'log.json'), ('HISTORY', tmp_path / 'history.json'),
                    ('README', tmp_path / 'README.md')):
        monkeypatch.setattr(w, name, f)
    monkeypatch.setattr(w.time, 'sleep', lambda s: None)
    joint = DOC.replace('<isTenPercentOwner>1</isTenPercentOwner>', '<isDirector>1</isDirector>')
    idx_line = ('4                ACME CORP                                 797       20261222    '
                'edgar/data/797/0000001001-26-000001.txt\n')

    def text(url):
        if 'daily-index' in url:
            if 'form.20261222' not in url:
                raise OSError('no index')
            return idx_line
        return joint
    log = w.run(today=pd.Timestamp('2026-12-23').date(), get=lambda url: {'data': [[797, 'Acme', 'ACME', 'NYSE']]},
                text=text, fetch_prices=lambda t, s: {'ACME': _px(seed=2), '^GSPC': _px(seed=3)}, members=[],
                get_bytes=lambda url: (_ for _ in ()).throw(OSError('x')))
    e = log['entries'][0]
    assert e['owners'] == [1001, 1002] and e['value'] == 60750.0


def test_nyse_verdict():
    d = pd.bdate_range('2026-01-05', periods=40)
    ent = [{'groups': ['nyse'], 'entry_date': str(x.date()), 'outcomes': {'252': 0.05 + 0.01 * (k % 3)}}
           for k, x in enumerate(d)]
    v = w.verdict(ent, w.NYSE_JUDGE, 'nyse')
    assert v['matured'] == 40 and v['passes']
    assert w.verdict(ent, w.NYSE_JUDGE, 'sp')['matured'] == 0
    log = {'updated': 'x', 'entries': [], 'verdict': {'matured': 0, 'needed': 30}, 'verdict_nyse': v,
           'verdict_nyse_60': {'matured': 0}}
    assert 'NYSE verdict' in w.readme(log) and 'passes' in w.readme(log)
