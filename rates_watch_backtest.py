"""Rates watch backtest: do Treasury-yield alarms warn of weak S&P 500 months ahead?

Research only (asked 23 Dec 2026: "comprueba tus suposiciones con un backtest para ver si mejoras al vigilante").
Nothing here changes macro.py or a trading rule; a watch built on it would only log.

Data (in data/, fetched 2026-12-12): h15-monthly.csv (Fed H.15 month-end yields: 3m from 1981-09, 2y/5y/10y from
1976-06) and spx-monthly.json (S&P 500 monthly closes, price only, no dividends). The last month is still forming
and never used.

Each alarm is read at a month-end close and only acts from the next month (no look-ahead). For every alarm:
  months on, forward S&P 500 return over 3/6/12 months while on vs off, share of 6-month losses,
  share of months followed by a 15% drop within 12 months, and a switch test: S&P 500 when off, 3-month
  T-bill yield when on (2y yield before 1981-09). Compared with buy and hold: CAGR and max drawdown.
Out of sample: the threshold grid is chosen on 1976-2000 only and then judged on 2001-2026.
A rule "improves the watch" only if, in 2001-2026, its alarm months have lower 6-month returns than other months
AND the switch keeps at least buy-and-hold CAGR minus 0.5 pp while cutting max drawdown by at least 1 pp.

Cross with inflation and recession (asked 23 Dec 2026: "cruzalo con la curva de inflacion y los factores de
recesion"): data/us-macro-monthly.csv holds US CPI inflation YoY and the unemployment rate by reference month
(TradingView ECONOMICS:USIRYY / USUR, latest revised values). They are used with a one-month lag: the value for
month M only counts from the end of month M+1 (release about two weeks after the month). Revised data, not the
first prints, so the recession and inflation filters look slightly better than they would have in real time.
  inflation rising  CPI YoY up more than 0.5 pp over 6 months;  inflation high  CPI YoY >= 3%
  real 5y yield     5y yield minus CPI YoY
  Sahm-type rule    3-month mean unemployment >= 0.5 pp above its low of the prior 12 months

Growth regime (asked 23 Dec 2026: good global growth outlook + falling oil/raw materials = risk-on, "lo que paso
entre 2022 y 2024"): UN/UNDP forecast vintages cannot be fetched here, so growth is proxied by the OECD composite
leading indicator for the US (data/global-proxies-monthly.csv, used with a two-month publication lag; revised data,
so it looks better than it was in real time). Disinflation = WTI or CPI YoY lower than six months earlier.
Oil data start 1985, so the split for this section is 1985-08..2000-12 / 2001-01..2026-11.

Global breadth and ISM (asked 23 Dec 2026): share of OECD leading indicators (US, China from 1992, Germany, Japan,
UK; two-month lag) that rose over three months, from data/oecd-breadth-monthly.csv, and the US ISM manufacturing
PMI (one-month lag; revised only for seasonal factors, so the most real-time-honest series here).

Usage: python rates_watch_backtest.py [--out research/rates-watch-backtest-<date>.md]
"""
import argparse
import csv
import math
from pathlib import Path

import numpy as np

import yield_curve_study as ycs

ROOT = Path(__file__).resolve().parent
SPLIT = '2000-12'
DROP = -0.15


def frame():
    y, c = ycs.load_yields(), ycs.load_spx()
    months = [m for m in sorted(c) if m in y and 'y10' in y[m] and 'y5' in y[m]][:-1]  # drop forming month
    get = lambda k: np.array([y[m].get(k, np.nan) for m in months], dtype=float)
    d = dict(m=months, c=np.array([c[m] for m in months], dtype=float), y10=get('y10'), y5=get('y5'),
             y2=get('y2'), y3m=get('y3m'))
    d.update(macro(months))
    return d


def macro(months, path=ROOT / 'data' / 'us-macro-monthly.csv'):
    """CPI YoY and unemployment known at each month-end (one-month publication lag), plus derived series."""
    raw = {}
    for row in csv.DictReader(ln for ln in Path(path).read_text().splitlines() if not ln.startswith('#')):
        raw[row['month']] = (float(row['cpi_yoy']) if row['cpi_yoy'] else np.nan,
                             float(row['unemployment']) if row['unemployment'] else np.nan)
    keys = sorted(raw)

    def known(m, k):
        """Latest value of field k for a reference month <= m minus one month."""
        y, mo = int(m[:4]), int(m[5:7]) - 1
        if mo == 0:
            y, mo = y - 1, 12
        ref = f'{y}-{mo:02d}'
        for key in reversed([x for x in keys if x <= ref]):
            if not np.isnan(raw[key][k]):
                return raw[key][k]
        return np.nan
    cpi = np.array([known(m, 0) for m in months])
    ur = np.array([known(m, 1) for m in months])
    ur3 = np.array([np.nanmean(ur[max(0, i - 2):i + 1]) for i in range(len(ur))])
    sahm = np.array([ur3[i] - np.nanmin(ur3[i - 12:i]) if i >= 12 else np.nan for i in range(len(ur))])
    return dict(cpi=cpi, ur=ur, sahm=sahm)


def chg(a, k):
    out = np.full(len(a), np.nan)
    out[k:] = a[k:] - a[:-k]
    return out


def rules(d):
    y10, y5 = d['y10'], d['y5']
    d3, d12, d3_5 = chg(y10, 3), chg(y10, 12), chg(y5, 3)
    short = np.where(np.isnan(d['y3m']), d['y2'], d['y3m'])
    inv = y10 - short < 0
    return {
        'A level>=5 & 3m rise>=0.75 (proposal)': (y10 >= 5) & (d3 >= 0.75),
        'B level>=5 only': y10 >= 5,
        'C 3m rise>=0.75 only': d3 >= 0.75,
        'D 12m rise>1.0': d12 > 1.0,
        'E 5y 3m rise>=0.75': d3_5 >= 0.75,
        'F curve 10y-3m inverted': inv,
        'G A or F': ((y10 >= 5) & (d3 >= 0.75)) | inv,
    }


def proxies(months, path=ROOT / 'data' / 'global-proxies-monthly.csv', cli_lag=2):
    """WTI and copper month-end closes (known at month-end) and the US OECD CLI known with a publication lag."""
    raw = {r['month']: r for r in
           csv.DictReader(ln for ln in Path(path).read_text().splitlines() if not ln.startswith('#'))}

    def ser(k, lag=0):
        out = []
        for i in range(len(months)):
            v = raw.get(months[i - lag], {}).get(k, '') if i >= lag else ''
            out.append(float(v) if v else np.nan)
        return np.array(out)
    return dict(wti=ser('wti'), copper=ser('copper'), cli=ser('us_cli', cli_lag))


def growth(d):
    """Risk-on = growth outlook improving and disinflation; plus the parts and the opposite regime."""
    p = proxies(d['m'])
    with np.errstate(invalid='ignore'):
        up = chg(p['cli'], 3) > 0
        oil_dn = chg(np.log(p['wti']), 6) < 0
        cpi_dn = chg(d['cpi'], 6) < 0
        cu_up = chg(np.log(p['copper']), 6) > 0
    return {
        'growth up (CLI rising 3m)': up,
        'oil down 6m': oil_dn,
        'CPI down 6m': cpi_dn,
        'copper up 6m': cu_up,
        'RISK-ON growth up & oil down': up & oil_dn,
        'RISK-ON growth up & (oil or CPI down)': up & (oil_dn | cpi_dn),
        'growth up & CPI up': up & ~cpi_dn,
        'RISK-OFF growth down & CPI up': ~up & ~cpi_dn,
    }


def breadth(d, path=ROOT / 'data' / 'oecd-breadth-monthly.csv'):
    """Global CLI breadth (share of countries with a rising CLI, needs >= 4) and the ISM, publication-lagged."""
    m = d['m']
    raw = {r['month']: r for r in
           csv.DictReader(ln for ln in Path(path).read_text().splitlines() if not ln.startswith('#'))}

    def ser(k, lag):
        return np.array([float(raw.get(m[i - lag], {}).get(k, '') or 'nan') if i >= lag else np.nan
                         for i in range(len(m))])
    clis = [ser(f'{c}_cli', 2) for c in ('cn', 'de', 'jp', 'gb')] + [proxies(m)['cli']]
    with np.errstate(invalid='ignore'):
        up = np.array([np.where(np.isnan(chg(v, 3)), np.nan, chg(v, 3) > 0) for v in clis], dtype=float)
        n = np.sum(~np.isnan(up), axis=0)
        br = np.where(n >= 4, np.nansum(up, axis=0) / np.maximum(n, 1), np.nan)
    return br, ser('ism', 1)


def breadth_rules(d):
    br, ism = breadth(d)
    gr = growth(d)
    dis = gr['oil down 6m'] | gr['CPI down 6m']
    with np.errstate(invalid='ignore'):
        return {
            'breadth >= 60%': br >= 0.6,
            'breadth <= 40%': br <= 0.4,
            'breadth rising 3m': chg(br, 3) > 0,
            'ISM > 50': ism > 50,
            'ISM < 50 & falling 3m': (ism < 50) & (chg(ism, 3) < 0),
            'ISM rising 3m': chg(ism, 3) > 0,
            'US CLI up & disinflation (previous)': gr['RISK-ON growth up & (oil or CPI down)'],
            'breadth >= 60% & disinflation': (br >= 0.6) & dis,
            'ISM rising & disinflation': (chg(ism, 3) > 0) & dis,
            'breadth <= 40% & ISM < 50': (br <= 0.4) & (ism < 50),
        }


def cross(d):
    """The 5y rule (E) crossed with inflation and recession filters, and those filters alone."""
    e = chg(d['y5'], 3) >= 0.75
    up = chg(d['cpi'], 6) > 0.5
    high = d['cpi'] >= 3
    real = d['y5'] - d['cpi']
    sahm = d['sahm'] >= 0.5
    return {
        'E 5y 3m rise>=0.75': e,
        'I1 inflation rising (CPI +0.5pp in 6m)': up,
        'I2 inflation high (CPI>=3%)': high,
        'E & inflation rising': e & up,
        'E & inflation not rising': e & ~up,
        'E & inflation high': e & high,
        'E & real 5y yield >= 2%': e & (real >= 2),
        'R Sahm-type rule (unemployment +0.5pp)': sahm,
        'E or Sahm': e | sahm,
    }


def grid(d):
    """Level x speed thresholds for the in-sample search."""
    y10, d3 = d['y10'], chg(d['y10'], 3)
    out = {}
    for lvl in (0, 3, 4, 4.5, 5, 6):
        for sp in (0.25, 0.5, 0.75, 1.0):
            out[f'level>={lvl} & 3m rise>={sp}'] = (y10 >= lvl) & (d3 >= sp)
    return out


def fwd(c, i, h):
    return c[i + h] / c[i] - 1 if i + h < len(c) else np.nan


def stats(d, sig, lo, hi):
    """Alarm statistics for signal months whose month falls in [lo, hi]."""
    m, c = d['m'], d['c']
    idx = [i for i in range(len(m)) if lo <= m[i] <= hi]
    on = [i for i in idx if sig[i]]
    off = [i for i in idx if not sig[i]]

    def mean(ix, h):
        v = [fwd(c, i, h) for i in ix]
        v = [x for x in v if not np.isnan(x)]
        return (float(np.mean(v)) if v else np.nan), len(v)

    def drop12(ix):
        v = []
        for i in ix:
            if i + 12 < len(c):
                v.append(c[i + 1:i + 13].min() / c[i] - 1 <= DROP)
        return float(np.mean(v)) if v else np.nan

    def neg6(ix):
        v = [fwd(c, i, 6) < 0 for i in ix if i + 6 < len(c)]
        return float(np.mean(v)) if v else np.nan
    r = dict(months=len(idx), on=len(on))
    for h in (3, 6, 12):
        r[f'on{h}'], _ = mean(on, h)
        r[f'off{h}'], _ = mean(off, h)
    r['neg6_on'], r['neg6_off'] = neg6(on), neg6(off)
    r['drop_on'], r['drop_off'] = drop12(on), drop12(off)
    r.update(switch(d, sig, idx))
    return r


def switch(d, sig, idx):
    """Monthly switch: S&P 500 next month when the alarm is off at this month-end, T-bills when on."""
    c = d['c']
    bill = np.where(np.isnan(d['y3m']), d['y2'], d['y3m'])
    eq, bh = [1.0], [1.0]
    for i in idx:
        if i + 1 >= len(c):
            break
        r = c[i + 1] / c[i] - 1
        bh.append(bh[-1] * (1 + r))
        eq.append(eq[-1] * (1 + (bill[i] / 100 / 12 if sig[i] else r)))
    yrs = (len(eq) - 1) / 12

    def mdd(x):
        x = np.array(x)
        return float((x / np.maximum.accumulate(x) - 1).min())
    return dict(cagr=eq[-1] ** (1 / yrs) - 1, cagr_bh=bh[-1] ** (1 / yrs) - 1, mdd=mdd(eq), mdd_bh=mdd(bh))


def improves(r):
    return (r['on6'] < r['off6'] and r['cagr'] >= r['cagr_bh'] - 0.005 and r['mdd'] >= r['mdd_bh'] + 0.01)


def pct(x, nd=1):
    return '–' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x * 100:+.{nd}f}%'


def share(x):
    return '–' if isinstance(x, float) and math.isnan(x) else f'{x * 100:.0f}%'


def table(d, sigs, lo, hi):
    rows = ['| Rule | Alarm months | 6m return on / off | 12m on / off | 6m loss on / off | 15% drop on / off '
            '| Switch CAGR / B&H | Max DD switch / B&H | Improves |',
            '|---|---|---|---|---|---|---|---|---|']
    res = {}
    for name, sig in sigs.items():
        r = stats(d, sig, lo, hi)
        res[name] = r
        rows.append(f"| {name} | {r['on']} of {r['months']} | {pct(r['on6'])} / {pct(r['off6'])} | "
                    f"{pct(r['on12'])} / {pct(r['off12'])} | {share(r['neg6_on'])} / {share(r['neg6_off'])} | "
                    f"{share(r['drop_on'])} / {share(r['drop_off'])} | {pct(r['cagr'])} / {pct(r['cagr_bh'])} | "
                    f"{pct(r['mdd'], 0)} / {pct(r['mdd_bh'], 0)} | {'yes' if improves(r) else 'no'} |")
    return '\n'.join(rows), res


def pick(d):
    """In-sample (1976-2000) choice: the grid cell with the lowest on-minus-off 6m return, at least 12 alarm months."""
    best = None
    for name, sig in grid(d).items():
        r = stats(d, sig, d['m'][0], SPLIT)
        if r['on'] < 12 or np.isnan(r['on6']):
            continue
        gap = r['on6'] - r['off6']
        if best is None or gap < best[1]:
            best = (name, gap, sig)
    return best


def report(d):
    lo, hi = d['m'][0], d['m'][-1]
    sigs = rules(d)
    name, gap, sig = pick(d)
    sigs_oos = dict(sigs, **{f'H in-sample best: {name}': sig})
    full, _ = table(d, sigs, lo, hi)
    ins, _ = table(d, sigs_oos, lo, SPLIT)
    oos, res = table(d, sigs_oos, '2001-01', hi)
    now = len(d['m']) - 1
    cx = cross(d)
    gr, gp = growth(d), proxies(d['m'])
    gr_tables = [table(d, gr, '1985-08', SPLIT)[0], table(d, gr, '2001-01', hi)[0]]
    brr = breadth_rules(d)
    bw, bi = breadth(d)
    br_tables = [table(d, brr, '1985-08', SPLIT)[0], table(d, brr, '2001-01', hi)[0]]
    br_switch = []
    for k in ('breadth >= 60%', 'breadth >= 60% & disinflation', 'ISM > 50'):
        for a, z in (('1985-08', SPLIT), ('2001-01', hi)):
            r = stats(d, ~brr[k], a, z)
            br_switch.append(f'- {k}, {a} to {z}: invested only while on: CAGR {pct(r["cagr"])} vs '
                             f'{pct(r["cagr_bh"])}, max DD {pct(r["mdd"], 0)} vs {pct(r["mdd_bh"], 0)}')
    gr_switch = []
    for a, z in (('1985-08', SPLIT), ('2001-01', hi)):
        r = stats(d, ~gr['RISK-ON growth up & (oil or CPI down)'], a, z)
        gr_switch.append(f'- {a} to {z}: invested only while risk-on: CAGR {pct(r["cagr"])} vs buy and hold '
                         f'{pct(r["cagr_bh"])}, max DD {pct(r["mdd"], 0)} vs {pct(r["mdd_bh"], 0)}, '
                         f'{r["on"]} months out of stocks')
    cross_tables = [table(d, cx, lo, hi)[0], table(d, cx, lo, SPLIT)[0], table(d, cx, '2001-01', hi)[0]]
    cur = {k: bool(v[now]) for k, v in sigs_oos.items()}
    last = {k: next((d['m'][i] for i in range(now, -1, -1) if v[i]), None) for k, v in sigs_oos.items()}
    lines = [
        '# Rates watch backtest',
        '',
        f"S&P 500 monthly closes (price only) and Fed H.15 month-end yields, {lo} to {hi}. Research only; "
        'no trading rule changes. Alarms act from the month after the reading.',
        '',
        f'## Full period {lo} to {hi}', '', full, '',
        f'## In sample {lo} to {SPLIT} (threshold grid chosen here)', '',
        f'Best grid cell: **{name}** (6-month return on minus off: {pct(gap)}).', '', ins, '',
        f'## Out of sample 2001-01 to {hi} (the judgment)', '', oos, '',
        '"Improves" = alarm months have lower 6-month returns than other months, and the switch keeps at least '
        'buy-and-hold CAGR minus 0.5 pp while cutting the max drawdown by at least 1 pp. Months overlap, so on/off gaps are not '
        'independent; treat small gaps as noise.', '',
        '## Cross with inflation and recession (full period / in sample / out of sample)', '',
        cross_tables[0], '', f'In sample {lo} to {SPLIT}:', '', cross_tables[1], '',
        f'Out of sample 2001-01 to {hi}:', '', cross_tables[2], '',
        f"Now: CPI YoY known {d['cpi'][now]:.1f}%, CPI 6-month change {d['cpi'][now] - d['cpi'][now - 6]:+.1f} pp, "
        f"real 5y yield {d['y5'][now] - d['cpi'][now]:+.2f}%, unemployment {d['ur'][now]:.1f}%, "
        f"Sahm-type gap {d['sahm'][now]:+.2f} pp.", '',
        '\n'.join(f"- {k}: {'ON' if v[now] else 'off'}; last alarm "
                  f"{next((d['m'][i] for i in range(now, -1, -1) if v[i]), 'never')}" for k, v in cx.items()), '',
        '## Growth regime: risk-on = growth outlook up and disinflation', '',
        'Read the risk-on rows as "6m return in / out of the regime". The switch columns treat the regime as '
        '"alarm", i.e. out of stocks WHILE the row is on; for risk-on rows the useful switch is the opposite '
        '(only invested while on), reported below the tables.', '',
        f'1985-08 to {SPLIT}:', '', gr_tables[0], '', f'2001-01 to {hi}:', '', gr_tables[1], '',
        '\n'.join(gr_switch), '',
        f"Now: CLI known {gp['cli'][now]:.2f} (3m {gp['cli'][now] - gp['cli'][now - 3]:+.2f}), "
        f"WTI {gp['wti'][now]:.1f} ({gp['wti'][now] / gp['wti'][now - 6] - 1:+.0%} in 6m), "
        f"copper {gp['copper'][now]:.2f} ({gp['copper'][now] / gp['copper'][now - 6] - 1:+.0%} in 6m).", '',
        '\n'.join(f"- {k}: {'ON' if v[now] else 'off'}" for k, v in gr.items()), '',
        'Regime by month since 2021-06 (R = risk-on, g = growth up, o = oil down, c = CPI down): '
        + ' '.join(f"{d['m'][i]}:{'R' if gr['RISK-ON growth up & (oil or CPI down)'][i] else '-'}"
                   f"{'g' if gr['growth up (CLI rising 3m)'][i] else ''}{'o' if gr['oil down 6m'][i] else ''}"
                   f"{'c' if gr['CPI down 6m'][i] else ''}" for i in range(len(d['m'])) if d['m'][i] >= '2021-06'), '',
        '## Global breadth of OECD leading indicators and the ISM', '',
        'Same reading as the growth section: "6m return on / off" per row; the switch columns are "out while on". '
        'The lines below each table give "invested only while on".', '',
        f'1985-08 to {SPLIT}:', '', br_tables[0], '', f'2001-01 to {hi}:', '', br_tables[1], '',
        '\n'.join(br_switch), '',
        f"Now: breadth {bw[now]:.0%} of leading indicators rising, ISM known {bi[now]:.1f}.", '',
        'Breadth / ISM by month 2022-2023: ' + ' '.join(
            f"{d['m'][i]}:{bw[i]:.0%}/{bi[i]:.0f}" for i in range(len(d['m'])) if '2022-01' <= d['m'][i] <= '2023-12'),
        '',
        f"## Now ({d['m'][now]}): 10y {d['y10'][now]:.2f}%, 3-month change "
        f"{d['y10'][now] - d['y10'][now - 3]:+.2f} pp", '',
        '\n'.join(f"- {k}: {'ON' if v else 'off'}; last alarm {last.get(k) or 'never'}" for k, v in cur.items()), '',
    ]
    return '\n'.join(lines), res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    a = ap.parse_args()
    text, _ = report(frame())
    if a.out:
        Path(a.out).write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
