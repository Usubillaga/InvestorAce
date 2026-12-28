"""InvestorAce™ study: PEAD with a confirmed reaction, +15% take-profit and -5% stop-loss (owner, 27 Dec 2026:
"positive reaction held the next day, sell the stock if it rises more than 15% and a 5% stop loss. BACKTEST").

Event and entry as pead_hold_study.py "confirm" (fixed there before its run): earnings 8-K, reaction >= +5% vs the
S&P 500 over the filing session and the next with 2x volume, and the session after still >= +5% from the close before
the filing; buy at the open after that session.

Exit, fixed before the run, on daily bars from the entry day:
  take profit  +15% from the entry price; stop loss -5%
  a gap beyond either level fills at that day's open; when one bar touches both, the stop counts first (daily bars
  cannot tell the order, so the worse case is assumed)
  neither within 504 sessions: sold at that close; a trade still open when the data end is left out
Excess = trade return minus the S&P 500 from the entry open to the exit day's close.

Baseline: the same bracket from a 1-in-10 sample of liquid days in the same stage, group and half (buy the next
open). Beside it, the reaction entry with the same bracket, and the 20-session hold from pead_hold_study.
Passes (fixed before the run): stocks never in the S&P 500, stage 2, 8-K events: mean and median trade excess above
the baseline in 2000-2012 and in 2013-now, and Newey-West t >= 2.0 on monthly means (lag = months held).
No costs and no slippage beyond the gap rule; survivors only. Research only: no rule in InvestorAce reads this.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et
import hammer_volume_study as hv
import pead_hold_study as ph

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'pead_bracket.json'
OUT_MD = ROOT / 'backtests' / 'pead_bracket.md'
TP, SL, CAP = 0.15, 0.05, 504
SPLIT = ph.SPLIT
EVERY = 10
T_PASS = 2.0
ENTRIES = {'confirm': 'Reaction held the next day (the owner\'s rule)', 'react': 'Buy the open after the reaction'}


def bracket(o, h, l, c, io, ic, days, tp=TP, sl=SL, cap=CAP):
    """For decisions on `days` (enter at the next open): (excess, return, sessions held, exit kind).

    Kind: 1 take profit, -1 stop, 0 time; NaN rows where the data end first."""
    n = len(c)
    days = np.asarray(days, int)
    m = len(days)
    out_x, out_r, out_h, out_k = (np.full(m, np.nan) for _ in range(4))
    if not m:
        return out_x, out_r, out_h, out_k
    width = cap
    pad = np.full(width, np.nan)
    O, H, L, C = (np.concatenate([a, pad]) for a in (o, h, l, c))
    IC = np.concatenate([ic, pad])
    from numpy.lib.stride_tricks import sliding_window_view as win
    ent = days + 1
    ok = ent < n
    e = ent[ok]
    P = o[e]
    up, dn = P * (1 + tp), P * (1 - sl)
    Wo, Wh, Wl = win(O, width)[e], win(H, width)[e], win(L, width)[e]
    gap_dn = Wo <= dn[:, None]
    gap_up = Wo >= up[:, None]
    gap_dn[:, 0] = gap_up[:, 0] = False                        # the entry bar opens at the entry price
    hit_dn = gap_dn | (Wl <= dn[:, None])
    hit_up = gap_up | (Wh >= up[:, None])
    any_hit = hit_dn | hit_up
    first = np.where(any_hit.any(axis=1), any_hit.argmax(axis=1), -1)
    rows = np.arange(len(e))
    j = np.where(first >= 0, first, width - 1)
    stop = (first >= 0) & hit_dn[rows, j]                      # stop first when both touch
    price = np.where(stop, np.where(gap_dn[rows, j], Wo[rows, j], dn),
                     np.where(first >= 0, np.where(gap_up[rows, j], Wo[rows, j], up), win(C, width)[e][rows, j]))
    jj = e + j
    valid = jj < n
    with np.errstate(invalid='ignore', divide='ignore'):
        r = price / P - 1
        ri = IC[jj] / io[e] - 1
    kind = np.where(first < 0, 0.0, np.where(stop, -1.0, 1.0))
    held = (j + 1).astype(float)
    x = r - ri
    bad = ~valid | ~np.isfinite(x) | ~np.isfinite(r)
    x[bad], r[bad], held[bad], kind[bad] = np.nan, np.nan, np.nan, np.nan
    idx = np.flatnonzero(ok)
    out_x[idx], out_r[idx], out_h[idx], out_k[idx] = x, r, held, kind
    return out_x, out_r, out_h, out_k


class Rows:
    def __init__(self):
        self.parts = {}

    def add(self, key, dates, x, r, held, kind):
        d = np.asarray(dates, 'datetime64[D]').astype(np.int64).astype(np.int32)
        self.parts.setdefault(key, []).append((d, *(np.asarray(a, np.float32) for a in (x, r, held, kind))))

    def frame(self, key):
        p = self.parts.get(key)
        if not p:
            return pd.DataFrame(columns=['date', 'x', 'r', 'held', 'kind'])
        df = pd.DataFrame({k: np.concatenate([q[i] for q in p]) for i, k in
                           enumerate(['date', 'x', 'r', 'held', 'kind'])})
        df['date'] = pd.to_datetime(df['date'].astype(np.int64), unit='D')
        return df.dropna(subset=['x'])


def scan(t, f, idx, group, e_days, p_days, ev, base, start=et.START):
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 300:
        return
    ix = idx.reindex(f.index)
    o, h, l, c = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close'))
    v = f['Volume'].to_numpy(float)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    dates = f.index
    st = et.stage_of(c)
    with np.errstate(invalid='ignore'):
        dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
        liquid = (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
    ok = (dates >= start) & liquid & ~np.isnan(st)
    late = np.asarray(dates >= SPLIT)
    off = sum(map(ord, t)) % EVERY
    pick = np.flatnonzero(ok)
    pick = pick[pick % EVERY == off]
    if len(pick):
        x, r, held, kind = bracket(o, h, l, c, io, ic, pick)
        for s in (2, 'all'):
            m = np.ones(len(pick), bool) if s == 'all' else st[pick] == s
            for hm in (~late[pick], late[pick]):
                sel = m & hm
                if sel.any():
                    base.add((group, s), dates[pick[sel]].to_numpy('datetime64[D]'), x[sel], r[sel], held[sel],
                             kind[sel])
    for sample, d0_days in (('8k', e_days), ('wide', list(e_days) + list(p_days))):
        rows = [(R, a, b) for R, a, b in ph.reactions(c, v, ic, et.session_index(dates, d0_days)) if ok[R]]
        if not rows:
            continue
        R = np.array([q[0] for q in rows])
        conf = np.array([q[2] for q in rows])
        for entry, days, keep in (('confirm', R + 1, conf >= ph.REACT), ('react', R, np.ones(len(R), bool))):
            days, sR = days[keep], R[keep]
            inside = days < len(c)
            days, sR = days[inside], sR[inside]
            if not len(days):
                continue
            x, r, held, kind = bracket(o, h, l, c, io, ic, days)
            for s in (2, 'all'):
                m = np.ones(len(days), bool) if s == 'all' else st[sR] == s
                if m.any():
                    ev.add((sample, entry, group, s), dates[sR[m]].to_numpy('datetime64[D]'), x[m], r[m], held[m],
                           kind[m])


def stats(df):
    if not len(df):
        return {'n': 0}
    x, r = df['x'].to_numpy(float), df['r'].to_numpy(float)
    k = df['kind'].to_numpy(float)
    held = float(df['held'].mean())
    return {'n': int(len(x)), 'mean': float(x.mean()), 'median': float(np.median(x)), 'ret': float(r.mean()),
            'ret_median': float(np.median(r)), 'win': float((r > 0).mean()), 'tp': float((k == 1).mean()),
            'sl': float((k == -1).mean()), 'time': float((k == 0).mean()), 'held': held,
            'held_median': float(df['held'].median()), 'per_month': float(x.mean() / held * 21) if held else None}


def judge(ev, base, sample, entry, group, s):
    e, b = ev.frame((sample, entry, group, s)), base.frame((group, s))
    res = {}
    for half, me, mb in (('all', None, None), ('early', e['date'] < SPLIT, b['date'] < SPLIT),
                         ('late', e['date'] >= SPLIT, b['date'] >= SPLIT)):
        res[half] = {'sig': stats(e if me is None else e[me]), 'base': stats(b if mb is None else b[mb])}
    held = res['all']['sig'].get('held') or 1
    res['t'] = ph.nw_t(e['date'], e['x'], max(1, math.ceil(held / 21)))
    ok = res['t'] is not None and res['t'] >= T_PASS
    for half in ('early', 'late'):
        x, bb = res[half]['sig'], res[half]['base']
        ok = ok and bool(x.get('n') and bb.get('n') and x['mean'] > bb['mean'] and x['median'] > bb['median'])
    res['passes'] = bool(ok)
    return res


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}}
    for sample in ('8k', 'wide'):
        for entry in ENTRIES:
            for g in ('never', 'ever'):
                for s in (2, 'all'):
                    out['tables'][f'{sample}|{entry}|{g}|{s}'] = judge(ev, base, sample, entry, g, s)
    out['decides'] = out['tables']['8k|confirm|never|2']['passes']
    return out


def _p(x, d=2):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def _q(x):
    return '—' if x is None else f'{x * 100:.0f}%'


def report(r, meta):
    L = [f'# InvestorAce™ — PEAD with +15% take-profit and −5% stop ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; earnings 8-K dates for '
         f'{r["coverage"]["8k"]:,} companies. Entry at the open after the confirmation day (or after the reaction); '
         'exit at +15% or −5% from the entry price (gaps fill at the open, the stop counts first when one bar touches '
         'both), else after 504 sessions. Baseline = the same bracket from sampled liquid days in the same stage. '
         'No costs; survivors only. Rules fixed before the run; research only.', '',
         f'**Verdict (confirmed reaction, stage 2, never in the S&P 500): '
         f'{"passes" if r["decides"] else "does not pass"}.**', '',
         '| Sample | Entry | Group | Stage | Trades | Take profit | Stop | Time | Win | Trade return (mean / median) '
         '| Excess (mean / median) | Base excess (mean / median) | Base TP / stop | Days held (mean / median) | '
         'Excess per month | 2000–12 vs base | 2013– vs base | NW t | Passes |',
         '|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for key, v in r['tables'].items():
        sample, entry, g, s = key.split('|')
        a, b = v['all']['sig'], v['all']['base']
        if not a.get('n'):
            continue
        e = []
        for half in ('early', 'late'):
            x, bb = v[half]['sig'], v[half]['base']
            e.append(_p(x['mean'] - bb['mean']) if x.get('n') and bb.get('n') else '—')
        t = '—' if v['t'] is None else f'{v["t"]:.1f}'
        L.append(f'| {"8-K" if sample == "8k" else "8-K + 10-Q/K"} | {entry} | {g} | {"2" if s == "2" else "all"} | '
                 f'{a["n"]:,} | {_q(a["tp"])} | {_q(a["sl"])} | {_q(a["time"])} | {_q(a["win"])} | '
                 f'{_p(a["ret"])} / {_p(a["ret_median"])} | {_p(a["mean"])} / {_p(a["median"])} | '
                 f'{_p(b.get("mean"))} / {_p(b.get("median"))} | {_q(b.get("tp"))} / {_q(b.get("sl"))} | '
                 f'{a["held"]:.0f} / {a["held_median"]:.0f} | {_p(a["per_month"])} | {e[0]} | {e[1]} | {t} | '
                 f'{"yes" if v["passes"] else "no"} |')
    L += ['', 'With +15% / −5% a trade breaks even at a take-profit share of 25% (before costs); the take-profit and stop '
          'columns show how far each set is from that. "Time" = neither level within 504 sessions.', '']
    return '\n'.join(L)


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    filings = ph.load_filings([c for _, c in pairs])
    split = {cik: ph.split_dates(v) for cik, v in filings.items()}
    coverage = {'8k': sum(1 for e, _ in split.values() if e), 'periodic': sum(1 for _, p in split.values() if p)}
    cik_of = dict(pairs)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base = Rows(), Rows()
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            e, p = split.get(cik_of[t], ([], []))
            scan(t, f, idx, 'ever' if t in ever else 'never', e, p, ev, base)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    result = summarize(ev, base, coverage)
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
