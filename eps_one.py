"""GAAP diluted EPS (TTM) vs. price for stocks outside the universe, on request (BlackBerry, Red Cat, RF Industries; Dec 2026).

Same data and rules as eps_history.fetch (SEC companyfacts, 10-Q three-month facts, Q4 derived, split-adjusted;
Yahoo month-end closes), for the tickers in TICKERS. Writes backtests/eps-one/<TICKER>.json (the research workflow commits backtests/); the chart is rendered with
eps_history.svg. Display only.
"""
import json
import os
from datetime import date, datetime, timedelta, timezone

import eps_history as eh

TICKERS = ('RFIL',)
OUT = eh.ROOT / 'backtests' / 'eps-one'


def main(today=None):
    import insider
    import market_universe as mu
    today = today or date.today()
    client = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=print)
    ciks = insider.ciks(client.get_json(insider.TICKERS_URL))
    OUT.mkdir(parents=True, exist_ok=True)
    for ticker in TICKERS:
        cik = ciks.get(ticker.upper())
        if not cik:
            print(f'{ticker}: no SEC CIK')
            continue
        payload = client.get_json(mu.companyfacts_url(cik)) or {}
        rows, splits = eh.quarters(payload, today)
        points = eh.ttm(rows)
        months, weekly = eh._prices(ticker)
        start = (today - timedelta(days=365 * eh.YEARS)).isoformat()
        doc = dict(ticker=ticker, symbol=ticker, cik=int(cik), generated_at=datetime.now(timezone.utc).isoformat(),
                   build='on request', source=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json',
                   eps_tag=next((t for t in eh.TAGS if t in ((payload.get('facts') or {}).get('us-gaap') or {})), None),
                   splits=[dict(s, last_pre=s['last_pre'].isoformat(), first_post=s['first_post'].isoformat())
                           for s in splits],
                   quarters=[dict(q, start=q['start'].isoformat(), end=q['end'].isoformat(), eps=round(q['eps'], 4))
                             for q in rows if q['end'].isoformat() >= start],
                   ttm=[dict(end=p['end'].isoformat(), ttm=p['ttm']) for p in points if p['end'].isoformat() >= start],
                   prices=months, stage=eh.stage(weekly))
        (OUT / f'{ticker}.json').write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
        print(f"{ticker}: {len(doc['quarters'])} quarters, {len(doc['ttm'])} TTM points, stage {doc['stage']}")


if __name__ == '__main__':
    main()
