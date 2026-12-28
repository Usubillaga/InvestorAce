import json
from datetime import date

import numpy as np
import pandas as pd

import pead_paper_watch as pw

INDEX = ('Form Type   Company Name   CIK   Date Filed   File Name\n'
         '8-K              Alpha Corp                                  101         20261222    edgar/data/101/x.txt\n'
         '8-K              Beta Inc                                    202         20261222    edgar/data/202/y.txt\n'
         '10-Q             Gamma                                       303         20261222    edgar/data/303/z.txt\n')


def _frame(n, jump_at=None, seed=1, start='2025-01-02'):
    rng = np.random.default_rng(seed)
    d = pd.bdate_range(start, periods=n)
    c = 20 * np.exp(np.cumsum(np.full(n, 0.002) + rng.normal(0, 0.004, n)))
    v = np.full(n, 2e5)
    if jump_at is not None:
        c[jump_at:] *= 1.10
        v[jump_at] = 1e6
    return pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * 0.99, 'Close': c, 'Volume': v}, index=d)


def test_index_parse():
    assert pw.eightk_ciks(date(2026, 12, 22), text=lambda url: INDEX) == {101, 202}
    assert pw.eightk_ciks(date(2026, 12, 22), text=lambda url: (_ for _ in ()).throw(OSError())) == set()


def test_check_and_update():
    f = _frame(330, jump_at=300)
    idx = _frame(330, seed=2) * 0 + 100
    filing = str(f.index[299].date())
    state, info = pw.check(f, idx, filing)
    assert state == 'signal' and info['reaction_day'] == str(f.index[300].date()) and info['stage'] == 2
    assert pw.check(f.iloc[:300], idx, filing)[0] == 'pending'
    e = pw.update({'reaction_day': info['reaction_day'], **info}, f, idx)
    assert e['entry_date'] == str(f.index[301].date()) and e['confirmed'] is True
    assert '20' in e['outcomes'] and '60' not in e['outcomes']


def test_run_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(pw, 'DIR', tmp_path)
    monkeypatch.setattr(pw, 'LOG', tmp_path / 'log.json')
    monkeypatch.setattr(pw, 'README', tmp_path / 'README.md')
    monkeypatch.setattr(pw.time, 'sleep', lambda s: None)
    n = 300
    long = _frame(n, jump_at=n - 4, start=str((pd.Timestamp('2026-12-24') - pd.offsets.BDay(n - 1)).date()))
    filing_day = long.index[n - 5]
    idx = long * 0 + 100

    def get(url):
        if url.endswith('company_tickers_exchange.json'):
            return {'data': [[101, 'Alpha Corp', 'AAA', 'NYSE'], [202, 'Beta Inc', 'BBB', 'Nasdaq']]}
        if 'CIK0000000101' in url:
            return {'filings': {'recent': {'form': ['8-K'], 'filingDate': [str(filing_day.date())],
                                           'items': ['2.02,9.01']}}}
        return {'filings': {'recent': {'form': ['8-K'], 'filingDate': [str(filing_day.date())], 'items': ['5.02']}}}

    def text(url):
        return INDEX.replace('20261222', filing_day.strftime('%Y%m%d')) if filing_day.strftime('%Y%m%d') in url \
            else (_ for _ in ()).throw(OSError())
    log = pw.run(today=date(2026, 12, 24), get=get, text=text, members=[],
                 fetch_prices=lambda t, s: {'AAA': long, '^GSPC': idx})
    assert [e['ticker'] for e in log['entries']] == ['AAA'] and log['entries'][0]['group'] == 'never'
    assert log['checked'][f'BBB|{filing_day.date()}'] == 'no-earnings'
    assert 'AAA' in (tmp_path / 'README.md').read_text()
    json.loads((tmp_path / 'log.json').read_text())
    again = pw.run(today=date(2026, 12, 24), get=get, text=text, members=[],
                   fetch_prices=lambda t, s: {'AAA': long, '^GSPC': idx})
    assert len(again['entries']) == 1


def test_verdict():
    es = [{'group': 'never', 'entry_date': str(d.date()), 'outcomes': {'20': 0.01 + 0.002 * (i % 3)}}
          for i, d in enumerate(pd.bdate_range('2027-01-04', periods=35, freq='W-MON'))]
    v = pw.verdict(es)
    assert v['matured'] == 35 and v['passes'] is True
