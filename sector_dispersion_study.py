"""Sector dispersion since 1999: does a +2 sigma dispersion reading tell anything about what comes next? (User's
question, 8 Dec 2026, after a TradingView chart of S&P 500 sector dispersion at the 96th percentile, z 2.18.)
Research only: no label, score or trading rule reads this.

Data: the nine original Select Sector SPDR ETFs (XLB XLE XLF XLI XLK XLP XLU XLV XLY, all trading since Dec 1998)
and SPY, dividend-adjusted daily closes from Yahoo. XLRE (2015) and XLC (2018) are left out so the number of
sectors, and with it the level of dispersion, stays the same over the whole sample.

Dispersion (an approximation of the chart's "realized dispersion"; its exact formula is not public):
    disp_t = 100 * sqrt(252) * sqrt(mean over the last 21 sessions of the cross-sectional variance of the nine
             sector daily returns)
    z_t    = (disp_t - mean of disp over the last 1260 sessions) / std over the same 1260 sessions
Signal: the first session with z >= 2 after at least 21 sessions with z < 2 (episodes, so overlapping days do
not count many times). Also reported: the chart's own reading, the average pairwise correlation of the sectors
over 21 sessions.

Fixed before the run. For each forward window (5, 21 and 63 sessions after the signal close):
  H1  SPY return after signals differs from SPY after all days
  H2  equal-weight nine sectors minus SPY (the "rest of the market vs the cap-weighted index") differs
  H3  reversal: the worst sector of the last 21 sessions minus the best one differs (positive = reversal)
  H4  SPY realized volatility over the window is higher (a sanity check: dispersion comes with turbulence)
A hypothesis holds only if the bootstrap p (5000 sets of as many random dates, two-sided) is < 0.05 for that
window AND the mean has the same sign in 1999-2012 and 2013-now. Several windows and hypotheses are tested, so
one hit among twelve is expected by chance: it is reported, not acted upon.
"""
import json
import statistics
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'sector_dispersion.json'
OUT_MD = ROOT / 'backtests' / 'sector_dispersion.md'
SECTORS = ('XLB', 'XLE', 'XLF', 'XLI', 'XLK', 'XLP', 'XLU', 'XLV', 'XLY')
WINDOW = 21
BASE = 1260
Z = 2.0
GAP = 21
HORIZONS = (5, 21, 63)
DRAWS = 5000
P_PASS = 0.05
SPLIT = '2013-01-01'
HYPOTHESES = ('H1', 'H2', 'H3', 'H4')
NAMES = {'H1': 'SPY return', 'H2': 'equal-weight sectors minus SPY', 'H3': 'worst minus best sector (reversal)',
         'H4': 'SPY realized volatility'}


# ------------------------------------------------------------------ measures
def dispersion(ret):
    """ret: daily returns, sessions x sectors. Annualized realized cross-sectional dispersion in percent."""
    var = ret.var(axis=1, ddof=0)
    return 100 * np.sqrt(252) * np.sqrt(var.rolling(WINDOW).mean())


def zscore(disp):
    m, s = disp.rolling(BASE).mean(), disp.rolling(BASE).std()
    return (disp - m) / s


def pair_corr(ret, end):
    c = ret.iloc[max(0, end - WINDOW + 1):end + 1].corr().to_numpy()
    iu = np.triu_indices_from(c, 1)
    return float(np.nanmean(c[iu]))


def episodes(z, level=Z, gap=GAP):
    """Positions of the first z >= level after at least `gap` sessions under it."""
    out, last = [], None
    v = z.to_numpy()
    for i, x in enumerate(v):
        if np.isnan(x) or x < level:
            continue
        if last is None or i - last > gap:
            out.append(i)
        last = i
    return out


def outcomes(px, spy, h):
    """Per-position forward values for horizon h (NaN where the window is not complete)."""
    n = len(spy)
    ret = px.pct_change()
    spy_r = spy.pct_change()
    ew = ret.mean(axis=1)
    past = px / px.shift(WINDOW) - 1
    s = spy.to_numpy()
    fwd_spy = np.full(n, np.nan)
    fwd_ew = np.full(n, np.nan)
    rev = np.full(n, np.nan)
    vol = np.full(n, np.nan)
    p = px.to_numpy()
    ewv = ew.to_numpy()
    spr = spy_r.to_numpy()
    pv = past.to_numpy()
    for i in range(n - h):
        fwd_spy[i] = s[i + h] / s[i] - 1
        fwd_ew[i] = np.prod(1 + ewv[i + 1:i + h + 1]) - 1 - fwd_spy[i]     # rebalanced daily, as the chart's mean
        row = pv[i]
        if not np.isnan(row).any():
            lo, hi = int(np.argmin(row)), int(np.argmax(row))
            rev[i] = (p[i + h, lo] / p[i, lo]) - (p[i + h, hi] / p[i, hi])
        if h >= 5:
            vol[i] = float(np.std(spr[i + 1:i + h + 1], ddof=1) * np.sqrt(252))
    return dict(H1=fwd_spy, H2=fwd_ew, H3=rev, H4=vol)


def bootstrap_p(values, picks, pool, rng, draws=DRAWS):
    """Two-sided p of the mean at `picks` against means of as many random positions from `pool`."""
    x = values[picks]
    x = x[~np.isnan(x)]
    pool_v = values[pool]
    pool_v = pool_v[~np.isnan(pool_v)]
    if len(x) < 3 or len(pool_v) < 100:
        return None, None, None
    base = float(pool_v.mean())
    sims = rng.choice(pool_v, size=(draws, len(x)), replace=True).mean(axis=1)
    obs = float(x.mean())
    p = float(np.mean(np.abs(sims - base) >= abs(obs - base)))
    return obs, base, p


def study(px, spy, seed=1):
    px = px.dropna()
    spy = spy.reindex(px.index).ffill()
    ret = px.pct_change()
    disp = dispersion(ret)
    z = zscore(disp)
    idx = px.index
    sig = episodes(z)
    rng = np.random.default_rng(seed)
    valid = np.flatnonzero(z.notna().to_numpy())
    split = idx.searchsorted(pd.Timestamp(SPLIT))
    results = {}
    for h in HORIZONS:
        out = outcomes(px, spy, h)
        row = {}
        for k in HYPOTHESES:
            obs, base, p = bootstrap_p(out[k], np.array(sig), valid, rng)
            early = [out[k][i] for i in sig if i < split and not np.isnan(out[k][i])]
            late = [out[k][i] for i in sig if i >= split and not np.isnan(out[k][i])]
            pool_e = out[k][valid[valid < split]]
            pool_l = out[k][valid[valid >= split]]
            de = statistics.fmean(early) - np.nanmean(pool_e) if early else None
            dl = statistics.fmean(late) - np.nanmean(pool_l) if late else None
            same = de is not None and dl is not None and np.sign(de) == np.sign(dl) and de != 0
            row[k] = dict(signal=obs, all_days=base, diff=None if obs is None else obs - base, p=p,
                          early_diff=None if de is None else float(de), late_diff=None if dl is None else float(dl),
                          n=int(sum(~np.isnan(out[k][sig]))) if sig else 0,
                          holds=bool(p is not None and p < P_PASS and same))
        results[str(h)] = row
    last = len(idx) - 1
    events = []
    for i in sig:
        e = dict(date=str(idx[i].date()), disp=round(float(disp.iloc[i]), 2), z=round(float(z.iloc[i]), 2),
                 pair_corr=round(pair_corr(ret, i), 2))
        for h in HORIZONS:
            if i + h <= last:
                e[f'spy_{h}'] = float(spy.iloc[i + h] / spy.iloc[i] - 1)
        events.append(e)
    now = dict(date=str(idx[last].date()), disp=round(float(disp.iloc[last]), 2), z=round(float(z.iloc[last]), 2),
               pair_corr=round(pair_corr(ret, last), 2),
               sectors_21d={s: round(float(px[s].iloc[last] / px[s].iloc[last - WINDOW] - 1), 4) for s in px.columns},
               spy_21d=round(float(spy.iloc[last] / spy.iloc[last - WINDOW] - 1), 4))
    return dict(schema='sector-dispersion-v1', start=str(idx[0].date()), end=str(idx[last].date()),
                sessions=len(idx), episodes=len(sig), events=events, results=results, now=now,
                any_holds=any(r['holds'] for row in results.values() for r in row.values()))


# ------------------------------------------------------------------ report
def _p(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


def _pv(x):
    return '—' if x is None else f'{x:.3f}'


def report(r):
    lines = ['# Sector dispersion: what follows a +2σ reading?', '',
             f"Nine sector SPDRs and SPY, {r['start']} → {r['end']} ({r['sessions']} sessions). Dispersion = annualized "
             f"cross-sectional volatility of the sector returns over {WINDOW} sessions; z against {BASE} sessions. "
             f"{r['episodes']} episodes with z ≥ {Z:g} (first day after {GAP} sessions below). Bootstrap against "
             f"random dates ({DRAWS} draws, two-sided). A hypothesis holds only with p < {P_PASS} and the same sign "
             'in 1999-2012 and 2013-now.', '']
    n = r['now']
    lines += [f"**Now ({n['date']}):** dispersion {n['disp']}, z {n['z']}, average pair correlation {n['pair_corr']}, "
              f"SPY 21 sessions {_p(n['spy_21d'])}.", '']
    for h, row in r['results'].items():
        lines += [f'## {h} sessions after the signal', '',
                  '| Hypothesis | n | After signal | All days | Difference | p | 1999-2012 | 2013-now | Holds |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---|']
        for k in HYPOTHESES:
            x = row[k]
            lines.append(f"| {k} {NAMES[k]} | {x['n']} | {_p(x['signal'])} | {_p(x['all_days'])} | {_p(x['diff'])} | "
                         f"{_pv(x['p'])} | {_p(x['early_diff'])} | "
                         f"{_p(x['late_diff'])} | {'yes' if x['holds'] else 'no'} |")
        lines.append('')
    lines += ['## Episodes', '', '| Date | Dispersion | z | Pair corr | SPY +5 | SPY +21 | SPY +63 |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for e in r['events']:
        lines.append(f"| {e['date']} | {e['disp']} | {e['z']} | {e['pair_corr']} | {_p(e.get('spy_5'))} | "
                     f"{_p(e.get('spy_21'))} | {_p(e.get('spy_63'))} |")
    lines += ['', '**Verdict:** ' + ('at least one hypothesis holds (see the tables; with twelve tests one hit is '
                                     'expected by chance).' if r['any_holds'] else
                                     'no hypothesis holds: a +2σ dispersion reading told nothing reliable about '
                                     'what followed, beyond what the tables show.'), '']
    return '\n'.join(lines)


def download(tickers, retries=4, pause=20):
    import yfinance as yf
    for attempt in range(retries):
        raw = yf.download(list(tickers), start='1998-12-22', auto_adjust=True, progress=False, threads=False)
        close = raw['Close'] if len(raw) else pd.DataFrame()
        if len(close) and all(t in close and close[t].notna().sum() > 5000 for t in tickers):
            close.index = close.index.tz_localize(None) if close.index.tz is not None else close.index
            return close
        time.sleep(pause * (attempt + 1))
    raise RuntimeError('Yahoo returned no sector history (rate limited?); keeping the previous results')


def main():
    close = download(SECTORS + ('SPY',))
    cutoff = pd.Timestamp.now(tz='America/New_York').normalize().tz_localize(None)
    close = close[close.index < cutoff]
    r = study(close[list(SECTORS)], close['SPY'])
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
