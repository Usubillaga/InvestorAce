"""InvestorAce™ study: earnings surprise (SUE) from SEC XBRL filings and the drift after it (owner, 27 Dec 2026:
"both": test the earnings surprise and improve the Nasdaq bot).

Why: post-earnings drift in the literature (Bernard and Thomas 1989) is measured on the earnings surprise, not on
the price reaction that edge_trio_study / pead_hold_study used and that failed. This is the reported number itself.

Surprise, fixed before the run (seasonal random walk, as in the literature, on net income instead of EPS so that
stock splits cannot fake a surprise):
  quarterly net income  us-gaap NetIncomeLoss (else ProfitLoss) from the company's 10-Q and 10-K XBRL facts, the value
                        as first reported; the fourth quarter = the fiscal year minus the three quarters inside it
  UE                    net income of the quarter minus the same quarter a year earlier
  SUE                   UE / standard deviation of the previous 8 UEs (at least 4)
  event day             the filing day of the 10-Q / 10-K; entry at the next open (the earnings release often came
                        a few days earlier, so this measures only the drift that was still left to buy)
  top / bottom          SUE in the top / bottom 10% of all events filed in the previous four calendar quarters
Exits: close 5, 20, 60, 126 and 252 sessions after the filing day, and the trend exits of pead_hold_study.
Excess vs the S&P 500; baseline = a 1-in-10 sample of liquid days in the same stage, group and half, held alike.

Passes (fixed before the run): top decile, stocks never in the S&P 500, held 60 sessions, in all stages and in stage
2 alone: mean and median excess above the baseline in 2010-2017 and in 2018-now, and Newey-West t >= 2.0 on monthly
means. The bottom decile should drift down; it and the top-minus-bottom spread are reported beside it.
XBRL facts start in 2009-2011 (small companies last), so the study starts in 2010. Survivors only.
Research only: no rule in InvestorAce reads this.
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et
import hammer_volume_study as hv
import pead_hold_study as ph

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'sue.json'
OUT_MD = ROOT / 'backtests' / 'sue.md'
CACHE = ROOT / '.cache' / 'sec_net_income.json'
CONCEPT = 'https://data.sec.gov/api/xbrl/companyconcept/CIK{:010d}/us-gaap/{}.json'
TAGS = ('NetIncomeLoss', 'ProfitLoss')
START, SPLIT = pd.Timestamp('2010-01-01'), pd.Timestamp('2018-01-01')
JUDGE = 'd60'
EXITS = ['d5', 'd20', 'd60', 'd126', 'd252', 'sma50', 'sma200']
LOOKBACK_STD, MIN_STD = 8, 4
DECILE = 0.10
EVERY = 10
T_PASS = 2.0


# ---------- surprise ----------

def quarters(facts):
    """{period end: (value, first filed)} of quarterly net income from 10-Q/10-K facts, Q4 derived from the year."""
    first = {}
    for f in facts:
        if f.get('form') not in ('10-Q', '10-K') or 'start' not in f:
            continue
        s, e = pd.Timestamp(f['start']), pd.Timestamp(f['end'])
        key = (s, e)
        if key not in first or f['filed'] < first[key][1]:
            first[key] = (float(f['val']), f['filed'])
    q = {e: v for (s, e), v in first.items() if 80 <= (e - s).days <= 100}
    starts = {e: s for (s, e) in first if 80 <= (e - s).days <= 100}
    derived = {}
    for (s, e), (val, filed) in first.items():
        if not 350 <= (e - s).days <= 380 or e in q:
            continue
        inside = [x for x in q if s < x < e and starts[x] >= s - pd.Timedelta(days=7)]
        if len(inside) == 3:
            derived[e] = (val - sum(q[x][0] for x in inside), filed)
    q.update(derived)
    return dict(sorted(q.items()))


def surprises(q):
    """[(filed, period end, SUE)] from quarterly values, seasonal random walk."""
    ends = list(q)
    ue = {}
    for e in ends:
        prev = [p for p in ends if abs((e - p).days - 365) <= 20]
        if prev:
            ue[e] = q[e][0] - q[prev[0]][0]
    out = []
    keys = list(ue)
    for i, e in enumerate(keys):
        past = [ue[k] for k in keys[max(0, i - LOOKBACK_STD):i]]
        if len(past) < MIN_STD:
            continue
        sd = float(np.std(past, ddof=1))
        if sd > 0:
            out.append((q[e][1], str(e.date()), ue[e] / sd))
    return out


def label(events):
    """Add 'top' / 'bottom' / 'mid' by the SUE cut-offs of the four previous calendar quarters (point in time).

    events: DataFrame with columns cik, filed, sue."""
    ev = events.copy()
    ev['filed'] = pd.to_datetime(ev['filed'])
    ev['q'] = ev['filed'].dt.to_period('Q')
    ev['label'] = None
    for q in sorted(ev['q'].unique()):
        past = ev[(ev['q'] < q) & (ev['q'] >= q - 4)]['sue']
        if len(past) < 200:
            continue
        lo, hi = past.quantile(DECILE), past.quantile(1 - DECILE)
        m = ev['q'] == q
        ev.loc[m, 'label'] = np.where(ev.loc[m, 'sue'] >= hi, 'top', np.where(ev.loc[m, 'sue'] <= lo, 'bottom', 'mid'))
    return ev.dropna(subset=['label'])


def fetch_net_income(ciks, get=et._get, rate=et.SEC_RATE, sleep=time.sleep, clock=time.monotonic):
    """{cik: [(filed, end, sue)]}; a company without the tags or that fails is left out."""
    out, last, failed = {}, [0.0], 0
    for n, cik in enumerate(ciks, 1):
        for tag in TAGS:
            wait = 1.0 / rate - (clock() - last[0])
            if wait > 0:
                sleep(wait)
            last[0] = clock()
            try:
                data = get(CONCEPT.format(cik, tag))
            except Exception:                              # noqa: BLE001 - 404 when the tag is not used
                failed += 1
                continue
            facts = data.get('units', {}).get('USD', [])
            if facts:
                try:
                    ev = surprises(quarters(facts))
                except (KeyError, ValueError, TypeError):    # malformed facts: leave the company out
                    failed += 1
                    break
                if ev:
                    out[cik] = ev
                break
        if n % 500 == 0:
            print(f'net income: {n}/{len(ciks)} companies, {len(out)} with surprises', file=sys.stderr, flush=True)
    return out


def load(ciks):
    if CACHE.exists():
        cached = {int(k): [tuple(x) for x in v] for k, v in json.loads(CACHE.read_text()).items()}
        if cached:
            return cached
    got = fetch_net_income(ciks)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({str(k): v for k, v in got.items()}))
    return got


# ---------- prices ----------

def scan(t, f, idx, group, events, ev, base, start=START, labels=('top', 'bottom', 'mid')):
    """events: [(filed, label)] for one stock."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 300:
        return
    ix = idx.reindex(f.index)
    o, c = f['Open'].to_numpy(float), f['Close'].to_numpy(float)
    v = f['Volume'].to_numpy(float)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    dates = f.index
    st = et.stage_of(c)
    s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
    s200 = pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        below50, below200 = c < s50, c < s200
        dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
        liquid = (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
    ok = (dates >= start) & liquid & ~np.isnan(st)
    off = sum(map(ord, t)) % EVERY
    pick = np.flatnonzero(ok)
    pick = pick[pick % EVERY == off]
    if len(pick):
        out = ph.outcomes(o, c, io, ic, below50, below200, pick)
        for s in (2, 'all'):
            m = np.ones(len(pick), bool) if s == 'all' else st[pick] == s
            if m.any():
                d = dates[pick[m]].to_numpy('datetime64[D]')
                for name in EXITS:
                    x, r, held = out[name]
                    base.add((group, s, name), d, x[m], r[m], held[m])
    if not events:
        return
    days = pd.DatetimeIndex([e[0] for e in events])
    labs = np.array([e[1] for e in events])
    d0 = dates.searchsorted(days)
    keep = d0 < len(dates)
    d0, labs = d0[keep], labs[keep]
    keep = ok[d0]
    d0, labs = d0[keep], labs[keep]
    if not len(d0):
        return
    out = ph.outcomes(o, c, io, ic, below50, below200, d0)
    for lab in labels:
        for s in (2, 'all'):
            m = (labs == lab) & (np.ones(len(d0), bool) if s == 'all' else st[d0] == s)
            if m.any():
                d = dates[d0[m]].to_numpy('datetime64[D]')
                for name in EXITS:
                    x, r, held = out[name]
                    ev.add((lab, group, s, name), d, x[m], r[m], held[m])


# ---------- statistics ----------

def judge(ev, base, lab, group, s, name, split=SPLIT, t_pass=T_PASS):
    e, b = ev.frame((lab, group, s, name)), base.frame((group, s, name))
    res = {}
    for half, me, mb in (('all', None, None), ('early', e['date'] < split, b['date'] < split),
                         ('late', e['date'] >= split, b['date'] >= split)):
        res[half] = {'sig': ph.stats(e if me is None else e[me]), 'base': ph.stats(b if mb is None else b[mb])}
    held = res['all']['sig'].get('held') or 1
    res['t'] = ph.nw_t(e['date'], e['x'], max(1, math.ceil(held / 21)))
    ok = res['t'] is not None and res['t'] >= t_pass
    for half in ('early', 'late'):
        x, bb = res[half]['sig'], res[half]['base']
        ok = ok and bool(x.get('n') and bb.get('n') and x['mean'] > bb['mean'] and x['median'] > bb['median'])
    res['passes'] = bool(ok)
    return res


def spread(ev, group, s, name, hi='top', lo='bottom'):
    """Top minus bottom decile, monthly means, Newey-West t."""
    top, bot = ev.frame((hi, group, s, name)), ev.frame((lo, group, s, name))
    if not len(top) or not len(bot):
        return {'n': 0}
    mt = top.groupby(top['date'].dt.to_period('M'))['x'].mean()
    mb = bot.groupby(bot['date'].dt.to_period('M'))['x'].mean()
    d = (mt - mb).dropna()
    if len(d) < 6:
        return {'n': int(len(d))}
    held = float(top['held'].mean()) or 1
    t = ph.nw_t(d.index.to_timestamp(), d.to_numpy(), max(1, math.ceil(held / 21)))
    return {'n': int(len(d)), 'mean': float(d.mean()), 't': t}


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}, 'spread': {}}
    for lab in ('top', 'bottom', 'mid'):
        for g in ('never', 'ever'):
            for s in (2, 'all'):
                out['tables'][f'{lab}|{g}|{s}'] = {n: judge(ev, base, lab, g, s, n) for n in EXITS}
    for g in ('never', 'ever'):
        for s in (2, 'all'):
            out['spread'][f'{g}|{s}'] = {n: spread(ev, g, s, n) for n in EXITS}
    out['decides'] = {s: out['tables'][f'top|never|{s}'][JUDGE]['passes'] for s in ('all', 2)}
    return out


def _p(x, d=2):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — earnings surprise (SUE) from SEC filings ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; {cov["companies"]:,} companies with quarterly '
         f'net income in XBRL, {cov["events"]:,} surprises labelled. SUE = net income minus the same quarter a year '
         'earlier, over the standard deviation of the previous 8 such changes; top / bottom = the highest / lowest 10% '
         'of the previous four quarters\' surprises. Entry at the open after the 10-Q / 10-K filing day. Excess vs the '
         'S&P 500; baseline = sampled liquid days in the same stage, held alike. Survivors only. Rules fixed before the '
         'run; research only.', '',
         f'**Verdict (top decile, never in the S&P 500, 60 sessions): all stages '
         f'{"passes" if r["decides"]["all"] else "does not pass"}; stage 2 '
         f'{"passes" if r["decides"][2] else "does not pass"}.**', '']
    for g, glabel in (('never', 'never in the S&P 500 (decides)'), ('ever', 'ever in the S&P 500')):
        for s in ('all', 2):
            L += [f'## {glabel} — {"all stages" if s == "all" else "stage 2"}', '',
                  '| Decile | Exit | Events | Excess (mean) | Median | Hit | Base excess | 2010–17 vs base | '
                  '2018– vs base | NW t | Passes |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
            for lab in ('top', 'mid', 'bottom'):
                tab = r['tables'][f'{lab}|{g}|{s}']
                for name in EXITS:
                    v = tab[name]
                    a, b = v['all']['sig'], v['all']['base']
                    if not a.get('n'):
                        continue
                    e = []
                    for half in ('early', 'late'):
                        x, bb = v[half]['sig'], v[half]['base']
                        e.append(_p(x['mean'] - bb['mean']) if x.get('n') and bb.get('n') else '—')
                    t = '—' if v['t'] is None else f'{v["t"]:.1f}'
                    L.append(f'| {lab} | {ph.EXIT_LABEL[name]} | {a["n"]:,} | {_p(a["mean"])} | {_p(a["median"])} | '
                             f'{a["hit"] * 100:.0f}% | {_p(b.get("mean"))} | {e[0]} | {e[1]} | {t} | '
                             f'{"yes" if v["passes"] and lab == "top" else ("—" if lab != "top" else "no")} |')
            sp = r['spread'][f'{g}|{s}']
            L += ['', 'Top minus bottom decile (monthly means): ' + '; '.join(
                f'{ph.EXIT_LABEL[n]} {_p(sp[n].get("mean"))}'
                + ('' if sp[n].get('t') is None else f' (t {sp[n]["t"]:.1f})') for n in EXITS if sp[n].get('n')), '']
    return '\n'.join(L)


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    sue = load([c for _, c in pairs])
    rows = [(cik, filed, s) for cik, evs in sue.items() for filed, _end, s in evs]
    lab = label(pd.DataFrame(rows, columns=['cik', 'filed', 'sue']))
    by_cik = {}
    for r in lab.itertuples():
        by_cik.setdefault(r.cik, []).append((r.filed, r.label))
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base = ph.Store(), ph.Store()
    cik_of = dict(pairs)
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            scan(t, f, idx, 'ever' if t in ever else 'never', by_cik.get(cik_of[t], []), ev, base)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    result = summarize(ev, base, {'companies': len(sue), 'events': int(len(lab))})
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
