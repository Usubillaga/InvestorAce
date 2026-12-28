"""InvestorAce™ weekly digest and crash-risk alert (owner, 27 Dec 2026: "make both, the risk alert and the weekly
summary"). Information only: no label, score, order or trading rule reads these files.

Crash-risk alert
    Every universe member whose measured crash risk (risk_view.stock_risk: the share of stock-weeks in its Weinstein
    sub-stage x volatility tercile that fell 20%+ within 13 weeks, backtests/substage.md, 2010-now) is at or above
    RISK_ALERT. The volatility split passed its test (t >= 2, both halves); the threshold of 25%, about twice the
    universe median, is the owner's choice, not tested (nicht getestet / manuelle Entscheidung, 27 Dec 2026).
    New = not on last week's list.

Weekly digest
    The signals the paper watches logged in the last 7 days (pead-paper, insider-paper, investor-paper), each with
    its weekly stage, crash risk and, when a scorecard exists, the distance to the card's Buy price. A list to
    research, not to buy; how each signal did in its test is written above the table (see backtests/).

Usage: python weekly_digest.py  -> weekly-digest/<date>.md, weekly-digest/latest.md, weekly-digest/state.json
"""
import json
from datetime import date, timedelta
from pathlib import Path

import insider_signals_card as isc
import investor_paper_watch as ipw
import risk_view as rv
import stock_scorecard as sc

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'weekly-digest'
RISK_ALERT = 0.25           # crash risk at or above which a stock is listed (owner decision, not tested)
WINDOW_DAYS = 7


def _load(path, default=None):
    p = Path(path)
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default


def risks(sub, backtest):
    """{ticker: (crash risk, row)} for every universe member with a measured risk."""
    out = {}
    for t, row in (sub or {}).get('rows', {}).items():
        r, _ = rv.stock_risk(row, backtest or {})
        if r is not None:
            out[t] = (float(r), row)
    return out


def cards(folder=ROOT / 'scorecards'):
    """{ticker: (buy price, card price, card date)} from the English scorecards."""
    out = {}
    for p in sorted(Path(folder).glob('*.json')):
        if p.name.count('.') > 1:
            continue
        try:
            f = json.loads(p.read_text(encoding='utf-8'))
            v = sc.valuation(f['valuation'], f['price'])
        except (KeyError, ValueError, TypeError, StopIteration, json.JSONDecodeError):
            continue
        out[str(f.get('ticker', p.stem)).upper()] = (v['buy'], float(f['price']), (f.get('stage') or {}).get('asof'))
    return out


def alert(risk, previous):
    rows = sorted(((r, t, row) for t, (r, row) in risk.items() if r >= RISK_ALERT), key=lambda x: (-x[0], x[1]))
    prev = set(previous or [])
    return [{'ticker': t, 'risk': r, 'code': row.get('code'), 'vol': row.get('vb'), 'weeks': row.get('weeks'),
             'far': bool(row.get('far')), 'new': t not in prev} for r, t, row in rows]


def signals(pead, insider, since, both=None, followed=None):
    out = []
    for b in (followed or {}).get('baskets', []):          # Druckenmiller, Tepper, Hohn (investor_paper_watch.py)
        for e in b['stocks'] if b['picked'] >= since else []:
            out.append({'ticker': e['ticker'], 'source': 'Followed investor', 'filed': b['picked'],
                        'stage': (e.get('weekly_stage') or {}).get('stage'),
                        'detail': ipw.who_text(e['who']), 'group': f'lists of {b["period"]}',
                        'price': e.get('price') or e['avg'] * (1 + e['gain']),
                        'excess': (e.get('latest') or {}).get('excess')})
    for e in (both or {}).get('entries', []):              # weekly scanner, stages 1 and 2 (pead_insider_watch.py)
        if e.get('reaction_day', '') >= since and e.get('stage') in (1, 2):
            out.append({'ticker': e['ticker'], 'source': 'Insiders + PEAD', 'filed': e['reaction_day'],
                        'stage': e['stage'], 'detail': f'reaction {e["react"] * 100:+.1f}%, ${e["value"] / 1e3:,.0f}k bought',
                        'group': 'S&P 500 member' if e.get('member') else 'not in S&P 500',
                        'price': (e.get('latest') or {}).get('close') or e.get('close_r'),
                        'excess': (e.get('latest') or {}).get('excess')})
    for e in (pead or {}).get('entries', []):
        if e.get('filing', '') >= since:
            out.append({'ticker': e['ticker'], 'source': 'PEAD', 'filed': e['filing'], 'stage': e.get('stage'),
                        'detail': f'reaction {e["react"] * 100:+.1f}%' + (', held next day' if e.get('confirmed') else ''),
                        'group': 'never in S&P 500' if e.get('group') == 'never' else 'ever in S&P 500',
                        'price': (e.get('latest') or {}).get('close'), 'excess': (e.get('latest') or {}).get('excess')})
    for e in (insider or {}).get('entries', []):
        if e.get('filed', '') >= since:
            ws = e.get('weekly_stage') or {}
            out.append({'ticker': e['ticker'], 'source': 'Insider', 'filed': e['filed'],
                        'stage': ws.get('stage', e.get('stage')),
                        'detail': f'${e["value"] / 1e6:,.2f}M, {len(e["owners"])} insider(s)',
                        'group': ', '.join('S&P 500' if g == 'sp' else 'NYSE' for g in e.get('groups', [])
                                           if not (g == 'sp' and e['ticker'] in isc.NOT_SP)),
                        'price': (e.get('latest') or {}).get('close'), 'excess': (e.get('latest') or {}).get('excess')})
    return sorted(out, key=lambda s: (s['filed'], s['ticker']), reverse=True)


def _pct(x, d=1):
    return '' if x is None else f'{x * 100:+.{d}f}%'


def report(today, risk, flagged, sigs, card, sub_week):
    new = [a for a in flagged if a['new']]
    lines = [f'# InvestorAce™ weekly digest — {today}', '',
             'Information only, not a buy or sell list. Nothing here is an order or changes a model label.', '',
             f'## Crash-risk alert (risk ≥ {RISK_ALERT:.0%}, week to {sub_week})', '',
             f'{len(flagged)} of {len(risk)} universe members; {len(new)} new this week. Risk = share of stock-weeks '
             'in the same Weinstein sub-stage and volatility tercile that fell 20%+ within 13 weeks (2010–now, '
             'backtests/substage.md; the volatility split passed its test). Stocks among the 10% farthest below their '
             '52-week high get their measured extra crash rate added (backtests/far_high_risk.md, passed t 3.1; '
             'owner decision 27 Dec 2026). The 25% threshold is the owner\'s choice, not tested.', '',
             '| Stock | New | Crash risk | Sub-stage | Volatility | Weeks in stage | Far below 52-week high | Card |',
             '|---|---|---:|---|---|---:|---|---|']
    for a in flagged:
        lines.append(f'| {a["ticker"]} | {"new" if a["new"] else ""} | {a["risk"]:.0%} | {rv.sub_name(a["code"])} | '
                     f'{a["vol"] or ""} | {a["weeks"] or ""} | {"yes" if a.get("far") else ""} | '
                     f'{"yes" if a["ticker"] in card else ""} |')
    if not flagged:
        lines.append('| none | | | | | | | |')
    lines += ['', f'## Signals logged in the last {WINDOW_DAYS} days', '',
              'From the PEAD, insider and followed-investor paper watches. PEAD passed 1 of 9 tests (20 sessions, never-in-S&P stage 2); '
              'insider purchases did not pass in the S&P 500 group and the NYSE result was found after the fact. '
              'Insiders + PEAD above the 36-month SMA (weekly scanner, stages 1 and 2) did not pass its backtest. '
              'Followed investors are Druckenmiller, Tepper and Hohn only (owner\'s decision, 28 Dec 2026): they passed at '
              't ≥ 1.5 but were chosen after the result (backtests/investor_each.md), and the lists are weeks old. '
              'Each is judged forward in its paper log.', '',
              '| Stock | Signal | Filed | Group | Detail | Weekly stage | Crash risk | Latest vs S&P 500 | Card Buy | Price vs Buy |',
              '|---|---|---|---|---|---:|---:|---:|---:|---:|']
    for s in sigs:
        r = risk.get(s['ticker'], (None, None))[0]
        buy = card.get(s['ticker'])
        gap = '' if not buy or not s['price'] else _pct(s['price'] / buy[0] - 1, 0)
        lines.append(f'| {s["ticker"]} | {s["source"]} | {s["filed"]} | {s["group"]} | {s["detail"]} | '
                     f'{s["stage"] or ""} | {"" if r is None else format(r, ".0%")} | {_pct(s["excess"])} | '
                     f'{"" if not buy else format(buy[0], ",.2f")} | {gap} |')
    if not sigs:
        lines.append('| none | | | | | | | | | |')
    lines += ['', 'Sources: risk-view/substages.json (weekly Yahoo bars), backtests/substage.json, pead-paper/log.json, '
              'insider-paper/log.json, pead-insider/log.json, investor-paper/log.json (SEC EDGAR), scorecards/*.json (Buy = 20% below the card\'s Base value).', '',
              'InvestorAce™ · personal research, not investment advice.', '']
    return '\n'.join(lines)


def run(today=None, root=ROOT, out=None):
    out = Path(out or root / 'weekly-digest')
    today = today or date.today()
    sub = _load(root / 'risk-view' / 'substages.json', {})
    risk = risks(sub, _load(root / 'backtests' / 'substage.json', {}))
    state = _load(out / 'state.json', {})
    flagged = alert(risk, state.get('flagged'))
    since = (today - timedelta(days=WINDOW_DAYS)).isoformat()
    sigs = signals(_load(root / 'pead-paper' / 'log.json'), _load(root / 'insider-paper' / 'log.json'), since,
                   _load(root / 'pead-insider' / 'log.json'), _load(root / 'investor-paper' / 'log.json'))
    text = report(today.isoformat(), risk, flagged, sigs, cards(root / 'scorecards'), sub.get('week', '—'))
    out.mkdir(exist_ok=True)
    (out / f'{today.isoformat()}.md').write_text(text, encoding='utf-8')
    (out / 'latest.md').write_text(text, encoding='utf-8')
    (out / 'state.json').write_text(json.dumps({'date': today.isoformat(), 'flagged': [a['ticker'] for a in flagged]},
                                               indent=1) + '\n', encoding='utf-8')
    return text, flagged, sigs


def main():
    text, _, _ = run()
    print(text)


if __name__ == '__main__':
    main()
