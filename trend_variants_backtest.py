"""Trend-rule variants on the S&P 500 and the Nasdaq: confirmations, weekly checks and the V6 / V7 alarms.

Research only. It follows trend_spx_long_backtest.py with variants asked for one after another on 23-24 Dec 2026:
  - "Revisa semanal con backtest compara con el mes": weekly vs month-end checks;
  - "Si usamos las medidas entre sí como confirmaciones": V1-V3;
  - "si el S&P 500 está debajo de la SMA 200 entonces se sale la mitad y la otra mitad con la confirmación V2": V6;
  - "al salir la mitad al cruce de la muerte, solo volver a entrar al cruce de oro": V7, V8;
  - "entrar cuando el precio cruce los 50 SMA en el mes y salirse a los 200 SMA semana": V9.
Each variant was defined after the results of the previous ones had been seen, so this is a search, not a test fixed
in advance. V6 and V7 are kept only as weekly alarms, by the owner's decision of 24 Dec 2026 ("V6 y V7 ambas como
alarma"): not tested in advance / manual decision. They change no trading rule.

Data: data/fred-index-daily.csv (daily FRED closes: Nasdaq Composite from 1971, S&P 500 for the last 10 years),
data/spx-monthly.json (S&P 500 month-end closes from 1976) and data/h15-monthly.csv (3-month T-bill, 2-year before
1981-09). Price only, no dividends; up to 2026-11-30. Cash earns the T-bill; 0.1% of the position moved.

Monthly components, decided at a month-end close and used from the next week or month:
  tsmom12  12-month return above 12 months of T-bill interest
  sma10    month-end close above the average of the last 10 month-end closes
  tsmom6   6-month return above 6 months of T-bill interest
Variants on month-end data (S&P 500 from 1976, Nasdaq from 1972):
  V1 invested only if tsmom12 and sma10   V2 invested if tsmom12 or sma10   V3 at least two of tsmom12, sma10, tsmom6
Weekly components, at each week's last close (daily averages of 50 and 200 sessions):
  above200  close above the 200-session average
  cross     50-session average above the 200-session average (golden cross; below = death cross)
  V8 half   out when a week closes below the 200-session average; back only after a new golden cross
  V9 half   out when a week closes below the 200-session average; back when a month-end close is above the
            50-session average
Weekly variants: V6 = half above200 + half V2;  V7 = half cross + half V2;  V8, V9 = their half + half V2.
"""
import bisect
import csv
import datetime as dt
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
LAST_DAY = '2026-11-30'
COST = 0.001


def load_bill():
    with open(os.path.join(DATA, 'h15-monthly.csv')) as f:
        rows = csv.DictReader(line for line in f if not line.startswith('#'))
        return {r['month']: float(r['y3m'] or r['y2']) for r in rows if r['y3m'] or r['y2']}


def load_daily(column, last=LAST_DAY):
    with open(os.path.join(DATA, 'fred-index-daily.csv')) as f:
        rows = csv.DictReader(line for line in f if not line.startswith('#'))
        return [(r['date'], float(r[column])) for r in rows if r[column] and r['date'] <= last]


def load_spx_monthly():
    with open(os.path.join(DATA, 'spx-monthly.json')) as f:
        closes = json.load(f)['closes']
    return [(m + '-28', v) for m, v in sorted(closes.items()) if m <= LAST_DAY[:7]]


def last_of(daily, key):
    out = {}
    for day, close in daily:
        out[key(day)] = (day, close)
    return [out[k] for k in sorted(out)]


def week_key(day):
    y, m, d = map(int, day.split('-'))
    return '%d-%02d' % dt.date(y, m, d).isocalendar()[:2]


def averages(daily, n):
    out, total = {}, 0.0
    for i, (day, close) in enumerate(daily):
        total += close
        if i >= n:
            total -= daily[i - n][1]
        if i >= n - 1:
            out[day] = total / n
    return out


def momentum(points, i, lookback, per_year, bill):
    """True if the return over `lookback` periods beats the T-bill over the same periods (True without history)."""
    if i < lookback:
        return True
    growth = 1.0
    for k in range(i - lookback, i):
        growth *= 1 + bill.get(points[k][0][:7], 5.0) / 100 / per_year
    return points[i][1] / points[i - lookback][1] > growth


def above_average(points, i, n):
    if i < n - 1:
        return True
    return points[i][1] > sum(p[1] for p in points[i - n + 1:i + 1]) / n


def monthly_components(months, bill):
    out = {}
    for i, (day, _) in enumerate(months):
        t12, s10, t6 = (momentum(months, i, 12, 12, bill), above_average(months, i, 10),
                        momentum(months, i, 6, 12, bill))
        out[day] = {'tsmom12': t12, 'sma10': s10, 'V1': t12 and s10, 'V2': t12 or s10,
                    'V3': t12 + s10 + t6 >= 2}
    return out


def run(points, positions, per_year, bill, start, end):
    """CAGR %, max drawdown %, share of the position moved per year, from per-period positions in [0, 1]."""
    equity = peak = 1.0
    worst, moved, n, prev = 0.0, 0.0, 0, None
    for i in range(len(points) - 1):
        day, close = points[i]
        if not start <= day <= end:
            continue
        pos = positions[i]
        if prev is not None:
            equity *= 1 - COST * abs(pos - prev)
            moved += abs(pos - prev)
        prev = pos
        cash = bill.get(day[:7], 5.0) / 100 / per_year
        equity *= 1 + pos * (points[i + 1][1] / close - 1) + (1 - pos) * cash
        n += 1
        peak = max(peak, equity)
        worst = min(worst, equity / peak - 1)
    years = n / per_year
    return {'cagr': (equity ** (1 / years) - 1) * 100, 'max_dd': worst * 100, 'moved': moved / years}


def weekly_positions(daily, bill):
    """Per week: the position of every weekly variant, and the components behind them."""
    weeks = last_of(daily, week_key)
    months = last_of(daily, lambda d: d[:7])
    month_days = [d for d, _ in months]
    monthly = monthly_components(months, bill)
    s50, s200 = averages(daily, 50), averages(daily, 200)
    rows = []
    v8 = v9 = True
    v8_prev_cross = True
    for i, (day, close) in enumerate(weeks):
        j = bisect.bisect_right(month_days, day) - 1
        v2 = monthly[month_days[j]]['V2'] if j >= 0 else True
        if day in s200:
            above, cross = close > s200[day], s50[day] > s200[day]
            if v8 and not above:
                v8, v8_prev_cross = False, cross
            elif not v8:
                if cross and not v8_prev_cross:
                    v8 = True
                v8_prev_cross = cross
            month_end = months[j]
            if v9 and not above:
                v9 = False
            elif (not v9 and i > 0 and month_end[0] > weeks[i - 1][0] and month_end[0] in s50
                  and month_end[1] > s50[month_end[0]]):
                v9 = True
        else:
            above = cross = True
        rows.append({'V2': float(v2), 'above200': float(above), 'cross': float(cross),
                     'tsmom52': float(momentum(weeks, i, 52, 52, bill)), 'sma40w': float(above_average(weeks, i, 40)),
                     'V6': 0.5 * above + 0.5 * v2, 'V7': 0.5 * cross + 0.5 * v2,
                     'V8': 0.5 * v8 + 0.5 * v2, 'V9': 0.5 * v9 + 0.5 * v2, 'hold': 1.0})
    return weeks, rows


def table(points, rows, keys, per_year, bill, periods):
    lines = []
    for key in keys:
        positions = [r[key] for r in rows]
        cells = ['%+.1f%% / %.0f%% / %.1f' % (r['cagr'], r['max_dd'], r['moved'])
                 for r in (run(points, positions, per_year, bill, lo, hi) for _, lo, hi in periods)]
        lines.append('| %s | %s |' % (key, ' | '.join(cells)))
    return lines


def status(column, bill, last='2026-12-31'):
    """Latest alarm state from all daily closes in the file (December 2026 included)."""
    daily = load_daily(column, last)
    weeks, rows = weekly_positions(daily, bill)
    s50, s200 = averages(daily, 50), averages(daily, 200)
    day, close = daily[-1]
    return {'day': day, 'close': close, 'sma50': s50[day], 'sma200': s200[day], 'V2': rows[-1]['V2'],
            'V6': rows[-1]['V6'], 'V7': rows[-1]['V7']}


def main():
    bill = load_bill()
    long_periods = (('total', '1972-01-01', LAST_DAY), ('to 1999', '1972-01-01', '1999-12-31'),
                    ('2000-09', '1999-12-25', '2009-12-31'), ('2010-19', '2009-12-25', '2019-12-31'),
                    ('2020-26', '2019-12-25', LAST_DAY))
    head = '| Variant | ' + ' | '.join(p[0] for p in long_periods) + ' |'
    sep = '|---|' + '---|' * len(long_periods)
    print('CAGR / max drawdown / share of the position moved per year.\n')
    for name, months in (('S&P 500, month-end, 1976-2026', load_spx_monthly()),
                         ('Nasdaq Composite, month-end, 1972-2026', last_of(load_daily('nasdaqcom'), lambda d: d[:7]))):
        comp = monthly_components(months, bill)
        rows = [dict({k: float(v) for k, v in comp[d].items()}, hold=1.0) for d, _ in months]
        print('### ' + name + '\n\n' + head + '\n' + sep)
        print('\n'.join(table(months, rows, ('hold', 'tsmom12', 'sma10', 'V1', 'V2', 'V3'), 12, bill, long_periods)))
        print()
    for name, column, periods in (('Nasdaq Composite, weekly, 1972-2026', 'nasdaqcom', long_periods),
                                  ('S&P 500, weekly, 2017-2026', 'sp500', (('2017-26', '2017-12-01', LAST_DAY),))):
        weeks, rows = weekly_positions(load_daily(column), bill)
        print('### ' + name + '\n\n| Variant | ' + ' | '.join(p[0] for p in periods) + ' |\n|---|' + '---|' * len(periods))
        print('\n'.join(table(weeks, rows, ('hold', 'V2', 'tsmom52', 'sma40w', 'above200', 'cross',
                                            'V6', 'V7', 'V8', 'V9'), 52, bill, periods)))
        print()
    for column in ('sp500', 'nasdaqcom'):
        s = status(column, bill)
        print('- %s on %s: close %.1f, 50-day %.1f, 200-day %.1f; V2 half %s, V6 %.0f%% invested, V7 %.0f%% invested' % (
            column, s['day'], s['close'], s['sma50'], s['sma200'], 'in' if s['V2'] else 'out', s['V6'] * 100,
            s['V7'] * 100))


if __name__ == '__main__':
    main()
