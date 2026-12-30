"""InvestorAce™: the six ladder levels of every universe member, sized by its own volatility (owner, 30 Dec 2026).

Same rule as plan v50 of ladder_vol_study.py: 10 shares at the last completed close and 10 more after each further fall of
half a month of volatility (standard deviation of the daily log returns of the last 63 sessions, times sqrt(21)). The study
found it better than fixed 5% steps for all fallen stocks together, not better than the same number of shares at once, and
worse than fixed steps for calm stocks, so this is a list of prices, not a buy signal.

Beside it, from the stock's own last six years: how often it fell to each level within 126 sessions, and the median number
of sessions until its close first left one month of volatility around the starting price.

Runs in the research-study workflow (Yahoo prices); writes backtests/ladder_levels.json. No holdings of anybody are read.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_volume_study as hv
import insider_paper_watch as ip
import ladder_study as ls
import ladder_vol_study as lv

OUT = Path(__file__).resolve().parent / 'backtests' / 'ladder_levels.json'
YEARS, MIN_STARTS, YEAR = 6, 126, 252


def fetch(tickers, now=None):
    import yfinance as yf
    start = ((now or datetime.now(timezone.utc)) - timedelta(days=int(365.25 * YEARS))).date()
    raw = yf.download(sorted(tickers), start=str(start), auto_adjust=True, progress=False, threads=True, group_by='ticker')
    errors = ' '.join(str(e) for e in getattr(yf.shared, '_ERRORS', {}).values())
    return raw, ('RateLimit' in errors or 'Too Many Requests' in errors)


def touched(o, low, drops, life=ls.LIFE):
    """Share of starting days after which the low reached each drop within `life` sessions; None when too few."""
    n = len(o) - life + 1
    if n < MIN_STARTS:
        return None
    depth = np.lib.stride_tricks.sliding_window_view(low, life).min(axis=1) / o[:n] - 1
    return [float((depth <= -d + 1e-12).mean()) for d in drops]


def days_in_range(c, vol):
    """Median sessions until the close first leaves +/- one month of volatility; None when too few finished starts."""
    a, out = np.log(c), []
    for i in np.flatnonzero(vol > 0):
        if i + YEAR >= len(a):
            break
        gone = np.flatnonzero(np.abs(a[i + 1:i + YEAR + 1] - a[i]) > vol[i] * np.sqrt(lv.MONTH))
        out.append(gone[0] + 1 if gone.size else YEAR + 1)
    return float(np.median(out)) if len(out) >= MIN_STARTS else None


def levels(f):
    """The row of one stock from its completed daily bars, or None without 63 daily returns."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
    f = f[(f['Open'] > 0) & (f['Low'] > 0) & (f['Close'] > 0)]
    vol = np.log(f['Close']).diff().rolling(lv.WINDOW).std().to_numpy()
    if not len(f) or not vol[-1] > 0:
        return None
    price, drops = float(f['Close'].iloc[-1]), lv.drops('v50', vol[-1])
    month = float(vol[-1] * np.sqrt(lv.MONTH))
    stage = ip.weekly_stage(f['Close'])
    return {'date': str(f.index[-1].date()), 'price': price, 'vol': float(vol[-1]), 'month': month,
            'drops': drops, 'levels': [price * (1 - d) for d in drops],
            'range': [price * float(np.exp(-month)), price * float(np.exp(month))],
            'touched': touched(f['Open'].to_numpy(float), f['Low'].to_numpy(float), drops),
            'days_in_range': days_in_range(f['Close'].to_numpy(float), vol), 'sessions': len(f),
            'stage': stage[0] if stage else None, 'high': float(f['High'].iloc[-YEAR:].max())}


def main():
    import engine
    now = datetime.now(timezone.utc)
    today = pd.Timestamp(now.date())                                       # today's bar may still be running
    rows = {t: d for t, d in engine.DATA.items() if d.get('yf')}
    pairs = {c: f'EUR{c.upper()}=X' for c in {d.get('cur') for d in rows.values()} if c and c != 'EUR'}
    frames = hv.download({d['yf'] for d in rows.values()} | set(pairs.values()), fetch=fetch)
    frames = {t: f[f.index < today] for t, f in frames.items()}
    fx = {c: float(frames[p]['Close'].iloc[-1]) * (100 if c == 'GBp' else 1)          # London quotes in pence
          for c, p in pairs.items() if p in frames and len(frames[p])}
    out, missing = {}, [t for t in engine.DATA if t not in rows]
    for t, d in sorted(rows.items()):
        f = frames.get(d['yf'])
        if f is not None and d.get('primary_perimeter_since'):
            f = f[f.index >= pd.Timestamp(d['primary_perimeter_since'])]
        row = levels(f) if f is not None and len(f) else None
        if row is None:
            missing.append(t)
        else:
            out[t] = {'name': d.get('name') or t, 'cur': d.get('cur'), 'yf': d['yf'], **row}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({'made': now.isoformat(timespec='seconds'), 'per_eur': fx, 'rows': out, 'missing': missing},
                              indent=1, allow_nan=False) + '\n', encoding='utf-8')
    print(f'# Ladder levels by volatility\n\n{len(out)} stocks, without prices: {", ".join(missing) or "none"}. '
          f'Currencies per euro: {fx}')
    if len(out) < 0.9 * len(rows):
        print('fewer than 90% of the stocks have prices', file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
