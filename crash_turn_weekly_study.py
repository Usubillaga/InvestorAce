"""InvestorAce™ study: the turn after a crash on WEEKLY bars, filtered by the crash-risk alert, crossed with insider
purchases (owner, 27 Dec 2026, after crash_turn_study.py failed: "the floor was weekly, not daily; daily is too
volatile. Test it with the risk filter. Cross everything.").

Changed from crash_turn_study.py (the owner's measurement correction, fixed before this run):
  crash     the lowest WEEKLY close of the 52 weeks before the earnings week is at most 50% of the highest weekly close
            of the 104 weeks before it
  base      that 52-week low was set at least 8 weeks before the earnings week
  trend     close(R) above the 40-week SMA of weekly closes, and that SMA no more than 1% lower than 4 weeks earlier
            (substage_backtest.py's "flat")
  unchanged the earnings 8-K reaction (>= +5% vs the S&P 500 over d0-1..R) with volume >= 3x its 20-session mean
Weekly values use only weeks that ended before the earnings day d0.

Crash risk at the event, as risk_view.stock_risk: the measured crash rate of the stock's Weinstein sub-stage x
volatility tercile (backtests/substage.json; terciles by its fixed annualised cut-offs), plus the far-below-52-week-high
lift when the stock is among the lowest 10% of close / 52-week high of all stocks that week. Note: the cell rates were
measured on the universe 2010-now, so before 2010 the filter uses rates from later data.

Decides (fixed before the run): safe = weekly turn with crash risk < 25% (the alert threshold), stocks ever in the
S&P 500, all stages, at 60 AND 126 sessions: mean and median excess above the baseline in 2000-2012 and in 2013-now,
and Newey-West t >= 2.5 (stricter: second try of the same idea).
Explored (the owner's "cross everything"; a hit here is a hypothesis for a paper watch, not a result): the weekly turn
without filter, with high risk, far / not far, with an insider purchase ($25k+, insider_study.py) in the 90 days before
d0, and safe with an insider purchase. Each is one more test: with about 30 tests, one or two reach t >= 2 by chance.
Survivors only, no costs. Research only: no rule in InvestorAce reads this.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import hammer_volume_study as hv
import insider_study as ins
import pead_hold_study as ph
import risk_view as rv
import substage_backtest as sb
import sue_study as su
from weinstein_backtest import weekly

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'crash_turn_weekly.json'
OUT_MD = ROOT / 'backtests' / 'crash_turn_weekly.md'
START, SPLIT = ph.START, ph.SPLIT
LOW_W, HIGH_W, CRASH, BASE_W = 52, 104, 0.50, 8
SMA_W, SLOPE_W, SLIP = 40, 4, -0.01
VOL_X, RISK_MAX, INSIDER_DAYS = 3.0, 0.25, 90
T_DECIDE = 2.5
JUDGE = ('d60', 'd126')
LABELS = ('safe', 'turn', 'risky', 'far', 'nofar', 'ins', 'safe_ins')
NAMES = {'safe': 'weekly turn, crash risk < 25% (decides)', 'turn': 'weekly turn, no filter',
         'risky': 'weekly turn, crash risk >= 25%', 'far': 'weekly turn, far below 52-week high',
         'nofar': 'weekly turn, not far', 'ins': 'weekly turn + insider purchase (90 d)',
         'safe_ins': 'safe + insider purchase (90 d)'}


def weekly_features(w):
    """Per weekly bar: crash, base, sma40, sma slope ok, sub-stage, vol bucket, nearness (all from that week back)."""
    c, h = w['Close'].astype(float), w['High'].astype(float)
    lo = c.rolling(LOW_W, min_periods=LOW_W).min()
    hi = c.rolling(HIGH_W, min_periods=HIGH_W).max()
    sma = c.rolling(SMA_W, min_periods=SMA_W).mean()
    vol = sb.volatility(c.to_numpy()).to_numpy() * math.sqrt(52)
    return pd.DataFrame({'crash': (lo <= CRASH * hi).to_numpy(), 'sma': sma.to_numpy(),
                         'flat': (sma / sma.shift(SLOPE_W) - 1 >= SLIP).to_numpy(),
                         'code': list(sb.substages(c.to_numpy())), 'vol': vol,
                         'near': (c / h.rolling(LOW_W, min_periods=LOW_W).max()).to_numpy()}, index=w.index)


def vol_bucket(v, cut):
    if v is None or not np.isfinite(v):
        return None
    return 'L' if v <= cut['low_mid'] else 'M' if v <= cut['mid_high'] else 'H'


def candidates(f, w, feats, e_days, index_close):
    """[(R, weekly row position)] for weekly turns: earnings reaction with 3x volume after a weekly crash + base,
    close(R) above a flat-or-rising 40-week SMA."""
    c, v = f['Close'].to_numpy(float), f['Volume'].to_numpy(float)
    dates = f.index
    v20 = pd.Series(v).shift(1).rolling(20, min_periods=20).mean().to_numpy()
    wend = w.index.to_numpy('datetime64[ns]')
    wc = w['Close'].to_numpy(float)
    out = []
    for R, _, _ in ph.reactions(c, v, index_close, et.session_index(dates, e_days)):
        d0 = R - 1
        k = int(np.searchsorted(wend, dates[d0].to_datetime64(), 'left')) - 1   # last week ended before d0
        if k < HIGH_W:
            continue
        x = feats.iloc[k]
        since = LOW_W - 1 - int(np.argmin(wc[k - LOW_W + 1:k + 1]))          # weeks from the 52-week low to week k
        if not (x['crash'] and since >= BASE_W):
            continue
        if not (v20[d0] > 0 and max(v[d0], v[R]) >= VOL_X * v20[d0]):
            continue
        if not (np.isfinite(x['sma']) and c[R] > x['sma'] and x['flat']):
            continue
        out.append((R, k))
    return out


class Pending:
    def __init__(self):
        self.rows, self.near = [], []

    def add_near(self, w, feats):
        ok = np.isfinite(feats['near'].to_numpy(float))
        self.near.append((w.index.to_numpy('datetime64[D]')[ok], feats['near'].to_numpy(np.float32)[ok]))

    def cutoffs(self):
        if not self.near:
            return pd.Series(dtype=float)
        d = np.concatenate([a for a, _ in self.near])
        v = np.concatenate([b for _, b in self.near])
        return pd.Series(v).groupby(d).quantile(rv.FAR_DECILE)

    def flush(self, ev, bt):
        cut = self.cutoffs()
        for r in self.rows:
            q = cut.get(r['week'])
            far = bool(q is not None and np.isfinite(r['near']) and r['near'] <= q)
            risk, _ = rv.stock_risk({'code': r['code'], 'vb': r['vb'], 'far': far}, bt)
            labs = ['turn', 'far' if far else 'nofar']
            if risk is not None:
                labs.append('safe' if risk < RISK_MAX else 'risky')
            if r['ins']:
                labs.append('ins')
                if risk is not None and risk < RISK_MAX:
                    labs.append('safe_ins')
            for lab in labs:
                for s in (2, 'all'):
                    if s == 2 and r['stage'] != 2:
                        continue
                    for name in su.EXITS:
                        x, ret, held = r['out'][name]
                        ev.add((lab, r['group'], s, name), [r['date']], [x], [ret], [held])
        return len(self.rows)


def scan(t, f, idx, group, e_days, buys, pend, base, cut, start=START):
    f = ct.clean(f)
    if len(f) < 300:
        return
    su.scan(t, f, idx, group, [], None, base, start=start)            # baseline only
    w = weekly(f, today=f.index[-1] + pd.Timedelta(days=7))
    if len(w) < HIGH_W + 2:
        return
    feats = weekly_features(w)
    pend.add_near(w, feats)
    ix = idx.reindex(f.index)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    found = candidates(f, w, feats, e_days, ic)
    if not found:
        return
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    st = et.stage_of(c)
    s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
    s200 = pd.Series(c).rolling(200, min_periods=200).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
        liquid = (c >= et.MIN_PRICE) & (dollar >= et.MIN_DOLLAR_VOL)
        below50, below200 = c < s50, c < s200
    found = [(R, k) for R, k in found if f.index[R] >= start and liquid[R] and not np.isnan(st[R])]
    if not found:
        return
    days = np.array([R for R, _ in found])
    out = ph.outcomes(o, c, io, ic, below50, below200, days)
    buys = np.asarray(sorted(pd.to_datetime(buys)), 'datetime64[D]') if len(buys) else np.array([], 'datetime64[D]')
    for i, (R, k) in enumerate(found):
        d0 = f.index[R - 1].to_datetime64().astype('datetime64[D]')
        ins_hit = bool(len(buys) and ((buys <= d0) & (buys > d0 - np.timedelta64(INSIDER_DAYS, 'D'))).any())
        x = feats.iloc[k]
        pend.rows.append(dict(group=group, date=f.index[R].to_datetime64().astype('datetime64[D]'),
                              stage=st[R], week=w.index[k].to_datetime64().astype('datetime64[D]'),
                              code=x['code'], vb=vol_bucket(x['vol'], cut), near=float(x['near']), ins=ins_hit,
                              out={n: tuple(float(a[i]) for a in out[n]) for n in su.EXITS}))


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}}
    for lab in LABELS:
        for g in ('ever', 'never'):
            for s in (2, 'all'):
                out['tables'][f'{lab}|{g}|{s}'] = {
                    n: su.judge(ev, base, lab, g, s, n, split=SPLIT, t_pass=T_DECIDE if lab == 'safe' else 2.0)
                    for n in su.EXITS}
    out['decides'] = all(out['tables']['safe|ever|all'][n]['passes'] for n in JUDGE)
    out['hints'] = sorted(f'{k}:{n}' for k, v in out['tables'].items() if not k.startswith('safe|ever|all')
                          for n in JUDGE if v[n]['passes'])
    return out


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — the turn after a crash, weekly bars, crash-risk filter ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices, 2000-now; {cov["turns"]:,} weekly turns '
         '(earnings reaction >= +5% vs the S&P 500 with 3x volume, after a 50%+ fall in weekly closes, no new weekly '
         'low for 8 weeks, close above a 40-week SMA that stopped falling). safe = crash risk < 25% as in the alert. '
         'Entry at the next open; excess vs the S&P 500; baseline = sampled liquid days in the same stage. Survivors '
         'only, no costs. Rules fixed before the run; research only.', '',
         f'**Verdict (safe, ever in the S&P 500, all stages, 60 and 126 sessions, t >= {T_DECIDE}): '
         f'{"passes" if r["decides"] else "does not pass"}.**', '',
         'Explored crosses that reach t >= 2 at 60 or 126 sessions (hypotheses only; about 30 tests were run, so one '
         'or two such hits are expected by chance): ' + (', '.join(r['hints']) or 'none') + '.', '',
         'Groups: ' + '; '.join(f'{k} = {v}' for k, v in NAMES.items()) + '.', '']
    L += ins.table(r, LABELS, groups=(('ever', 'ever in the S&P 500 (decides)'), ('never', 'never in the S&P 500')),
                   halves=('2000–12', '2013–'))
    return '\n'.join(L) + '\n'


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    filings = ph.load_filings([c for _, c in pairs])
    earn = {cik: ph.split_dates(v)[0] for cik, v in filings.items()}
    buys = {cik: [d for d, lab in v if lab == 'any'] for cik, v in ins.events(ins.load()).items()}
    bt = json.loads((ROOT / 'backtests' / 'substage.json').read_text())
    cut = bt['cutoffs']
    cik_of = dict(pairs)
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
            cik = cik_of[t]
            scan(t, f, idx, 'ever' if t in ever else 'never', earn.get(cik, []), buys.get(cik, []), pend, base, cut)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices, {len(pend.rows)} turns',
              file=sys.stderr, flush=True)
    turns = pend.flush(ev, bt)
    result = summarize(ev, base, {'turns': turns})
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
