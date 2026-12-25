"""Stage-2 filter on the Nasdaq-100 leaders, out of sample, with point-in-time index weights (25 Dec 2026, the
user's request: "the 20 stocks that represent the index, re-weighted when the index changes; a newcomer that leads
the index and is in stage 2 is where the money goes").

Why out of sample: the stage-2 filter was found on two hand-made lists of large S&P 500 stocks over 2007-2026
(scratch study, 25 Dec 2026). This run uses a different index (Nasdaq-100), a list nobody chose with hindsight and
a period with its own crashes (2020, 2022).

Universe, point in time: the 20 largest holdings of QQQ at every 30 Sep from 2004 to 2018 (annual reports,
N-30B-2) and at every quarter end since Sep 2019 (N-PORT-P), all from the SEC (research/nasdaq100_top20.json).
A list is used from the first session after its date (index weights are public every day; the filing comes later).
A company with no Yahoo history any more (acquired or delisted: Yahoo!, Dell before 2013, Celgene, DirecTV, ...)
is marked "X:" and replaced by QQQ itself, for every variant alike; the report gives the weight share affected.

Extension (25 Dec 2026, the user: "use the longest sample available"): the first run covered Oct 2019 - Dec 2026
only. 2004-2019 is new data for this rule, so it is reported on its own and the verdict is taken there too.

Rules, fixed before the run (weights drifting with prices between two lists added 25 Dec 2026, after the user
pointed out that the index re-weights itself every day; before, every monthly rebalance reset the weights to the
list date's, which sold winners between lists):
  stage 2      daily close above the 40-week average of completed weekly closes, the average above its value
               4 weeks earlier (the InvestorAce card method)
  rebalance    first session of every month and the first session after each quarter end; 0.1% per side;
               cash earns the 13-week T-bill (^IRX)
  A  QQQ                         the fund, buy and hold
  B  top 20 by index weight      weights as in the index (normalised to 100%)
  C  B, stage 2 only             a name not in stage 2 has its weight in cash
  D  B, stage 2 only, renormal.  the stage-2 names share 100% by their index weights; cash only if none qualifies
  E  D, newcomers x2             a name that was not in the previous quarter's top 20 gets double weight
  F  5 strongest in stage 2      6-month return skipping the last month, equal weight
Passes (decided before the first run): C or D beats B on CAGR / |max drawdown| and loses at most 1 point of CAGR.
Prices: Yahoo adjusted closes (dividends included), so A and B are comparable. Paper research only; no rule in
InvestorAce reads this.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
WEIGHTS = ROOT / 'research' / 'nasdaq100_top20.json'
OUT_JSON = ROOT / 'backtests' / 'nasdaq_stage2.json'
OUT_MD = ROOT / 'backtests' / 'nasdaq_stage2.md'
COST = 0.001
VARIANTS = ['A', 'B', 'C', 'D', 'E', 'F']
NAMES = {'A': 'QQQ buy and hold', 'B': 'Top 20 by index weight', 'C': 'Top 20, stage 2 only (rest cash)',
         'D': 'Top 20, stage 2 only, renormalised', 'E': 'D with newcomers at double weight',
         'F': '5 strongest of the 20 in stage 2'}


def load_snapshots(path=WEIGHTS):
    d = json.loads(path.read_text())
    return {pd.Timestamp(k): {t: w for t, w in v} for k, v in sorted(d['snapshots'].items())}


def stage2_flags(close, day):
    """True/False per column: stage 2 on `day`, from weekly closes of weeks completed before day's week."""
    wk = close.loc[:day].resample('W-FRI').last()
    wk = wk[wk.index < day - pd.Timedelta(days=day.weekday())]  # drop the week in progress
    if len(wk) < 44:
        return pd.Series(False, index=close.columns)
    sma = wk.iloc[-40:].mean()
    sma4 = wk.iloc[-44:-4].mean()
    px = close.loc[:day].iloc[-1]
    return (px > sma) & (sma > sma4) & wk.iloc[-44:].notna().all()


def targets(variant, day, snap, prev, close, stage2, snap_day=None):
    """Target weights on `day`. Index weights move with prices between two lists, as in the index itself: a name's
    weight is its weight on the list date times its price change since then (snap_day), normalised."""
    if variant == 'A':
        return {'QQQ': 1.0}
    names = [t for t in snap if t in close.columns and not math.isnan(close.loc[:day, t].iloc[-1])]
    if snap_day is not None:
        now, then = close.loc[:day].iloc[-1], close.loc[:snap_day].iloc[-1]
        cap = {t: snap[t] * (now[t] / then[t] if then[t] == then[t] and then[t] else 1.0) for t in names}
    else:
        cap = {t: snap[t] for t in names}
    tot = sum(cap.values())
    base = {t: cap[t] / tot for t in names}
    if variant == 'B':
        return base
    ok = [t for t in names if stage2.get(t, False)]
    if variant == 'C':
        return {t: base[t] for t in ok}
    if variant in ('D', 'E'):
        raw = {t: base[t] * (2.0 if variant == 'E' and prev is not None and t not in prev else 1.0) for t in ok}
        s = sum(raw.values())
        return {t: v / s for t, v in raw.items()} if s else {}
    if variant == 'F':
        hist = close.loc[:day]
        if len(hist) < 127:
            return {}
        mom = {t: hist[t].iloc[-22] / hist[t].iloc[-127] - 1 for t in ok
               if not (math.isnan(hist[t].iloc[-127]) or math.isnan(hist[t].iloc[-22]))}
        pick = sorted(mom, key=lambda t: -mom[t])[:5]
        return {t: 1 / 5 for t in pick}
    raise ValueError(variant)


def simulate(close, cash_rate, snaps, start, end=None):
    days = close.loc[start:end].index
    snap_days = sorted(snaps)
    rets = close.pct_change()
    out = {}
    for v in VARIANTS:
        eq, peak, mdd, w, turn, inv = 1.0, 1.0, 0.0, {}, 0.0, []
        curve, last_snap = [], None
        for i in range(len(days) - 1):
            d, nxt = days[i], days[i + 1]
            past = [s for s in snap_days if s < d]
            if not past:
                continue
            cur = past[-1]
            rebalance = not w and not curve or d.month != days[i - 1].month or cur != last_snap
            if rebalance:
                snap = snaps[cur]
                prev = snaps[past[-2]] if len(past) > 1 else None
                st = stage2_flags(close[[t for t in snap if t in close.columns]], d) if v != 'A' else {}
                new = targets(v, d, snap, prev, close, dict(st) if v != 'A' else {}, snap_day=cur)
                t = sum(abs(new.get(k, 0) - w.get(k, 0)) for k in set(w) | set(new))
                eq *= 1 - COST * t
                turn += t
                w, last_snap = new, cur
            r = sum(wt * (0.0 if math.isnan(rets.at[nxt, k]) else rets.at[nxt, k]) for k, wt in w.items())
            invested = sum(w.values())
            rc = cash_rate.asof(d) / 100 * (nxt - d).days / 365 if not math.isnan(cash_rate.asof(d)) else 0.0
            r += (1 - invested) * rc
            eq *= 1 + r
            w = {k: wt * (1 + (0.0 if math.isnan(rets.at[nxt, k]) else rets.at[nxt, k])) / (1 + r) for k, wt in w.items()}
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1)
            inv.append(invested)
            curve.append((nxt, eq))
        yrs = (curve[-1][0] - curve[0][0]).days / 365.25
        cagr = eq ** (1 / yrs) - 1
        cs = pd.Series({k: x for k, x in curve})
        yearly = {str(y): round(float(g.iloc[-1] / cs[cs.index < g.index[0]].iloc[-1] - 1) if (cs.index < g.index[0]).any()
                                else float(g.iloc[-1] - 1), 4) for y, g in cs.groupby(cs.index.year)}
        out[v] = dict(name=NAMES[v], cagr=cagr, mdd=mdd, ratio=cagr / abs(mdd) if mdd < 0 else None,
                      invested=float(np.mean(inv)), turnover=turn / yrs, multiple=eq, yearly=yearly)
    return out


def verdict(res):
    b = res['B']
    ok = [v for v in ('C', 'D') if res[v]['ratio'] and b['ratio'] and res[v]['ratio'] > b['ratio']
          and res[v]['cagr'] >= b['cagr'] - 0.01]
    return dict(passed=bool(ok), variants=ok)


def today_picks(close, snaps):
    d = close.index[-1]
    cur = [s for s in sorted(snaps) if s < d][-1]
    snap = snaps[cur]
    st = stage2_flags(close[[t for t in snap if t in close.columns]], d)
    return dict(date=str(d.date()), snapshot=str(cur.date()), stage2=sorted(t for t, f in st.items() if f),
                not_stage2=sorted(t for t, f in st.items() if not f),
                D={k: round(v, 4) for k, v in targets('D', d, snap, None, close, dict(st), snap_day=cur).items()})


def with_proxies(close, snaps):
    """A top-20 name without a price history (marked X:, or missing at Yahoo) trades as QQQ, before it existed too."""
    out = close.copy()
    for t in sorted({t for s in snaps.values() for t in s}):
        if t not in out.columns or out[t].isna().all():
            out[t] = out['QQQ']
        elif t != 'QQQ':
            first = out[t].first_valid_index()
            # a listing younger than the snapshot (e.g. a spin-off) is QQQ until its own history starts
            out.loc[:first, t] = out.loc[:first, t].fillna(out.loc[:first, 'QQQ'] / out.at[first, 'QQQ'] * out.at[first, t])
    return out


def proxy_share(snaps, missing):
    miss = set(missing)
    return {str(d.date()): round(sum(w for t, w in s.items() if t in miss) / sum(s.values()), 4) for d, s in snaps.items()}


def report(r):
    out = ['# Stage-2 filter on the Nasdaq-100 leaders (out of sample, point-in-time weights)', '',
           f"Period {r['start']} to {r['end']}. Universe: QQQ's top 20 each 30 Sep 2004-2018 (annual reports) and each quarter end since (N-PORT), SEC.", '',
           '| Variant | Growth of 1 (compounded) | CAGR | Max drawdown | CAGR / maxDD | Avg invested | Turnover / yr |', '|---|---|---|---|---|---|---|']
    for v in VARIANTS:
        x = r['all'][v]
        out.append(f"| {v} {x['name']} | x{x['multiple']:.1f} | {x['cagr']*100:.2f}% | {x['mdd']*100:.1f}% | "
                   f"{x['ratio']:.2f} | {x['invested']*100:.0f}% | {x['turnover']:.1f}x |")
    out += ['', 'Calendar years:', '', '| Year | ' + ' | '.join(VARIANTS) + ' |', '|---' * (len(VARIANTS) + 1) + '|']
    for y in sorted(r['all']['A']['yearly']):
        out.append(f'| {y} | ' + ' | '.join(f"{r['all'][v]['yearly'].get(y, 0)*100:+.1f}%" for v in VARIANTS) + ' |')
    for k in ('new_2004_2019', 'seen_2019_2026'):
        h = r[k]
        out += ['', f"{k.replace('_', ' ').title()} ({h['range']}): " + '; '.join(
            f"{v} x{h['res'][v]['multiple']:.2f}, {h['res'][v]['cagr']*100:.1f}% / {h['res'][v]['mdd']*100:.0f}%" for v in VARIANTS)]
    vd, vn = r['verdict'], r['verdict_new']
    out += ['', f"Verdict on the whole period (rule fixed before the first run): {'PASSES' if vd['passed'] else 'FAILS'}"
            + (f" ({', '.join(vd['variants'])})" if vd['variants'] else ''),
            f"Verdict on 2004-2019 only (data the rule had not seen): {'PASSES' if vn['passed'] else 'FAILS'}"
            + (f" ({', '.join(vn['variants'])})" if vn['variants'] else ''),
            '', 'Weight share of the top 20 replaced by QQQ (no Yahoo history): ' + ', '.join(
                f"{d} {v*100:.0f}%" for d, v in r['proxy_share'].items() if v > 0),
            '', f"Today ({r['today']['date']}, list of {r['today']['snapshot']}): stage 2 = {', '.join(r['today']['stage2'])}; "
            f"not stage 2 = {', '.join(r['today']['not_stage2'])}.",
            '', f"Coverage: {r['coverage']}", '', 'Paper research only; no InvestorAce rule reads this.']
    return '\n'.join(out) + '\n'


def main():
    import yfinance as yf
    snaps = load_snapshots()
    tickers = sorted({t for s in snaps.values() for t in s}) + ['QQQ']
    real = [t for t in tickers if not t.startswith('X:')]
    raw = yf.download(real + ['^IRX'], start='2003-06-01', auto_adjust=False, progress=False, threads=True)
    adj = raw['Adj Close']
    close = adj[[t for t in real if t in adj.columns]].dropna(how='all')
    cash = adj['^IRX'].ffill()
    missing = sorted(t for t in tickers if t not in close.columns or close[t].isna().all())
    close = with_proxies(close, snaps)
    start = min(snaps) + pd.Timedelta(days=1)
    res = simulate(close, cash, snaps, start)
    cut = pd.Timestamp('2019-10-01')
    new = simulate(close, cash, snaps, start, cut)
    r = dict(start=str(close.loc[start:].index[0].date()), end=str(close.index[-1].date()), all=res,
             new_2004_2019=dict(range=f'{start.date()} to 2019-09-30', res=new),
             seen_2019_2026=dict(range='2019-10-01 to end (the first run)', res=simulate(close, cash, snaps, cut)),
             verdict=verdict(res), verdict_new=verdict(new), today=today_picks(close, snaps),
             proxy_share=proxy_share(snaps, missing),
             coverage=dict(wanted=len(tickers), priced=len(tickers) - len(missing), replaced_by_qqq=missing))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=str) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
