"""Hidden bear market under a record (user's request, 30 Nov 2026, after Scion's "The caldera under S. Park & Wall"):
on 6 Oct 2026 the S&P 500 closed at a record while 80.7% of its members were more than 10% below their own high,
54.9% more than 20% and 37.6% more than 30% (March 2000: 82.2 / 71.2 / 52.4%; October 2007: 62.0 / 43.1 / 30.4%).
Does a record with that many members already well off their highs warn of weaker returns or a deeper fall?

Daily, for the S&P 500 members of the day (fja05680/sp500, from 1996; the same data as panic_history.py): the share
of priced members more than 10%, 20% and 30% below their own ten-year high close (dividend-adjusted). A "record
zone" day is an S&P 500 close within 2% of its all-time closing high. For each level, signal days are record-zone
days with at least that share below; the baseline is every record-zone day.

Outcome on the S&P 500 index: the return over the next 126 and 252 sessions and the worst fall from the signal
close within 252 sessions. Means are over every day (overlapping); the test uses one event per 126 sessions (the
first qualifying day) so a long episode counts once.

The rule is fixed before the run. A level passes only if, in each of the three periods 1999-2009, 2010-2019 and
2020-now with at least two events, its 252-session return is below the baseline and its worst fall is deeper,
and over all events the return gap has t <= -2. Passing makes it a warning worth showing, never a sell rule.

Survivorship: Yahoo has no prices for many members that left the index long ago, mostly the failures, so before
about 2010 the shares below are too LOW (Scion's 2000 and 2007 counts are higher than ours). Coverage is reported
per year. Research only.
"""
import json
import math
import statistics
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'breadth_top.json'
OUT_MD = ROOT / 'backtests' / 'breadth_top.md'
START = '1999-01-01'
ZONE = 0.02
GAP = 126
HORIZONS = (126, 252)
DEPTHS = (0.10, 0.20, 0.30)
LEVELS = {0.10: (0.60, 0.70, 0.80), 0.20: (0.35, 0.45, 0.55), 0.30: (0.20, 0.30, 0.40)}
PERIODS = (('1999-2009', '1999-01-01', '2009-12-31'), ('2010-2019', '2010-01-01', '2019-12-31'),
           ('2020-now', '2020-01-01', '2099-12-31'))
SCION = {'2000-03-24': (0.822, 0.712, 0.524), '2007-10-09': (0.620, 0.431, 0.304),
         '2026-10-06': (0.807, 0.549, 0.376)}


def shares_below(dd, members):
    """{depth: daily share of priced members at least `depth` below their ten-year high}, plus priced counts."""
    priced = dd.notna() & members
    n = priced.sum(axis=1)
    out = {d: ((dd <= -d) & priced).sum(axis=1) / n.where(n > 0) for d in DEPTHS}
    return out, n, members.sum(axis=1)


def outcomes(spx):
    """Forward returns per horizon and the worst fall within 252 sessions, aligned to each signal day."""
    fwd = {h: spx.shift(-h) / spx - 1 for h in HORIZONS}
    low = spx[::-1].rolling(252, min_periods=252).min()[::-1].shift(-1)
    fwd['fall'] = (low / spx - 1).clip(upper=0)
    return pd.DataFrame(fwd)


def record_zone(spx):
    return spx >= spx.cummax() * (1 - ZONE)


def events(days, gap=GAP):
    """First qualifying day, then nothing for `gap` sessions (positions in the index)."""
    out, last = [], None
    for pos, day in days:
        if last is None or pos - last >= gap:
            out.append(day)
            last = pos
    return out


def cell(frame, days):
    sel = frame.loc[frame.index.intersection(days)].dropna()
    if not len(sel):
        return dict(n=0)
    return dict(n=len(sel), r126=float(sel[126].mean()), r252=float(sel[252].mean()), fall=float(sel['fall'].mean()),
                bear=float((sel['fall'] <= -0.20).mean()))


def tstat(xs, mu):
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return None if not sd else (statistics.fmean(xs) - mu) / (sd / math.sqrt(len(xs)))


def study(spx, dd, members, start=START):
    spx = spx.reindex(dd.index)
    share, priced, count = shares_below(dd, members)
    out = outcomes(spx)
    zone = record_zone(spx) & (spx.index >= pd.Timestamp(start))
    pos = {d: i for i, d in enumerate(spx.index)}
    zone_days = spx.index[zone]
    result = dict(zone=ZONE, gap=GAP, levels={}, periods=[p[0] for p in PERIODS])
    base = {name: cell(out, zone_days[(zone_days >= lo) & (zone_days <= hi)]) for name, lo, hi in PERIODS}
    base['all'] = cell(out, zone_days)
    result['baseline'] = base
    for depth, levels in LEVELS.items():
        for level in levels:
            days = zone_days[(share[depth].reindex(zone_days) >= level).values]
            ev = events([(pos[d], d) for d in days])
            row = dict(depth=depth, level=level, days=len(days), events=[str(d.date()) for d in ev])
            row['all'] = cell(out, days)
            row['periods'] = {}
            ok = True
            for name, lo, hi in PERIODS:
                c = cell(out, days[(days >= lo) & (days <= hi)])
                c['events'] = sum(1 for d in ev if lo <= str(d.date()) <= hi)
                row['periods'][name] = c
                if c['events'] >= 2:
                    ok = ok and c['r252'] < base[name]['r252'] and c['fall'] < base[name]['fall']
                else:
                    ok = False
            ev_r = [float(out.loc[d, 252]) for d in ev if d in out.index and out.loc[d, 252] == out.loc[d, 252]]
            row['event_r252'] = ev_r
            row['t'] = tstat(ev_r, base['all'].get('r252', 0.))
            row['passes'] = bool(ok and row['t'] is not None and row['t'] <= -2)
            result['levels'][f'{int(depth * 100)}/{int(level * 100)}'] = row
    last = spx.dropna().index[-1]
    result['now'] = dict(date=str(last.date()), record_zone=bool(zone.get(last, False)),
                         off_high=float(spx[last] / spx[:last].max() - 1),
                         shares={f'{int(d * 100)}': float(share[d][last]) for d in DEPTHS},
                         priced=int(priced[last]), members=int(count[last]))
    result['scion_check'] = {}
    for day, theirs in SCION.items():
        t = pd.Timestamp(day)
        if t in share[0.10].index:
            result['scion_check'][day] = dict(ours=[float(share[d][t]) for d in DEPTHS], scion=list(theirs),
                                              priced=int(priced[t]), members=int(count[t]))
    years = priced.groupby(priced.index.year).mean() / count.groupby(count.index.year).mean()
    result['coverage'] = {str(y): float(v) for y, v in years.items() if y >= int(start[:4])}
    result['passed'] = sorted(k for k, v in result['levels'].items() if v['passes'])
    return result


def pct(x, digits=1):
    return '—' if x is None else f'{100 * x:.{digits}f}%'


def report(r):
    lines = ['# Hidden bear market under a record: does it warn?', '',
             f"Record zone: S&P 500 within {pct(r['zone'], 0)} of its all-time close. Shares are of priced S&P 500 "
             'members of the day below their own ten-year high. Means over every day; events one per '
             f"{r['gap']} sessions.", '',
             '## Baseline: every record-zone day', '',
             '| Period | Days | Return 126 | Return 252 | Worst fall in 252 | Share with a 20%+ fall |',
             '|---|---:|---:|---:|---:|---:|']
    for name in r['periods'] + ['all']:
        b = r['baseline'][name]
        if b['n']:
            lines.append(f"| {name} | {b['n']} | {pct(b['r126'])} | {pct(b['r252'])} | {pct(b['fall'])} | {pct(b['bear'], 0)} |")
    lines += ['', '## Records with many members far below their high', '',
              '| Below / share | Days | Events | Return 252 | Worst fall | 20%+ fall | t (events vs baseline) | Passes |',
              '|---|---:|---:|---:|---:|---:|---:|---|']
    for key, v in r['levels'].items():
        a = v['all']
        t = '—' if v['t'] is None else f"{v['t']:.2f}"
        lines.append(f"| >{key.split('/')[0]}% below, ≥{key.split('/')[1]}% | {v['days']} | {len(v['events'])} | "
                     f"{pct(a.get('r252'))} | {pct(a.get('fall'))} | {pct(a.get('bear'), 0)} | {t} | "
                     f"{'yes' if v['passes'] else 'no'} |")
    lines += ['', '### By period (return 252 / worst fall, events)', '',
              '| Below / share | ' + ' | '.join(r['periods']) + ' |', '|---|' + '---|' * len(r['periods'])]
    for key, v in r['levels'].items():
        cells = []
        for name in r['periods']:
            c = v['periods'][name]
            cells.append('—' if not c['n'] else f"{pct(c['r252'])} / {pct(c['fall'])} ({c['events']})")
        lines.append(f"| >{key.split('/')[0]}%, ≥{key.split('/')[1]}% | " + ' | '.join(cells) + ' |')
    lines += ['', '### Event dates', '']
    for key, v in r['levels'].items():
        if v['events']:
            lines.append(f"- >{key.split('/')[0]}% below, ≥{key.split('/')[1]}%: " + ', '.join(v['events']))
    lines += ['', '## Check against Scion (their record dates)', '',
              '| Date | Ours >10 / >20 / >30 | Scion | Priced / members |', '|---|---|---|---|']
    for day, c in r['scion_check'].items():
        lines.append(f"| {day} | {' / '.join(pct(x, 0) for x in c['ours'])} | "
                     f"{' / '.join(pct(x, 0) for x in c['scion'])} | {c['priced']} / {c['members']} |")
    n = r['now']
    lines += ['', '## Now', '',
              f"{n['date']}: S&P 500 {pct(n['off_high'])} from its record ({'in' if n['record_zone'] else 'outside'} "
              f"the record zone); members below their ten-year high: >10% {pct(n['shares']['10'])}, >20% "
              f"{pct(n['shares']['20'])}, >30% {pct(n['shares']['30'])} ({n['priced']} of {n['members']} priced).",
              '', '## Coverage (priced share of members, yearly mean)', '',
              ', '.join(f'{y}: {pct(v, 0)}' for y, v in r['coverage'].items()), '',
              '**Verdict:** ' + (('passes: ' + ', '.join(r['passed']) + ' (a warning worth showing; not a sell rule).')
                                 if r['passed'] else 'no level passes the rule fixed before the run; research only.'),
              '']
    return '\n'.join(lines)


def main():
    import panic_backtest as pb
    import panic_history as ph
    rows = pb.fetch_members()
    tickers = sorted({pb.yahoo(t) for d, m in rows if d >= pd.Timestamp('1998-01-01') for t in m})
    spx, _ = ph.index_series()
    cutoff = pd.Timestamp.now(tz='America/New_York').normalize().tz_localize(None)
    spx = spx[spx.index < cutoff]
    data = ph.download(tickers)
    adj = data['adj']
    if adj.notna().any().sum() < 0.5 * len(tickers):
        raise RuntimeError('Too few tickers priced (rate limited?); keeping the previous results')
    index = spx.index[spx.index >= pd.Timestamp('1990-01-01')]      # ten years of highs before the first signals
    adj = adj.reindex(index)
    members = ph.membership(rows, index, adj.columns)
    result = study(spx.reindex(index), ph.drawdowns(adj), members)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8')
    md = report(result)
    OUT_MD.write_text(md, encoding='utf-8')
    print(md)


if __name__ == '__main__':
    main()
