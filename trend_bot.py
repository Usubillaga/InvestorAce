"""Paper bot for the V6 and V7 trend alarms on the S&P 500 and the Nasdaq Composite. Paper only, never an order.

Owner's request, 24 Dec 2026: "Construye el bot en papel con V6 y V7". The rules come from trend_variants_backtest.py
and were frozen as alarms the same day ("V6 y V7 ambas como alarma"): not tested in advance / manual decision.
They change no score, no trading rule and no portfolio, and nothing here talks to a broker.

Both variants hold two halves of one paper book per index:
  V2 half (shared)  decided only at a completed month-end close: invested if the 12-month return beats 12 months of
                    3-month T-bill interest OR the close is above the average of the last 10 month-end closes.
  V6 other half     the last completed weekly close against the 200-session average (above = invested).
  V7 other half     the 50-session average against the 200-session average (above = invested; death cross = out).
Each book starts with 100,000 at the close of the first week on or after INCEPTION and is replayed from the daily
closes on every run, so the result does not depend on when the job ran. Weekly price change, cash at T-bill / 52,
0.1% of the position moved. Price only, no dividends; the buy-and-hold book is computed the same way.

Data: FRED SP500 and NASDAQCOM daily closes and TB3MS (API with FRED_API_KEY, else the public graph CSV), falling
back to the dated snapshots in data/ when a source fails. Output: trend-bot/latest.json (state and books) and
trend-bot/log.jsonl (one line per run with the alarm changes).

Usage: python trend_bot.py [--offline] [--out trend-bot]
"""
from __future__ import annotations

import argparse
import bisect
import csv
import io
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import trend_variants_backtest as tv

ROOT = Path(__file__).resolve().parent
INCEPTION = '2026-12-24'
START_EQUITY = 100_000.0
COST = 0.001
UA = 'InvestorAce research bot research@example.com'
INDICES = (('sp500', 'SP500', 'S&P 500'), ('nasdaqcom', 'NASDAQCOM', 'Nasdaq Composite'))
VARIANTS = ('V6', 'V7')
GRAPH = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}'
API = 'https://api.stlouisfed.org/fred/series/observations?'


def download(url, limit=8_000_000):
    with urlopen(Request(url, headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=30) as response:
        body = response.read(limit + 1)
    if len(body) > limit or not body:
        raise ValueError('empty or oversized source')
    return body.decode('utf-8-sig')


def parse_graph_csv(body):
    rows = csv.reader(io.StringIO(body))
    next(rows)
    return [(d, float(v)) for d, v in rows if v not in ('', '.')]


def fred(series, start):
    key = os.getenv('FRED_API_KEY')
    if key:
        q = urlencode(dict(series_id=series, api_key=key, file_type='json', observation_start=start))
        obs = json.loads(download(API + q))['observations']
        return [(o['date'], float(o['value'])) for o in obs if o['value'] != '.']
    return parse_graph_csv(download(GRAPH.format(series=series, start=start)))


def completed(daily, today):
    """Drop the current week unless it is the weekend, and anything after today."""
    out = [(d, c) for d, c in daily if d <= today.isoformat()]
    if today.weekday() < 5:
        week = '%d-%02d' % today.isocalendar()[:2]
        out = [(d, c) for d, c in out if tv.week_key(d) != week]
    return out


def evaluate(daily, bill, today, inception=INCEPTION):
    """State of both alarms at the last completed week and the paper books since inception."""
    daily = completed(daily, today)
    weeks = tv.last_of(daily, tv.week_key)
    months = tv.last_of(daily, lambda d: d[:7])
    if months and months[-1][0][:7] == today.isoformat()[:7]:
        months = months[:-1]                              # the current month is not closed yet
    month_days = [d for d, _ in months]
    monthly = tv.monthly_components(months, bill)
    s50, s200 = tv.averages(daily, 50), tv.averages(daily, 200)

    def state(i):
        day, close = weeks[i]
        j = bisect.bisect_right(month_days, day) - 1
        v2 = monthly[month_days[j]]['V2'] if j >= 0 else True
        above, cross = close > s200[day], s50[day] > s200[day]
        return {'week': day, 'close': close, 'sma50': s50[day], 'sma200': s200[day], 'v2': bool(v2),
                'above200': above, 'golden': cross, 'month': month_days[j] if j >= 0 else None,
                'V6': 0.5 * above + 0.5 * v2, 'V7': 0.5 * cross + 0.5 * v2}

    start = next((i for i, (d, _) in enumerate(weeks) if d >= inception), None)
    books = {v: {'equity': START_EQUITY, 'weeks': []} for v in VARIANTS + ('hold',)}
    if start is not None:
        prev = {v: None for v in books}
        for i in range(start, len(weeks)):
            s = state(i)
            for v, book in books.items():
                pos = 1.0 if v == 'hold' else s[v]
                if i > start:
                    p_day, p_close = weeks[i - 1]
                    p_pos = prev[v]
                    cash = bill.get(p_day[:7], last_bill(bill)) / 100 / 52
                    book['equity'] *= 1 + p_pos * (s['close'] / p_close - 1) + (1 - p_pos) * cash
                if prev[v] is not None and pos != prev[v]:
                    book['equity'] *= 1 - COST * abs(pos - prev[v])
                prev[v] = pos
                book['weeks'].append({'week': s['week'], 'close': s['close'], 'exposure': pos,
                                      'equity': round(book['equity'], 2)})
    current = state(len(weeks) - 1)
    m = month_days.index(current['month']) if current['month'] else None
    if m is not None and m >= 12:
        growth = 1.0
        for k in range(m - 12, m):
            growth *= 1 + bill.get(months[k][0][:7], last_bill(bill)) / 1200
        current['tsmom12'] = (months[m][1] / months[m - 12][1] - 1) * 100
        current['bill12'] = (growth - 1) * 100
        current['sma10_month'] = sum(c for _, c in months[m - 9:m + 1]) / 10
        current['month_close'] = months[m][1]
    current['last_day'] = daily[-1][0]
    return current, books


def last_bill(bill):
    return bill[max(bill)] if bill else 4.0


def changes(previous, current):
    """Plain list of what moved since the previous run."""
    if not previous:
        return []
    out = []
    for key in ('v2', 'above200', 'golden'):
        if key in previous and previous[key] != current[key]:
            out.append({'part': key, 'from': previous[key], 'to': current[key]})
    for v in VARIANTS:
        if v in previous and previous[v] != current[v]:
            out.append({'part': v, 'from': previous[v], 'to': current[v]})
    return out


def gather(offline=False, today=None):
    today = today or datetime.now(timezone.utc).date()
    start = (today - timedelta(days=800)).isoformat()
    sources, bill = {}, tv.load_bill()
    if not offline:
        try:
            bill.update({d[:7]: v for d, v in fred('TB3MS', start)})
            sources['bill'] = 'FRED TB3MS'
        except Exception as error:                              # noqa: BLE001 - a source failure is reported
            sources['bill'] = 'repo snapshot data/h15-monthly.csv (FRED failed: %s)' % type(error).__name__
    else:
        sources['bill'] = 'repo snapshot data/h15-monthly.csv'
    series = {}
    for column, fred_id, _ in INDICES:
        try:
            if offline:
                raise RuntimeError('offline')
            series[column] = fred(fred_id, start)
            sources[column] = 'FRED ' + fred_id
        except Exception as error:                              # noqa: BLE001
            series[column] = tv.load_daily(column, last=today.isoformat())
            sources[column] = 'repo snapshot data/fred-index-daily.csv' + (
                '' if offline else ' (FRED failed: %s)' % type(error).__name__)
    return today, series, bill, sources


def run(out_dir, offline=False, today=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    latest_path = out / 'latest.json'
    previous = json.loads(latest_path.read_text(encoding='utf-8')) if latest_path.exists() else {}
    today, series, bill, sources = gather(offline, today)
    result = {'generated': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'today': today.isoformat(),
              'inception': INCEPTION, 'start_equity': START_EQUITY, 'sources': sources, 'indices': {}}
    log = {'generated': result['generated'], 'indices': {}}
    for column, _, name in INDICES:
        current, books = evaluate(series[column], bill, today)
        before = previous.get('indices', {}).get(column, {}).get('state')
        moved = changes(before, current) if before and before.get('week') != current['week'] else []
        result['indices'][column] = {'name': name, 'state': current, 'changes': moved, 'books': books}
        log['indices'][column] = {'week': current['week'], 'V6': current['V6'], 'V7': current['V7'],
                                  'changes': moved}
    latest_path.write_text(json.dumps(result, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    with (out / 'log.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(log, sort_keys=True) + '\n')
    return result


def summary(result):
    lines = ['| Index | Week | Close | 200-day | 50-day | V2 half | V6 | V7 | Changes |', '|---|---|---|---|---|---|---|---|---|']
    for item in result['indices'].values():
        s = item['state']
        lines.append('| %s | %s | %.1f | %.1f | %.1f | %s | %.0f%% | %.0f%% | %s |' % (
            item['name'], s['week'], s['close'], s['sma200'], s['sma50'], 'in' if s['v2'] else 'out',
            s['V6'] * 100, s['V7'] * 100, ', '.join(c['part'] for c in item['changes']) or '-'))
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--out', default=str(ROOT / 'trend-bot'))
    parser.add_argument('--today', help='YYYY-MM-DD (tests and replays)')
    args = parser.parse_args(argv)
    today = date.fromisoformat(args.today) if args.today else None
    print(summary(run(args.out, offline=args.offline, today=today)))


if __name__ == '__main__':
    main()
