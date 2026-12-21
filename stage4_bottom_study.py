"""How stocks get from stage 4 to the bottom, a stage 1 base and a new stage 2 (the user's question, 21 Dec 2026, on
Kioxia: "Gibt es ein Pattern zwischen Stufe 4, Boden und Stufe 1: wie lange dauert es, welche Struktur hat der Boden
am haeufigsten, welches KGV ist am Boden haeufig?").

Descriptive study, not a trading rule: nothing in the model reads it.

Stages are the InvestorAce weekly rule (substage_backtest.stages: 40-week SMA, 2-week confirmation, flat zone after a
stage 4 = stage 1 base). One cycle per decline:
  start    first confirmed stage-4 week after a confirmed stage 2 or 3
  end      first confirmed stage-2 week after it (a stage 1 that falls back into 4 stays in the same cycle: relapse);
           cycles with no stage 2 by the last week are open and kept out of the duration figures (censored)
  low      the lowest weekly low from start to end
  base     the last stage-1 run before the end
Bottom structure, fixed before the run, from weekly lows and highs inside the cycle (first match wins):
  retest     a later low within 5% of the low after a rally of at least 10%, at least 4 weeks after it (double bottom)
  undercut   an earlier low in the cycle within 5% above the low, with a 10% rally between them (the second low lower)
  higher     no retest, but after a 15% rally a pullback low 5-30% above the low (rising lows)
  v          none of these and a close 25% above the low within 8 weeks (V bottom)
  rounded    anything else (slow drift, rounded bottom)
Volume: selling climax = the highest weekly volume within 2 weeks of the low over the median of the 52 weeks before
it (>= 2x counts as a climax); accumulation at the stage-2 week = substage_backtest up/down volume ratio.
P/E: split-adjusted close times the splits after that week (the price traded then) over the trailing four calendar
quarters of diluted EPS from SEC frames, counted as known 60 days after the quarter end. Skipped when a split falls
within a year before or three years after the week, because frames can hold restated per-share values then.
Kioxia-type question: from the eighth week of the first stage-4 run, how much further down was the low, and when.

Universe: US SEC filers with a quarter of revenue >= $100M (growth_base_backtest.collect), Yahoo prices from 2005.
Survivorship: only today's listed filers, so bankrupt or delisted stocks are missing; real bottoms were deeper and
more cycles never reached stage 2. Open cycles and the censoring are reported.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import substage_backtest as sb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'stage4_bottom.json'
OUT_MD = ROOT / 'backtests' / 'stage4_bottom.md'
START = '2005-01-01'
PEAK_WEEKS = 52
NEAR, RALLY, MIN_GAP = 0.05, 0.10, 4
HIGHER_RALLY, HIGHER_MAX = 0.15, 0.30
V_GAIN, V_WEEKS = 0.25, 8
CLIMAX = 2.0
EPS_LAG_DAYS = 60
SPLIT_BEFORE_DAYS, SPLIT_AFTER_DAYS = 365, 3 * 365
WEEK8 = 8
STRUCTURES = ('retest', 'undercut', 'higher', 'v', 'rounded')
NAMES = {'retest': 'Double bottom (retest holds)', 'undercut': 'Double bottom (second low undercuts)',
         'higher': 'Higher lows (no retest)', 'v': 'V bottom', 'rounded': 'Rounded / drift'}


def structure(high, low, close, im, lo, hi):
    """Bottom shape around the low at index im inside [lo, hi) (numpy arrays)."""
    m = low[im]
    for j in range(im + MIN_GAP, hi):
        if low[j] <= m * (1 + NEAR) and np.max(high[im:j]) >= m * (1 + RALLY):
            return 'retest'
    for j in range(lo, im - MIN_GAP + 1):
        if low[j] <= m * (1 + NEAR) and np.max(high[j:im]) >= low[j] * (1 + RALLY):
            return 'undercut'
    peak = m
    for j in range(im + 1, hi):
        if peak >= m * (1 + HIGHER_RALLY) and m * (1 + NEAR) < low[j] <= m * (1 + HIGHER_MAX) and low[j] < peak:
            return 'higher'
        peak = max(peak, high[j])
    if im + 1 < hi and np.max(close[im + 1:min(hi, im + 1 + V_WEEKS)]) >= m * (1 + V_GAIN):
        return 'v'
    return 'rounded'


def cycles(w):
    """List of dicts, one per stage-4 cycle of one stock's weekly OHLCV frame (index = week end)."""
    w = w.dropna(subset=['Close'])
    if len(w) < sb.SMA_WEEKS + sb.SLOPE_WEEKS + 10:
        return []
    st = sb.stages(w['Close'])
    stage = st['stage'].to_numpy()
    c, h, lw = (w[k].to_numpy(float) for k in ('Close', 'High', 'Low'))
    v = w['Volume'].to_numpy(float) if 'Volume' in w else np.full(len(w), np.nan)
    sma = w['Close'].rolling(sb.SMA_WEEKS).mean().to_numpy()
    ratio = sb.up_down(w['Close'], w['Volume']).to_numpy() if 'Volume' in w else np.full(len(w), np.nan)
    idx = w.index
    out, i, n = [], 1, len(w)
    while i < n:
        if not (stage[i] == 4 and stage[i - 1] in (2, 3)):
            i += 1
            continue
        s4 = i
        e2, relapses, base, first1 = None, 0, None, None
        j = s4 + 1
        while j < n:
            if stage[j] == 2 and stage[j - 1] != 2:
                e2 = j
                break
            if stage[j] == 1 and stage[j - 1] != 1:
                base = j
                first1 = j if first1 is None else first1
            if stage[j] == 4 and stage[j - 1] == 1:
                relapses += 1
            j += 1
        hi = e2 if e2 is not None else n
        im = s4 + int(np.nanargmin(lw[s4:hi]))
        p0 = max(0, s4 - PEAK_WEEKS)
        peak = float(np.nanmax(h[p0:s4 + 1]))
        end4 = first1 if first1 is not None else hi
        vol_before = v[max(0, im - PEAK_WEEKS):im]
        med = float(np.nanmedian(vol_before)) if len(vol_before) and np.isfinite(vol_before).any() else float('nan')
        climax = float(np.nanmax(v[max(0, im - 2):min(n, im + 3)]) / med) if med and med > 0 else float('nan')
        k8 = s4 + WEEK8 - 1
        row = dict(start=idx[s4], low_date=idx[im], end=idx[e2] if e2 is not None else None, open=e2 is None,
                   weeks_stage4=end4 - s4, weeks_to_low=im - s4, weeks_low_to_end=(e2 - im) if e2 else None,
                   weeks_total=(e2 - s4) if e2 else None,
                   weeks_base=(e2 - base) if (e2 and base is not None) else None, relapses=relapses,
                   had_base=base is not None, depth=float(lw[im] / peak - 1), at_start=float(c[s4] / peak - 1),
                   ext_low=float(c[im] / sma[im] - 1) if np.isfinite(sma[im]) else None,
                   structure=structure(h, lw, c, im, s4, hi), climax=climax,
                   base_width=float(np.max(h[base:e2]) / np.min(lw[base:e2]) - 1) if (e2 and base is not None) else None,
                   ad_end=sb.ad_label(ratio[e2 - 1]) if e2 else None,
                   fwd26=float(c[e2 + 26] / c[e2] - 1) if e2 and e2 + 26 < n else None,
                   fwd52=float(c[e2 + 52] / c[e2] - 1) if e2 and e2 + 52 < n else None,
                   back_to_4=bool((stage[e2:e2 + 53] == 4).any()) if e2 and e2 + 52 < n else None,
                   idx=dict(start=s4, low=im, base=base, end=e2))
        if k8 < hi and im > k8:
            row.update(w8_more=float(lw[im] / c[k8] - 1), w8_weeks=im - k8, w8_drop=float(c[k8] / peak - 1))
        elif k8 < hi:
            row.update(w8_more=0.0, w8_weeks=0, w8_drop=float(c[k8] / peak - 1))
        out.append(row)
        i = hi if e2 is not None else n
    return out


def split_factor(splits):
    """Series: product of the splits strictly after each week (1 where none), for the price traded at the time."""
    s = splits.fillna(0).replace(0, 1.0).astype(float)
    return s[::-1].cumprod()[::-1].shift(-1).fillna(1.0)


def ttm_eps(quarters, when):
    """Sum of the latest four consecutive calendar-quarter EPS known by `when` ({(y, q): eps}); None if missing."""
    known = []
    for (y, q), e in quarters.items():
        qe = pd.Timestamp(y, 3 * q, 1) + pd.offsets.MonthEnd(0)
        if qe + pd.Timedelta(days=EPS_LAG_DAYS) <= when:
            known.append(((y, q), e))
    if len(known) < 4:
        return None
    known.sort()
    last = known[-4:]
    keys = [y * 4 + q for (y, q), _ in last]
    if keys != list(range(keys[0], keys[0] + 4)):
        return None
    return float(sum(e for _, e in last))


def pe(close, factor, split_dates, quarters, i):
    """(P/E or None, TTM EPS or None) at week index i; None when a split is too close to trust frame values."""
    when = close.index[i]
    for d in split_dates:
        if when - pd.Timedelta(days=SPLIT_BEFORE_DAYS) <= d <= when + pd.Timedelta(days=SPLIT_AFTER_DAYS):
            return None, None
    eps = ttm_eps(quarters, when)
    if eps is None:
        return None, None
    price = float(close.iloc[i] * factor.iloc[i])
    return (price / eps if eps > 0 else None), eps


def add_pe(rows, close, splits, quarters):
    factor = split_factor(splits) if splits is not None else pd.Series(1.0, index=close.index)
    dates = list(splits[splits.fillna(0) > 0].index) if splits is not None else []
    for r in rows:
        for key in ('start', 'low', 'base', 'end'):
            i = r['idx'].get(key)
            if i is None:
                continue
            p, e = pe(close, factor, dates, quarters, i)
            r[f'pe_{key}'], r[f'eps_{key}'] = p, e
    return rows


def _q(xs):
    xs = sorted(x for x in xs if x is not None and isinstance(x, (int, float)) and math.isfinite(x))
    if not xs:
        return dict(n=0)
    def at(p):
        return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]
    return dict(n=len(xs), p25=at(0.25), median=at(0.5), p75=at(0.75), mean=statistics.fmean(xs))


def study(rows):
    done = [r for r in rows if not r['open']]
    out = dict(cycles=len(rows), completed=len(done), open=len(rows) - len(done),
               stocks=len({r['sym'] for r in rows}))
    out['weeks'] = {k: _q([r[k] for r in done]) for k in
                    ('weeks_stage4', 'weeks_to_low', 'weeks_low_to_end', 'weeks_base', 'weeks_total')}
    out['depth'] = _q([r['depth'] for r in rows])
    out['at_start'] = _q([r['at_start'] for r in rows])
    out['ext_low'] = _q([r['ext_low'] for r in rows])
    out['relapse_share'] = statistics.fmean([r['relapses'] > 0 for r in done]) if done else None
    out['relapses'] = _q([r['relapses'] for r in done])
    out['base_width'] = _q([r['base_width'] for r in done])
    cl = [r['climax'] >= CLIMAX for r in rows if math.isfinite(r['climax'])]
    out['climax_share'] = statistics.fmean(cl) if cl else None
    out['climax'] = _q([r['climax'] for r in rows])
    ad = [r['ad_end'] for r in done if r['ad_end']]
    out['ad_end'] = {k: ad.count(k) / len(ad) for k in ('A', 'N', 'D')} if ad else {}
    struct = {}
    for s in STRUCTURES:
        g = [r for r in done if r['structure'] == s]
        struct[s] = dict(n=len(g), share=len(g) / len(done) if done else None,
                         weeks_total=_q([r['weeks_total'] for r in g])['median'] if g else None,
                         depth=_q([r['depth'] for r in g])['median'] if g else None,
                         fwd26=_q([r['fwd26'] for r in g]), fwd52=_q([r['fwd52'] for r in g]),
                         back_to_4=(statistics.fmean([r['back_to_4'] for r in g if r['back_to_4'] is not None])
                                    if any(r['back_to_4'] is not None for r in g) else None))
    out['structure'] = struct
    out['structure_open'] = {s: sum(r['structure'] == s for r in rows if r['open']) for s in STRUCTURES}
    pes = {}
    for key in ('start', 'low', 'base', 'end'):
        have = [r for r in rows if r.get(f'eps_{key}') is not None]
        pes[key] = dict(with_eps=len(have), loss_share=(statistics.fmean([r[f'eps_{key}'] <= 0 for r in have])
                                                        if have else None),
                        pe=_q([r[f'pe_{key}'] for r in have]))
    out['pe'] = pes
    both = [r for r in rows if r.get('eps_start') and r.get('eps_low') is not None and r['eps_start'] > 0]
    out['eps_change_start_to_low'] = _q([r['eps_low'] / r['eps_start'] - 1 for r in both])
    out['fwd'] = dict(fwd26=_q([r['fwd26'] for r in done]), fwd52=_q([r['fwd52'] for r in done]),
                      back_to_4=statistics.fmean([r['back_to_4'] for r in done if r['back_to_4'] is not None])
                      if any(r['back_to_4'] is not None for r in done) else None)
    w8 = [r for r in rows if r.get('w8_more') is not None]
    deep = [r for r in w8 if r['w8_drop'] <= -0.5]
    out['week8'] = dict(all=dict(more=_q([r['w8_more'] for r in w8]), weeks=_q([r['w8_weeks'] for r in w8]),
                                 low_already=statistics.fmean([r['w8_weeks'] == 0 for r in w8]) if w8 else None,
                                 more_20=statistics.fmean([r['w8_more'] <= -0.2 for r in w8]) if w8 else None),
                        deep=dict(more=_q([r['w8_more'] for r in deep]), weeks=_q([r['w8_weeks'] for r in deep]),
                                  low_already=statistics.fmean([r['w8_weeks'] == 0 for r in deep]) if deep else None,
                                  more_20=statistics.fmean([r['w8_more'] <= -0.2 for r in deep]) if deep else None))
    years = {}
    for r in rows:
        years[str(r['start'].year)] = years.get(str(r['start'].year), 0) + 1
    out['by_year'] = dict(sorted(years.items()))
    return out


def _p(x, d=0):
    return '–' if x is None else f'{100 * x:+.{d}f}%'


def _n(x, d=0):
    return '–' if x is None else f'{x:.{d}f}'


def _row(name, q, f=_n):
    if not q.get('n'):
        return f'| {name} | 0 | – | – | – |'
    return f"| {name} | {q['n']} | {f(q['p25'])} | {f(q['median'])} | {f(q['p75'])} |"


def report(r):
    L = ['# From stage 4 to the bottom, the stage 1 base and stage 2',
         '', 'Descriptive study (stage4_bottom_study.py). No trading rule reads it.', '',
         f"Cycles: {r['cycles']} in {r['stocks']} stocks; reached stage 2: {r['completed']}; still open: {r['open']}.",
         '', '## Duration (weeks, completed cycles)', '', '| Phase | n | 25% | median | 75% |', '|---|---:|---:|---:|---:|']
    for k, name in (('weeks_stage4', 'Stage 4 until the first stage 1'), ('weeks_to_low', 'Stage 4 start to the low'),
                    ('weeks_low_to_end', 'Low to stage 2'), ('weeks_base', 'Last stage 1 base'),
                    ('weeks_total', 'Stage 4 start to stage 2')):
        L.append(_row(name, r['weeks'][k]))
    L += ['', f"Relapses (stage 1 back into 4): {_p(r['relapse_share'])} of completed cycles.", '',
          '## Depth', '', '| Measure | n | 25% | median | 75% |', '|---|---:|---:|---:|---:|',
          _row('Low vs 52-week high', r['depth'], _p), _row('Already down at the stage-4 start', r['at_start'], _p),
          _row('Close vs 40-week SMA at the low', r['ext_low'], _p), _row('Width of the last base', r['base_width'], _p),
          '', '## Bottom structure (completed cycles)', '',
          '| Structure | n | share | median weeks to stage 2 | median depth | 26w after stage 2 (median) | 52w (median) | back in stage 4 within 52w |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for s in STRUCTURES:
        g = r['structure'][s]
        L.append(f"| {NAMES[s]} | {g['n']} | {_p(g['share'])} | {_n(g['weeks_total'])} | {_p(g['depth'])} | "
                 f"{_p(g['fwd26'].get('median'))} | {_p(g['fwd52'].get('median'))} | {_p(g['back_to_4'])} |")
    L += ['', f"Open cycles by structure so far: {r['structure_open']}.", '',
          '## Volume', '', f"Selling climax (volume >= {CLIMAX:.0f}x the 52-week median within 2 weeks of the low): "
          f"{_p(r['climax_share'])}; median ratio {_n(r['climax'].get('median'), 2)}.",
          f"Up/down volume at the stage-2 week: {', '.join(f'{k} {_p(v)}' for k, v in r['ad_end'].items())}.",
          '', '## P/E (trailing GAAP diluted EPS, price traded then)', '',
          '| Point | with EPS | loss-making | n P/E | 25% | median | 75% |', '|---|---:|---:|---:|---:|---:|---:|']
    for key, name in (('start', 'Stage 4 start'), ('low', 'Low'), ('base', 'Last base start'), ('end', 'Stage 2 start')):
        g = r['pe'][key]
        q = g['pe']
        L.append(f"| {name} | {g['with_eps']} | {_p(g['loss_share'])} | {q.get('n', 0)} | {_n(q.get('p25'), 1)} | "
                 f"{_n(q.get('median'), 1)} | {_n(q.get('p75'), 1)} |")
    e = r['eps_change_start_to_low']
    L += ['', f"TTM EPS from the stage-4 start to the low (positive start): median {_p(e.get('median'))} (n {e.get('n', 0)}).",
          '', '## After stage 2', '',
          f"26 weeks: median {_p(r['fwd']['fwd26'].get('median'))}; 52 weeks: median {_p(r['fwd']['fwd52'].get('median'))}; "
          f"back in stage 4 within 52 weeks: {_p(r['fwd']['back_to_4'])}.", '',
          '## From week 8 of stage 4 (the Kioxia question)', '',
          '| Group | n | low already in | another 20%+ down | further decline (median) | weeks to the low (median) |',
          '|---|---:|---:|---:|---:|---:|']
    for k, name in (('all', 'All cycles'), ('deep', 'Already 50%+ below the 52-week high at week 8')):
        g = r['week8'][k]
        L.append(f"| {name} | {g['more'].get('n', 0)} | {_p(g['low_already'])} | {_p(g['more_20'])} | "
                 f"{_p(g['more'].get('median'))} | {_n(g['weeks'].get('median'))} |")
    L += ['', f"Cycle starts by year: {r['by_year']}.", '',
          'Survivorship: only stocks listed today; bankruptcies and delistings are missing, so real bottoms were deeper '
          'and fewer cycles reached stage 2. Durations cover completed cycles only.']
    if r.get('coverage'):
        L += ['', f"Coverage: {r['coverage']}"]
    return '\n'.join(L) + '\n'


def _clean(rows):
    for r in rows:
        r.pop('idx', None)
        for k, v in list(r.items()):
            if isinstance(v, pd.Timestamp):
                r[k] = v.date().isoformat()
    return rows


def main():
    import yfinance as yf
    import market_universe as mu
    import growth_base_backtest as gb
    from weinstein_backtest import weekly
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    quarters = gb.collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
                          range(gb.FIRST_YEAR, gb.LAST_YEAR + 1))
    ciks = sorted({c for rows in quarters.values() for c, row in rows.items()
                   if c in tickers and (row.get('rev') or 0) >= gb.MIN_QUARTER_REVENUE})
    eps = {tickers[c]: {k: rows[c]['eps'] for k, rows in quarters.items() if c in rows and rows[c].get('eps') is not None}
           for c in ciks}
    wanted = sorted(eps)
    rows, priced = [], 0
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start=START, auto_adjust=False, actions=True, progress=False, threads=True,
                          group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s not in have:
                continue
            fr = raw[s].dropna(subset=['Close'])
            if len(fr) < 300:
                continue
            w = weekly(fr[['Open', 'High', 'Low', 'Close', 'Volume']])
            splits = (fr['Stock Splits'].replace(0, np.nan).resample('W-FRI').prod(min_count=1)
                      .reindex(w.index) if 'Stock Splits' in fr else None)
            priced += 1
            got = add_pe(cycles(w), w['Close'], splits, eps[s])
            for r in got:
                r['sym'] = s
            rows += got
    r = study(rows)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=priced)
    keep = ('sym', 'start', 'low_date', 'end', 'open', 'weeks_total', 'weeks_to_low', 'depth', 'structure', 'climax',
            'pe_low', 'eps_low', 'fwd26')
    r['rows'] = [{k: v for k, v in row.items() if k in keep} for row in _clean(rows)]
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
