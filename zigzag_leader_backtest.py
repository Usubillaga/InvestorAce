"""Zig-zag consolidation + leading sector + leading stock: back test (owner question, 21 Dec 2026, from a post on
SNDK's 2025-26 stage 2 run). Research only: no label, score or trading rule reads this.

Claim tested: a breakout from a mature zig-zag consolidation is most explosive when the stock leads the leading
sector. All three parts are made exact here, before the run:

  Stage 2         weekly close above a rising 30-week SMA (SMA above its value 4 weeks earlier).
  Leading sector  the sector (SEC SIC code -> market_universe.sector_from_sic) is among the top 3 by 13-week
                  return of its equal-weight member index; only sectors with >= 10 priced members count.
  Leading stock   13-week return in the top 10% of its sector that week.
  Zig-zag base    the 20 weeks before the signal week:
                    depth 10-45% (lowest low vs highest high),
                    >= 2 swing lows (low below the 2 weeks either side) and the last two rising,
                    >= 2 separate tests of the top (weekly high within 3% of the base high) that failed,
                    compression: the range of the last 8 weeks <= 75% of the range of the first 12.
  Breakout        weekly close above the base high.

Variants (one signal per stock per 13 weeks each):
  A  combo       zig-zag breakout + stage 2 + leading sector + leading stock      (the post's claim)
  B  zig-zag     zig-zag breakout + stage 2
  C  leaders     breakout above the 20-week high + stage 2 + leading sector + leading stock (no zig-zag)

Outcome: close-to-close return 13 and 26 weeks after the signal close; crash = a close >= 20% below the signal close
within 13 weeks. Edge = signal return minus the mean return of every stage-2 week of the same stock.

Pass rule for A, fixed before the run (signals 2011 to now):
  (1) mean 26-week edge > 0 with t >= 2 across stocks, and 13-week edge > 0;
  (2) 26-week edge positive in both halves (2011-2017 and 2018-now);
  (3) crash rate no more than 2 points above the stage-2 baseline crash rate;
  (4) A's 26-week edge above C's: the zig-zag must add to leadership alone.
Caveats: today's ticker map and today's SIC code (survivorship, sector drift); US SEC filers with a quarter of
revenue >= $100M; Yahoo dividend-adjusted prices.
"""
import json
import math
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'zigzag_leader.json'
OUT_MD = ROOT / 'backtests' / 'zigzag_leader.md'
START = '2010-01-01'
FIRST_SIGNAL = pd.Timestamp('2011-01-01')
SPLIT = pd.Timestamp('2018-01-01')
BASE = 20
LATE, EARLY = 8, 12
DEPTH = (0.10, 0.45)
TOP_BAND = 0.03
COMPRESS = 0.75
SWING = 2
TOP_SECTORS = 3
LEADER_PCT = 0.9
MIN_MEMBERS = 10
COOLDOWN = 13
CRASH = -0.20
T_PASS = 2.0
CRASH_SLACK = 0.02
VARIANTS = ('A', 'B', 'C')
LABELS = {'A': 'A · zig-zag breakout + leading sector + leading stock', 'B': 'B · zig-zag breakout only',
          'C': 'C · 20-week breakout + leading sector + leading stock'}


# ---------------------------------------------------------------- pattern
def zigzag(high, low, close_t):
    """True if the BASE weeks (arrays, oldest first) form a mature zig-zag base and close_t breaks out above it."""
    h, l = np.asarray(high, float), np.asarray(low, float)
    if len(h) != BASE or not np.isfinite(h).all() or not np.isfinite(l).all():
        return False
    top, bottom = h.max(), l.min()
    if not (top > 0 and close_t > top):
        return False
    depth = 1 - bottom / top
    if not DEPTH[0] <= depth <= DEPTH[1]:
        return False
    swings = [i for i in range(SWING, BASE - SWING)
              if l[i] < l[i - SWING:i].min() and l[i] < l[i + 1:i + 1 + SWING].min()]
    if len(swings) < 2 or not l[swings[-1]] > l[swings[-2]]:
        return False
    near = h >= top * (1 - TOP_BAND)
    tests = int(near[0]) + int(np.sum(near[1:] & ~near[:-1]))
    if tests < 2:
        return False
    early = h[:EARLY].max() - l[:EARLY].min()
    late = h[-LATE:].max() - l[-LATE:].min()
    return early > 0 and late <= COMPRESS * early


# ---------------------------------------------------------------- panel
def sector_leadership(closes, sectors):
    """closes: DataFrame weeks x symbols; sectors: {symbol: sector}. -> (lead_sector bool frame, leader bool frame)."""
    ret = closes.pct_change(fill_method=None)
    r13 = closes / closes.shift(13) - 1
    lead_sector = pd.DataFrame(False, index=closes.index, columns=closes.columns)
    leader = pd.DataFrame(False, index=closes.index, columns=closes.columns)
    groups = {}
    for s, sec in sectors.items():
        if s in closes.columns and sec and sec != 'Unbekannt':
            groups.setdefault(sec, []).append(s)
    sec_r13 = {}
    for sec, members in groups.items():
        r = ret[members]
        count = r.notna().sum(axis=1)
        idx = (1 + r.mean(axis=1).fillna(0)).cumprod()
        sr = idx / idx.shift(13) - 1
        sec_r13[sec] = sr.where(count >= MIN_MEMBERS)
        pct = r13[members].rank(axis=1, pct=True)
        leader.loc[:, members] = (pct >= LEADER_PCT) & (count >= MIN_MEMBERS).values[:, None]
    table = pd.DataFrame(sec_r13)
    rank = table.rank(axis=1, ascending=False)
    for sec, members in groups.items():
        top = (rank[sec] <= TOP_SECTORS).fillna(False)
        lead_sector.loc[:, members] = np.repeat(top.values[:, None], len(members), axis=1)
    return lead_sector, leader


def signals(w, lead_sector, leader):
    """w: weekly DataFrame (High, Low, Close) of one stock; lead_sector/leader: bool Series on the same index.
    -> (dict variant -> list of week positions, stage2 bool array)."""
    c, h, l = w['Close'].values, w['High'].values, w['Low'].values
    sma = w['Close'].rolling(30).mean().values
    stage2 = np.zeros(len(c), bool)
    stage2[34:] = (c[34:] > sma[34:]) & (sma[34:] > sma[30:-4])
    ls = lead_sector.reindex(w.index).fillna(False).values
    ld = leader.reindex(w.index).fillna(False).values
    out = {v: [] for v in VARIANTS}
    last = {v: -10 ** 9 for v in VARIANTS}
    for t in range(max(BASE, 34), len(c)):
        if not stage2[t]:
            continue
        top = np.nanmax(h[t - BASE:t])
        if not c[t] > top:
            continue
        lead = bool(ls[t] and ld[t])
        zig = zigzag(h[t - BASE:t], l[t - BASE:t], c[t])
        for v, ok in (('A', zig and lead), ('B', zig), ('C', lead)):
            if ok and t - last[v] >= COOLDOWN:
                out[v].append(t)
                last[v] = t
    return out, stage2


def outcomes(close, t):
    c0 = close[t]
    res = {}
    for hz in (13, 26):
        res[hz] = close[t + hz] / c0 - 1 if t + hz < len(close) else None
    window = close[t + 1:t + 14]
    res['crash'] = bool(len(window) == 13 and window.min() / c0 - 1 <= CRASH) if len(window) == 13 else None
    return res


def _t(xs):
    xs = [x for x in xs if x is not None and math.isfinite(x)]
    if len(xs) < 3 or statistics.stdev(xs) == 0:
        return None
    return statistics.fmean(xs) / (statistics.stdev(xs) / math.sqrt(len(xs)))


def study(weeklies, sectors):
    """weeklies {symbol: weekly OHLC DataFrame}; sectors {symbol: sector}."""
    closes = pd.DataFrame({s: w['Close'] for s, w in weeklies.items()})
    lead_sector, leader = sector_leadership(closes, sectors)
    rows = {v: [] for v in VARIANTS}
    base_rows = []
    for s, w in weeklies.items():
        if s not in lead_sector.columns:
            continue
        sig, stage2 = signals(w, lead_sector[s], leader[s])
        close = w['Close'].values
        dates = w.index
        b = [outcomes(close, t) for t in np.flatnonzero(stage2) if dates[t] >= FIRST_SIGNAL]
        if not b:
            continue
        mean = {hz: statistics.fmean([x[hz] for x in b if x[hz] is not None] or [float('nan')]) for hz in (13, 26)}
        crashes = [x['crash'] for x in b if x['crash'] is not None]
        base_rows.append(dict(sym=s, n=len(b), crash=sum(crashes) / len(crashes) if crashes else None))
        for v in VARIANTS:
            for t in sig[v]:
                if dates[t] < FIRST_SIGNAL:
                    continue
                o = outcomes(close, t)
                rows[v].append(dict(sym=s, date=str(dates[t].date()), half=1 if dates[t] < SPLIT else 2,
                                    r13=o[13], r26=o[26], crash=o['crash'],
                                    e13=None if o[13] is None else o[13] - mean[13],
                                    e26=None if o[26] is None else o[26] - mean[26]))
    base_crash = statistics.fmean([r['crash'] for r in base_rows if r['crash'] is not None] or [float('nan')])
    summary = {}
    for v in VARIANTS:
        sig = rows[v]
        per = {}
        for r in sig:
            per.setdefault(r['sym'], []).append(r)

        def stock_means(key, half=None):
            vals = []
            for rs in per.values():
                xs = [r[key] for r in rs if r[key] is not None and (half is None or r['half'] == half)]
                if xs:
                    vals.append(statistics.fmean(xs))
            return vals
        crashes = [r['crash'] for r in sig if r['crash'] is not None]
        s = dict(signals=len(sig), stocks=len(per))
        for key in ('e13', 'e26', 'r13', 'r26'):
            vals = stock_means(key)
            s[key] = statistics.fmean(vals) if vals else None
            s[key + '_t'] = _t(vals)
        for half in (1, 2):
            vals = stock_means('e26', half)
            s[f'e26_h{half}'] = statistics.fmean(vals) if vals else None
        s['crash'] = sum(crashes) / len(crashes) if crashes else None
        summary[v] = s
    a, c = summary['A'], summary['C']
    checks = dict(
        edge=bool(a['e26'] is not None and a['e26'] > 0 and (a['e26_t'] or 0) >= T_PASS and (a['e13'] or 0) > 0),
        halves=bool((a['e26_h1'] or 0) > 0 and (a['e26_h2'] or 0) > 0),
        crash=bool(a['crash'] is not None and a['crash'] <= base_crash + CRASH_SLACK),
        adds=bool(a['e26'] is not None and c['e26'] is not None and a['e26'] > c['e26']))
    recent = sorted(rows['A'], key=lambda r: r['date'])[-15:]
    return dict(schema='zigzag-leader-v1', summary=summary, base_crash=base_crash, checks=checks,
                passes=all(checks.values()), recent=recent, stocks=len(weeklies))


# ---------------------------------------------------------------- report
def _p(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:+.2f}%'


def _c(x):
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{100 * x:.1f}%'


def _f(x, d=1):
    return '—' if x is None else f'{x:+.{d}f}'


def report(r):
    lines = ['# Zig-zag consolidation + leading sector + leading stock: back test', '',
             f"{r['stocks']} US stocks (SEC filers with a quarter of revenue >= $100M, today's ticker map and SIC "
             'sector), weekly bars, signals 2011-now. Edge = return after the signal minus the mean after any '
             'stage-2 week of the same stock, averaged per stock; t across stocks. Crash = a close 20% below the '
             'signal close within 13 weeks. Rules are in the script header and were fixed before the run.', '',
             '| Variant | Signals | Stocks | 13 w edge | t | 26 w edge | t | 26 w 2011-17 | 26 w 2018-now | '
             '26 w raw | Crash rate |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for v in VARIANTS:
        s = r['summary'][v]
        lines.append(f"| {LABELS[v]} | {s['signals']} | {s['stocks']} | {_p(s['e13'])} | {_f(s['e13_t'])} | "
                     f"{_p(s['e26'])} | {_f(s['e26_t'])} | {_p(s['e26_h1'])} | {_p(s['e26_h2'])} | {_p(s['r26'])} | "
                     f"{_c(s['crash'])} |")
    lines += ['', f"Crash rate of any stage-2 week (baseline): {_c(r['base_crash'])}", '',
              '## Pass checks for A', '',
              f"- 26 w edge > 0 with t >= 2 and 13 w edge > 0: {'yes' if r['checks']['edge'] else 'no'}",
              f"- positive in both halves: {'yes' if r['checks']['halves'] else 'no'}",
              f"- crash rate at most 2 points above baseline: {'yes' if r['checks']['crash'] else 'no'}",
              f"- beats leadership alone (C): {'yes' if r['checks']['adds'] else 'no'}", '',
              '**Verdict:** ' + ('CONFIRMED: the combination adds an edge.' if r['passes'] else
                                 'NOT CONFIRMED: the combination does not pass; nothing in InvestorAce changes.'), '',
              '## Latest A signals', '', '| Date | Stock | 13 w | 26 w | Crash |', '|---|---|---:|---:|---|']
    for x in r['recent']:
        crash = '—' if x['crash'] is None else ('yes' if x['crash'] else 'no')
        lines.append(f"| {x['date']} | {x['sym']} | {_p(x['r13'])} | {_p(x['r26'])} | {crash} |")
    lines += ['', 'Research only: no trading rule in InvestorAce reads this.', '']
    return '\n'.join(lines)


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
    sectors = {}
    for cik in ciks:
        sub = mu.parse_submission(sec.get_json(mu.submissions_url(cik), tries=2))
        if sub:
            sectors[tickers[cik]] = mu.sector_from_sic(sub['sic'])
    wanted = sorted(sectors)
    weeklies = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start=START, auto_adjust=True, progress=False, threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
                if len(fr) > 300:
                    weeklies[s] = weekly(fr)
    r = study(weeklies, sectors)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted),
                         priced=len(weeklies),
                         sectors={k: sum(1 for s in weeklies if sectors.get(s) == k) for k in sorted(set(sectors.values()))})
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))
    print(f"coverage: {r['coverage']}")


if __name__ == '__main__':
    main()
