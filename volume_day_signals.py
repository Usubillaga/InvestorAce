"""InvestorAce™: the current heavy-volume days (owner, 28 Dec 2026: "a card with the current 2x volume signals").

Same definitions as volume_day_study.py: volume / mean of the previous 20 sessions, 2x to 3x or above 3x, down or up
against the previous close, close >= $5, 20-day dollar volume >= $1M. Lists every signal of the last 10 completed
sessions with the return since the next open, the S&P 500 over the same days, the Weinstein stage, the RSI and the
move in standard deviations (sigma_move_study.zscore). Each session also
gets the median volume ratio of all liquid stocks: on index and options expiry days almost everything trades heavily,
so a 2x day says nothing about the single stock there.

Runs in the research-study workflow (Yahoo prices); writes backtests/volume_day_signals.json. A list, not a buy signal.
"""
import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_allus_study as ha
import hammer_volume_study as hv
import insider_paper_watch as ip
import sigma_move_study as sm
import volume_day_direction_study as dd
import volume_day_study as vd

OUT = Path(__file__).resolve().parent / 'backtests' / 'volume_day_signals.json'
SESSIONS, HISTORY_DAYS = 10, 600


def last_complete(now):
    """The last calendar day whose US session is over (21:20 UTC; an hour late in summer time does no harm)."""
    return (now if (now.hour, now.minute) >= (21, 20) else now - timedelta(days=1)).date()


def fetch_recent(tickers, now=None):
    import yfinance as yf
    start = ((now or datetime.now(timezone.utc)) - timedelta(days=HISTORY_DAYS)).date()
    raw = yf.download(sorted(tickers), start=str(start), auto_adjust=True, progress=False, threads=True, group_by='ticker')
    errors = ' '.join(str(e) for e in getattr(yf.shared, '_ERRORS', {}).values())
    return raw, ('RateLimit' in errors or 'Too Many Requests' in errors)


def names():
    import urllib.request
    agent = os.environ.get('SEC_USER_AGENT') or 'InvestorAce research bot research@example.com'
    req = urllib.request.Request(ha.TICKERS_URL, headers={'User-Agent': agent})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode('utf-8'))['data']
    keep = set(ha.universe(data))
    return {t: n for _, n, t, _ in data if t in keep}


def signals(ticker, f, idx, sessions):
    """(signal rows, {session: volume ratio}) of one stock; f and idx hold completed sessions only."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    if len(f) < 60:
        return [], {}
    o, h, l, c, v = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    avg = pd.Series(v).shift(1).rolling(vd.VOL_WINDOW, min_periods=vd.VOL_WINDOW).mean().to_numpy()
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    rows, ratios, stage = [], {}, None
    rsi, z = dd.rsi(c), sm.zscore(c)
    for i in range(len(c) - len(sessions) - 2, len(c)):
        if i < 1 or f.index[i] not in sessions or not avg[i] > 0:
            continue
        if not (c[i] >= ha.MIN_PRICE and dollar[i] >= ha.MIN_DOLLAR_VOL):
            continue
        ratio, move = v[i] / avg[i], c[i] / c[i - 1] - 1
        day = str(f.index[i].date())
        ratios[day] = ratio
        if ratio < vd.LOW or not move:
            continue
        if stage is None:
            stage = ip.weekly_stage(f['Close']) or (None,)
        row = {'ticker': ticker, 'date': day, 'side': 'up' if move > 0 else 'down', 'ratio': ratio, 'move': move,
               'close': c[i], 'last': c[-1], 'dollar': dollar[i], 'stage': stage[0],
               'place': (c[i] - l[i]) / (h[i] - l[i]) if h[i] > l[i] else 0.5, 'since': None, 'spx': None,
               'held': len(c) - 1 - i, 'rsi': float(rsi[i]), 'sigma': float(z[i])}
        if i + 1 < len(c) and o[i + 1] > 0:
            row['since'] = c[-1] / o[i + 1] - 1
            row['spx'] = float(idx['Close'].iloc[-1] / idx['Open'].loc[f.index[i + 1]] - 1)
        rows.append(row)
    return rows, ratios


def main():
    import panic_backtest as pb
    now = datetime.now(timezone.utc)
    end = pd.Timestamp(last_complete(now))
    name = names()
    members = {pb.yahoo(t) for t in pb.fetch_members()[-1][1]}
    idx = hv.download(['^GSPC'], fetch=fetch_recent).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo')
    idx = idx[idx.index <= end]
    sessions = set(idx.index[-SESSIONS:])
    tickers = sorted(set(name) | members)
    rows, ratios, got = [], {}, 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK], fetch=fetch_recent)
        for t, f in frames.items():
            f = f[f.index <= end]
            if not len(f) or f.index[-1] != idx.index[-1]:                 # stale or halted: no current signal
                continue
            got += 1
            r, q = signals(t, f, idx, sessions)
            rows += [{**x, 'name': name.get(t, t), 'member': t in members} for x in r]
            for day, x in q.items():
                ratios.setdefault(day, []).append(x)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)}', file=sys.stderr, flush=True)
    days = {d: {'median_ratio': float(np.median(x)), 'stocks': len(x), 'heavy': float(np.mean(np.array(x) >= vd.LOW))}
            for d, x in sorted(ratios.items())}
    rows.sort(key=lambda r: (r['date'], r['dollar']), reverse=True)
    clean = [{k: (None if isinstance(v, float) and not math.isfinite(v) else v) for k, v in r.items()} for r in rows]
    out = {'asof': str(idx.index[-1].date()), 'made': now.isoformat(timespec='seconds'), 'stocks': got, 'days': days,
           'rows': clean}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    print(f'# Heavy-volume days, last {SESSIONS} sessions to {out["asof"]}\n\n{got:,} stocks, {len(rows):,} signals.')
    for d, x in days.items():
        print(f'- {d}: median ratio {x["median_ratio"]:.2f}, 2x or more {x["heavy"] * 100:.0f}% of {x["stocks"]:,}')


if __name__ == '__main__':
    main()
