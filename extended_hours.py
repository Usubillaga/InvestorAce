"""InvestorAce™ premarket and after-hours prices for the chart scan (owner, 2 Jan 2027).

Reads Yahoo's 5-minute bars with extended hours for the US listings of the universe and writes one small file with the
latest premarket or after-hours candle of each stock and the regular session it is measured against. extended-hours.yml
keeps that file as the single commit of the branch `live-prices`; chart-scan.html reads it from there, so no site build is
needed. Display only: no label, score, trading rule or stored quote reads it.

High and low come from the closes of the 5-minute bars, because single prints outside the session are often wrong.
Alpaca is asked only for what Yahoo did not deliver, under the owner's decision of 30 Dec 2026 (the owner answers for its
terms; deleting the two secrets switches it off). Its free plan gives prices older than 16 minutes; the row names it.
A stock without trades outside the session is left out, never filled.
"""
import argparse
import json
import math
from datetime import date, datetime, time, timezone
from pathlib import Path

VERSION, BATCH, MAX_MOVE, MIN_SHARE = 1, 80, .6, .5
OPEN, CLOSE, EARLY = time(9, 30), time(16), time(13)
EARLY_DAYS = {date(2027, 11, 26), date(2028, 7, 3), date(2028, 11, 24)}         # NYSE closes at 13:00


def candle(rows, closes_only):
    """{o, h, l, c, t} of [(time, open, high, low, close)]."""
    top = [max(r[1], r[4]) if closes_only else r[2] for r in rows]
    low = [min(r[1], r[4]) if closes_only else r[3] for r in rows]
    r6 = lambda x: float(f'{x:.6g}')
    return {'o': r6(rows[0][1]), 'h': r6(max(top)), 'l': r6(min(low)), 'c': r6(rows[-1][4]), 't': int(rows[-1][0].timestamp())}


def reading(rows):
    """The latest extended session of one stock, or None. rows = [(New York time, o, h, l, c)], oldest first."""
    rows = [r for r in rows if all(math.isfinite(x) and x > 0 for x in r[1:])]
    if not rows:
        return None
    days = {}
    for r in rows:
        day, clock = r[0].date(), r[0].time()
        part = 'pre' if clock < OPEN else 'reg' if clock < (EARLY if day in EARLY_DAYS else CLOSE) else 'post'
        days.setdefault(day, {}).setdefault(part, []).append(r)
    day = max(days)
    phase = 'post' if 'post' in days[day] else 'pre' if 'pre' in days[day] else None
    base = max((d for d in days if 'reg' in days[d] and (d < day or phase == 'post')), default=None)
    if phase is None or base is None or (phase == 'post' and base != day):
        return None
    ref, ext = candle(days[base]['reg'], False), candle(days[day][phase], True)
    if abs(ext['c'] / ref['c'] - 1) > MAX_MOVE:                                  # split or wrong print
        return None
    return {'phase': phase, 'day': str(day), **ext, 'ref': {'day': str(base), **{k: ref[k] for k in 'ohlc'}}}


def listings():
    import engine
    return {t: d.get('yf', t) for t, d in engine.DATA.items() if (d.get('cur') or 'USD') == 'USD' and '.' not in d.get('yf', t)}


def rows_of(frame):
    f = frame.dropna(subset=['Open', 'High', 'Low', 'Close'])
    times = f.index.tz_convert('America/New_York').to_pydatetime()
    return list(zip(times, *(f[k].astype(float) for k in ('Open', 'High', 'Low', 'Close'))))


def alpaca(symbols, now=None, get=None):
    """{Yahoo symbol: reading} from Alpaca's 5-minute bars, extended hours included; {} without the owner's keys."""
    import alpaca_probe
    from zoneinfo import ZoneInfo
    key, secret = alpaca_probe.credentials()
    if not symbols or not (get or key and secret):
        return {}
    now, zone = now or datetime.now(timezone.utc), ZoneInfo('America/New_York')
    raw, _ = alpaca_probe.raw_bars(sorted(symbols), now, get or (lambda p: alpaca_probe.request(p, key, secret)), timeframe='5Min', days=5)
    out = {}
    for s, bars in raw.items():
        rows = [(datetime.fromisoformat(b['t'].replace('Z', '+00:00')).astimezone(zone), *(float(b[k]) for k in 'ohlc')) for b in bars]
        if r := reading(rows):
            out[s] = {**r, 'src': 'Alpaca'}
    return out


def with_backup(symbols, primary=None, backup=alpaca):
    """Yahoo's readings, completed by the backup; a failing source never stops the other one."""
    try:
        got = (primary or collect)(symbols)
    except Exception as exc:
        print(f'Yahoo unavailable: {type(exc).__name__}')
        got = {}
    left = {t: s for t, s in symbols.items() if t not in got}
    if left:
        try:
            more = backup(sorted(set(left.values())))
        except Exception as exc:
            print(f'Alpaca unavailable: {type(exc).__name__}')
            more = {}
        got.update({t: more[s] for t, s in left.items() if s in more})
    return got


def compare(symbols, got, backup):
    """How well the backup matches Yahoo: counts only, never a price."""
    both = [(got[t], backup[s]) for t, s in symbols.items() if t in got and s in backup and got[t].get('src') is None]
    same = [(a, b) for a, b in both if (a['phase'], a['day']) == (b['phase'], b['day'])]
    near = sum(abs(a['c'] / b['c'] - 1) <= .01 for a, b in same)
    base = sum(abs(a['ref']['c'] / b['ref']['c'] - 1) <= .005 for a, b in same)
    return (f'Backup check: Alpaca has {len(backup)} of {len(symbols)}; same session as Yahoo {len(same)} of {len(both)}; '
            f'price within 1%: {near}; regular close within 0.5%: {base}')


def collect(symbols, download=None):
    if download is None:
        import yfinance
        download = yfinance.download
    out, names = {}, sorted(set(symbols.values()))
    for i in range(0, len(names), BATCH):
        part = names[i:i + BATCH]
        raw = download(part, period='5d', interval='5m', prepost=True, auto_adjust=False, progress=False, threads=True, group_by='ticker')
        for s in part:
            if raw is not None and len(raw) and s in raw.columns.get_level_values(0) and (r := reading(rows_of(raw[s]))):
                out[s] = r
    return {t: out[s] for t, s in symbols.items() if s in out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--check-backup', action='store_true')
    args = parser.parse_args()
    symbols = listings()
    got = with_backup(symbols)
    if args.check_backup:
        print(compare(symbols, got, alpaca(sorted(set(symbols.values())))))
    phases = {p: sum(r['phase'] == p for r in got.values()) for p in ('pre', 'post')}
    print(f'{len(got)} of {len(symbols)} US stocks: {phases["pre"]} premarket, {phases["post"]} after hours; '
          f'{sum("src" in r for r in got.values())} from Alpaca; days {", ".join(sorted({r["day"] for r in got.values()})) or "none"}')
    if len(got) < MIN_SHARE * len(symbols):
        raise SystemExit('Too few stocks; the file online stays as it is.')
    if args.output:
        args.output.write_text(json.dumps({'version': VERSION, 'at': int(datetime.now(timezone.utc).timestamp()), 'source': 'Yahoo Finance, Alpaca',
                                           'stocks': got}, separators=(',', ':'), allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
