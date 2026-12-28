import json
from datetime import date

import weekly_digest as w


def _setup(root):
    (root / 'risk-view').mkdir()
    (root / 'backtests').mkdir()
    (root / 'pead-paper').mkdir()
    (root / 'insider-paper').mkdir()
    (root / 'scorecards').mkdir()
    (root / 'risk-view' / 'substages.json').write_text(json.dumps({'week': '2026-12-25', 'rows': {
        'AAA': {'code': '4l', 'vb': 'H', 'weeks': 10}, 'BBB': {'code': '2e', 'vb': 'L', 'weeks': 3}}}))
    (root / 'backtests' / 'substage.json').write_text(json.dumps({
        'vol_passes': True, 'rule': {'min_cell': 1},
        'test13': {'subs': {'4l': {'crash': 0.2}, '2e': {'crash': 0.1}}},
        'risk': {'grid': {'4l': {'H': {'crash': 0.33, 'obs': 500}}, '2e': {'L': {'crash': 0.05, 'obs': 500}}}}}))
    (root / 'pead-paper' / 'log.json').write_text(json.dumps({'entries': [
        {'ticker': 'BBB', 'filing': '2026-12-22', 'react': 0.07, 'confirmed': True, 'group': 'never', 'stage': 2,
         'latest': {'close': 12.0, 'excess': 0.02}},
        {'ticker': 'OLD', 'filing': '2026-11-02', 'react': 0.07, 'group': 'never', 'stage': 2, 'latest': {}}]}))
    (root / 'insider-paper' / 'log.json').write_text(json.dumps({'entries': [
        {'ticker': 'BBT', 'filed': '2026-12-21', 'groups': ['sp', 'nyse'], 'owners': [1], 'value': 5e4,
         'weekly_stage': {'stage': 4}, 'latest': {'close': 27.0, 'excess': -0.01}}]}))
    (root / 'scorecards' / 'BBB.json').write_text(json.dumps({
        'ticker': 'BBB', 'price': 11.0, 'valuation': {'shares_m': 100.0, 'scenarios': [
            {'name': 'Base', 'fcf_bn': 0.1, 'rate': 0.1}]}}))


def test_run(tmp_path):
    _setup(tmp_path)
    text, flagged, sigs = w.run(today=date(2026, 12, 27), root=tmp_path)
    assert [a['ticker'] for a in flagged] == ['AAA'] and flagged[0]['new']
    assert [s['ticker'] for s in sigs] == ['BBB', 'BBT']
    bbt = next(s for s in sigs if s['ticker'] == 'BBT')
    assert bbt['group'] == 'NYSE'                      # BBT in the S&P 500 was BB&T, another company
    assert '| BBB | PEAD |' in text and '8.00 | +50%' in text     # Buy = 20% below a $10 Base
    assert (tmp_path / 'weekly-digest' / 'latest.md').exists()
    _, flagged2, _ = w.run(today=date(2027, 1, 3), root=tmp_path)
    assert not flagged2[0]['new']


def test_scanner_signals_in_stage_1_and_2_reach_the_digest():
    e = {'ticker': 'ACM', 'reaction_day': '2026-12-24', 'react': 0.12, 'value': 1e5, 'member': True, 'close_r': 90.0}
    both = {'entries': [{**e, 'stage': 1}, {**e, 'ticker': 'LATE', 'stage': 4},
                        {**e, 'ticker': 'OLD', 'stage': 2, 'reaction_day': '2026-11-02'}]}
    s, = w.signals(None, None, '2026-12-20', both)
    assert s['ticker'] == 'ACM' and s['source'] == 'Insiders + PEAD' and s['price'] == 90.0


def test_followed_investors_reach_the_digest():
    b = {'period': '2026-09-30', 'picked': '2026-12-28', 'stocks': [
        {'ticker': 'STX', 'who': {'Druckenmiller (Duquesne)': {'weight': 0.076, 'grew': 1.8}}, 'avg': 100.0, 'gain': -0.3}]}
    s, = w.signals(None, None, '2026-12-26', None, {'baskets': [b, {**b, 'picked': '2026-11-01'}]})
    assert s['source'] == 'Followed investor' and abs(s['price'] - 70) < 1e-9 and s['detail'] == 'Druckenmiller (+180%, 7.6%)'
