"""Three display-only checks next to the automatic model signal (user's request, 10 Dec 2026).

Adobe showed "Buy" in the scoreboard while its own scorecard put the buy zone far lower
and the stock was in a falling trend. Nothing here changes a label, a score or a rank:
the falling-knife flags failed their backtest (backtests/knife_filter.md, #359), so they
may inform the reader but not the rule.

  1. entry   the model's own price limits: Buy / Strong Buy up to which price
  2. zone    the scorecard's cash-valuation buy zone where a scorecard exists, and a
             conflict note when the model says Buy above that zone
  3. trap    "falling trend" hint: weekly close below its 40-week average and that
             average lower than 4 weeks earlier (flag B of the knife study, t = 1.0)
"""

import json
from html import escape
from pathlib import Path

import stock_scorecard

SMA_WEEKS, SLOPE_WEEKS = 40, 4
BUY_LABELS = ('Buy', 'Strong Buy')

CSS = """
.signal-check{display:block;font-size:11px;line-height:1.55;margin-top:4px;max-width:230px}
.signal-check.entry{color:var(--mu)}.signal-check.zone{color:#b7cee2}
.signal-check.conflict{color:#e5b45c;font-weight:600}.signal-check.trap{color:#f06a6a;font-weight:600}
"""


def falling_trend(close):
    """Weekly trend reading from a daily close series (pandas, DatetimeIndex) or None."""
    try:
        weekly = close.dropna().resample('W-FRI').last().dropna()
    except Exception:
        return None
    if len(weekly) < SMA_WEEKS + SLOPE_WEEKS:
        return None
    sma = weekly.rolling(SMA_WEEKS).mean()
    last, now, before = float(weekly.iloc[-1]), float(sma.iloc[-1]), float(sma.iloc[-1 - SLOPE_WEEKS])
    return dict(close=round(last, 4), sma40=round(now, 4), sma40_4w_ago=round(before, 4),
                falling=bool(last < now and now < before), week=weekly.index[-1].date().isoformat())


def scorecard_zone(ticker, folder=None):
    """Buy / Strong Buy zone of the English scorecard for `ticker`, or None."""
    path = Path(folder or stock_scorecard.FACTS) / f'{ticker.upper()}.json'
    if not path.exists():
        return None
    try:
        facts = json.loads(path.read_text(encoding='utf-8'))
        v = stock_scorecard.valuation(facts['valuation'], facts['price'])
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        return None
    return dict(buy=v['buy'], strong_buy=v['strong_buy'], currency=facts.get('currency'),
                period=facts.get('tag'), condition=(facts.get('valuation') or {}).get('condition'))


def _money(value):
    return format(value, ',.2f')


def checks(ticker, item, trend, currency, folder=None):
    """Plain data for the three checks, so tests do not parse HTML."""
    label = (item or {}).get('label')
    t = (item or {}).get('price_thresholds') or {}
    price = t.get('price') or (item or {}).get('price')
    zone = scorecard_zone(ticker, folder)
    if zone and zone.get('currency') and currency and zone['currency'] != currency:
        zone = None   # a card in another currency line cannot be compared with this quote
    conflict = bool(zone and label in BUY_LABELS and price and price > zone['buy'])
    trap = bool(trend and trend.get('falling'))
    return dict(label=label, price=price, buy=t.get('buy'), strong_buy=t.get('strong_buy'),
                zone=zone, conflict=conflict, trap=trap, trend=trend)


def html(ticker, item, trend, currency, folder=None):
    c = checks(ticker, item, trend, currency, folder)
    out = []
    limits = [f'{name} ≤ {_money(value)}' for name, value in (('Buy', c['buy']), ('Strong Buy', c['strong_buy']))
              if value is not None]
    if limits:
        out.append('<span class="signal-check entry">Model: ' + escape(' · '.join(limits)) + '</span>')
    if c['zone']:
        z = c['zone']
        out.append('<span class="signal-check zone">Scorecard ' + escape(z.get('period') or '') + ': Buy ≤ '
                   + _money(z['buy']) + ' · Strong Buy ≤ ' + _money(z['strong_buy']) + '</span>')
    if c['conflict']:
        out.append('<span class="signal-check conflict" title="' + escape(c['zone'].get('condition') or '', quote=True)
                   + '">⚠ Model and scorecard disagree: price above the scorecard buy zone</span>')
    if c['trap']:
        tr = c['trend']
        out.append('<span class="signal-check trap" title="Flag B of the falling-knife study: not confirmed by the '
                   'backtest (t = 1.0). Display only; label and rank unchanged.">▼ Falling trend: below a falling '
                   f'40-week average ({_money(tr["sma40"])}) · not backtest-confirmed</span>')
    return ''.join(out)
