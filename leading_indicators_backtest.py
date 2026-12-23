"""Leading indicators backtest: housing, jobless claims, credit spreads, financial conditions and temp help.

Research only (asked 23 Dec 2026 after a market comment on the US housing and labour slowdown: "Backtest de
indicadores adelantados?", then "Sí, calcula los tres" for credit spreads, NFCI and temp help). Nothing here changes
a trading rule.

Data: data/fred-leading-monthly.csv (FRED, monthly means) and data/spx-monthly.json (S&P 500 monthly closes, price
only). Months up to 2026-11; the forming December is not used.

Signals, fixed before the run. Permits, starts and temp help are released about a month later, so the value for
month M counts from the end of M+1. Claims, the Baa spread and the NFCI are weekly or daily and count in the month.
  A  building permits, last 3 months <= -10% vs the same 3 months a year earlier
  B  housing starts, the same
  C  initial jobless claims, last 3 months >= +15% vs a year earlier
  D  A and C together
  E  Baa corporate minus 10-year Treasury spread up >= 1.0 pt vs 6 months earlier
  F  Chicago Fed NFCI above 0 (financial conditions tighter than average)
  G  temporary help employment <= -3% vs a year earlier

Two questions per signal:
  stocks      forward S&P 500 return over 6 and 12 months while on vs off, in 1976-2000 and 2001-2026. It
              "passes" with the rule of macro_signals_backtest.py: same sign, >= 2 pp at 6 months in both periods,
              >= 5 episodes in each.
  recessions  for each NBER recession start since 1970 (inside the signal's data): did the signal fire in the
              12 months before, and how early? An episode is a false alarm if no recession starts within 18 months
              and it does not begin during a recession.
"""
import csv
import os

import macro_signals_backtest as base

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'fred-leading-monthly.csv')
LAST_MONTH = '2026-11'
shift = base.shift


def load():
    with open(DATA) as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith('#')))
    cols = [c for c in rows[0] if c != 'month']
    return {c: {r['month']: float(r[c]) for r in rows if r[c] and r['month'] <= LAST_MONTH} for c in cols}


def change_3m(series, month, years=1):
    now = [series.get(shift(month, k)) for k in range(3)]
    before = [series.get(shift(month, k + 12 * years)) for k in range(3)]
    if None in now + before:
        return None
    return (sum(now) / sum(before) - 1) * 100


def build(d):
    months = sorted(d['recession'])

    def make(test):
        return {m: v for m in months if (v := test(m)) is not None}

    def below(series, limit, lag):
        return lambda m: None if (x := change_3m(series, shift(m, lag))) is None else x <= limit

    signals = {
        'A Building permits -10% y/y': make(below(d['permits'], -10, 1)),
        'B Housing starts -10% y/y': make(below(d['starts'], -10, 1)),
        'C Initial claims +15% y/y': make(lambda m: None if (x := change_3m(d['initial_claims'], m)) is None
                                          else x >= 15),
    }
    a, c = signals['A Building permits -10% y/y'], signals['C Initial claims +15% y/y']
    signals['D Permits and claims together'] = {m: a[m] and c[m] for m in months if m in a and m in c}
    baa = d['baa_10y']
    signals['E Baa spread +1 pt in 6 months'] = make(
        lambda m: baa[m] - baa[shift(m, 6)] >= 1.0 if m in baa and shift(m, 6) in baa else None)
    signals['F NFCI above 0'] = make(lambda m: d['nfci'][m] > 0 if m in d['nfci'] else None)
    temp = d['temp_help']

    def temp_signal(m):
        p = shift(m)
        return temp[p] / temp[shift(p, 12)] - 1 <= -0.03 if p in temp and shift(p, 12) in temp else None

    signals['G Temp help -3% y/y'] = make(temp_signal)
    return signals


def episodes(signal):
    return [m for m, v in sorted(signal.items()) if v and not signal.get(shift(m), False)]


def recession_starts(recession, start='1970-01'):
    return [m for m in sorted(recession) if m >= start and recession[m] == 1 and recession.get(shift(m)) == 0]


def recession_record(signal, recession):
    """Lead in months before each recession start (None = no warning), and the false alarms."""
    first = min(signal)
    starts = [r for r in recession_starts(recession) if shift(r, 12) >= first]
    leads = {}
    for r in starts:
        fired = [k for k in range(13) if signal.get(shift(r, k))]
        leads[r] = max(fired) if fired else None
    all_starts = recession_starts(recession, '1900-01')
    false = [m for m in episodes(signal) if not recession.get(m)
             and not any(shift(m, -k) in all_starts for k in range(19))
             and shift(m, -18) <= LAST_MONTH]
    open_now = [m for m in episodes(signal) if shift(m, -18) > LAST_MONTH]
    return leads, false, open_now


def main():
    d = load()
    spx, months, _, _ = base.build()
    pct = lambda x: '–' if x is None else '%+.1f%%' % x
    signals = build(d)
    print('| Signal | now | period | months on | episodes | 6m on / off | 12m on / off | 6m losses on / off | stocks pass |')
    print('|---|---|---|---|---|---|---|---|---|')
    for name, sig in signals.items():
        stock = {m: v for m, v in sig.items() if m in spx}
        res = [base.evaluate(spx, months, stock, lo, hi) for _, lo, hi in base.PERIODS]
        ok = 'yes' if base.passes(res) else 'no'
        last = max(sig)
        for (label, _, _), (stats, ep) in zip(base.PERIODS, res):
            if not stats[6][0]:
                continue
            print('| %s | %s | %s | %d | %d | %s / %s | %s / %s | %s / %s | %s |' % (
                name, ('on' if sig[last] else 'off') + ' (' + last + ')', label, stats[6][0], ep,
                pct(stats[6][1]), pct(stats[6][2]), pct(stats[12][1]), pct(stats[12][2]),
                pct(stats[6][3]), pct(stats[6][4]), ok))
    print()
    print('| Signal | recessions warned (lead) | episodes | false alarms | still open |')
    print('|---|---|---|---|---|')
    for name, sig in signals.items():
        leads, false, open_now = recession_record(sig, d['recession'])
        warned = sum(v is not None for v in leads.values())
        detail = ', '.join('%s %s' % (r[:4], 'no' if v is None else '%dm' % v) for r, v in leads.items())
        print('| %s | %d of %d (%s) | %d | %d (%s) | %s |' % (
            name, warned, len(leads), detail, len(episodes(sig)), len(false),
            ', '.join(m[:4] for m in false) or '–', ', '.join(open_now) or '–'))
    print()
    print('Latest: permits %+.1f%%, starts %+.1f%%, claims %+.1f%% (3m y/y); Baa spread %.2f (6m change %+.2f); '
          'NFCI %.2f; temp help %+.1f%% y/y' % (
              change_3m(d['permits'], LAST_MONTH), change_3m(d['starts'], LAST_MONTH),
              change_3m(d['initial_claims'], LAST_MONTH), d['baa_10y'][LAST_MONTH],
              d['baa_10y'][LAST_MONTH] - d['baa_10y'][shift(LAST_MONTH, 6)], d['nfci'][LAST_MONTH],
              (d['temp_help'][LAST_MONTH] / d['temp_help'][shift(LAST_MONTH, 12)] - 1) * 100))


if __name__ == '__main__':
    main()
