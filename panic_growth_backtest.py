"""Panic buys of steady growers, with the exits of the user's Pine strategy "InvestorAce | Panic, Euphoria and SMA 200
Volume Exit" (asked for on 8 Dec 2026: "el pronóstico fundamental con este trading backtest y scanner"). Research
only: no label, score or trading rule reads this.

Entry: the close after the first thermometer close at or under 20 (an episode ends after 63 sessions without one, as
in panic_backtest.py). The thermometer is market_pulse's four scores (S&P 500 vs SMA 200 and SMA 50, VIX, breadth of
the S&P 500 members of the day above their SMA 200), the same as panic_history.py and the Pine script.

Signals: from mid 2012 only, because the steady-growth score of growth_quality_backtest.py needs eight usable quarters
of SEC XBRL data, which starts in 2009. That leaves about six panic signals: far too few for a t-test. The study is
DESCRIPTIVE, whatever it shows.

Baskets on each signal day (equal weight, liquid US stocks: close >= $10 and 50-session mean dollar volume >= $20M):
  TOP  steady-growth score in the top fifth of the scored liquid stocks
  ALL  every scored liquid stock
  SPX  the S&P 500 index (no volume, so euphoria exits only)
Exits (the Pine options), each stock sold at the close after its trigger, 0.1% per side, dividend-adjusted returns:
  euphoria          the whole basket at the close after the first thermometer close >= 90
  euphoria_decline  the close after the first thermometer decline once it has closed >= 90 (the Pine option)
  cross             euphoria, or earlier for a stock whose close crosses under its SMA 200 with volume > its 20-day mean
  close             euphoria, or earlier for a stock that closes under its SMA 200 with volume > its 20-day mean
  close_after_63    as close, but the SMA rule only from 63 sessions after the entry
No euphoria yet: the position is marked at the last close and called open.

Fixed before the run: the score "helps in panics" only if, under the euphoria exit, TOP beats ALL in all signals but
at most one AND on average. Even then it stays descriptive (n is about six) and changes no rule.

Scanner: the thermometer today and the top 20 by score among liquid stocks, with the distance to the SMA 200, relative
volume, whether the SMA rule would fire today, and the InvestorAce label and buy price when the stock is in the
universe. Survivorship: today's SEC ticker map, so companies that vanished are missing from TOP and ALL alike.
"""
import glob
import json
import os
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import growth_base_backtest as gb
import growth_quality_backtest as gq
import panic_backtest as pb
import panic_history as ph

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'panic_growth.json'
OUT_MD = ROOT / 'backtests' / 'panic_growth.md'
SIGNAL_START = '2012-06-01'
PANIC = 20.
EUPHORIA = 90.
COST = 0.001
STRESS_COST = 0.003  # sensitivity only: 20 extra bps per executed side
SMA = 200
VOL_WINDOW = 20
RELVOL = 1.0
GRACE = 63
HORIZONS = (63, 126, 252)
MIN_PRICE = 10.
MIN_DOLLAR_VOLUME = 20e6
DV_WINDOW = 50
EARLY = 5                       # an SMA exit within this many sessions of the entry counts as "sold at once"
EXITS = ('euphoria', 'euphoria_decline', 'cross', 'close', 'close_after_63')
BASKETS = ('TOP', 'ALL', 'SPX')
SCAN_TOP = 20


# ------------------------------------------------------------------ exits
def euphoria_pos(heat, start, decline=False):
    """(position of the exit close, open?). Exit = close after the first close >= 90 after `start`; with `decline`,
    the close after the first close lower than the previous one once the thermometer has closed >= 90."""
    h = heat.to_numpy()
    hits = np.flatnonzero(h[start + 1:] >= EUPHORIA)
    if not len(hits):
        return len(h) - 1, True
    trigger = start + 1 + int(hits[0])
    if decline:
        later = np.flatnonzero(np.diff(h[trigger:]) < 0)
        if not len(later):
            return len(h) - 1, True
        trigger = trigger + int(later[0]) + 1
    end = trigger + 1
    return (end, False) if end < len(h) else (len(h) - 1, True)


def _sma_fill(close, sma, relvol, entry, end, rule):
    """Position of the close after the first SMA 200 + volume trigger in (entry, end]; None if no fill through end."""
    c, s, v = close.to_numpy(), sma.to_numpy(), relvol.to_numpy()
    first = entry + 1 + (GRACE if rule == 'close_after_63' else 0)
    for t in range(first, end):
        if not (c[t] < s[t] and v[t] > RELVOL):
            continue
        if rule == 'cross' and not c[t - 1] >= s[t - 1]:
            continue
        return t + 1
    return None


def sma_exit_pos(close, sma, relvol, entry, end, rule):
    return _sma_fill(close, sma, relvol, entry, end, rule) or end


def _ret(adj, a, b, sold=True, cost=COST):
    x, y = adj[a], adj[b]
    if not (np.isfinite(x) and np.isfinite(y) and x > 0 and y > 0):
        return None
    return y / x * (1 - cost) ** (2 if sold else 1) - 1


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.fmean(xs) if xs else None


# ------------------------------------------------------------------ baskets
def liquid(close, volume, pos):
    dv = (close * volume).iloc[max(0, pos - DV_WINDOW + 1):pos + 1].mean()
    return (close.iloc[pos] >= MIN_PRICE) & (dv >= MIN_DOLLAR_VOLUME)


def scored(day, syms, rows_of, annual_of):
    """Score frame (index: symbols) on `day` from point-in-time SEC data; empty if fewer than 30 stocks."""
    recs = {}
    for s in syms:
        x = gq.components(rows_of.get(s) or [], annual_of.get(s), day)
        if x:
            recs[s] = {c: x.get(c, np.nan) for c in gq.COMPONENTS}
    f = pd.DataFrame.from_dict(recs, orient='index')
    if len(f) < 30:
        return pd.DataFrame()
    for c in gq.COMPONENTS:
        if c not in f:
            f[c] = np.nan
    f['score'] = gq.score(f[list(gq.COMPONENTS)])
    return f.dropna(subset=['score'])


def _complete(xs):
    return statistics.fmean(xs) if xs and None not in xs else None


def _basket(row, key, names, legs):
    """Preserve the initial denominator, including failed orders and unpriced holdings."""
    selected = [legs[s] for s in names]
    row[key] = _complete([x[0] for x in selected])
    row[key + '_cash'] = sum(x[1] == 'cash' for x in selected)
    row[key + '_unresolved'] = sum(x[0] is None for x in selected)
    row[key + '_early'] = sum(x[1] == 'early' for x in selected) / len(names)
    row[key + '_stress'] = _complete([x[2] for x in selected])


# Verified stock + cash consideration, effective before the session opens.
# https://investors.rocketlabcorp.com/news-releases/news-release-details/rocket-lab-completes-iridium-acquisition-creating-end-end-space
CONVERSIONS = {'IRDM': (pd.Timestamp('2026-12-17'), 'RKLB', 27., .4)}


def conversion_return(data, symbol, entry, stop, sold, cost):
    """Mark the contractual entitlement, carrying cash at zero and the stock at total return."""
    close, adj, volume = (data[key] for key in ('close', 'adj', 'volume'))
    effective, successor, cash, shares = CONVERSIONS[symbol]
    index = close.index
    if not index[entry] < effective <= index[stop] or effective not in index or successor not in close:
        return None
    t = index.get_loc(effective)
    before = close[symbol].iat[t - 1]
    initial = adj[symbol].iat[entry]
    prior = adj[symbol].iat[t - 1]
    first = close[successor].iat[t]
    basis = adj[successor].iat[t]
    last = adj[successor].iat[stop]
    values = (initial, prior, before, first, basis, last, close[successor].iat[stop],
              volume[successor].iat[t], volume[successor].iat[stop])
    if not all(np.isfinite(v) and v > 0 for v in values):
        return None
    units = (1 - cost) * prior / initial / before
    stock = shares * first * last / basis
    return units * (cash + stock * (1 - cost if sold else 1)) - 1


def event(day, data, heat, spx, rows_of, annual_of, universe=None):
    close, adj, volume, sma, relvol = (data[k] for k in ('close', 'adj', 'volume', 'sma', 'relvol'))
    index = close.index
    pos = index.get_loc(day)
    entry = pos + 1
    if entry >= len(index) - 1:
        return None
    liq = liquid(close, volume, pos)
    if universe is not None:
        liq &= liq.index.isin(universe)
    f = scored(day, list(liq[liq].index), rows_of, annual_of)
    if f.empty:
        return None
    k = max(1, int(len(f) * gq.QUINTILE))
    picks = dict(TOP=list(f.nlargest(k, 'score').index), ALL=list(f.index))
    ends = {'euphoria': euphoria_pos(heat, pos), 'euphoria_decline': euphoria_pos(heat, pos, decline=True)}
    spx_v = spx.to_numpy()
    out = dict(date=str(day.date()), heat=round(float(heat.iloc[pos]), 1), entry=str(index[entry].date()),
               names=dict(TOP=len(picks['TOP']), ALL=len(picks['ALL'])), exits={}, horizons={},
               top=picks['TOP'][:15])

    # Require both a usable adjusted price and evidence of trading at each fill.
    def quoted(s, t):
        values = (close[s].iat[t], adj[s].iat[t], volume[s].iat[t])
        return all(np.isfinite(v) and v > 0 for v in values)

    failed = {s for s in picks['ALL'] if not quoted(s, entry)}
    out['unfilled'] = sorted(failed)

    def evaluate(end, is_open, rule=None):
        legs, unresolved, conversions = {}, {}, []
        for s in picks['ALL']:
            if s in failed:
                legs[s] = (0., 'cash', 0.)
                continue
            fill = None
            if rule and not rule.startswith('euphoria'):
                fill = _sma_fill(close[s], sma[s], relvol[s], entry, end, rule)
            stop = fill if fill is not None else end
            sold = fill is not None or not is_open
            if s in CONVERSIONS and index[entry] < CONVERSIONS[s][0] <= index[stop]:
                net = conversion_return(data, s, entry, stop, sold, COST)
                if net is not None:
                    conversions.append(s)
                    legs[s] = (net, 'converted', conversion_return(data, s, entry, stop, sold, STRESS_COST))
                else:
                    unresolved[s] = str(index[stop].date())
                    legs[s] = (None, 'unknown', None)
                continue
            if not quoted(s, stop):
                unresolved[s] = str(index[stop].date())
                legs[s] = (None, 'unknown', None)
                continue
            px = adj[s].to_numpy()
            early = stop - entry <= EARLY and stop < end
            legs[s] = (_ret(px, entry, stop, sold), 'early' if early else 'held',
                       _ret(px, entry, stop, sold, cost=STRESS_COST))
        row = dict(exit=str(index[end].date()), sessions=int(end - entry), open=bool(is_open),
                   unresolved=unresolved, conversions=conversions, SPX=_ret(spx_v, entry, end, not is_open))
        for key, names in picks.items():
            _basket(row, key, names, legs)
        return row

    for rule in EXITS:
        end, is_open = ends['euphoria_decline' if rule == 'euphoria_decline' else 'euphoria']
        out['exits'][rule] = evaluate(end, is_open, rule)
    for h in HORIZONS:
        if entry + h < len(index):
            out['horizons'][str(h)] = evaluate(entry + h, False)
    return out


def summarize(events):
    def aggregate(rows):
        diff = [r['TOP'] - r['ALL'] for r in rows if r['TOP'] is not None and r['ALL'] is not None]
        complete = len(diff) == len(rows)
        return dict(n=len(rows), paired=len(diff),
                    **{b: _complete([r[b] for r in rows]) for b in BASKETS},
                    top_minus_all=_mean(diff) if complete else None, top_wins=sum(d > 0 for d in diff),
                    top_early=_mean([r['TOP_early'] for r in rows]), all_early=_mean([r['ALL_early'] for r in rows]),
                    sessions=_mean([r['sessions'] for r in rows]))
    out = {rule: aggregate([e['exits'][rule] for e in events]) for rule in EXITS}
    hz = {str(h): aggregate([e['horizons'][str(h)] for e in events if str(h) in e['horizons']])
          for h in HORIZONS}
    main = out['euphoria']
    helps = None
    if main['paired'] == main['n']:
        helps = bool(main['n'] >= 2 and main['top_wins'] >= main['n'] - 1 and (main['top_minus_all'] or 0) > 0)
    return dict(exits=out, horizons=hz, helps=helps)


# ------------------------------------------------------------------ scanner
def latest_run(pattern=str(ROOT / 'history' / 'runs' / '*.json')):
    files = sorted(glob.glob(pattern))
    if not files:
        return {}
    try:
        return json.loads(Path(files[-1]).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def scan(data, heat, rows_of, annual_of, run=None):
    close, volume, sma, relvol = (data[k] for k in ('close', 'volume', 'sma', 'relvol'))
    pos = len(close.index) - 1
    day = close.index[pos]
    liq = liquid(close, volume, pos)
    f = scored(day, list(liq[liq].index), rows_of, annual_of)
    out = dict(date=str(day.date()), heat=None if np.isnan(heat.iloc[pos]) else round(float(heat.iloc[pos]), 1),
               panic=bool(heat.iloc[pos] <= PANIC), names=[])
    if f.empty:
        return out
    run = run or {}
    for s, row in f.nlargest(SCAN_TOP, 'score').iterrows():
        c, m, v = close[s].iloc[pos], sma[s].iloc[pos], relvol[s].iloc[pos]
        opp = ((run.get(s) or {}).get('opportunity') or {}) if isinstance(run.get(s), dict) else {}
        buy = (opp.get('price_thresholds') or {}).get('buy') if isinstance(opp, dict) else None
        out['names'].append(dict(sym=s, score=round(float(row['score']), 3), close=round(float(c), 2),
                                 vs_sma200=None if not m > 0 else round(float(c / m - 1), 4),
                                 relvol=None if np.isnan(v) else round(float(v), 2),
                                 sma_rule=bool(c < m and v > RELVOL), label=opp.get('label') if opp else None,
                                 buy=None if buy is None else round(float(buy), 2)))
    return out


# ------------------------------------------------------------------ study
def prepare(frames, spx):
    index = spx.index
    close = pd.DataFrame({s: f['Close'] for s, f in frames.items()}).reindex(index)
    adj = pd.DataFrame({s: f['Adj Close'] for s, f in frames.items()}).reindex(index)
    volume = pd.DataFrame({s: f['Volume'] for s, f in frames.items()}).reindex(index)
    return dict(close=close, adj=adj, volume=volume, sma=close.rolling(SMA).mean(),
                relvol=volume / volume.rolling(VOL_WINDOW).mean())


def study(frames, quarters, annual, tickers, spx, vix, members_rows, run=None, start=SIGNAL_START, reference=None):
    spx = spx.dropna()
    data = prepare(frames, spx)
    members = ph.membership(members_rows, spx.index, data['adj'].columns)
    heat = ph.breadth_heat(spx, vix, data['adj'], members)
    days = pb.signals(heat[heat.index >= pd.Timestamp(start)], panic=PANIC)[0]
    cik_of = {s: c for c, s in tickers.items()}
    rows_of = {s: gq.quarter_rows(quarters, cik_of.get(s)) for s in frames}
    annual_of = {s: annual.get(cik_of.get(s)) for s in frames}
    events = [e for e in (event(d, data, heat, spx, rows_of, annual_of) for d in days) if e]
    r = dict(schema='panic-growth-v1', start=start, end=str(spx.index[-1].date()), stocks=len(frames),
             signals=[str(d.date()) for d in days], events=events, scan=scan(data, heat, rows_of, annual_of, run))
    # Restrict and re-rank on each signal date. Never substitute today's membership.
    # This sensitivity still lacks vanished issuers in the SEC and price feed.
    r['historical_sp500'] = []
    snapshot = max((d for d, _ in members_rows if d <= spx.index[-1]), default=None)
    r['control_asof'] = str(snapshot.date()) if snapshot is not None else None
    end_members = {pb.yahoo(t) for t in pb.members_on(members_rows, snapshot) or []} if snapshot is not None else set()
    for day in days:
        tickers_then = pb.members_on(members_rows, day)
        universe = {pb.yahoo(t) for t in tickers_then or []}
        trial = event(day, data, heat, spx, rows_of, annual_of, universe) if universe else None
        # Explicitly biased control for the same index, with all other filters fixed.
        control = event(day, data, heat, spx, rows_of, annual_of, end_members) if end_members and day <= snapshot else None
        r['historical_sp500'].append(dict(date=str(day.date()), members=len(universe) or None,
                                          missing_symbols=sorted(universe.difference(frames)), event=trial,
                                          end_members_control=control))
    if reference is not None:
        ref = [d for d in reference if d >= start]
        r['reference'] = dict(panic_history=ref, missing=[d for d in ref if d not in r['signals']],
                              extra=[d for d in r['signals'] if d not in ref])
    if events:
        r['summary'] = summarize(events)
    return r


# ------------------------------------------------------------------ report
def _p(x):
    return '—' if x is None else f'{100 * x:+.1f}%'


def _s(x):
    return '—' if x is None else f'{100 * x:.0f}%'


def report(r):
    lines = ['# Panic buys of steady growers (Pine exits)', '',
             f"Thermometer panic signals (close ≤ {PANIC:g}) {r['start']} → {r['end']}: {len(r['signals'])}. "
             'TOP = steady-growth score top fifth of liquid stocks, ALL = every scored liquid stock, SPX = S&P 500. '
             'Equal weight, next close, 0.1% per fill. Stocks include dividends. SPX is a price-only reference. '
             'Unfilled weight stays in cash at 0%. Missing sale or mark leaves a basket unresolved. '
             f"**Descriptive only: {len(r.get('events', []))} events cannot be tested for significance.** "
             "Survivorship: today's SEC ticker map.", '']
    ref = r.get('reference')
    if ref:
        lines += [f"Check against panic_history.py: missing {', '.join(ref['missing']) or 'none'}; "
                  f"extra {', '.join(ref['extra']) or 'none'}.", '']
    if not r.get('events'):
        return '\n'.join(lines + ['No events.', ''])
    s = r['summary']
    lines += ['## Per signal (exit at euphoria ≥ 90)', '',
              '| Signal | Heat | Names TOP/ALL | Exit | Sessions | TOP | ALL | SPX | TOP − ALL |',
              '|---|---:|---:|---|---:|---:|---:|---:|---:|']
    for e in r['events']:
        x = e['exits']['euphoria']
        d = None if x['TOP'] is None or x['ALL'] is None else x['TOP'] - x['ALL']
        lines.append(f"| {e['date']} | {e['heat']} | {e['names']['TOP']}/{e['names']['ALL']} | {x['exit']}"
                     f"{' (open)' if x['open'] else ''} | {x['sessions']} | {_p(x['TOP'])} | {_p(x['ALL'])} | "
                     f"{_p(x['SPX'])} | {_p(d)} |")
    lines += ['', '## Execution audit and S&P 500 membership sensitivity (euphoria)', '',
              'Stress assumes 30 bp per fill including 20 bp extra slippage. Historical membership is restricted '
              'to available symbols and scores. Missing delistings and SEC revisions can still bias the comparison. '
              f"End-list uses the last available list ({r.get('control_asof')}) retrospectively as a biased control. "
              "Dashes indicate missing coverage.", '',
              'IRDM holdings converted on 2026-12-17 are marked at $27 cash plus 0.4 RKLB shares per share. '
              'The stock leg follows RKLB total return until the basket exit. '
              '[Merger terms](https://investors.rocketlabcorp.com/news-releases/news-release-details/'
              'rocket-lab-completes-iridium-acquisition-creating-end-end-space).', '',
              '| Signal | Cash slots ALL | Unresolved ALL | TOP / ALL stress | Members | Absent symbols | Scored | Then TOP / ALL | End-list TOP / ALL |',
              '|---|---:|---:|---|---:|---:|---:|---|---|']
    by_date = {p['date']: p for p in r.get('historical_sp500', [])}
    for e in r['events']:
        x = e['exits']['euphoria']
        p = by_date.get(e['date'], {})
        trial = p.get('event') or {}
        control = p.get('end_members_control') or {}
        z = control.get('exits', {}).get('euphoria', {})
        y = trial.get('exits', {}).get('euphoria', {})
        lines.append(f"| {e['date']} | {x.get('ALL_cash', '—')} | {x.get('ALL_unresolved', '—')} | "
                     f"{_p(x.get('TOP_stress'))} / {_p(x.get('ALL_stress'))} | {p.get('members') or '—'} | "
                     f"{len(p['missing_symbols']) if p.get('members') else '—'} | "
                     f"{trial.get('names', {}).get('ALL', '—')} | {_p(y.get('TOP'))} / {_p(y.get('ALL'))} | "
                     f"{_p(z.get('TOP'))} / {_p(z.get('ALL'))} |")
    lines += ['', '## Exit rules (means over signals)', '',
              '| Exit | Mean sessions | TOP | ALL | SPX | TOP − ALL | TOP wins | Sold within 5 sessions TOP / ALL |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
    for rule in EXITS:
        x = s['exits'][rule]
        lines.append(f"| {rule} | {x['sessions']:.0f} | {_p(x['TOP'])} | {_p(x['ALL'])} | {_p(x['SPX'])} | "
                     f"{_p(x['top_minus_all'])} | {x['top_wins']}/{x.get('paired', x['n'])} | {_s(x['top_early'])} / {_s(x['all_early'])} |")
    lines += ['', '## Fixed holding periods (sessions)', '', '| Hold | n | TOP | ALL | SPX | TOP wins |',
              '|---|---:|---:|---:|---:|---:|']
    for h, x in s['horizons'].items():
        lines.append(f"| {h} | {x['n']} | {_p(x['TOP'])} | {_p(x['ALL'])} | {_p(x['SPX'])} | {x['top_wins']}/{x.get('paired', x['n'])} |")
    m = s['exits']['euphoria']
    lines += ['', '## Decision', '',
              f"Rule fixed before the run: TOP beats ALL in all signals but at most one and on average (euphoria exit). "
              f"TOP wins {m['top_wins']} of {m.get('paired', m['n'])} comparable pairs, mean {_p(m['top_minus_all'])}.", '',
              '**Verdict:** ' + ('unresolved prices prevent a verdict.' if s['helps'] is None else
                                 'the score helped in these panics (descriptive, no rule changes).' if s['helps']
                                 else 'the score did not help in these panics.'), '']
    sc = r.get('scan') or {}
    lines += ['## Scanner', '',
              f"Thermometer on {sc.get('date')}: {sc.get('heat')} — "
              + ('**PANIC: buy signal.**' if sc.get('panic') else f'no buy signal (needs ≤ {PANIC:g}).'), '',
              '| # | Stock | Score | Close | vs SMA 200 | Rel. volume | SMA rule now | InvestorAce | Buy ≤ |',
              '|---:|---|---:|---:|---:|---:|---|---|---:|']
    for i, n in enumerate(sc.get('names') or [], 1):
        lines.append(f"| {i} | {n['sym']} | {n['score']:.2f} | {n['close']:.2f} | {_p(n['vs_sma200'])} | "
                     f"{'—' if n['relvol'] is None else n['relvol']} | {'sell' if n['sma_rule'] else '—'} | "
                     f"{n['label'] or '—'} | {'—' if n['buy'] is None else n['buy']} |")
    return '\n'.join(lines + [''])


def main():
    import yfinance as yf
    import market_universe as mu
    sec = mu.SecClient(os.environ.get('SEC_USER_AGENT'), log=lambda *a: None)
    universe = mu.parse_universe(sec.get_json(mu.TICKERS_URL))
    tickers = {row['cik']: row['yahoo'] for row in universe}
    # Retain this historic identifier if removed from the current ticker map.
    tickers.setdefault(1418819, 'IRDM')
    get = lambda tag, unit, period: sec.get_json(mu.frame_url(tag, unit, period), tries=2)
    quarters = gb.collect(get, range(gb.FIRST_YEAR, gb.LAST_YEAR + 1), fields=gq.QUARTER_FIELDS)
    annual = gq.collect_annual(get, range(gb.FIRST_YEAR, gb.LAST_YEAR + 1))
    wanted = sorted({tickers[c] for rows in quarters.values() for c, row in rows.items()
                     if c in tickers and (row.get('rev') or 0) >= gb.MIN_QUARTER_REVENUE})
    wanted = sorted(set(wanted) | {'IRDM', 'RKLB'})
    spx, vix = ph.index_series()
    cutoff = pd.Timestamp.now(tz='America/New_York').normalize().tz_localize(None)
    spx = spx[(spx.index >= pd.Timestamp('2010-06-01')) & (spx.index < cutoff)]
    frames = {}
    for i in range(0, len(wanted), 100):
        part = wanted[i:i + 100]
        raw = yf.download(part, start='2010-06-01', auto_adjust=False, progress=False, threads=True, group_by='ticker')
        have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
        for s in part:
            if s in have:
                fr = raw[s][['Close', 'Adj Close', 'Volume']].dropna(subset=['Close', 'Adj Close'])
                if not fr.empty:
                    fr.index = fr.index.tz_localize(None) if fr.index.tz is not None else fr.index
                    frames[s] = fr
    try:
        reference = json.loads((ROOT / 'backtests' / 'panic_history.json').read_text(encoding='utf-8'))['events']
        reference = [e['date'] for e in reference]
    except (OSError, ValueError, KeyError):
        reference = None
    r = study(frames, quarters, annual, tickers, spx, vix, pb.fetch_members(), run=latest_run(), reference=reference)
    r['coverage'] = dict(sec_calls=sec.calls, sec_failures=sec.failures, symbols_wanted=len(wanted), priced=len(frames))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))
    print(f"coverage: {r['coverage']}")


if __name__ == '__main__':
    main()
