"""Trend following on the S&P 500 since 1976: 12-month momentum vs T-bill and the 10-month average.

Research only (asked 23 Dec 2026: "gibt es einen Algorithmus, um die Bewegungen vorherzusagen", then "Ja,
Trendfolge-Backtest mit tsmom rechnen"). It extends tsmom_backtest.py, which starts in 2000 on dividend-adjusted ETF
prices, back to 1976 with the same two rules. Nothing here changes a trading rule.

Data: data/spx-monthly.json (S&P 500 month-end closes, PRICE ONLY) and data/h15-monthly.csv (3-month T-bill yield,
2-year yield before 1981-09). Months up to 2026-11.

Rules, the same as tsmom_backtest.py, checked at each month-end close and held for the next month:
  tsmom12  hold the S&P 500 if its 12-month return beats 12 months of T-bill interest, else cash
  sma10    hold the S&P 500 if its month-end close is above the average of the last 10 month-end closes, else cash
Cash earns the T-bill yield / 12 per month; 0.1% per switch.

Biases, both in favour of the trend rules:
  - no dividends. Buy and hold misses them every month; the rules miss them only while invested and earn the
    T-bill instead, so their edge is overstated by about the dividend yield times the share of months in cash
    (about 0.7 pp a year since 1976);
  - month-end closes hide drawdowns inside a month.
"""
import csv
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
LAST_MONTH = '2026-11'
COST = 0.001
RULES = ('buy_hold', 'tsmom12', 'sma10')
PERIODS = (('1976-2026', '1976-07', LAST_MONTH), ('1976-1999', '1976-07', '1999-12'),
           ('2000-2009', '1999-12', '2009-12'), ('2010-2019', '2009-12', '2019-12'),
           ('2020-2026', '2019-12', LAST_MONTH))


def load():
    with open(os.path.join(DATA, 'spx-monthly.json')) as f:
        spx = {k: v for k, v in json.load(f)['closes'].items() if k <= LAST_MONTH}
    with open(os.path.join(DATA, 'h15-monthly.csv')) as f:
        rows = csv.DictReader(line for line in f if not line.startswith('#'))
        bill = {r['month']: float(r['y3m'] or r['y2']) for r in rows if r['y3m'] or r['y2']}
    return spx, bill


def signal(rule, closes, bill, i, months):
    """1 = hold the index next month, 0 = cash. Without enough price or T-bill history the rules hold, like buy
    and hold."""
    if rule == 'buy_hold':
        return 1
    if rule == 'sma10':
        if i < 9:
            return 1
        return int(closes[months[i]] > sum(closes[months[k]] for k in range(i - 9, i + 1)) / 10)
    if i < 12 or any(months[k] not in bill for k in range(i - 12, i)):
        return 1
    cash = 1.0
    for k in range(i - 12, i):
        cash *= 1 + bill[months[k]] / 1200
    return int(closes[months[i]] / closes[months[i - 12]] > cash)


def run(rule, closes, bill, start, end):
    """CAGR %, max drawdown % (month-end), switches per year, share of months invested %."""
    months = sorted(closes)
    span = [m for m in months if start <= m <= end]
    equity = peak = 1.0
    worst, switches, invested, pos = 0.0, 0, 0, None
    for m in span[:-1]:
        i = months.index(m)
        s = signal(rule, closes, bill, i, months)
        if pos is not None and s != pos:
            equity *= 1 - COST
            switches += 1
        pos = s
        r = closes[months[i + 1]] / closes[m] - 1 if s else bill[m] / 1200
        equity *= 1 + r
        invested += s
        peak = max(peak, equity)
        worst = min(worst, equity / peak - 1)
    years = (len(span) - 1) / 12
    return {'cagr': (equity ** (1 / years) - 1) * 100, 'max_dd': worst * 100,
            'switches_per_year': switches / years, 'invested': invested / (len(span) - 1) * 100}


def current(closes, bill):
    months = sorted(closes)
    i = len(months) - 1
    avg = sum(closes[months[k]] for k in range(i - 9, i + 1)) / 10
    return {'month': months[i], 'close': closes[months[i]], 'sma10': avg,
            'return_12m': (closes[months[i]] / closes[months[i - 12]] - 1) * 100,
            'tsmom12': signal('tsmom12', closes, bill, i, months), 'sma10_signal': signal('sma10', closes, bill, i, months)}


def main():
    closes, bill = load()
    print('| Period | Buy and hold | 12-month momentum vs T-bill | Above the 10-month average |')
    print('|---|---|---|---|')
    for label, start, end in PERIODS:
        cells = []
        for rule in RULES:
            r = run(rule, closes, bill, start, end)
            cells.append('%+.1f%% a year, max %.1f%%%s' % (
                r['cagr'], r['max_dd'],
                '' if rule == 'buy_hold' else ', %.1f switches a year, %.0f%% invested' % (
                    r['switches_per_year'], r['invested'])))
        print('| %s | %s |' % (label, ' | '.join(cells)))
    c = current(closes, bill)
    print()
    print('Latest (%s): S&P 500 %.2f, 10-month average %.2f -> sma10 %s; 12-month return %+.1f%% -> tsmom12 %s' % (
        c['month'], c['close'], c['sma10'], 'invested' if c['sma10_signal'] else 'cash', c['return_12m'],
        'invested' if c['tsmom12'] else 'cash'))


if __name__ == '__main__':
    main()
