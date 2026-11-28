"""Time of a buy within the day: premarket, open, 30-60 minutes after the open, or the close (user's request,
28 Nov 2026, after the three 'now' accounts).

For a buy-and-hold position the time of the buy only changes the entry price, so each timing is compared by the
return from its price to the same day's close: a positive mean says buying earlier paid, a negative one that the
close was cheaper. Yahoo limits intraday history, so each timing uses the longest data it has:
  open vs close        daily bars since 1993 (SPY), 2003 (RSP), 1999 (QQQ);
  10:30 vs close       hourly bars, about two years (the bar from 09:30 closes at 10:30);
  10:00 vs close       30-minute bars, about 60 days;
  premarket vs close   1-minute bars with pre/post market, about 7 days (the last premarket trade).
Mondays are shown apart (the 'now' accounts buy on a Monday). No costs: the open and premarket have wider spreads,
so a real order there costs more than in this table. Research only.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'entry_time.json'
OUT_MD = ROOT / 'backtests' / 'entry_time.md'
SYMBOLS = ('SPY', 'RSP', 'QQQ')
NY = 'America/New_York'


def stats(r):
    """Summary of entry-to-close returns (a Series)."""
    r = r.dropna()
    if not len(r):
        return dict(n=0)
    return dict(n=int(len(r)), mean=float(r.mean()), median=float(r.median()), up=float((r > 0).mean()),
                worst=float(r.min()), best=float(r.max()))


def daily_study(bars):
    """bars: daily OHLC (DataFrame with Open, Close). Open-to-close returns, all days and Mondays, by decade."""
    r = bars['Close'] / bars['Open'] - 1
    out = dict(all=stats(r), monday=stats(r[r.index.dayofweek == 0]))
    out['by_period'] = {f'{lo}-{hi}': stats(r[(r.index.year >= lo) & (r.index.year <= hi)])
                        for lo, hi in ((1993, 1999), (2000, 2009), (2010, 2019), (2020, 2030))}
    # the overnight part, close to next open, for scale: where the returns of holding come from
    out['overnight'] = stats(bars['Open'] / bars['Close'].shift() - 1)
    return out


def intraday_study(bars, minute):
    """bars: intraday closes (Series, New York time). Return from the first bar at or after `minute` (New York
    minutes) to that day's last regular bar (by 16:00)."""
    s = bars.dropna()
    rows = {}
    for day, g in s.groupby(s.index.date):
        m = g.index.hour * 60 + g.index.minute
        entry = g[m >= minute]
        close = g[m < 16 * 60]
        if len(entry) and len(close):
            rows[pd.Timestamp(day)] = close.iloc[-1] / entry.iloc[0] - 1
    r = pd.Series(rows, dtype=float)
    return dict(all=stats(r), monday=stats(r[r.index.dayofweek == 0]))


def premarket_study(bars):
    """bars: 1-minute closes with pre/post market (New York time). Last premarket trade (before 09:30) to the close."""
    s = bars.dropna()
    rows = {}
    for day, g in s.groupby(s.index.date):
        m = g.index.hour * 60 + g.index.minute
        pre, close = g[m < 9 * 60 + 30], g[(m >= 9 * 60 + 30) & (m < 16 * 60)]
        if len(pre) and len(close):
            rows[pd.Timestamp(day)] = close.iloc[-1] / pre.iloc[-1] - 1
    r = pd.Series(rows, dtype=float)
    return dict(all=stats(r), monday=stats(r[r.index.dayofweek == 0]))


def _ny(frame):
    frame.index = frame.index.tz_convert(NY) if frame.index.tz is not None else frame.index.tz_localize(NY)
    return frame


def fetch(download=None):
    import yfinance as yf
    download = download or (lambda **k: yf.download(list(SYMBOLS), auto_adjust=True, progress=False, threads=True,
                                                     group_by='column', **k))
    daily = download(start='1993-01-01', interval='1d')
    hourly = _ny(download(period='730d', interval='1h')['Close'])
    half = _ny(download(period='60d', interval='30m')['Close'])
    minute = _ny(download(period='7d', interval='1m', prepost=True)['Close'])
    return daily, hourly, half, minute


def study(daily, hourly, half, minute):
    out = {}
    for sym in SYMBOLS:
        if sym not in daily['Close'].columns:
            continue
        bars = pd.DataFrame({'Open': daily['Open'][sym], 'Close': daily['Close'][sym]}).dropna()
        out[sym] = dict(start=str(bars.index[0].date()), open_to_close=daily_study(bars),
                        at_1030_to_close=intraday_study(hourly[sym], 10 * 60 + 30) if sym in hourly else None,
                        at_1000_to_close=intraday_study(half[sym], 10 * 60) if sym in half else None,
                        premarket_to_close=premarket_study(minute[sym]) if sym in minute else None)
    return dict(schema='entry-time-v1', symbols=out)


def _p(x, d=3):
    return '—' if x is None else f'{100 * x:+.{d}f}%'


def report(r):
    lines = ['# Time of the buy within the day', '',
             'Return from each entry price to the same day\'s close. Positive: buying earlier was cheaper on average; '
             'negative: the close was cheaper. No costs (spreads are wider at the open and in the premarket).', '',
             '| Symbol | Entry | Data | Days | Mean to close | Median | Up days | Mondays: n / mean |',
             '|---|---|---|---:|---:|---:|---:|---|']
    names = (('open_to_close', 'Open', 'daily'), ('at_1000_to_close', '10:00', '30-min, ~60 d'),
             ('at_1030_to_close', '10:30', 'hourly, ~2 y'), ('premarket_to_close', 'Premarket', '1-min, ~7 d'))
    for sym, s in r['symbols'].items():
        for key, label, data in names:
            c = s.get(key)
            if not c or not c['all'].get('n'):
                continue
            a, m = c['all'], c['monday']
            lines.append(f"| {sym} | {label} | {data}{' since ' + s['start'][:4] if key == 'open_to_close' else ''} | "
                         f"{a['n']} | {_p(a['mean'])} | {_p(a['median'])} | {100 * a['up']:.0f}% | "
                         f"{m.get('n', 0)} / {_p(m.get('mean'))} |")
    lines += ['', '## Open to close by period, and the overnight part', '',
              '| Symbol | Period | Days | Mean open to close | Up days |', '|---|---|---:|---:|---:|']
    for sym, s in r['symbols'].items():
        oc = s['open_to_close']
        for period, c in oc['by_period'].items():
            if c.get('n'):
                lines.append(f"| {sym} | {period} | {c['n']} | {_p(c['mean'])} | {100 * c['up']:.0f}% |")
        o = oc['overnight']
        lines.append(f"| {sym} | overnight (close to next open), all | {o['n']} | {_p(o['mean'])} | {100 * o['up']:.0f}% |")
    return '\n'.join(lines) + '\n'


def main():
    result = study(*fetch())
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=lambda o: o.item()) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(result), encoding='utf-8')
    print(report(result))


if __name__ == '__main__':
    main()
