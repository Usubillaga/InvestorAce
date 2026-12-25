"""Bollinger squeeze backtest on US indices: does a squeeze come before a bigger move, or a move in one direction?

Research only (asked 23 Dec 2026 after a sponsored post said SNDK "could be gearing up for a big move" because its
Bollinger Bands were the tightest since April: "Ja, Squeeze-Backtest ... Jetzt rechnen", "Leg den Index-Squeeze auch
in die Studie"). Nothing here changes a trading rule.

Data: data/fred-index-daily.csv, daily closes from FRED (Nasdaq Composite from 1971, Nasdaq-100 from 1986, S&P 500
and Dow Jones for the last 10 years only). Single stocks (SNDK, index leaders) are a separate run on TradingView data.

Rules, fixed before the run:
  squeeze   the 20-day Bollinger bandwidth (4 x standard deviation / 20-day average) is below its minimum of the
            120 trading days before; a new event needs at least 20 trading days since the last one
  outcome   index return over the next 50 trading days (about 10 weeks), compared with all other days
  stage     at the event: close vs the 200-day average (about 40 weeks) and that average vs 20 days earlier
  halves    each index's history split at its middle date
  passes    volatility: mean absolute move after a squeeze >= 1.25x the other days, in both halves;
            direction: share of rises differs from the other days by >= 10 pp in the same direction in both halves

Run: python bollinger_squeeze_backtest.py
"""
import csv
import os
import statistics

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'fred-index-daily.csv')
INDICES = (('nasdaqcom', 'Nasdaq Composite'), ('nasdaq100', 'Nasdaq-100'), ('sp500', 'S&P 500'), ('djia', 'Dow Jones'))
WINDOW, LOOKBACK, COOLDOWN, HORIZON = 20, 120, 20, 50


def load(column):
    with open(DATA) as f:
        rows = csv.DictReader(line for line in f if not line.startswith('#'))
        return [(r['date'], float(r[column])) for r in rows if r[column]]


def bandwidth(closes):
    out = [None] * len(closes)
    for i in range(WINDOW - 1, len(closes)):
        w = closes[i - WINDOW + 1:i + 1]
        out[i] = 4 * statistics.pstdev(w) / (sum(w) / WINDOW)
    return out


def squeezes(bw):
    events, last = [], None
    for i in range(WINDOW - 1 + LOOKBACK, len(bw)):
        if bw[i] < min(bw[i - LOOKBACK:i]) and (last is None or i - last >= COOLDOWN):
            events.append(i)
            last = i
    return events


def stage(closes, i, length=200, slope=20):
    if i < length - 1 + slope:
        return None
    ma = sum(closes[i - length + 1:i + 1]) / length
    before = sum(closes[i - slope - length + 1:i - slope + 1]) / length
    up = ma > before
    return (2 if up else 1) if closes[i] > ma else (3 if up else 4)


def summary(returns):
    if not returns:
        return None
    return {'n': len(returns), 'mean': statistics.mean(returns) * 100,
            'abs': statistics.mean(abs(r) for r in returns) * 100,
            'up': sum(r > 0 for r in returns) / len(returns) * 100,
            'max': max(returns) * 100, 'min': min(returns) * 100}


def analyse(series):
    dates = [d for d, _ in series]
    closes = [c for _, c in series]
    events = set(squeezes(bandwidth(closes)))
    middle = dates[len(dates) // 2]
    rows = [(dates[i], i in events, closes[i + HORIZON] / closes[i] - 1, stage(closes, i))
            for i in range(WINDOW - 1 + LOOKBACK, len(closes) - HORIZON)]
    halves = []
    for first in (True, False):
        part = [r for r in rows if (r[0] < middle) == first]
        halves.append((summary([r[2] for r in part if r[1]]), summary([r[2] for r in part if not r[1]])))
    volatility = all(s and s['abs'] >= 1.25 * b['abs'] for s, b in halves)
    diffs = [s['up'] - b['up'] for s, b in halves if s]
    direction = len(diffs) == 2 and (all(d >= 10 for d in diffs) or all(d <= -10 for d in diffs))
    by_stage = {k: summary([r[2] for r in rows if r[1] and r[3] == k]) for k in (1, 2, 3, 4)}
    return {'from': dates[0], 'to': dates[-1], 'middle': middle, 'events': len(events), 'halves': halves,
            'volatility': volatility, 'direction': direction, 'by_stage': by_stage}


def main():
    pct = lambda x: '%+.1f%%' % x
    print('| Index | data | events | half | after squeeze: mean / abs move / rises | other days: mean / abs move / rises '
          '| abs move ratio | rises diff |')
    print('|---|---|---|---|---|---|---|---|')
    results = {}
    for column, name in INDICES:
        r = results[name] = analyse(load(column))
        for k, (s, b) in enumerate(r['halves']):
            print('| %s | %s to %s | %d | %s | %s / %.1f%% / %.0f%% | %s / %.1f%% / %.0f%% | x%.2f | %+.0f pp |' % (
                name, r['from'][:4], r['to'][:4], s['n'], ('before ', 'from ')[k] + r['middle'],
                pct(s['mean']), s['abs'], s['up'], pct(b['mean']), b['abs'], b['up'], s['abs'] / b['abs'],
                s['up'] - b['up']))
    print()
    for name, r in results.items():
        print('- %s: volatility passes: %s; direction passes: %s; by stage: %s' % (
            name, 'yes' if r['volatility'] else 'no', 'yes' if r['direction'] else 'no',
            ', '.join('stage %d n=%d mean %s rises %.0f%%' % (k, s['n'], pct(s['mean']), s['up'])
                      for k, s in r['by_stage'].items() if s)))


if __name__ == '__main__':
    main()
