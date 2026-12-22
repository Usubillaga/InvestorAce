"""Paper portfolios that test the automatic InvestorAce™ labels out of sample.

A portfolio file in paper_trades/ freezes its holdings, weights, entry and
exit dates before the entry date. The nightly build records the recent
closes of every tracked symbol (macro.pulse.tracked), so the evaluation
reads entry and exit closes from committed snapshots and never from
hindsight. Nothing here changes a score, a label or the real portfolio.
"""
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT / 'paper_trades'
TRACK_DAYS_AFTER_EXIT = 5
ROUND2 = 'v18-2026-11-24'
ROUND2_FILES = {
    '2026-11-24-round2-rules-v18.json': 'rules',
    '2026-11-24-round2-pure-model-v18.json': 'score',
}


def load(folder=FOLDER):
    out = []
    for path in sorted(Path(folder).glob('*.json')):
        doc = json.loads(path.read_text(encoding='utf-8'))
        if doc.get('schema') == 'paper-portfolio-v1':
            if path.name in ROUND2_FILES:
                doc['comparison_group'] = ROUND2
            out.append(dict(doc, _file=path.name))
    return out


def _symbols(doc):
    symbols = [h['yahoo'] for h in doc.get('holdings', [])]
    symbols += [h['yahoo'] for h in (doc.get('control_basket') or {}).get('holdings', [])]
    symbols += [h['yahoo'] for h in (doc.get('discretionary') or {}).get('holdings', [])]
    if doc.get('benchmark', {}).get('yahoo'):
        symbols.append(doc['benchmark']['yahoo'])
    return symbols


def tracked_symbols(today, folder=FOLDER):
    """Symbols of portfolios whose window is open (entry - 3 days to exit + 5 days)."""
    out = set()
    for doc in load(folder):
        for top_up in resolve_top_ups(doc, Path(folder).parent / 'history' / 'runs'):
            if top_up.get('holdings'):
                out.update(h['yahoo'] for h in top_up['holdings'])
        start = date.fromisoformat(doc['entry_date']) - timedelta(days=3)
        end = (date.fromisoformat(doc['exit_date']) + timedelta(days=TRACK_DAYS_AFTER_EXIT)
               if doc.get('exit_date') else None)          # open-ended: tracked until every holding is sold
        if start <= today and (end is None or today <= end):
            out.update(_symbols(doc))
    return sorted(out)


def _close_on_or_before(series, day):
    """Last close on or before `day` from [(date, close)], with its date."""
    best = None
    for when, value in series or []:
        if when <= day and value:
            best = (when, value)
    return best


def _close_on_or_after(series, day):
    """First close on or after `day`: the first price executable after the decision."""
    for when, value in sorted(series or []):
        if when >= day and value:
            return (when, value)
    return None


def _days(day, n):
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


LABEL_KEY = '@label:'       # series key for the label history of a ticker (rule-based exits)
DETERIORATED = ('Hold Negative', 'Sell')
US_CLOSE_UTC = '21:05'      # NYSE closes at 21:00 UTC in winter; summer is earlier, so this is conservative


def merge_series(snapshots):
    """{symbol: [(date, close)]} merged over several snapshots' pulse.tracked.

    A build that ran during the trading day records that day's partial bar. It is not a close, so a row dated
    on the capture day counts only when the build ran after the US close; later snapshots overwrite earlier."""
    merged = {}
    for snapshot in snapshots:
        evidence = (snapshot or {}).get('_evidence') or {}
        tracked = (((evidence.get('macro') or {}).get('pulse') or {}).get('tracked')) or {}
        captured = str(evidence.get('captured_at') or '')
        day, clock = captured[:10], captured[11:16]
        partial_day = day if captured and clock < US_CLOSE_UTC else None
        for symbol, rows in tracked.items():
            target = merged.setdefault(symbol, {})
            for when, value in rows:
                if when != partial_day:
                    target[when] = value
        if captured:
            # Label history for rule-based exits: one observation per build, keyed by its capture time.
            for ticker, row in (snapshot or {}).items():
                opportunity = row.get('opportunity') if isinstance(row, dict) and not ticker.startswith('_') else None
                if isinstance(opportunity, dict):
                    merged.setdefault(LABEL_KEY + ticker, {})[captured] = opportunity.get('label')
    return {s: sorted(v.items()) for s, v in merged.items()}


def closing_evidence(series, folder):
    """Fill archive gaps from dated, post-close daily bars. Archived closes take priority."""
    merged = {symbol: dict(rows) for symbol, rows in series.items()}
    for path in sorted(folder.glob('*.json')):
        record = json.loads(path.read_text(encoding='utf-8'))
        session = date.fromisoformat(record['session'])
        retrieved = datetime.fromisoformat(record['retrieved_at'])
        # These US and Amsterdam quotes were collected after the dated session.
        if path.stem != session.isoformat() or retrieved.tzinfo is None or retrieved.astimezone(timezone.utc).date() <= session:
            raise ValueError(f'Unconfirmed closing session in {path}')
        for symbol, bar in record['bars'].items():
            day = datetime.fromtimestamp(bar['timestamp'], ZoneInfo(bar['timezone'])).date()
            close = bar['close']
            if day != session or not bar['source'] or type(close) not in (int, float) or not math.isfinite(close) or close <= 0:
                raise ValueError(f'Invalid daily close for {symbol} in {path}')
            merged.setdefault(symbol, {}).setdefault(session.isoformat(), round(close, 6))
    return {symbol: sorted(rows.items()) for symbol, rows in merged.items()}


def rule_exit(series, ticker, entry, as_of, confirm=2):
    """First sale day under the deterioration rule, or None while the holding is kept.

    A holding is sold when `confirm` consecutive builds after the entry close label it Hold Negative or Sell.
    Builds without a label (missing data) are skipped, not counted either way. The sale is the first close
    after the confirming build: the same day for a build before the US close, the next day for one after it."""
    streak = 0
    for captured, label in series.get(LABEL_KEY + ticker) or []:
        day, clock = captured[:10], captured[11:16]
        if day < entry or (day == entry and clock < US_CLOSE_UTC) or label is None:
            continue
        streak = streak + 1 if label in DETERIORATED else 0
        if streak >= confirm:
            sale = day if clock < US_CLOSE_UTC else _days(day, 1)
            return dict(day=sale, decided_at=captured, label=label) if sale <= as_of else None
    return None


TOP_UP_LABELS = ('Buy', 'Strong Buy')
TOP_UP_CURRENCIES = ('USD', 'EUR')


def top_up_holdings(snapshot, universe=None, technical=False):
    """Buys of one build weighted by (score - 6.5), the round 3 weight rule; other listing currencies left out.

    technical=True keeps only Buys that pass the active account's stock-level entry filter in that build."""
    if universe is None:
        from engine import DATA as universe
    if technical:
        from active_rules import _inputs, stock_entry
    rows = []
    for ticker, row in sorted(snapshot.items()):
        opportunity = row.get('opportunity') if isinstance(row, dict) and not ticker.startswith('_') else None
        if not isinstance(opportunity, dict) or opportunity.get('label') not in TOP_UP_LABELS:
            continue
        if technical and not stock_entry(_inputs(snapshot, ticker).get('timing') or row.get('timing') or {}):
            continue
        spec = universe.get(ticker) or {}
        currency = spec.get('cur') or 'USD'
        score = opportunity.get('score')
        if currency not in TOP_UP_CURRENCIES or not score or score <= 6.5 or not spec:
            continue
        rows.append(dict(ticker=ticker, yahoo=spec.get('yf') or ticker, label=opportunity['label'],
                         score=round(score, 3), currency=currency, signal_price=opportunity.get('price')))
    total = sum(r['score'] - 6.5 for r in rows)
    for r in rows:
        r['weight_pct'] = round(100 * (r['score'] - 6.5) / total, 2)
    return sorted(rows, key=lambda r: -r['weight_pct'])


def _decision_build(runs, day, extra=()):
    """First build captured on or after `day` and before that day's US close: its labels decide the top-up."""
    stamp = day.replace('-', '')
    paths = sorted(p for p in Path(runs).glob('*.json') if p.name[:8] >= stamp) if Path(runs).is_dir() else []
    # File names start with the capture time, so the files are read in order and only until the first match.
    snapshots = (json.loads(p.read_text(encoding='utf-8')) for p in paths)
    for snapshot in list(snapshots_until_match(snapshots, day)) + list(extra):
        captured = str((snapshot.get('_evidence') or {}).get('captured_at') or '')
        if captured[:10] >= day and captured[11:16] < US_CLOSE_UTC:
            return snapshot, captured
    return None, None


def snapshots_until_match(snapshots, day):
    for snapshot in snapshots:
        yield snapshot
        captured = str((snapshot.get('_evidence') or {}).get('captured_at') or '')
        if captured[:10] >= day and captured[11:16] < US_CLOSE_UTC:
            return


def resolve_top_ups(doc, runs=ROOT / 'history' / 'runs', extra=(), universe=None):
    """Planned contributions with their holdings: frozen in the file, else taken from the decision build.

    A contribution buys at the close of the day of its decision build, so nothing after the decision is used.
    Until that build exists the contribution stays pending (holdings None)."""
    out = []
    for top_up in doc.get('top_ups') or []:
        top_up = dict(top_up)
        if not top_up.get('holdings'):
            snapshot, captured = _decision_build(runs, top_up['date'], extra)
            if snapshot:
                top_up.update(holdings=top_up_holdings(snapshot, universe, top_up.get('filter') == 'technical'),
                              signal_snapshot_captured=captured,
                              entry_date=captured[:10])
            else:
                top_up.update(holdings=None, entry_date=top_up['date'])
        out.append(top_up)
    return out


def _evaluate_top_ups(doc, series, as_of, top_ups):
    """Each contribution is its own sleeve: own entry, same sale rule, same benchmark and control from its entry."""
    rows = []
    for top_up in top_ups:
        sub = dict(doc, holdings=top_up.get('holdings') or [], entry_date=top_up['entry_date'],
                   capital=top_up['amount'], top_ups=None)
        result = _evaluate(sub, series, as_of)
        if top_up.get('holdings') is None:
            result.update(status='PENDING', holdings=[])
        _capital(sub, result)
        result.update(amount=float(top_up['amount']), date=top_up['date'], note=top_up.get('note'),
                      signal_snapshot_captured=top_up.get('signal_snapshot_captured'))
        rows.append(result)
    return rows


def _leg(holdings, series, entry, exit_, exits=None):
    rows, weight_used, total = [], 0., 0.
    for h in holdings:
        sale = (exits or {}).get(h.get('ticker'))
        if sale:
            sold = _close_on_or_after(series.get(h['yahoo']), sale['day'])
            if sold and sold[0] <= exit_:
                start = _close_on_or_after(series.get(h['yahoo']), entry)
                if start and start[0] <= _days(entry, 4) and sold[0] >= start[0]:
                    change = 100 * (sold[1] / start[1] - 1)
                    rows.append(dict(h, entry_close=start[1], entry_close_date=start[0], exit_close=sold[1],
                                     exit_close_date=sold[0], return_pct=change, status='SOLD',
                                     sold_on_label=sale['label'], sale_decided_at=sale['decided_at']))
                    weight_used += h['weight_pct']
                    total += h['weight_pct'] * change
                    continue
        start = _close_on_or_after(series.get(h['yahoo']), entry)
        if start and (start[0] > _days(entry, 4) or start[0] > exit_):
            start = None                       # no entry close yet, or only a late one
        end = _close_on_or_before(series.get(h['yahoo']), exit_)
        if not start or not end or end[0] < start[0] or end[0] < _days(exit_, -4):
            rows.append(dict(h, status='NO_PRICE'))   # missing or stale close: never 0% by default
            continue
        change = 100 * (end[1] / start[1] - 1)
        rows.append(dict(h, entry_close=start[1], entry_close_date=start[0], exit_close=end[1],
                         exit_close_date=end[0], return_pct=change, status='PRICED'))
        weight_used += h['weight_pct']
        total += h['weight_pct'] * change
    return rows, (total / weight_used if weight_used else None), weight_used


def _size(rows, amount, fx, account='USD', *, planned=False):
    """Whole shares per position, never more than `amount` in total.

    Rounding down first, then the leftover cash buys one more share at a time for the position furthest below
    its target, as long as the cash covers it. Sizing uses the entry close once known, else the signal price.
    `fx` gives the value of one unit of each listing currency in the account currency, at a rate fixed in the
    portfolio file; it only sizes and values the positions, returns stay in each listing currency."""
    sized = []
    for h in rows:
        currency = h.get('currency') or 'USD'
        rate = 1. if currency == account else (fx or {}).get(currency)
        price = h.get('entry_close') or h.get('signal_price')
        if price and rate:
            unit = price * rate
            target = amount * h['weight_pct'] / 100
            shares = h['shares_planned'] if planned else math.floor(target / unit)
            sized.append([h, unit, target, shares])
    cash = amount - sum(unit * n for _, unit, _, n in sized)
    while not planned:
        short = [x for x in sized if x[2] - x[1] * x[3] > 0 and x[1] <= cash + 1e-9]
        if not short:
            break
        pick = max(short, key=lambda x: x[2] - x[1] * x[3])
        pick[3] += 1
        cash -= pick[1]
    cost = value = 0.
    for h, unit, _, shares in sized:
        latest = h.get('exit_close')
        rate = unit / (h.get('entry_close') or h.get('signal_price'))
        h.update(shares=shares, cost=shares * unit, sizing_price=h.get('entry_close') or h.get('signal_price'),
                 sizing='ENTRY_CLOSE' if h.get('entry_close') else 'SIGNAL_PRICE',
                 value_now=shares * latest * rate if latest and h.get('entry_close') else shares * unit)
        cost += h['cost']
        value += h['value_now']
    return cost, value


def _capital(doc, result):
    """Sizing of the model sleeve and the pick sleeve in the account currency; the file fixes capital and FX."""
    capital = doc.get('capital')
    if not capital:
        return
    account = doc.get('account_currency') or 'USD'
    sleeve = float(result.get('discretionary_sleeve_pct') or 0.)
    fx = doc.get('fx') or {}
    cost = value = 0.
    for rows, amount in ((result['holdings'], capital * (100 - sleeve) / 100),
                         (result.get('discretionary') or [], capital * sleeve / 100)):
        c, v = _size(rows, amount, fx, account)
        cost, value = cost + c, value + v
    result.update(capital=float(capital), invested=cost, cash=capital - cost, value_now=value + (capital - cost),
                  pnl=value - cost, fx=fx, account_currency=account)


SYMBOL = {'EUR': '€', 'USD': '$'}


def signed(value, cur, money):
    """+€12 / −€49 with whole units; a rounding residue never shows as −€0."""
    value = round(value)
    css = 'up' if value > 0 else 'down' if value < 0 else ''
    return f'<span class="{css}">{"−" if value < 0 else "+"}{cur}{money(abs(value))}</span>'


def evaluate(doc, series, as_of=None, top_ups=None):
    result = _evaluate(doc, series, as_of)
    if doc.get('comparison_group') == ROUND2:
        _round2_account(doc, result)
    else:
        _capital(doc, result)
    if doc.get('top_ups'):
        top_ups = resolve_top_ups(doc) if top_ups is None else top_ups
        day = (as_of or datetime.now(timezone.utc).date()).isoformat()
        rows = _evaluate_top_ups(doc, series, as_of, top_ups)
        made = [t for t in rows if t['date'] <= day and t['status'] != 'PENDING']
        contributed = result['capital'] + sum(t['amount'] for t in made)
        value = result['value_now'] + sum(t['value_now'] for t in made)
        result.update(top_ups=rows, contributed=contributed, value_total=value, pnl_total=value - contributed)
    return result


def _round2_account(doc, result):
    """Two alternative EUR accounts with the same opening NAV and frozen FX."""
    fixed = 'planned_cash_eur' in doc
    initial = doc['account_value_eur'] if fixed else doc['capital']
    rows = result['holdings'] + result['discretionary']
    bench = result['benchmark_return_pct']
    result.update(comparison_group=ROUND2, benchmark_return_pct=None, capital=initial, account_currency=doc['account_currency'],
                  invested=None, cash=None, value_now=None, pnl=None, account_return_pct=None,
                  combined_return_pct=None, excess_combined_vs_benchmark_pct=None,
                  account_status='Awaiting complete closes')
    if fixed and (abs(initial - doc['capital'] - doc['planned_cash_eur']) > 0.005 or
                  any(type(h.get('shares_planned')) is not int or h['shares_planned'] < 0 for h in rows)):
        result['account_status'] = 'Invalid frozen plan'
        return
    if not rows or any(h.get('entry_close_date') != doc['entry_date'] or h['status'] != 'PRICED' for h in rows):
        return
    mark = rows[0]['exit_close_date']
    if any(h['exit_close_date'] != mark for h in rows) or (result['final'] and mark != doc['exit_date']):
        return
    fx = doc['fx']
    currency = doc['account_currency']
    planned_cost = 0.
    for h in rows:
        listing = h.get('currency') or 'USD'
        rate = 1. if listing == currency else fx.get(listing)
        if not all(x is not None and math.isfinite(x) and x > 0 for x in (rate, h['entry_close'], h['exit_close'])):
            result['account_status'] = 'Invalid close or FX'
            return
        if fixed:
            planned_cost += h['shares_planned'] * h['entry_close'] * rate
    if planned_cost > initial + 1e-8:
        result['account_status'] = 'Frozen plan exceeds opening NAV'
        return
    cost, value = _size(rows, initial, fx, currency, planned=fixed)
    cash = initial - cost
    pnl = value - cost
    ret = 100 * pnl / initial
    if result.get('benchmark_dates') != (doc['entry_date'], mark):
        bench = None
    if fixed:
        tech = sum(h['cost'] for h in rows if h.get('sector') in ('Technology', 'Software', 'Ad Tech'))
        flags = [h['ticker'] for h in rows if h['cost'] > 0.10 * initial]
        if tech > 0.35 * initial:
            flags.append('Technology group')
        result['entry_cap_breaches'] = flags
    result.update(account_status='Valued', account_mark=mark, invested=cost, cash=cash, value_now=value + cash,
                  pnl=pnl, account_return_pct=ret, combined_return_pct=ret, benchmark_return_pct=bench,
                  excess_combined_vs_benchmark_pct=ret - bench if bench is not None else None)


def _control_label(doc):
    """Short name of the control basket; the first rounds used the earnings-IV list."""
    return (doc.get('control_basket') or {}).get('short_name') or 'Earnings-IV basket'


def _evaluate(doc, series, as_of=None):
    """Weighted returns of the holdings, the control basket and the benchmark."""
    open_ended = not doc.get('exit_date')
    if open_ended:
        exit_ = (as_of or datetime.now(timezone.utc).date()).isoformat()
    else:
        exit_ = min(doc['exit_date'], (as_of or date.fromisoformat(doc['exit_date'])).isoformat())
    entry = doc['entry_date']
    if exit_ < entry:
        # Before the entry date nothing is held; no return is computed.
        pending = lambda hs: [dict(h, status='PENDING') for h in hs]
        pick = doc.get('discretionary') or {}
        return dict(name=doc['name'], entry_date=entry, valued_to=None, final=False, status='PENDING',
                    portfolio_return_pct=None, priced_weight_pct=0., holdings=pending(doc['holdings']),
                    control_return_pct=None, control_priced_weight_pct=0.,
                    control=pending((doc.get('control_basket') or {}).get('holdings', [])),
                    benchmark_return_pct=None, excess_vs_benchmark_pct=None, excess_vs_control_pct=None,
                    discretionary_name=pick.get('name'), discretionary=pending(pick.get('holdings', [])),
                    discretionary_return_pct=None, control_label=_control_label(doc),
                    discretionary_sleeve_pct=float(pick.get('sleeve_weight_pct') or 0.),
                    combined_return_pct=None, excess_combined_vs_benchmark_pct=None)
    exits = ({h['ticker']: rule_exit(series, h['ticker'], entry, exit_) for h in doc['holdings']}
             if open_ended else None)
    holdings, portfolio, used = _leg(doc['holdings'], series, entry, exit_, exits)
    control_rows, control, control_used = _leg((doc.get('control_basket') or {}).get('holdings', []),
                                               series, entry, exit_)
    bench = None
    benchmark_dates = None
    if doc.get('benchmark'):
        rows, bench, _ = _leg([dict(doc['benchmark'], weight_pct=100.)], series, entry, exit_)
        benchmark_dates = (rows[0].get('entry_close_date'), rows[0].get('exit_close_date'))
    # The user's own pick is a separate sleeve: the model result stays clean.
    pick = doc.get('discretionary') or {}
    pick_rows, pick_return, _ = _leg(pick.get('holdings', []), series, entry, exit_)
    sleeve = float(pick.get('sleeve_weight_pct') or 0.) if pick_rows else 0.
    combined = ((100 - sleeve) * portfolio + sleeve * pick_return) / 100 \
        if None not in (portfolio, pick_return) and sleeve else None
    final = exit_ == doc['exit_date'] if not open_ended else False
    return dict(name=doc['name'], entry_date=entry, valued_to=exit_, final=final,
                **({'benchmark_dates': benchmark_dates} if doc.get('comparison_group') == ROUND2 else {}),
                status='FINAL' if final else 'RUNNING', discretionary_name=pick.get('name'), discretionary=pick_rows,
                discretionary_return_pct=pick_return, discretionary_sleeve_pct=sleeve,
                combined_return_pct=combined,
                excess_combined_vs_benchmark_pct=combined - bench if None not in (combined, bench) else None,
                portfolio_return_pct=portfolio, priced_weight_pct=used, holdings=holdings,
                control_return_pct=control, control_priced_weight_pct=control_used, control=control_rows,
                control_label=_control_label(doc), benchmark_return_pct=bench,
                excess_vs_benchmark_pct=portfolio - bench if None not in (portfolio, bench) else None,
                excess_vs_control_pct=portfolio - control if None not in (portfolio, control) else None)


def signed_pp(value):
    return '—' if value is None else f'{value:+.2f} pp'


def report(result):
    """Short markdown summary for the user."""
    pct = lambda v: '—' if v is None else ('%+.2f%%' % v)
    if result.get('comparison_group') == ROUND2:
        summary = f"**{result['name']}** · {result['account_status']}"
        if result['account_return_pct'] is None:
            return summary
        flags = ', '.join(result.get('entry_cap_breaches', []))
        head = (f"{summary} · {result['account_mark']} · account {pct(result['account_return_pct'])} · "
                f"S&P 500 {pct(result['benchmark_return_pct'])} · excess "
                f"{signed_pp(result['excess_combined_vs_benchmark_pct'])} · "
                f"opening EUR {result['capital']:,.2f} · cash EUR {result['cash']:,.2f} · "
                f"NAV EUR {result['value_now']:,.2f}")
        lines = [head, '| Ticker | Shares | Entry | Latest |', '|---|---:|---:|---:|']
        for h in result['holdings'] + result['discretionary']:
            lines.append(f"| {h['ticker']} | {h['shares']} | {h['entry_close']} | {h['exit_close']} |")
        if flags:
            lines.append('Over cap at entry: ' + flags)
        return '\n'.join(lines)
    if result.get('status') == 'PENDING':
        return f"**{result['name']}** · starts with the close of {result['entry_date']}; nothing held yet."
    control = result.get('control_label') or 'Earnings-IV basket'
    legacy = control == 'Earnings-IV basket'
    lines = [f"**{result['name']}** · {result['entry_date']} → {result['valued_to']}"
             + ('' if result['final'] else ' (interim)'),
             f"InvestorAce™ Buy portfolio {pct(result['portfolio_return_pct'])} · "
             f"S&P 500 {pct(result['benchmark_return_pct'])} · "
             f"{'earnings-IV basket' if legacy else control} {pct(result['control_return_pct'])}",
             f"Excess vs S&P 500 {pct(result['excess_vs_benchmark_pct'])} · "
             f"vs {'IV basket' if legacy else control} {pct(result['excess_vs_control_pct'])}"]
    if result.get('discretionary'):
        picks = ', '.join(f"{h['ticker']} {pct(h.get('return_pct'))}" for h in result['discretionary'])
        sleeve = result['discretionary_sleeve_pct']
        lines += [f"{result['discretionary_name']}: {picks} · "
                  f"combined ({100 - sleeve:.0f}% model + {sleeve:.0f}% pick) {pct(result['combined_return_pct'])}"
                  f" · vs S&P 500 {pct(result['excess_combined_vs_benchmark_pct'])}"]
    if result.get('capital'):
        cur = SYMBOL.get(result.get('account_currency'), '')
        lines.append(f"Capital {cur}{result['capital']:,.0f}: invested {cur}{result['invested']:,.0f}, cash "
                     f"{cur}{result['cash']:,.0f}, value {cur}{result['value_now']:,.0f}, gain/loss {result['pnl']:+,.0f} {cur}")
    lines += ['', '| Ticker | Label | Weight | Shares | Entry | Exit | Return |', '|---|---|---|---|---|---|---|']
    ranked = lambda h: -h['return_pct'] if h.get('return_pct') is not None else float('inf')
    for h in sorted(result['holdings'], key=ranked):
        lines.append(f"| {h['ticker']} | {h['label']} {h['score']:.2f} | {h['weight_pct']:.1f}% | "
                     f"{h.get('shares', '—')} | {h.get('entry_close', '—')} | {h.get('exit_close', '—')} | "
                     f"{pct(h.get('return_pct'))} |")
    missing = [h['ticker'] for h in result['holdings'] + result['control'] + result.get('discretionary', [])
               if h['status'] != 'PRICED']
    if missing:
        lines.append('\nNot priced: ' + ', '.join(missing))
    return '\n'.join(lines)


PAGE = 'paper-test.html'


def _pct(value, css=True):
    from html import escape
    if value is None:
        return '<span class="muted">—</span>'
    text = escape('%+.2f%%' % value)
    return f'<span class="{"up" if value > 0 else "down" if value < 0 else ""}">{text}</span>' if css else text


def _price(h, key):
    value = h.get(key)
    return '<span class="muted">—</span>' if value is None else format(value, ',.2f')


def combine(results, docs):
    """Both portfolios as one view: totals and one position table. Evaluation stays separate per test."""
    parts = [(r, d) for r, d in zip(results, docs) if r.get('capital') and r.get('comparison_group') != ROUND2
             and not d.get('separate_account')]
    if len(parts) < 2:
        return None
    rows = []
    for r, d in parts:
        name = d.get('short_name') or d['name']
        for h in r['holdings']:
            rows.append(dict(h, portfolio=name))
        for h in r.get('discretionary') or []:
            rows.append(dict(h, portfolio=name + ' · your pick'))
    rows = [h for h in rows if h.get('shares') is not None]
    capital = sum(r['capital'] for r, _ in parts)
    invested = sum(r['invested'] for r, _ in parts)
    value = sum(r['value_now'] for r, _ in parts)
    for h in rows:
        h['gain'] = h['value_now'] - h['cost']
    return dict(capital=capital, invested=invested, cash=capital - invested, value_now=value,
                pnl=value - capital, return_on_invested_pct=100 * (value - capital) / invested if invested else None,
                rows=sorted(rows, key=lambda h: -h['cost']))


def comparison(results, docs):
    """Side-by-side figures per test and together: returns against the S&P 500 and the controls."""
    cols = []
    for r, d in zip(results, docs):
        if r.get('comparison_group') == ROUND2:
            cols.append(dict(name=d['short_name'], since=r['entry_date'], mark=r.get('account_mark'),
                             model=r['portfolio_return_pct'], pick=r['discretionary_return_pct'],
                             control=r['control_return_pct'], bench=r['benchmark_return_pct'],
                             total=r['account_return_pct'], invested=r['invested'], pnl=r['pnl'],
                             best=[], worst=[], comparison_group=ROUND2))
            continue
        moved = [h for h in r['holdings'] if h.get('return_pct') is not None
                 and (h.get('exit_close_date') or '') > (h.get('entry_close_date') or '')]
        ranked = sorted(moved, key=lambda h: -h['return_pct'])
        invested = r.get('invested')
        cols.append(dict(name=d.get('short_name') or d['name'], since=r['entry_date'], model=r['portfolio_return_pct'],
                         bench=r['benchmark_return_pct'], control=r['control_return_pct'] if r['control'] else None,
                         pick=r.get('discretionary_return_pct'), invested=invested, pnl=r.get('pnl'),
                         total=100 * r['pnl'] / invested if invested and r.get('pnl') is not None and r['status'] != 'PENDING'
                         else None,
                         best=ranked[:3], worst=ranked[::-1][:3] if len(ranked) > 3 else [],
                         separate=bool(d.get('separate_account'))))
    # A separate account (round 3 on) is its own test: never summed into the first round's total.
    pooled = [c for c in cols if c.get('comparison_group') != ROUND2 and not c.get('separate')]
    priced = [c for c in pooled if c['invested'] and c['total'] is not None]
    if len(pooled) > 1 and priced:
        invested = sum(c['invested'] for c in priced)
        pnl = sum(c['pnl'] for c in priced)
        with_bench = [c for c in priced if c['bench'] is not None]
        bench = (sum(c['bench'] * c['invested'] for c in with_bench) / sum(c['invested'] for c in with_bench)
                 if with_bench else None)
        cols.append(dict(name='Together', since=min(c['since'] for c in priced), model=None, bench=bench, control=None,
                         pick=None, invested=invested, pnl=pnl, total=100 * pnl / invested, best=[], worst=[]))
    for c in cols:
        c['excess'] = c['total'] - c['bench'] if None not in (c['total'], c['bench']) else None
    return cols


def render(results, docs, *, now):
    """One page with every paper portfolio: rules, live result, holdings."""
    from html import escape
    from war_scenario import shell, label
    body = ['<h1>Paper test</h1><p class="lead">A fictitious portfolio that checks whether the automatic '
            'InvestorAce™ Buy labels beat the market out of sample. Holdings, weights and dates were frozen '
            'before the entry date; prices come only from the nightly builds, never from hindsight. '
            f'Updated {escape(now.strftime("%Y-%m-%d %H:%M"))} UTC.</p>']
    legacy = []
    round2 = []
    for r, d in zip(results, docs):
        (round2 if r.get('comparison_group') == ROUND2 else legacy).append((r, d))
    if round2:
        body.append('<h2>Round 2 · account comparison</h2><table><thead><tr><th>Account</th>'
                    '<th>Close / status</th><th>Opening EUR</th><th>Invested EUR</th><th>Cash EUR</th>'
                    '<th>NAV EUR</th><th>Return</th><th>S&amp;P 500</th><th>Excess (pp)</th></tr></thead><tbody>')
        money = lambda n: '—' if n is None else format(n, ',.2f')
        for r, d in round2:
            body.append(f'<tr><th>{escape(d["short_name"])}</th>'
                        f'<td>{escape(r.get("account_mark") or r["account_status"])}</td>'
                        + ''.join(f'<td>{money(r[k])}</td>' for k in ('capital', 'invested', 'cash', 'value_now'))
                        + f'<td>{_pct(r["account_return_pct"])}</td><td>{_pct(r["benchmark_return_pct"])}</td>'
                        + f'<td>{money(r["excess_combined_vs_benchmark_pct"])}</td></tr>')
        body.append('</tbody></table>')
        for r, d in round2:
            body.append(f'<details><summary>{escape(d["short_name"])} · positions</summary>'
                        '<table><tr><th>Ticker</th><th>Plan qty</th><th>Priced qty</th><th>Entry</th>'
                        '<th>Latest</th><th>Return</th></tr>')
            for h in r['holdings'] + r['discretionary']:
                body.append(f'<tr><td>{escape(h["ticker"])}</td><td>{h.get("shares_planned", "—")}</td>'
                            f'<td>{h.get("shares", "—")}</td><td>{_price(h, "entry_close")}</td>'
                            f'<td>{_price(h, "exit_close")}</td><td>{_pct(h.get("return_pct"))}</td></tr>')
            body.append('</table>')
            if r.get('entry_cap_breaches'):
                body.append('<p>Over cap at entry: ' + escape(', '.join(r['entry_cap_breaches'])) + '</p>')
            if r['control']:
                body.append('<p>Sold basket (control): ' + _pct(r['control_return_pct']) + '</p>')
            body.append('</details>')
    results = [r for r, _ in legacy]
    docs = [d for _, d in legacy]
    together = combine(results, docs)
    if together:
        money0 = lambda v: format(v, ',.0f')
        cur = SYMBOL.get(docs[0].get('account_currency') or 'USD', '')
        gain = together['pnl']
        cols = comparison(results, docs)
        names = lambda hs: ', '.join(f'{h["ticker"]} {h["return_pct"]:+.1f}%' for h in hs) or '—'
        money_cell = lambda v: '—' if v is None else signed(v, cur, money0)
        spec = [('InvestorAce™ Buys (model)', lambda c: _pct(c['model'])),
                ('S&P 500, same dates', lambda c: _pct(c['bench'])),
                ('Earnings-IV control basket', lambda c: _pct(c['control'])),
                ('Your pick (OXY)', lambda c: _pct(c['pick'])),
                ('All positions incl. pick', lambda c: f'<b>{_pct(c["total"])}</b>'),
                ('Excess vs S&P 500', lambda c: f'<b>{_pct(c["excess"])}</b>'),
                ('Gain / loss', lambda c: money_cell(c['pnl'])),
                ('Best', lambda c: escape(names(c['best']))),
                ('Weakest', lambda c: escape(names(c['worst'])))]
        compare_table = ('<h3>Comparison</h3><div class="tw"><table><thead><tr><th class="l"></th>'
                         + ''.join(f'<th>{escape(c["name"])}<br><small class="muted">since {escape(c["since"])}</small></th>'
                                   for c in cols) + '</tr></thead><tbody>'
                         + ''.join('<tr><td class="l">' + escape(label_) + '</td>' + ''.join(f'<td>{cell(c)}</td>' for c in cols)
                                   + '</tr>' for label_, cell in spec)
                         + '</tbody></table></div><p class="muted">"All positions" is the gain on invested money in the '
                         'account currency, including the OXY pick; "Together" weighs both tests by invested money, its '
                         'S&amp;P 500 figure too. Each test is compared with the S&amp;P 500 over its own dates.</p>')
        css = 'up' if gain > 0 else 'down' if gain < 0 else ''
        trs = ''.join(
            f'<tr><td><b>{escape(h["ticker"])}</b></td><td class="l muted">{escape(h["portfolio"])}</td>'
            f'<td class="l">{label(h.get("label"), h.get("score"))}</td><td><b>{h["shares"]:,}</b></td>'
            f'<td>{cur}{money0(h["cost"])}</td><td>{cur}{money0(h["value_now"])}</td>'
            f'<td>{signed(h["gain"], cur, money0)}</td>'
            f'<td>{_pct(h.get("return_pct"))}</td></tr>' for h in together['rows'])
        body.append(
            '<h2>Both portfolios together</h2><p class="lead">One view of every position. Each test keeps its own '
            'entry date, benchmark comparison and result below; they are not merged, so the first test stays a clean '
            'out-of-sample check.</p><div class="tiles">'
            f'<div class="tile"><span>Capital (one account)</span><b>{cur}{money0(together["capital"])}</b></div>'
            f'<div class="tile"><span>Invested</span><b>{cur}{money0(together["invested"])}</b></div>'
            f'<div class="tile"><span>Cash left</span><b>{cur}{money0(together["cash"])}</b></div>'
            f'<div class="tile"><span>Value now</span><b>{cur}{money0(together["value_now"])}</b></div>'
            f'<div class="tile"><span>Gain / loss</span><b class="{css}">{"+" if gain >= 0 else "−"}{cur}{money0(abs(gain))}'
            f'</b></div></div>' + compare_table + '<h3>Every position</h3><div class="tw"><table><thead><tr><th>Ticker</th><th class="l">Portfolio</th>'
            '<th class="l">Label</th><th>Shares</th><th>Invested</th><th>Value now</th><th>Gain / loss</th>'
            '<th>Return</th></tr></thead><tbody>' + trs + '</tbody></table></div>')
    for result, doc in zip(results, docs):
        status = result['status']
        state = {'PENDING': f"Not started: entry at the close of {result['entry_date']}",
                 'RUNNING': f"Running: valued to {result['valued_to']} (interim)",
                 'FINAL': f"Final: {result['entry_date']} → {result['valued_to']}"}[status]
        sleeve = result.get('discretionary_sleeve_pct') or 0.
        tiles = [('InvestorAce™ Buy portfolio', result['portfolio_return_pct']),
                 ('S&P 500', result['benchmark_return_pct']),
                 ('Excess vs S&P 500', result['excess_vs_benchmark_pct']),
                 ((result.get('control_label') or 'Earnings-IV basket') + ' (control)', result['control_return_pct'])]
        if result.get('discretionary'):
            tiles += [('Your pick: ' + ', '.join(h['ticker'] for h in result['discretionary']),
                       result['discretionary_return_pct']),
                      (f'Combined {100 - sleeve:.0f}% model + {sleeve:.0f}% pick', result['combined_return_pct'])]
        if not result['control']:
            tiles = [t for t in tiles if not t[0].endswith(' (control)')]
        money = lambda v: format(v, ',.0f')
        cur = SYMBOL.get(doc.get('account_currency') or 'USD', '')
        dollars = ''
        if result.get('capital'):
            pnl = result.get('pnl') or 0.
            dollars = ('<div class="tiles">'
                       f'<div class="tile"><span>Capital</span><b>{cur}{money(result["capital"])}</b></div>'
                       f'<div class="tile"><span>Invested (whole shares)</span><b>{cur}{money(result["invested"])}</b></div>'
                       f'<div class="tile"><span>Cash left</span><b>{cur}{money(result["cash"])}</b></div>'
                       f'<div class="tile"><span>Value now</span><b>{cur}{money(result["value_now"])}</b></div>'
                       f'<div class="tile"><span>Gain / loss</span><b class="{"up" if pnl > 0 else "down" if pnl < 0 else ""}">'
                       f'{"+" if pnl >= 0 else "−"}{cur}{money(abs(pnl))}</b></div></div>')
        exit_text = (f'exit at the close of {escape(doc["exit_date"])}' if doc.get('exit_date')
                     else 'no end date: a holding is sold only when the model labels it Hold Negative or Sell')
        body.append(f'<h2>{escape(doc["name"])}</h2><p><b>{escape(state)}</b> · {exit_text}</p><div class="tiles">'
                    + ''.join(f'<div class="tile"><span>{escape(name)}</span><b>{_pct(value)}</b></div>'
                              for name, value in tiles) + '</div>' + dollars)
        rule = str(doc.get('weight_rule') or '').strip().rstrip('.')
        rule = rule[len('Weight '):] if rule.lower().startswith('weight ') else rule
        selection = doc.get('selection_note') or ('every Buy label in the '
                    f'{str(doc.get("signal_snapshot_captured", ""))[:10]} snapshot')
        sizing = ''
        if doc.get('capital'):
            fx = ', '.join(f'1 {k} = {v} {doc.get("account_currency") or "USD"}' for k, v in (doc.get('fx') or {}).items())
            sizing = (f' Sizing: {cur}{money(doc["capital"])} split by weight, whole shares at the entry close'
                      + (f' (fixed rate {escape(fx)} for sizing and dollar values only)' if fx else '')
                      + '; the rest stays cash.')
        body.append('<div class="note"><b>Rules.</b> Holdings: ' + escape(selection) + ' '
                    f'(model {escape(str(doc.get("model", "")))}, regime {escape(str(doc.get("regime", "")))}). '
                    f'Weights: {escape(rule)}. Entry: first close on or after {escape(doc["entry_date"])}; '
                    + (f'exit: last close on or before {escape(doc["exit_date"])}, each in its listing currency. '
                       if doc.get('exit_date') else
                       'exit: the first close after two consecutive builds label a holding Hold Negative or Sell '
                       '(builds without a label are skipped); the sale price then stays fixed and the money is cash. ')
                    + 'A missing or stale close is shown as not priced, never as 0%. '
                    + (('Control: ' + escape((doc.get('control_basket') or {}).get('name') or
                                              'the earnings-week implied-volatility list, equal weight') + '. ')
                       if result['control'] else '')
                    + 'Benchmark: S&P 500 price index.' + escape(sizing) + '</div>')
        rows = []
        for h in sorted(result['holdings'], key=lambda h: -h['weight_pct']):
            contribution = h['weight_pct'] * h['return_pct'] / 100 if h.get('return_pct') is not None else None
            have = h.get('shares') is not None
            rows.append(f'<tr><td><b>{escape(h["ticker"])}</b></td><td class="l">{label(h.get("label"), h.get("score"))}</td>'
                        f'<td>{h["weight_pct"]:.1f}%</td>'
                        + (f'<td><b>{h["shares"]:,}</b></td><td>{cur}{money(h["cost"])}</td>' if have else '')
                        + f'<td>{_price(h, "signal_price")} {escape(h.get("currency", ""))}</td>'
                        f'<td>{_price(h, "entry_close")}</td><td>{_price(h, "exit_close")}</td>'
                        f'<td>{_pct(h.get("return_pct"))}</td><td>{_pct(contribution)}</td></tr>')
        sized = result.get('capital') is not None
        body.append('<h2>Model holdings</h2><div class="tw"><table><thead><tr><th>Ticker</th><th class="l">Label</th>'
                    '<th>Weight</th>' + ('<th>Shares</th><th>Invested</th>' if sized else '')
                    + '<th>Signal price</th><th>Entry close</th><th>Latest close</th><th>Return</th>'
                    '<th>Contribution</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>')
        if result.get('discretionary'):
            pick = doc.get('discretionary') or {}
            rows = ''.join(f'<tr><td><b>{escape(h["ticker"])}</b></td><td class="l">{label(h.get("label"), h.get("score"))}</td>'
                           + (f'<td><b>{h["shares"]:,}</b></td><td>{cur}{money(h["cost"])}</td>' if h.get('shares') is not None else '')
                           + f'<td>{_price(h, "signal_price")}</td><td>{_price(h, "entry_close")}</td>'
                           f'<td>{_price(h, "exit_close")}</td><td>{_pct(h.get("return_pct"))}</td></tr>'
                           for h in result['discretionary'])
            body.append(f'<h2>{escape(result.get("discretionary_name") or "Your pick")} · {sleeve:.0f}% sleeve</h2>'
                        f'<p class="lead">{escape(pick.get("rationale", ""))}</p><div class="tw"><table><thead><tr>'
                        '<th>Ticker</th><th class="l">Model label</th>' + ('<th>Shares</th><th>Invested</th>' if sized else '')
                        + '<th>Signal price</th><th>Entry close</th>'
                        '<th>Latest close</th><th>Return</th></tr></thead><tbody>' + rows + '</tbody></table></div>')
        rows = ''.join(f'<tr><td><b>{escape(h["ticker"])}</b></td><td>{_pct(h.get("implied_move_pct"), css=False).replace("+", "±")}</td>'
                       f'<td class="l">{label(h.get("investorace_label"))}</td><td>{_price(h, "entry_close")}</td>'
                       f'<td>{_price(h, "exit_close")}</td><td>{_pct(h.get("return_pct"))}</td></tr>'
                       for h in sorted(result['control'], key=lambda h: h['ticker']))
        if result['control']:
            body.append('<h2>Control basket</h2><div class="tw"><table><thead><tr><th>Ticker</th><th>Implied move</th>'
                        '<th class="l">InvestorAce™ label</th><th>Entry close</th><th>Latest close</th><th>Return</th>'
                        '</tr></thead><tbody>' + rows + '</tbody></table></div>')
        missing = [h['ticker'] for h in result['holdings'] + result['control'] + result.get('discretionary', [])
                   if h['status'] == 'NO_PRICE']
        if missing:
            body.append('<div class="note">Not priced yet: ' + escape(', '.join(missing)) + '</div>')
    body.append('<div class="note">Paper money only. Research, not an approved purchase recommendation.</div>')
    return shell('Paper test', ''.join(body))


def site_pages(root, build, *, now=None):
    """paper-test.html from committed snapshots; empty when no portfolio exists."""
    now = now or datetime.now(timezone.utc)
    docs = load(Path(root) / 'paper_trades')
    if not docs:
        return []
    start = min(date.fromisoformat(d['entry_date']) for d in docs) - timedelta(days=7)
    snapshots = []
    for path in sorted((Path(root) / 'history' / 'runs').glob('*.json')):
        try:
            stamp = datetime.strptime(path.name[:8], '%Y%m%d').date()
        except ValueError:
            continue
        if stamp >= start:
            snapshots.append(json.loads(path.read_text(encoding='utf-8')))
    snapshots.append(build['record'])
    series = closing_evidence(merge_series(snapshots), Path(root) / 'paper_trades' / 'closing-evidence')
    runs = Path(root) / 'history' / 'runs'
    results = [evaluate(doc, series, now.date(), resolve_top_ups(doc, runs, [build['record']]) if doc.get('top_ups')
                        else None) for doc in docs]
    pages = [(Path(PAGE), render(results, docs, now=now))]
    if ROUND2_FILES.keys() <= {d['_file'] for d in docs}:
        from paper_round2 import snapshot
        data = snapshot(docs, series, now, Path(root) / 'paper_trades')
        pages.append((Path('paper-round2.json'), json.dumps(data, ensure_ascii=False, allow_nan=False)))
    from paper_round3 import page as round3_page
    round3 = round3_page(results, docs, series)
    if round3:
        pages.append((Path('paper-round3.json'), round3))
    return pages


def main(argv=None):
    import argparse
    import glob
    parser = argparse.ArgumentParser(description='Evaluate paper portfolios from committed snapshots.')
    parser.add_argument('--as-of', help='valuation date (YYYY-MM-DD); default: each exit date')
    args = parser.parse_args(argv)
    snapshots = [json.loads(Path(p).read_text(encoding='utf-8')) for p in sorted(glob.glob(str(ROOT / 'history/runs/*.json')))]
    series = closing_evidence(merge_series(snapshots), FOLDER / 'closing-evidence')
    for doc in load():
        as_of = date.fromisoformat(args.as_of) if args.as_of else None
        print(report(evaluate(doc, series, as_of)))
        print()


if __name__ == '__main__':
    main()
