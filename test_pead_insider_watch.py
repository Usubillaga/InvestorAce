from datetime import date

import numpy as np
import pandas as pd

import edge_trio_study as et
import pead_insider_watch as w

FORM4 = '''<ownershipDocument><documentType>4</documentType><issuer><issuerCik>7</issuerCik></issuer>
<reportingOwner><reportingOwnerId><rptOwnerCik>99</rptOwnerCik></reportingOwnerId><reportingOwnerRelationship>
<isDirector>1</isDirector></reportingOwnerRelationship></reportingOwner><nonDerivativeTable><nonDerivativeTransaction>
<transactionDate><value>2026-11-20</value></transactionDate><transactionCoding><transactionCode>P</transactionCode>
</transactionCoding><transactionAmounts><transactionShares><value>1000</value></transactionShares>
<transactionPricePerShare><value>100</value></transactionPricePerShare><transactionAcquiredDisposedCode><value>A</value>
</transactionAcquiredDisposedCode></transactionAmounts></nonDerivativeTransaction></nonDerivativeTable>
</ownershipDocument>'''


def world(monkeypatch, end, filed='2026-11-23'):
    days = pd.bdate_range('2022-08-01', end)
    c = 50 * np.exp(np.cumsum(np.random.default_rng(1).normal(0.0008, 0.005, len(days))))
    f = pd.DataFrame({'Open': c, 'High': c, 'Low': c, 'Close': c, 'Volume': 1e6}, index=days)
    d0 = days.searchsorted(pd.Timestamp('2026-12-16'))
    f.iloc[d0 + 1:, :4] *= 1.12
    f.iloc[d0, 4] = 5e6
    idx = pd.DataFrame({k: 100.0 for k in ('Open', 'High', 'Low', 'Close')} | {'Volume': 1.0}, index=days)
    monkeypatch.setattr(w.time, 'sleep', lambda s: None)
    monkeypatch.setattr(w.pw, 'eightk_ciks', lambda day, text: {7} if day == date(2026, 12, 16) else set())

    def get(url):
        if url == et.TICKERS_URL:
            return {'data': [[7, 'Acme Inc', 'ACM', 'NYSE']]}
        return {'filings': {'recent': {'form': ['8-K', '4'], 'filingDate': ['2026-12-16', filed],
                                       'items': ['2.02,9.01', ''], 'accessionNumber': ['1-1-1', '2-2-2']}}}
    return dict(get=get, text=lambda url: FORM4, fetch_prices=lambda need, start: {'ACM': f, '^GSPC': idx},
                members=[(pd.Timestamp('2026-12-01'), {'ACM'})])


def test_first_run_seeds_and_later_run_enters_after_the_report(tmp_path, monkeypatch):
    log = w.run(date(2026, 12, 19), folder=tmp_path / 'a', **world(monkeypatch, '2026-12-18'))
    e, = log['entries']
    assert e['seed'] and e['member'] and e['reaction_day'] == '2026-12-17' and e['value'] == 1e5
    assert e['stage'] == 2 and e['over_sma36'] > 0 and e['entry_date'] == '2026-12-18'
    (tmp_path / 'b').mkdir()
    (tmp_path / 'b' / 'log.json').write_text('{"entries": []}')
    log = w.run(date(2026, 12, 19), folder=tmp_path / 'b', **world(monkeypatch, '2026-12-18'))
    assert not log['entries'][0]['seed'] and 'entry_date' not in log['entries'][0]
    assert 'next open' in (tmp_path / 'b' / 'README.md').read_text()
    log = w.run(date(2026, 12, 26), folder=tmp_path / 'b', **world(monkeypatch, '2026-12-25'))
    assert len(log['entries']) == 1 and log['entries'][0]['entry_date'] == '2026-12-21'


def test_no_signal_without_a_recent_purchase(tmp_path, monkeypatch):
    log = w.run(date(2026, 12, 19), folder=tmp_path, **world(monkeypatch, '2026-12-18', filed='2026-09-01'))
    assert not log['entries'] and log['stats']['pead'] == 1 and log['stats']['both'] == 0
    assert '| none |' in (tmp_path / 'README.md').read_text()


def test_verdict_ignores_seed_and_late_stages():
    def e(i, **k):
        return {'seed': False, 'member': True, 'stage': 2, 'entry_date': str(date(2027, 1, 4 + i % 20)),
                'outcomes': {'126': 0.05 + 0.001 * (i % 7)}, **k}
    assert w.verdict([e(i) for i in range(30)], True)['passes']
    assert w.verdict([e(1, seed=True), e(2, stage=4), e(3, member=False)], True)['matured'] == 0
