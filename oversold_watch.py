"""Oversold Watch alarm for the watchlist "Blue", which also holds the whole InvestorAce™ universe (user's request,
29 Nov 2026).

After each US close: weekly RSI 14 of COMPLETED weeks (a week counts once its Friday has closed) and daily RSI 14.
Only a new weekly close below 30 raises the alarm (user's request, 29 Nov 2026: alarms only on what showed an
edge; signal_lab.py: +4.0% over 20 sessions vs a normal day). The daily RSI is recorded for context, never alarmed. New signals are
written to oversold-watch/latest.json; the workflow posts them once on the panic thread (issue 241), so GitHub
notifies the user. A reason to review the company, not an order.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import signal_lab as sl

ROOT = Path(__file__).resolve().parent
LATEST = ROOT / 'oversold-watch' / 'latest.json'
LEVEL = 30.


def read_signals(close, today=None):
    """{'weekly': (date, rsi) or None, 'daily': (date, rsi) or None, 'weekly_rsi', 'daily_rsi'} for one symbol.
    Weekly uses completed weeks only: the current week counts when today is its last session (Friday close)."""
    close = close.dropna()
    if len(close) < 60:
        return None
    last = close.index[-1]
    today = pd.Timestamp(today or last)
    weeks = close.resample('W-FRI').last().dropna()
    if len(weeks) and weeks.index[-1] > today.normalize() and today.weekday() < 4:
        weeks = weeks.iloc[:-1]                    # the week in progress does not count before its Friday
    wr = sl.rsi(weeks, 14)
    dr = sl.rsi(close, 14)
    out = dict(weekly_rsi=round(float(wr.iloc[-1]), 1) if len(wr) and wr.iloc[-1] == wr.iloc[-1] else None,
               daily_rsi=round(float(dr.iloc[-1]), 1) if dr.iloc[-1] == dr.iloc[-1] else None, weekly=None, daily=None)
    if len(wr) > 1 and wr.iloc[-1] < LEVEL <= wr.iloc[-2]:
        out['weekly'] = (str(weeks.index[-1].date()), round(float(wr.iloc[-1]), 1))
    if len(dr) > 1 and dr.iloc[-1] < LEVEL <= dr.iloc[-2]:
        out['daily'] = (str(last.date()), round(float(dr.iloc[-1]), 1))
    return out


def run(closes, previous=None, today=None):
    """closes: {symbol: Series}. Returns the snapshot with 'new' signals not reported before."""
    previous = previous or {}
    seen = set(previous.get('seen', []))
    rows, new = {}, []
    for sym, c in closes.items():
        r = read_signals(c, today)
        if not r:
            continue
        rows[sym] = r
        for kind in ('weekly',):                   # the daily cross is weaker (t 2.0) and raises no alarm
            if r[kind]:
                key = f'{sym}:{kind}:{r[kind][0]}'
                if key not in seen:
                    new.append(dict(symbol=sym, kind=kind, date=r[kind][0], rsi=r[kind][1]))
                    seen.add(key)
    watch = sorted(s for s, r in rows.items() if r['weekly_rsi'] is not None and r['weekly_rsi'] < LEVEL)
    return dict(schema='oversold-watch-v1', as_of=datetime.now(timezone.utc).isoformat(timespec='minutes'),
                level=LEVEL, new=new, weekly_below=watch, rows=rows, seen=sorted(seen)[-500:])


def message(snapshot):
    new = snapshot['new']
    if not new:
        return ''
    weekly = [n for n in new if n['kind'] == 'weekly']
    if not weekly:
        return ''
    lines = ['Oversold Watch (watchlist Blue)',
             'Buy-watch, weekly RSI closed below 30: ' + ', '.join(f"{n['symbol']} ({n['rsi']})" for n in weekly)]
    lines.append('Review the company (InvestorAce™ label, news) before buying; backtest: weekly +4% vs a normal day over '
                 '20 sessions, not proven to the full standard. Not an order.')
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import engine
    # the Blue watchlist holds every InvestorAce universe member since 29 Nov 2026 (user's request)
    symbols = sorted(set(sl.BLUE) | {row.get('yf') or key for key, row in engine.DATA.items()})
    raw = yf.download(symbols, period='2y', auto_adjust=True, progress=False, threads=True)['Close']
    raw.index = raw.index.tz_localize(None) if raw.index.tz is not None else raw.index
    try:
        previous = json.loads(LATEST.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        previous = {}
    snap = run({s: raw[s] for s in raw.columns}, previous, today=pd.Timestamp.now(tz='America/New_York').tz_localize(None))
    LATEST.parent.mkdir(parents=True, exist_ok=True)
    LATEST.write_text(json.dumps(snap, indent=1) + '\n', encoding='utf-8')
    Path('oversold-message.txt').write_text(message(snap), encoding='utf-8')
    print(message(snap) or 'no new oversold signal', '\nweekly RSI below 30:', ', '.join(snap['weekly_below']) or 'none')


if __name__ == '__main__':
    main()
