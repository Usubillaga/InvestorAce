"""InvestorAce™ study: post-earnings drift (PEAD) - does a confirmed reaction help, and how long to hold
(owner, 27 Dec 2026: "repeat the PEAD backtest with more stocks; is the reaction >= +5% and does it hold the next day;
buying the next day, how many days to hold for a good return: buy and hold, 6 months, 12 months, until the trend
is lost").

Why: in edge_trio_study.py the earnings reaction >= +5% (vs the S&P 500, with 2x volume) passed only inside stage 2
on stocks never in the S&P 500: +0.34% vs -0.15% on stage-2 days over 20 sessions, t 2.5, one of nine tests, and
negative at 60 sessions. This study keeps that signal unchanged and asks the owner's two questions.

Events, as in edge_trio_study (fixed there before its run):
  d0       first session on or after the filing day of an earnings 8-K (item 2.02, before Aug 2004 item 12)
  R        d0 + 1; reaction = close(R) / close(d0 - 1) - 1 minus the S&P 500 over the same sessions, >= +5%, with
           volume >= 2x its 20-session mean on d0 or R
  stage    Weinstein stage on R from the daily SMA 200 and its change over 20 sessions (stage 2 = above, rising)
More events ("more stocks"): many small companies publish no earnings 8-K; their news is the 10-Q or 10-K. In the
wider sample a 10-Q or 10-K filing with no earnings 8-K within 10 days either side is an event too. It is reported
apart; the 8-K sample is the one the earlier pass came from.

Entries (both at an open):
  react    buy at the open after R (the earlier study)
  confirm  only if the next session still closes >= +5% above the S&P 500 measured from close(d0 - 1); buy at the
           open after that session
Exits: close 1, 5, 10, 20, 40, 60, 126 (6 months) and 252 (12 months) sessions after the entry decision day, and two
trend exits: the first close below the SMA 50, and the first close below the SMA 200 (the end of stage 2), at most
504 sessions. Excess = stock return minus the S&P 500 return from the same open to the same close.

Baseline: a 1-in-10 sample of liquid days in the same stage, group and half, with the same entry and exits.
Passes (fixed before the run): never in the S&P 500, stage 2, per entry and exit: mean and median excess above the
baseline in 2000-2012 and in 2013-now, and Newey-West t >= 2.0 on monthly means (lag = months held). 2 entries x 10
exits = 20 tests, so t >= 3.0 is shown as "robust" too. The best holding period is reported, not adopted.
Survivors only: long holds flatter every return; the baseline carries the same bias.
Research only: no rule in InvestorAce reads this.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et
import hammer_volume_study as hv

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'pead_hold.json'
OUT_MD = ROOT / 'backtests' / 'pead_hold.md'
CACHE = ROOT / '.cache' / 'sec_filings.json'
START, SPLIT = et.START, et.SPLIT
REACT = 0.05
FIXED = (1, 5, 10, 20, 40, 60, 126, 252)
TREND = ('sma50', 'sma200')
EXITS = [f'd{h}' for h in FIXED] + list(TREND)
EXIT_LABEL = {**{f'd{h}': f'{h} d' for h in FIXED}, 'd126': '126 d (6 m)', 'd252': '252 d (12 m)',
              'sma50': 'until close < SMA 50', 'sma200': 'until close < SMA 200'}
CAP = 504
CURVE = (1, 2, 3, 5, 10, 15, 20, 30, 40, 60, 90, 126, 189, 252)
ENTRIES = {'react': 'Buy the open after the reaction', 'confirm': 'Buy only if the next day still holds +5%'}
SAMPLES = {'8k': 'Earnings 8-K events', 'wide': '8-K plus 10-Q/10-K events (more stocks)'}
GROUPS = ('never', 'ever')
EVERY = 10
T_PASS, T_ROBUST = 2.0, 3.0


def filing_dates(block):
    """Tagged filing days: 'E:' earnings 8-K (2.02 / 12), 'P:' 10-Q or 10-K."""
    out = []
    for form, day, items in zip(block.get('form', []), block.get('filingDate', []), block.get('items', [])):
        if form in ('8-K', '8-K/A') and items:
            tokens = {s.strip() for s in str(items).split(',')}
            if '2.02' in tokens or '12' in tokens:
                out.append('E:' + day)
        elif form in ('10-Q', '10-K', '10-K405'):
            out.append('P:' + day)
    return out


def split_dates(tagged):
    e = sorted({d[2:] for d in tagged if d.startswith('E:')})
    p = sorted({d[2:] for d in tagged if d.startswith('P:')})
    if not e:
        return e, p
    ed = pd.DatetimeIndex(e)
    lone = [d for d in p if np.min(np.abs((ed - pd.Timestamp(d)).days)) > 10]
    return e, lone


def reactions(c, v, ic, d0s):
    """[(R, reaction, confirmed reaction or nan)] for loud reactions >= +5%."""
    n = len(c)
    v20 = pd.Series(v).shift(1).rolling(20, min_periods=20).mean().to_numpy()
    out = []
    for d0 in d0s:
        if d0 < 1 or d0 + 1 >= n or not v20[d0] > 0:
            continue
        with np.errstate(invalid='ignore', divide='ignore'):
            react = (c[d0 + 1] / c[d0 - 1] - 1) - (ic[d0 + 1] / ic[d0 - 1] - 1)
            conf = (c[d0 + 2] / c[d0 - 1] - 1) - (ic[d0 + 2] / ic[d0 - 1] - 1) if d0 + 2 < n else np.nan
        if np.isfinite(react) and react >= REACT and max(v[d0], v[d0 + 1]) >= 2 * v20[d0]:
            out.append((d0 + 1, float(react), float(conf)))
    return out


def outcomes(o, c, io, ic, below50, below200, days):
    """Excess, return and sessions held for every exit, deciding on day i, entering at open i+1.

    NaN where the data end first (a trend exit not reached within CAP sessions closes at CAP)."""
    n = len(c)
    days = np.asarray(days, int)
    res = {}
    ent = days + 1
    valid = ent < n
    e_o = np.where(valid, o[np.minimum(ent, n - 1)], np.nan)
    e_io = np.where(valid, io[np.minimum(ent, n - 1)], np.nan)

    def at(j):
        ok = valid & (j < n)
        jj = np.minimum(j, n - 1)
        with np.errstate(invalid='ignore', divide='ignore'):
            r = np.where(ok, c[jj] / e_o - 1, np.nan)
            ri = np.where(ok, ic[jj] / e_io - 1, np.nan)
        x = r - ri
        x[~np.isfinite(x)] = np.nan
        r[~np.isfinite(r)] = np.nan
        return x, r
    for h in FIXED:
        x, r = at(days + h)
        res[f'd{h}'] = (x, r, np.full(len(days), float(h)))
    for name, below in (('sma50', below50), ('sma200', below200)):
        pos = np.flatnonzero(below)
        if len(pos):
            k = np.searchsorted(pos, ent)
            j = np.where(k < len(pos), pos[np.minimum(k, len(pos) - 1)], n + CAP)
        else:
            j = np.full(len(days), n + CAP)
        j = np.minimum(j, days + CAP)
        x, r = at(j)
        res[name] = (x, r, (j - days).astype(float))
    return res


def curve(o, c, io, ic, days):
    days = np.asarray(days, int)
    n = len(c)
    ent = days + 1
    out = {}
    for h in CURVE:
        j = days + h
        ok = (ent < n) & (j < n)
        jj, ee = np.minimum(j, n - 1), np.minimum(ent, n - 1)
        with np.errstate(invalid='ignore', divide='ignore'):
            x = np.where(ok, (c[jj] / o[ee] - 1) - (ic[jj] / io[ee] - 1), np.nan)
        x[~np.isfinite(x)] = np.nan
        out[h] = x
    return out


class Store:
    """Rows of (key, date, excess, return, sessions) collected as arrays."""

    def __init__(self):
        self.parts = {}

    def add(self, key, dates, x, r, held):
        # compact: days since 1970 as int32, values as float32 (about 36M baseline rows in a full run)
        days = np.asarray(dates, 'datetime64[D]').astype(np.int64).astype(np.int32)
        f32 = [np.asarray(a, np.float32) for a in (x, r, held)]
        self.parts.setdefault(key, []).append((days, *f32))

    def frame(self, key):
        parts = self.parts.get(key)
        if not parts:
            return pd.DataFrame(columns=['date', 'x', 'r', 'held'])
        df = pd.DataFrame({'date': np.concatenate([p[0] for p in parts]), 'x': np.concatenate([p[1] for p in parts]),
                           'r': np.concatenate([p[2] for p in parts]), 'held': np.concatenate([p[3] for p in parts])})
        df['date'] = pd.to_datetime(df['date'].astype(np.int64), unit='D')
        return df.dropna(subset=['x'])


def scan(t, f, idx, group, e_days, p_days, ev, base, curves, start=START):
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
    late = np.asarray(dates >= SPLIT)
    # baseline: one day in ten, decided that day, entered at the next open
    off = sum(map(ord, t)) % EVERY
    pick = np.flatnonzero(ok)
    pick = pick[pick % EVERY == off]
    if len(pick):
        out = outcomes(o, c, io, ic, below50, below200, pick)
        cv = curve(o, c, io, ic, pick)
        for s in (2, 'all'):
            m = np.ones(len(pick), bool) if s == 'all' else st[pick] == s
            for half, hm in (('early', ~late[pick]), ('late', late[pick])):
                sel = m & hm
                if not sel.any():
                    continue
                d = dates[pick[sel]].to_numpy('datetime64[D]')
                for name, (x, r, held) in out.items():
                    base.add((group, s, name), d, x[sel], r[sel], held[sel])
            for h, x in cv.items():
                curves.add((group, s, 'base', h), dates[pick[m]].to_numpy('datetime64[D]'), x[m], x[m], x[m] * 0 + h)
    for sample, d0_days in (('8k', e_days), ('wide', list(e_days) + list(p_days))):
        d0s = et.session_index(dates, d0_days)
        rows = [(R, a, b) for R, a, b in reactions(c, v, ic, d0s) if ok[R]]
        if not rows:
            continue
        R = np.array([r[0] for r in rows])
        conf = np.array([r[2] for r in rows])
        for entry, days, keep in (('react', R, np.ones(len(R), bool)), ('confirm', R + 1, conf >= REACT)):
            days, sR = days[keep], R[keep]
            days, sR = days[days < len(c)], sR[days < len(c)]
            if not len(days):
                continue
            out = outcomes(o, c, io, ic, below50, below200, days)
            cv = curve(o, c, io, ic, days)
            for s in (2, 'all'):
                m = np.ones(len(days), bool) if s == 'all' else st[sR] == s
                if not m.any():
                    continue
                d = dates[sR[m]].to_numpy('datetime64[D]')
                for name, (x, r, held) in out.items():
                    ev.add((sample, entry, group, s, name), d, x[m], r[m], held[m])
                for h, x in cv.items():
                    curves.add((group, s, f'{sample}:{entry}', h), d, x[m], x[m], x[m] * 0 + h)


def nw_t(dates, values, lag):
    """Newey-West t of the mean of monthly means (lag in months)."""
    s = pd.Series(np.asarray(values, float), index=pd.DatetimeIndex(dates)).dropna()
    if s.empty:
        return None
    m = s.groupby(s.index.to_period('M')).mean().to_numpy()
    n = len(m)
    if n < 6:
        return None
    e = m - m.mean()
    var = (e @ e) / n
    for k in range(1, min(lag, n - 1) + 1):
        var += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    if var <= 0:
        return None
    return float(m.mean() / math.sqrt(var / n))


def stats(df):
    if not len(df):
        return {'n': 0}
    x = df['x'].to_numpy(float)
    return {'n': int(len(x)), 'mean': float(x.mean()), 'median': float(np.median(x)), 'hit': float((x > 0).mean()),
            'ret': float(df['r'].mean()), 'held': float(df['held'].mean()),
            'per_month': float(x.mean() / df['held'].mean() * 21) if df['held'].mean() > 0 else None}


def judge(ev, base, sample, entry, group, s, name):
    e, b = ev.frame((sample, entry, group, s, name)), base.frame((group, s, name))
    res = {}
    for half, m_e, m_b in (('all', None, None), ('early', e['date'] < SPLIT, b['date'] < SPLIT),
                           ('late', e['date'] >= SPLIT, b['date'] >= SPLIT)):
        res[half] = {'sig': stats(e if m_e is None else e[m_e]), 'base': stats(b if m_b is None else b[m_b])}
    held = res['all']['sig'].get('held') or 1
    res['t'] = nw_t(e['date'], e['x'], max(1, math.ceil(held / 21)))
    ok = res['t'] is not None and res['t'] >= T_PASS
    for half in ('early', 'late'):
        x, bb = res[half]['sig'], res[half]['base']
        ok = ok and bool(x.get('n') and bb.get('n') and x['mean'] > bb['mean'] and x['median'] > bb['median'])
    res['passes'] = bool(ok)
    res['robust'] = bool(ok and res['t'] >= T_ROBUST)
    return res


def summarize(ev, base, curves, coverage):
    out = {'coverage': coverage, 'tables': {}, 'curves': {}}
    for sample in SAMPLES:
        for entry in ENTRIES:
            for g in GROUPS:
                for s in (2, 'all'):
                    out['tables'][f'{sample}|{entry}|{g}|{s}'] = {n: judge(ev, base, sample, entry, g, s, n)
                                                                    for n in EXITS}
    for g in GROUPS:
        for s in (2, 'all'):
            for series in ['base'] + [f'{a}:{b}' for a in SAMPLES for b in ENTRIES]:
                out['curves'][f'{g}|{s}|{series}'] = {str(h): stats(curves.frame((g, s, series, h)))
                                                     for h in CURVE}
    return out


def _p(x, d=2):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def report(r, meta):
    L = [f'# InvestorAce™ — PEAD: confirmation and holding period ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; earnings 8-K dates for '
         f'{r["coverage"]["8k"]:,} companies, 10-Q/10-K dates for {r["coverage"]["periodic"]:,}. Event: earnings '
         'reaction ≥ +5% vs the S&P 500 over the filing session and the next, with 2× volume. Excess vs the S&P 500 '
         'from the entry open to the exit close; baseline = sampled liquid days in the same stage, held the same way. '
         'Survivors only. Rules fixed before the run; research only.', '']
    for sample, slabel in SAMPLES.items():
        for g, glabel in (('never', 'never in the S&P 500 (decides)'), ('ever', 'ever in the S&P 500')):
            L += [f'## {slabel} — stage 2, {glabel}', '',
                  '| Entry | Exit | Signals | Days held | Excess (mean) | Median | Hit | Stock return | Base excess | '
                  'Excess per month | 2000–12 vs base | 2013– vs base | NW t | Passes |',
                  '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
            for entry in ENTRIES:
                tab = r['tables'][f'{sample}|{entry}|{g}|2']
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
                    verdict = 'robust' if v['robust'] else ('yes' if v['passes'] else 'no')
                    L.append(f'| {entry} | {EXIT_LABEL[name]} | {a["n"]:,} | {a["held"]:.0f} | {_p(a["mean"])} | '
                             f'{_p(a["median"])} | {a["hit"] * 100:.0f}% | {_p(a["ret"])} | {_p(b.get("mean"))} | '
                             f'{_p(a["per_month"])} | {e[0]} | {e[1]} | {t} | {verdict} |')
            L.append('')
    L += ['## Excess by session after the entry (stage 2, never in the S&P 500, mean)', '',
          '| Sessions | Baseline | 8-K react | 8-K confirm | Wide react | Wide confirm |', '|---:|---:|---:|---:|---:|---:|']
    for h in CURVE:
        cells = []
        for series in ('base', '8k:react', '8k:confirm', 'wide:react', 'wide:confirm'):
            s = r['curves'][f'never|2|{series}'][str(h)]
            cells.append(_p(s.get('mean')))
        L.append(f'| {h} | ' + ' | '.join(cells) + ' |')
    best = []
    for entry in ENTRIES:
        tab = r['tables'][f'8k|{entry}|never|2']
        ranked = [(v['all']['sig']['mean'] - v['all']['base']['mean'], n) for n, v in tab.items()
                  if v['all']['sig'].get('n') and v['all']['base'].get('n')]
        if ranked:
            gap, n = max(ranked)
            best.append(f'{entry}: {EXIT_LABEL[n]} ({_p(gap)} over the baseline)')
    L += ['', 'Largest gap to the baseline (8-K, stage 2, never in the S&P 500), reported, not adopted: '
          + '; '.join(best) + '.', '',
          'Newey-West t uses monthly means with a lag of the months held; with 20 tests one t ≥ 2 is expected by '
          'chance, hence "robust" at t ≥ 3.', '']
    return '\n'.join(L)


def load_filings(ciks):
    if CACHE.exists():
        cached = {int(k): v for k, v in json.loads(CACHE.read_text()).items()}
        if set(ciks) <= set(cached):
            return cached
    got = et.fetch_earnings(ciks, parse=filing_dates)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({str(k): v for k, v in got.items()}))
    return got


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    filings = load_filings([c for _, c in pairs])
    split = {cik: split_dates(v) for cik, v in filings.items()}
    coverage = {'8k': sum(1 for e, _ in split.values() if e), 'periodic': sum(1 for _, p in split.values() if p)}
    cik_of = dict(pairs)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base, curves = Store(), Store(), Store()
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            e, p = split.get(cik_of[t], ([], []))
            scan(t, f, idx, 'ever' if t in ever else 'never', e, p, ev, base, curves)
        n8 = sum(len(p[0]) for k, v in ev.parts.items() if k[:2] == ('8k', 'react') and k[3] == 'all'
                 and k[4] == 'd1' for p in v)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices, {n8} 8-K events',
              file=sys.stderr, flush=True)
    result = summarize(ev, base, curves, coverage)
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
