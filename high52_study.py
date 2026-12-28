"""InvestorAce™ study: nearness to the 52-week high (owner, 27 Dec 2026: "Haz el de la cercanía a las 52 semanas").

Why: stocks trading close to their 52-week high tend to keep outperforming and those far below it to lag
(George and Hwang 2004, "The 52-Week High and Momentum Investing"). It fits the Weinstein stage 2 rule the repository
already uses, so the stage 2 tables ask whether nearness adds anything beyond the stage itself.

Rules, fixed before the run:
  nearness   close on the last trading day of a month / highest daily high of the last 252 sessions (that day
             included); needs 252 sessions of history
  deciles    each month, across all liquid stocks that month (point in time: that day's close is known when the
             decision is taken): near = the highest 10% of nearness, far = the lowest 10%, mid = the rest
  event day  the month's last trading day; entry at the next open
Exits, liquidity, excess vs the S&P 500 and the baseline (sampled liquid days in the same stage, held alike) as
sue_study. Passes (fixed before the run): near decile, stocks never in the S&P 500, all stages, at 60 AND at 126
sessions: mean and median excess above the baseline in 2010-2017 and in 2018-now, and Newey-West t >= 2.0 on
monthly means. Far (should lag), stage 2 (does nearness add to stage 2?) and the near-minus-far spread are reported
beside it. Survivors only, no costs. Research only: no rule in InvestorAce reads this.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et
import hammer_volume_study as hv
import insider_study as ins
import pead_hold_study as ph
import sue_study as su

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'high52.json'
OUT_MD = ROOT / 'backtests' / 'high52.md'
LABELS = ('near', 'far', 'mid')
JUDGE = ('d60', 'd126')
WINDOW = 252
DECILE = 0.10


def nearness(f):
    """Series: close / highest high of the last WINDOW sessions, NaN before WINDOW sessions exist."""
    hi = f['High'].rolling(WINDOW, min_periods=WINDOW).max()
    return f['Close'] / hi


def month_ends(dates):
    """Positions of the last trading day of each month in a DatetimeIndex."""
    s = pd.Series(np.arange(len(dates)), index=dates)
    return s.groupby(dates.to_period('M')).max().to_numpy()


class Pending:
    """Month-end candidates of every stock, kept compact until the monthly cross-section labels them."""

    def __init__(self):
        self.parts = []

    def add(self, group, dates, near, stage, out):
        self.parts.append(dict(group=group, date=np.asarray(dates, 'datetime64[D]'),
                               near=np.asarray(near, np.float32), stage=np.asarray(stage, np.float32),
                               out={n: tuple(np.asarray(a, np.float32) for a in out[n]) for n in su.EXITS}))

    def label(self):
        """Per part, an array of 'near' / 'far' / 'mid' by that month's cross-section of nearness."""
        if not self.parts:
            return []
        d = np.concatenate([p['date'] for p in self.parts]).astype('datetime64[M]')
        v = np.concatenate([p['near'] for p in self.parts])
        df = pd.DataFrame({'m': d, 'v': v})
        q = df.groupby('m')['v'].quantile([DECILE, 1 - DECILE]).unstack()
        lo, hi = q[DECILE].reindex(df['m']).to_numpy(), q[1 - DECILE].reindex(df['m']).to_numpy()
        lab = np.where(v >= hi, 'near', np.where(v <= lo, 'far', 'mid'))
        out, i = [], 0
        for p in self.parts:
            out.append(lab[i:i + len(p['near'])])
            i += len(p['near'])
        return out

    def flush(self, ev):
        for p, labs in zip(self.parts, self.label()):
            for lab in LABELS:
                for s in (2, 'all'):
                    m = (labs == lab) & (np.ones(len(labs), bool) if s == 'all' else p['stage'] == 2)
                    if m.any():
                        for name in su.EXITS:
                            x, r, held = p['out'][name]
                            ev.add((lab, p['group'], s, name), p['date'][m], x[m], r[m], held[m])


def scan(t, f, idx, group, pend, base, start=su.START):
    """Baseline days into `base` (sue_study.scan without events) and liquid month-ends into `pend`."""
    su.scan(t, f, idx, group, [], None, base)
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 300:
        return
    ix = idx.reindex(f.index)
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    st = et.stage_of(c)
    s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
    s200 = pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    near = nearness(f).to_numpy(float)
    with np.errstate(invalid='ignore'):
        below50, below200 = c < s50, c < s200
        dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
        liquid = (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
    pick = month_ends(f.index)
    pick = pick[(f.index[pick] >= start) & liquid[pick] & ~np.isnan(st[pick]) & np.isfinite(near[pick])]
    pick = pick[pick < len(c) - 1]
    if not len(pick):
        return
    out = ph.outcomes(o, c, io, ic, below50, below200, pick)
    pend.add(group, f.index[pick].to_numpy('datetime64[D]'), near[pick], st[pick], out)


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}, 'spread': {}}
    for lab in LABELS:
        for g in ('never', 'ever'):
            for s in (2, 'all'):
                out['tables'][f'{lab}|{g}|{s}'] = {n: su.judge(ev, base, lab, g, s, n) for n in su.EXITS}
    for g in ('never', 'ever'):
        for s in (2, 'all'):
            out['spread'][f'{g}|{s}'] = {n: su.spread(ev, g, s, n, hi='near', lo='far') for n in su.EXITS}
    out['decides'] = all(out['tables']['near|never|all'][n]['passes'] for n in JUDGE)
    out['adds_to_stage2'] = all(out['tables']['near|never|2'][n]['passes'] for n in JUDGE)
    return out


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — nearness to the 52-week high ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; {cov["events"]:,} stock-months. Nearness = '
         'month-end close / highest high of the last 252 sessions; near = the highest 10% that month, far = the '
         'lowest 10%. Entry at the next open. Excess vs the S&P 500; baseline = sampled liquid days in the same '
         'stage, held alike. Survivors only, no costs. Rules fixed before the run; research only.', '',
         f'**Verdict (near decile, never in the S&P 500, all stages, 60 and 126 sessions): '
         f'{"passes" if r["decides"] else "does not pass"}.** '
         f'Stage 2 only (does nearness add to stage 2?): {"passes" if r["adds_to_stage2"] else "does not pass"}.', '']
    L += ins.table(r, LABELS, halves=('2010–17', '2018–'))
    L += ['## Near minus far decile (monthly means)', '']
    for key, sp in r['spread'].items():
        g, s = key.split('|')
        L.append(f'- {g} in the S&P 500, {"all stages" if s == "all" else "stage 2"}: ' + '; '.join(
            f'{ph.EXIT_LABEL[n]} {su._p(sp[n].get("mean"))}'
            + ('' if sp[n].get('t') is None else f' (t {sp[n]["t"]:.1f})') for n in su.EXITS if sp[n].get('n')))
    return '\n'.join(L) + '\n'


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base, pend = ph.Store(), ph.Store(), Pending()
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            scan(t, f, idx, 'ever' if t in ever else 'never', pend, base)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    events = int(sum(len(p['near']) for p in pend.parts))
    pend.flush(ev)
    result = summarize(ev, base, {'events': events})
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
