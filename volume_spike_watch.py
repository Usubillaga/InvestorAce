"""Volume Spike Watch: prospective log of the volume signal from volume_breakout_backtest.py (owner's decision,
23 Dec 2026: "Spike-Signal als Beobachtungs-Scanner wöchentlich mitprotokollieren": ja).

Why only a log: in the 2006-2026 study (backtests/volume_breakout.md) SPIKE beat all stocks by +2.5% over 26 weeks
(t 2.2, positive in both halves), but it was one of four variants with no pass rule of its own, and its crash rate
was twice the average (19% vs ~9%). So it is watched, never traded.

Every Saturday, on the last completed week, with exactly the study's definitions (volume_breakout_backtest.signals):
  SPIKE  volume >= 3x the 10-week mean on an up week, close above a rising 30-week average
  V2     breakout over a 26-week base with volume >= 2x (the study's judged variant, logged as the comparison)
One entry per stock per 26 weeks per variant, as in the study. Universe: the study's (SEC filers with quarterly
revenue >= growth_base_backtest.MIN_QUARTER_REVENUE, priced on Yahoo).

Outcome, once 26 weeks have passed: return of the stock minus the return of RSP (equal-weight S&P 500) over the same
weeks. The study measured against the mean of all stocks; RSP is the nearest priced proxy, which the report says.
Fixed now, judged when at least 30 SPIKE entries have matured: mean excess > 0 with t >= 2.0 across entry weeks,
and the crash share (worst close within 13 weeks <= -20%) reported next to it. Passing would justify a scanner
page, still as a reason to look, never an order.
"""
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import volume_breakout_backtest as vb

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'volume-spike'
LOG = OUT / 'log.jsonl'
LATEST = OUT / 'latest.json'
BENCH = 'RSP'
HORIZON, CRASH_WEEKS, CRASH = 26, 13, -0.20
MIN_MATURED, T_PASS = 30, 2.0
WATCHED = ('SPIKE', 'V2')
TEXT = {
    'en': 'Volume Spike Watch, week to {week}: {spike} spike(s), {v2} volume breakout(s). Matured: {n} of {need} '
          'spike entries; mean 26-week excess vs RSP {ex}. Log only, not a buy signal.',
    'de': 'Volume Spike Watch, Woche bis {week}: {spike} Spike(s), {v2} Volumen-Ausbruch/-brüche. Ausgewertet: {n} von '
          '{need} Spike-Einträgen; mittlere 26-Wochen-Mehrrendite gegen RSP {ex}. Nur Protokoll, kein Kaufsignal.',
    'es': 'Volume Spike Watch, semana hasta {week}: {spike} pico(s), {v2} ruptura(s) con volumen. Evaluadas: {n} de '
          '{need} entradas de pico; exceso medio a 26 semanas frente a RSP {ex}. Solo registro, no es señal de compra.',
}


def hits(bars):
    """Entries of the last completed week common to the frames: [{ticker, variant, week, close, ratio, level}]."""
    if not bars:
        return None, []
    week = max(w.index[-1] for w in bars.values() if len(w))
    out = []
    for sym, w in bars.items():
        if not len(w) or w.index[-1] != week or len(w) < vb.BASE + vb.SMA:
            continue
        brk, hi, ratio, spike = vb.signals(w)
        t = len(w) - 1
        flags = {'SPIKE': bool(spike[t]), 'V2': bool(brk[t] and ratio[t] >= vb.HIGH_VOL)}
        for key in WATCHED:
            if flags[key]:
                out.append(dict(ticker=sym, variant=key, week=week.date().isoformat(),
                                close=round(float(w['Close'].iloc[t]), 4), ratio=round(float(ratio[t]), 2),
                                level=None if not np.isfinite(hi[t]) else round(float(hi[t]), 4)))
    return week.date().isoformat(), out


def new_entries(found, log):
    """Drop a hit when the same stock and variant was logged less than 26 weeks earlier (the study's spacing)."""
    last = {}
    for e in log:
        k = (e['ticker'], e['variant'])
        last[k] = max(last.get(k, e['week']), e['week'])
    keep = []
    for e in found:
        prev = last.get((e['ticker'], e['variant']))
        if prev and (pd.Timestamp(e['week']) - pd.Timestamp(prev)).days < vb.GAP * 7:
            continue
        keep.append(e)
    return keep


def mature(log, closes, bench):
    """Fill fwd26, bench26, excess26 and crash for entries whose 26 weeks have passed (weekly closes by ticker)."""
    for e in log:
        if e.get('excess26') is not None:
            continue
        w, b = closes.get(e['ticker']), bench
        if w is None or b is None:
            continue
        start = pd.Timestamp(e['week'])
        if start not in w.index or start not in b.index:
            continue
        i, j = w.index.get_loc(start), b.index.get_loc(start)
        if i + HORIZON >= len(w) or j + HORIZON >= len(b):
            continue
        fwd = w.iloc[i + HORIZON] / w.iloc[i] - 1
        ref = b.iloc[j + HORIZON] / b.iloc[j] - 1
        e['fwd26'], e['bench26'] = round(float(fwd), 4), round(float(ref), 4)
        e['excess26'] = round(float(fwd - ref), 4)
        e['crash13'] = bool(w.iloc[i + 1:i + 1 + CRASH_WEEKS].min() / w.iloc[i] - 1 <= CRASH)
    return log


def verdict(log, variant='SPIKE'):
    done = [e for e in log if e['variant'] == variant and e.get('excess26') is not None]
    by_week = pd.Series([e['excess26'] for e in done], index=[e['week'] for e in done], dtype=float)
    weekly = by_week.groupby(level=0).mean() if len(by_week) else by_week
    t = None
    if len(weekly) >= 2 and weekly.std(ddof=1) > 0:
        t = float(weekly.mean() / (weekly.std(ddof=1) / math.sqrt(len(weekly))))
    r = dict(variant=variant, matured=len(done), open=sum(1 for e in log if e['variant'] == variant) - len(done),
             mean_excess26=None if not done else round(float(by_week.mean()), 4),
             t_weeks=None if t is None else round(t, 2),
             crash13=None if not done else round(float(np.mean([e['crash13'] for e in done])), 3))
    r['status'] = ('collecting' if len(done) < MIN_MATURED else
                   'passes' if (r['mean_excess26'] or 0) > 0 and t is not None and t >= T_PASS else 'not confirmed')
    return r


def summary(week, found, spike):
    ex = '–' if spike['mean_excess26'] is None else f"{spike['mean_excess26'] * 100:+.1f}%"
    args = dict(week=week, spike=sum(e['variant'] == 'SPIKE' for e in found),
                v2=sum(e['variant'] == 'V2' for e in found), n=spike['matured'], need=MIN_MATURED, ex=ex)
    return {lang: s.format(**args) for lang, s in TEXT.items()}


def read_log():
    if not LOG.exists():
        return []
    return [json.loads(x) for x in LOG.read_text(encoding='utf-8').splitlines() if x.strip()]


def write(log, week, found, now):
    OUT.mkdir(exist_ok=True)
    LOG.write_text(''.join(json.dumps(e, sort_keys=True) + '\n' for e in log), encoding='utf-8')
    v = {k: verdict(log, k) for k in WATCHED}
    latest = dict(updated=now, week=week, hits=found, verdict=v, text=summary(week, found, v['SPIKE']),
                  rule=f'SPIKE judged after {MIN_MATURED} matured entries: mean 26-week excess vs {BENCH} > 0, '
                       f't >= {T_PASS} across entry weeks. Log only.')
    LATEST.write_text(json.dumps(latest, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return latest


def main():
    import yfinance as yf
    import market_universe as mu
    import growth_base_backtest as gb
    from weinstein_backtest import weekly
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    quarters = gb.collect(lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2),
                          range(gb.LAST_YEAR - 1, gb.LAST_YEAR + 1), fields=(('rev', gb.REVENUE, 'USD'),))
    log = read_log()
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= gb.MIN_QUARTER_REVENUE}
                    | {e['ticker'] for e in log if e.get('excess26') is None})
    bars = {}
    for i in range(0, len(wanted) + 1, 100):
        part = wanted[i:i + 100] + ([BENCH] if i == 0 else [])
        if not part:
            continue
        raw = yf.download(part, period='2y', auto_adjust=True, progress=False, threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Open', 'High', 'Low', 'Close', 'Volume']].dropna(subset=['Close'])
                if len(fr) > 60:
                    bars[s] = weekly(fr)
    bench = bars.pop(BENCH, None)
    week, found = hits(bars)
    found = new_entries(found, log)
    log = mature(log + found, {s: w['Close'] for s, w in bars.items()},
                 None if bench is None else bench['Close'])
    latest = write(log, week, found, datetime.now(timezone.utc).isoformat(timespec='seconds'))
    print(latest['text']['en'])
    for e in found:
        print(f"- {e['variant']} {e['ticker']} close {e['close']} volume {e['ratio']}x")
    print(f"Coverage: priced {len(bars)} of {len(wanted)}; SEC calls {sec.calls}, failures {sec.failures}.")


if __name__ == '__main__':
    main()
