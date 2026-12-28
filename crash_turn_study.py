"""InvestorAce™ study: the "turn after a crash" sequence seen in META 2022-23 and CVNA 2022-23 (owner, 27 Dec 2026:
"Sí, haz la prueba de la secuencia", after comparing NKE, LULU, PYPL, CVNA and META).

The sequence, fixed before the run (daily bars, every NYSE and Nasdaq stock with Yahoo prices, 2000-now):
  crash     the lowest close of the 252 sessions before the earnings day is at most 50% of the highest close of the
            504 sessions before it
  reaction  an earnings 8-K (item 2.02 / 12) reaction as in pead_hold_study.py: close(R) / close(d0 - 1) - 1 minus
            the S&P 500 >= +5%, with volume >= 2x its 20-session mean on d0 or R (R = d0 + 1)
  base      that 252-session low was set at least 40 sessions (about two months) before d0: no new low lately
  volume    volume on d0 or R >= 3x its 20-session mean
  trend     close(R) above the SMA 200 (about the 40-week line) and the SMA 200 no more than 1% lower than 20
            sessions earlier (it has stopped falling)
Groups, nested: crash = crash + reaction; turn = crash + reaction + base + volume + trend (the whole sequence).
Entry at the open after R. Exits, liquidity, excess vs the S&P 500 and the baseline (sampled liquid days in the
same stage, held alike) as sue_study.py.
Passes (fixed before the run): turn, stocks ever in the S&P 500 (where NKE, LULU, PYPL and META are), all stages,
at 60 AND at 126 sessions: mean and median excess above the baseline in 2000-2012 and in 2013-now, and Newey-West
t >= 2.0 on monthly means. Never in the S&P 500 and the crash group are reported beside it.
Survivors only (stocks that went to zero are missing, which flatters every bounce), no costs.
Research only: no rule in InvestorAce reads this.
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
OUT_JSON = ROOT / 'backtests' / 'crash_turn.json'
OUT_MD = ROOT / 'backtests' / 'crash_turn.md'
LABELS = ('turn', 'crash')
JUDGE = ('d60', 'd126')
START, SPLIT = ph.START, ph.SPLIT
LOW_WIN, HIGH_WIN, CRASH = 252, 504, 0.50
BASE_GAP, VOL_X, SMA_SLIP = 40, 3.0, -0.01


def events(f, e_days):
    """[(date of R, label)] for one stock; f must already be cleaned as sue_study.scan cleans it."""
    c, v = f['Close'].to_numpy(float), f['Volume'].to_numpy(float)
    n = len(c)
    if n < HIGH_WIN + 2 or not len(e_days):
        return []
    dates = f.index
    s = pd.Series(c)
    s200 = s.rolling(200, min_periods=200).mean().to_numpy()
    v20 = pd.Series(v).shift(1).rolling(20, min_periods=20).mean().to_numpy()
    out = []
    for R, _, _ in ph.reactions(c, v, _index_close(f), et.session_index(dates, e_days)):
        d0 = R - 1
        if d0 < HIGH_WIN:
            continue
        win = c[d0 - LOW_WIN:d0]
        lo, hi = win.min(), c[d0 - HIGH_WIN:d0].max()
        if not lo <= CRASH * hi:
            continue
        out.append((dates[R], 'crash'))
        base = LOW_WIN - int(np.argmin(win)) >= BASE_GAP          # sessions from the low to d0
        loud = v20[d0] > 0 and max(v[d0], v[R]) >= VOL_X * v20[d0]
        trend = np.isfinite(s200[R]) and np.isfinite(s200[R - 20]) and c[R] > s200[R] \
            and s200[R] / s200[R - 20] - 1 >= SMA_SLIP
        if base and loud and trend:
            out.append((dates[R], 'turn'))
    return out


_IDX = {}


def _index_close(f):
    """S&P 500 closes on the stock's sessions (set by main / tests through _IDX['close'])."""
    return _IDX['close'].reindex(f.index).to_numpy(float)


def clean(f):
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
    return f[(f['Open'] > 0) & (f['Close'] > 0)]


def scan(t, f, idx, group, e_days, ev, base):
    f = clean(f)
    if len(f) < 300:
        return 0
    _IDX['close'] = idx['Close']
    evs = events(f, e_days)
    su.scan(t, f, idx, group, evs, ev, base, start=START, labels=LABELS)
    return len(evs)


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}}
    for lab in LABELS:
        for g in ('never', 'ever'):
            for s in (2, 'all'):
                out['tables'][f'{lab}|{g}|{s}'] = {n: su.judge(ev, base, lab, g, s, n, split=SPLIT)
                                                   for n in su.EXITS}
    out['decides'] = all(out['tables']['turn|ever|all'][n]['passes'] for n in JUDGE)
    out['never'] = all(out['tables']['turn|never|all'][n]['passes'] for n in JUDGE)
    return out


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — the turn after a crash ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices, 2000-now. crash = an earnings reaction '
         '>= +5% vs the S&P 500 (2x volume) after a fall of 50% or more; turn = the same plus no new low for 40 '
         'sessions, 3x volume, close above an SMA 200 that has stopped falling. '
         f'{cov["crash"]:,} crash events, {cov["turn"]:,} turn events. Entry at the next open; excess vs the S&P 500; '
         'baseline = sampled liquid days in the same stage, held alike. Survivors only, no costs. Rules fixed before '
         'the run; research only.', '',
         f'**Verdict (turn, ever in the S&P 500, all stages, 60 and 126 sessions): '
         f'{"passes" if r["decides"] else "does not pass"}.** '
         f'Never in the S&P 500 (reported, not deciding): {"passes" if r["never"] else "does not pass"}.', '']
    L += ins.table(r, LABELS, groups=(('ever', 'ever in the S&P 500 (decides)'), ('never', 'never in the S&P 500')),
                   halves=('2000–12', '2013–'))
    return '\n'.join(L) + '\n'


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    filings = ph.load_filings([c for _, c in pairs])
    earn = {cik: ph.split_dates(v)[0] for cik, v in filings.items()}
    cik_of = dict(pairs)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base = ph.Store(), ph.Store()
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            scan(t, f, idx, 'ever' if t in ever else 'never', earn.get(cik_of[t], []), ev, base)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    cov = {lab: int(sum(len(p[0]) for k, v in ev.parts.items() if k[0] == lab and k[2] == 'all' and k[3] == 'd5'
                        for p in v)) for lab in LABELS}
    result = summarize(ev, base, cov)
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
