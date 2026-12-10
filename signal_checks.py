"""Three display-only checks next to the automatic model signal (user's request, 10 Dec 2026).

Adobe showed "Buy" in the scoreboard while its own scorecard put the buy zone far lower
and the stock was in a falling trend. Nothing here changes a label, a score or a rank:
the falling-knife flags failed their backtest (backtests/knife_filter.md, #359), so they
may inform the reader but not the rule.

  1. entry   the model's own price limits: Buy / Strong Buy up to which price
  2. zone    the scorecard's cash-valuation buy zone where a scorecard exists, and a
             conflict note when the model says Buy above that zone
  3. trap    falling trend: weekly close below its 40-week average and that average
             lower than 4 weeks earlier (Weinstein stage 4)

Rule G1 (user's decision, 10 Dec 2026, backtests/trend_gate.md): a Buy or Strong Buy in a
falling trend is "wait for trend": ranked behind every Buy without it and not opened as a
new position. Cheap stocks in a falling trend fell 20% or more within 13 weeks in 18.7% of
cases vs 10.4% (t = 7.1, both halves) at no cost in return; the study's portfolio-drawdown
check (b) was missed, the user adopted the rule anyway. Label and score are unchanged.
Extended to stage 3 (topping: close below a still-rising average) by the user's decision the
same day, from the study's stage table (information, no pass rule): crash rate stage 1 10.1%,
2 9.2%, 3 16.2%, 4 18.7%; 13-week excess return differences not significant (|t| < 1.5).

Stages (weekly chart, simplified Weinstein): 2 advancing = close above a rising 40-week
average; 4 declining = close below a falling one; 1 basing = close above a still-falling
average; 3 topping = close below a still-rising average.
"""

import json
from html import escape
from pathlib import Path

import stock_scorecard

SMA_WEEKS, SLOPE_WEEKS = 40, 4
BUY_LABELS = ('Buy', 'Strong Buy')
WAIT_STAGES = (3, 4)
STAGES = {1: 'Stage 1 · basing', 2: 'Stage 2 · advancing', 3: 'Stage 3 · topping', 4: 'Stage 4 · declining'}

CSS = """
.signal-check{display:block;font-size:11px;line-height:1.55;margin-top:4px;max-width:230px}
.signal-check.entry{color:var(--mu)}.signal-check.zone{color:#b7cee2}
.signal-check.conflict{color:#e5b45c;font-weight:600}.signal-check.trap{color:#f06a6a;font-weight:600}
.signal-check.stage{color:var(--mu)}.signal-check.eur{color:#b7cee2}.pill.trend-wait{color:#e5b45c;border:1px solid currentColor;margin-left:4px}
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
                falling=bool(last < now and now < before), stage=stage(last, now, before),
                week=weekly.index[-1].date().isoformat())


def stage(close, sma, sma_before):
    above, rising = close > sma, sma > sma_before
    return 2 if above and rising else 1 if above else 3 if rising else 4


def gate(label, trend):
    """Rule G1: WAIT for a Buy/Strong Buy in stage 3 or 4 (weekly); None when no trend is known."""
    if not trend:
        return None
    below = trend.get('falling') or trend.get('stage') in WAIT_STAGES
    return dict(rule='G1', status='WAIT' if label in BUY_LABELS and below else 'OPEN',
                stage=trend.get('stage'), close=trend.get('close'), sma40=trend.get('sma40'),
                sma40_4w_ago=trend.get('sma40_4w_ago'), week=trend.get('week'))


def waiting(item):
    return ((item or {}).get('trend_gate') or {}).get('status') == 'WAIT'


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


def eurusd_from_pulse(pulse):
    """The build's EUR/USD close (USD per euro) from the market pulse, with its date."""
    for move in (pulse or {}).get('moves') or []:
        if move.get('symbol') == 'EURUSD=X' and isinstance(move.get('close'), (int, float)) and move['close'] > 0:
            return dict(rate=move['close'], date=move.get('date'))
    return None


def eur_line(item, currency, eurusd):
    """US-dollar price and model limits in euros at the build's dated EUR/USD close.

    Display only: euros = dollars / EURUSD. A German venue's euro quote differs by its
    own spread and by FX moves since that close.
    """
    rate = (eurusd or {}).get('rate')
    if currency != 'USD' or not rate or rate <= 0:
        return None
    t = (item or {}).get('price_thresholds') or {}
    values = dict(price=t.get('price') or (item or {}).get('price'), buy=t.get('buy'), strong_buy=t.get('strong_buy'))
    eur = {k: v / rate for k, v in values.items() if isinstance(v, (int, float)) and v > 0}
    return dict(eur, rate=rate, date=(eurusd or {}).get('date')) if eur.get('price') else None


def html(ticker, item, trend, currency, folder=None, eurusd=None):
    c = checks(ticker, item, trend, currency, folder)
    out = []
    e = eur_line(item, currency, eurusd)
    if e:
        parts = [_money(e['price']) + ' €'] + [f'{name} ≤ {_money(e[key])} €' for name, key in
                                             (('Buy', 'buy'), ('Strong Buy', 'strong_buy')) if key in e]
        out.append('<span class="signal-check eur" data-eurusd="' + format(e['rate'], '.4f') + '">In EUR: '
                   + escape(' · '.join(parts)) + '<br><small>EUR/USD ' + format(e['rate'], '.4f')
                   + (' · ' + escape(str(e['date'])) if e.get('date') else '') + '</small></span>')
    limits = [f'{name} ≤ {_money(value)}' for name, value in (('Buy', c['buy']), ('Strong Buy', c['strong_buy']))
              if value is not None]
    if limits:
        out.append('<span class="signal-check entry">Model: ' + escape(' · '.join(limits)) + '</span>')
    if c['zone']:
        z = c['zone']
        # The card period (e.g. "Q4 FY2026") is English source text: keep it out of the translated line.
        out.append('<span class="signal-check zone" data-scorecard-period="' + escape(z.get('period') or '', quote=True)
                   + '">Scorecard buy zone: Buy ≤ ' + _money(z['buy']) + ' · Strong Buy ≤ ' + _money(z['strong_buy'])
                   + '</span>')
    if c['conflict']:
        out.append('<span class="signal-check conflict">⚠ Model and scorecard disagree: '
                   'price above the scorecard buy zone</span>')
    if c['trap']:
        tr = c['trend']
        out.append('<span class="signal-check trap">▼ Falling trend: below a falling 40-week average'
                   f' ({_money(tr["sma40"])})'
                   + (' · no new entry until the trend turns' if waiting(item) else '') + '</span>')
    elif c['trend'] and c['trend'].get('stage') == 3 and waiting(item):
        out.append('<span class="signal-check trap">Topping: below a still-rising 40-week average'
                   f' ({_money(c["trend"]["sma40"])}) · no new entry until the trend turns</span>')
    if c['trend'] and c['trend'].get('stage') in STAGES:
        out.append('<span class="signal-check stage">' + STAGES[c['trend']['stage']] + ' (weekly)</span>')
    return ''.join(out)
