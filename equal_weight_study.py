"""Equal weight against the ten largest (user's request, 28 Nov 2026, after Goldman Sachs' 2027 outlook expects the
AI investment impulse to peak): would an equal-weight-only basket have done better than the mixed basket (half the
ten largest, half equal weight) that the accounts buy?

Part A, the panic buys (no download): the 42-month-then-euphoria results of backtests/panic_history.json for the
ten largest by weight, all point-in-time members equal weighted (the RSP stand-in), the mix and the S&P 500, by
period and across the thermometer levels 20 to 10 and entry delays 0, 5, 10 sessions.

Part B, buys on any date (like the 'now' accounts): RSP, SPY, QQQ (the stand-in for the ten largest, which have
no long daily history as one basket) and 50% QQQ + 50% RSP (the stand-in for the mix), each bought on 20 dates
spread from 2004 to 2022 and held 42 months (882 sessions), plus every session by period. Total returns (adjusted
closes), no costs. A variant passes the user's rule only if it beats the mix in all three periods and from at
least 15 of the 20 start dates. Research only.
"""
import json
import statistics
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
PANIC = ROOT / 'backtests' / 'panic_history.json'
OUT_JSON = ROOT / 'backtests' / 'equal_weight.json'
OUT_MD = ROOT / 'backtests' / 'equal_weight.md'
BASKETS = ('top10_weight', 'all_members', 'mix', 'spx')
PERIODS = (('2000-2009', '2000-01-01', '2009-12-31'), ('2010-2019', '2010-01-01', '2019-12-31'),
           ('2020-now', '2020-01-01', '2099-12-31'))
HOLD = 882
STARTS = 20


def panic_part(panic):
    def cell(events):
        sel = [e for e in events if e.get('long_exit')]
        if not sel:
            return dict(n=0)
        out = dict(n=len(sel))
        for b in BASKETS:
            xs = [e['long_exit'][b] for e in sel if e['long_exit'].get(b) is not None]
            dd = [e['long_exit']['drawdown'][b] for e in sel if (e['long_exit'].get('drawdown') or {}).get(b) is not None]
            out[b] = dict(mean=statistics.fmean(xs), worst=min(xs), drawdown=statistics.fmean(dd) if dd else None)
        out['ew_beats_mix'] = sum(e['long_exit']['all_members'] > e['long_exit']['mix'] for e in sel)
        return out
    events = panic['events']
    periods = {name: cell([e for e in events if lo <= e['date'] <= hi]) for name, lo, hi in PERIODS}
    levels = {lv: {b: dict(mean=v['long_exit'][b]['mean'], worst=v['long_exit'][b]['worst'])
                   for b in BASKETS if b in (v.get('long_exit') or {})}
              for lv, v in panic.get('levels', {}).items()}
    delays = {k: {b: v['882'][b]['mean'] for b in BASKETS if b in v.get('882', {})}
              for k, v in panic.get('delays', {}).items()}
    return dict(all=cell(events), periods=periods, levels=levels, delays=delays)


def any_date_part(close):
    """close: adjusted closes with RSP, SPY, QQQ (daily). 42-month returns from 20 spread start dates and from
    every session, by period; 'mix' rebalances nothing (half and half bought once)."""
    close = close[['RSP', 'SPY', 'QQQ']].dropna()
    fwd = {s: close[s].shift(-HOLD) / close[s] - 1 for s in ('RSP', 'SPY', 'QQQ')}
    fwd['mix'] = (fwd['RSP'] + fwd['QQQ']) / 2
    frame = pd.DataFrame(fwd).dropna()
    picks = [frame.index[round(i * (len(frame) - 1) / (STARTS - 1))] for i in range(STARTS)]
    starts = [dict(date=str(d.date()), **{k: float(frame.at[d, k]) for k in frame.columns}) for d in picks]
    periods = {}
    for name, lo, hi in PERIODS:
        f = frame[(frame.index >= lo) & (frame.index <= hi)]
        if len(f):
            periods[name] = dict(days=len(f), **{k: float(f[k].mean()) for k in frame.columns},
                                 rsp_beats_mix=float((f['RSP'] > f['mix']).mean()))
    return dict(first=str(close.index[0].date()), starts=starts, periods=periods,
                rsp_beats_mix_starts=sum(s['RSP'] > s['mix'] for s in starts))


def verdict(a, b):
    """Equal weight passes only if it beats the mix in every period of both parts and from 15+ of 20 starts."""
    panic_ok = all(c.get('n') and c['all_members']['mean'] > c['mix']['mean'] for c in a['periods'].values())
    any_ok = b is None or (all(c['RSP'] > c['mix'] for c in b['periods'].values()) and b['rsp_beats_mix_starts'] >= 15)
    return dict(passes=bool(panic_ok and any_ok and b is not None), panic_periods_ok=panic_ok,
                any_date_ok=None if b is None else any_ok)


def _p(x):
    return '—' if x is None else f'{100 * x:+.1f}%'


def report(r):
    a, b, v = r['panic'], r['any_date'], r['verdict']
    lines = ['# Equal weight only vs the mixed basket', '',
             f"Verdict: equal weight only {'PASSES' if v['passes'] else 'does not pass'} the rule (beat the mix in all "
             'three periods and from 15+ of 20 start dates).', '',
             '## A. Panic buys under 20, held 42 months then sold at euphoria', '',
             '| Period | n | Ten largest | Equal weight (members) | Mix | S&P 500 | EW beats mix | Avg max drawdown T10 / EW / mix |',
             '|---|---:|---|---|---|---|---:|---|']
    for name, c in [('All', a['all'])] + list(a['periods'].items()):
        if not c.get('n'):
            continue
        f = lambda k: f"{_p(c[k]['mean'])} (worst {_p(c[k]['worst'])})"
        lines.append(f"| {name} | {c['n']} | {f('top10_weight')} | {f('all_members')} | {f('mix')} | {f('spx')} | "
                     f"{c['ew_beats_mix']}/{c['n']} | {_p(c['top10_weight']['drawdown'])} / "
                     f"{_p(c['all_members']['drawdown'])} / {_p(c['mix']['drawdown'])} |")
    lines += ['', 'Across levels (mean / worst, 42 months then euphoria):', '',
              '| Level | Ten largest | Equal weight | Mix |', '|---|---|---|---|']
    for lv, c in a['levels'].items():
        if all(k in c for k in ('top10_weight', 'all_members', 'mix')):
            lines.append(f"| < {lv} | " + ' | '.join(f"{_p(c[k]['mean'])} / {_p(c[k]['worst'])}"
                                                    for k in ('top10_weight', 'all_members', 'mix')) + ' |')
    lines += ['', 'Entry delays (mean at 42 months): ' + '; '.join(
        f"{k} sessions: T10 {_p(c.get('top10_weight'))}, EW {_p(c.get('all_members'))}, mix {_p(c.get('mix'))}"
        for k, c in a['delays'].items())]
    if b:
        lines += ['', f"## B. Bought on any date, held 42 months (RSP since {b['first'][:4]}; QQQ stands in for the "
                  'ten largest, 50% QQQ + 50% RSP for the mix)', '',
                  '| Period | Start days | RSP | SPY | QQQ | Mix | RSP beats mix |', '|---|---:|---|---|---|---|---:|']
        for name, c in b['periods'].items():
            lines.append(f"| {name} | {c['days']} | {_p(c['RSP'])} | {_p(c['SPY'])} | {_p(c['QQQ'])} | {_p(c['mix'])} | "
                         f"{100 * c['rsp_beats_mix']:.0f}% |")
        lines += ['', f"20 start dates: RSP beat the mix from {b['rsp_beats_mix_starts']} of 20.", '',
                  '| Start | RSP | SPY | QQQ | Mix |', '|---|---|---|---|---|']
        lines += [f"| {s['date']} | {_p(s['RSP'])} | {_p(s['SPY'])} | {_p(s['QQQ'])} | {_p(s['mix'])} |"
                  for s in b['starts']]
    return '\n'.join(lines) + '\n'


def main():
    panic = json.loads(PANIC.read_text(encoding='utf-8'))
    a = panic_part(panic)
    try:
        import yfinance as yf
        close = yf.download(['RSP', 'SPY', 'QQQ'], start='2003-05-01', auto_adjust=True, progress=False)['Close']
        close.index = close.index.tz_localize(None) if close.index.tz is not None else close.index
        b = any_date_part(close)
    except Exception as exc:                     # the panic part stands on its own
        print(f'any-date part unavailable: {type(exc).__name__}: {exc}')
        b = None
    r = dict(schema='equal-weight-v1', panic=a, any_date=b)
    r['verdict'] = verdict(a, b)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=lambda o: o.item()) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
