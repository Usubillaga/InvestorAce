"""Macro signals backtest: six US macro and market signals against the S&P 500 months ahead.

Research only (asked 23 Dec 2026: "Welche Backtests kannst du heute noch machen?" -> "Alle"). Nothing here changes
macro.py, the macro lights or a trading rule.

Data (all monthly, by reference month, in data/):
  spx-monthly.json                 S&P 500 monthly closes, price only; the forming month (2026-12) is never used
  h15-monthly.csv                  Fed H.15 month-end Treasury yields (10y from 1976-06)
  us-macro-monthly.csv             CPI inflation YoY and unemployment rate (revised values)
  global-proxies-monthly.csv       WTI crude and COMEX copper month-end closes
  us-sentiment-orders-monthly.csv  Michigan consumer sentiment (FRED UMCSENT) and durable goods orders (FRED DGORDER)

Signals, read at a month-end close; forward S&P 500 return over 3/6/12 months from that close:
  1  stage 3   close below a rising 10-month average (about 40 weeks; slope vs one month earlier)
  1b stage 4   close below a falling 10-month average
  2  CPI YoY >= 3% and 10-year yield >= 5%
  3  Sahm-type rule: 3-month mean unemployment >= 0.5 pp above its low of the prior 12 months
  4a Michigan sentiment down >= 5 points in one month
  4b Michigan sentiment below 60
  5  durable goods orders, last 3 months below the same 3 months a year earlier
  6  copper/oil price ratio lower than 6 months earlier
CPI, unemployment and durable goods are released about a month later, so the value for month M counts from the end
of M+1. A missing month in those series (e.g. no October 2025 report after the shutdown) repeats the previous value.
Revised data, not first prints: the macro signals look slightly better than they would have in real time.

A signal "passes" only if, in both 1976-2000 and 2001-2026, the 6-month return while on differs from the return
while off in the same direction by at least 2 pp, with at least 5 separate episodes in each period. With 8
variants tested on one sample, one of them passing by chance is not unlikely.

Run: python macro_signals_backtest.py  (prints the tables used in research/macro-signals-backtest-2026-12-23.md)
"""
import csv
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
LAST_MONTH = '2026-11'
PERIODS = (('1976-2000', '1976-01', '2000-12'), ('2001-2026', '2001-01', '2026-12'))


def shift(month, k=1):
    """Month string k months earlier (k may be negative)."""
    t = int(month[:4]) * 12 + int(month[5:]) - 1 - k
    return '%04d-%02d' % (t // 12, t % 12 + 1)


def _rows(name):
    with open(os.path.join(DATA, name)) as f:
        return list(csv.DictReader(line for line in f if not line.startswith('#')))


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def column(rows, col, key='month'):
    return {r[key][:7]: v for r in rows if (v := _num(r.get(col))) is not None}


def filled(series, start, end):
    """Monthly series with gaps filled by the previous value."""
    out, last, m = {}, None, start
    while m <= end:
        last = series.get(m, last)
        if last is not None:
            out[m] = last
        m = shift(m, -1)
    return out


def stages(closes, months):
    """Weinstein stage per month from a 10-month average and its change vs one month earlier."""
    out = {}
    for i in range(10, len(months)):
        avg = sum(closes[months[j]] for j in range(i - 9, i + 1)) / 10
        before = sum(closes[months[j]] for j in range(i - 10, i)) / 10
        up, above = avg > before, closes[months[i]] > avg
        out[months[i]] = (2 if up else 1) if above else (3 if up else 4)
    return out


def sahm(unemployment, month):
    def mean3(m):
        v = [unemployment.get(shift(m, k)) for k in range(3)]
        return None if None in v else sum(v) / 3
    now = mean3(month)
    lows = [mean3(shift(month, k)) for k in range(1, 13)]
    if now is None or None in lows:
        return None
    return now - min(lows) >= 0.5


def build():
    spx = {k: v for k, v in json.load(open(os.path.join(DATA, 'spx-monthly.json')))['closes'].items()
           if k <= LAST_MONTH}
    months = sorted(spx)
    h15 = _rows('h15-monthly.csv')
    y10 = column(h15, 'y10')
    macro = _rows('us-macro-monthly.csv')
    cpi = filled(column(macro, 'cpi_yoy'), '1975-01', LAST_MONTH)
    unemp = filled(column(macro, 'unemployment'), '1975-01', LAST_MONTH)
    proxies = _rows('global-proxies-monthly.csv')
    wti, copper = column(proxies, 'wti'), column(proxies, 'copper')
    so = _rows('us-sentiment-orders-monthly.csv')
    sent, orders = column(so, 'umcsent'), column(so, 'dgorder')

    st = stages(spx, months)
    signals = {
        '1 Stage 3 (below a rising 10-month average)': {m: st[m] == 3 for m in st},
        '1b Stage 4 (below a falling 10-month average)': {m: st[m] == 4 for m in st},
        '2 CPI >= 3% and 10y >= 5%': {m: cpi[shift(m)] >= 3 and y10[m] >= 5
                                      for m in months if shift(m) in cpi and m in y10},
        '3 Sahm-type rule': {m: v for m in months if (v := sahm(unemp, shift(m))) is not None},
        '4a Michigan sentiment -5 pts in a month': {m: sent[m] - sent[shift(m)] <= -5
                                                    for m in months if m in sent and shift(m) in sent},
        '4b Michigan sentiment below 60': {m: sent[m] < 60 for m in months if m in sent},
    }

    def durable(m):
        p = shift(m)
        a = [orders.get(shift(p, k)) for k in range(3)]
        b = [orders.get(shift(p, k + 12)) for k in range(3)]
        return None if None in a + b else sum(a) < sum(b)

    def copper_oil(m):
        b = shift(m, 6)
        if any(x not in s for x in (m, b) for s in (copper, wti)) or min(wti[m], wti[b]) <= 0:
            return None
        return copper[m] / wti[m] < copper[b] / wti[b]

    signals['5 Durable goods orders 3m below a year earlier'] = {
        m: v for m in months if (v := durable(m)) is not None}
    signals['6 Copper/oil ratio below 6 months earlier'] = {
        m: v for m in months if (v := copper_oil(m)) is not None}
    return spx, months, st, signals


def forward(spx, months, month, horizon):
    i = months.index(month)
    return spx[months[i + horizon]] / spx[month] - 1 if i + horizon < len(months) else None


def evaluate(spx, months, signal, lo, hi):
    """Per horizon: (months on, mean on %, mean off %, share of losses on %, share of losses off %), episodes."""
    out = {}
    for h in (3, 6, 12):
        on = [f for m, v in signal.items() if v and lo <= m <= hi
              and (f := forward(spx, months, m, h)) is not None]
        off = [f for m, v in signal.items() if not v and lo <= m <= hi
               and (f := forward(spx, months, m, h)) is not None]
        mean = lambda x: sum(x) / len(x) * 100 if x else None
        neg = lambda x: sum(f < 0 for f in x) / len(x) * 100 if x else None
        out[h] = (len(on), mean(on), mean(off), neg(on), neg(off))
    episodes = sum(1 for m, v in signal.items() if v and lo <= m <= hi and not signal.get(shift(m), False))
    return out, episodes


def passes(results):
    diffs = []
    for stats, episodes in results:
        _, on, off, _, _ = stats[6]
        if on is None or off is None or episodes < 5:
            return False
        diffs.append(on - off)
    return all(d <= -2 for d in diffs) or all(d >= 2 for d in diffs)


def transitions(st, months, lo, hi, horizon=3):
    counts = {}
    for m, s in st.items():
        i = months.index(m)
        if s == 3 and lo <= m <= hi and i + horizon < len(months):
            nxt = st[months[i + horizon]]
            counts[nxt] = counts.get(nxt, 0) + 1
    return counts


def main():
    spx, months, st, signals = build()
    pct = lambda x: '–' if x is None else '%+.1f%%' % x
    print('| Signal | now | period | months on | episodes | 3m on / off | 6m on / off | 12m on / off '
          '| 6m losses on / off | passes |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for name, sig in signals.items():
        last = max(sig)
        res = [evaluate(spx, months, sig, lo, hi) for _, lo, hi in PERIODS]
        ok = 'yes' if passes(res) else 'no'
        for (label, _, _), (stats, ep) in zip(PERIODS, res):
            n = stats[6][0]
            cells = ' | '.join('%s / %s' % (pct(stats[h][1]), pct(stats[h][2])) for h in (3, 6, 12))
            print('| %s | %s | %s | %d | %d | %s | %s / %s | %s |' % (
                name, ('on' if sig[last] else 'off') + ' (' + last + ')', label, n, ep, cells,
                pct(stats[6][3]), pct(stats[6][4]), ok))
    print()
    print('Stage 3 -> stage 3 months later:')
    for label, lo, hi in PERIODS + (('1976-2026', '1976-01', '2026-12'),):
        c = transitions(st, months, lo, hi)
        n = sum(c.values())
        print('  %s: %d months, %s' % (label, n, ', '.join('stage %d %d%%' % (k, round(v * 100 / n))
                                                       for k, v in sorted(c.items()))))
    print('Stage, last 6 months:', ', '.join('%s %d' % (m, st[m]) for m in months[-6:]))


if __name__ == '__main__':
    main()
