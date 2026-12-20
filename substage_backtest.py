"""Weinstein sub-stages and crash risk across the universe (the user's questions, 20 Dec 2026), on weekly bars.

v2 (20 Dec 2026, after the user's review of v1): the stage rule is closer to Weinstein, and risk is measured per
stock, not only per group. v1 (plain 40-week SMA + slope, no confirmation) is in git history (commit d92101a).

Stage rule, fixed before the run:
  ext      weekly close / 40-week SMA - 1;  slope = SMA / SMA 4 weeks earlier - 1
  raw 4    close more than 15% below the SMA (whatever the slope), or close below a SMA that is not rising,
           or close above a SMA that fell more than 1% in 4 weeks ("bounce": still stage 4)
  raw 3    close below the SMA (within 15%) while the SMA rises
  raw 1    close above a flat SMA (4-week change between -1% and 0)
  raw 2    close above a rising SMA
  confirm  a new stage counts only after 2 consecutive weekly closes in it; the run starts with the first of them
  early    run <= 8 weeks; late = run > 8, and stage 2 also late when the close is more than 25% above the SMA
Volatility: 26-week standard deviation of weekly log returns; terciles (low/mid/high) across the universe each week.

Questions, judged on 2010-now:
  A. Ranking (the user's original order 2 early > 1 late > 1 early > 2 late > 4 late > 3 early > 4 early > 3 late):
     passes when, at 13 AND 26 weeks, Spearman(priority, mean excess) >= 0.6, the top two minus the bottom two is
     positive with t >= 2.0, and positive in both halves (2010-2017, 2018-now).
  B. Crash risk (worst weekly close in the next 13 weeks at least 20% below entry), per sub-stage and per
     sub-stage x volatility tercile.
  C. Volatility separates crash risk when the per-week crash rate of the high tercile minus the low tercile is
     positive with t >= 2.0 (one week in 13, no overlap) and positive in both halves. Only then does the site show
     a crash rate per stock (sub-stage x tercile); otherwise it shows the sub-stage's rate.

Universe: every InvestorAce universe member (engine.DATA yf symbols), daily bars since 1993 from Yahoo folded into
weeks ending Friday (weinstein_backtest.weekly). Survivorship: today's universe, chosen partly because the companies
did well, so crash rates are likely too low in absolute terms. Research only: no trading rule reads this.
"""
import json
import math
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

import risk_view

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'substage.json'
OUT_MD = ROOT / 'backtests' / 'substage.md'
SMA_WEEKS, SLOPE_WEEKS = 40, 4
DEEP = 0.15                     # more than 15% below the SMA: stage 4 whatever the slope
FLAT = 0.01                     # SMA 4-week change within [-1%, 0]: flat
CONFIRM = 2                     # weekly closes needed to change stage
EARLY_WEEKS = 8
EXTENDED = 0.25
VOL_WEEKS = 26
HORIZONS = (13, 26)
OOS, HALF = '2010-01-01', '2018-01-01'
CRASH = -0.20
ORDER = ('2e', '1l', '1e', '2l', '4l', '3e', '4e', '3l')
ALL = ORDER + ('5e', '5l')      # 5 = sideways: a flat or turning zone with no stage 2 or 4 in the last MEMORY weeks
MEMORY = 104                    # weeks a stage 2 or 4 is remembered to call the next flat zone a top (3) or a base (1)
TOP, BOTTOM = ('2e', '1l'), ('4e', '3l')
BUCKETS = ('L', 'M', 'H')
RHO_PASS, T_PASS = 0.6, 2.0
MIN_CELL = 200                  # stock-weeks a sub-stage x tercile cell needs before the site shows its rate
NAMES = {'2e': '2 early', '1l': '1 late', '1e': '1 early', '2l': '2 late', '4l': '4 late', '3e': '3 early',
         '4e': '4 early', '3l': '3 late', '5e': 'sideways early', '5l': 'sideways late'}
UD_WEEKS = 13                   # up/down volume ratio window: volume of up weeks over volume of down weeks
ACC, DIST = 1.2, 1 / 1.2        # ratio at or above ACC: accumulation (A); at or below DIST: distribution (D)
SAFE_N = 5                       # cells in the safest and in the riskiest group of the combination test
BUCKET_NAMES = {'L': 'low volatility', 'M': 'mid volatility', 'H': 'high volatility'}


def raw_stage(close, sma, before):
    """Unconfirmed stage of one week (1-4) or None without the SMA and its 4-week-old value. 1 and 3 both mean a flat or
    turning zone; stages() names it top, base or sideways from the trend before it."""
    if not all(np.isfinite(x) and x > 0 for x in (close, sma, before)):
        return None
    ext, slope = close / sma - 1, sma / before - 1
    if ext < -DEEP:
        return 4
    if close > sma:
        return 2 if slope > 0 else 1 if slope >= -FLAT else 4
    return 3 if slope >= -FLAT else 4             # v3: below a flat SMA is part of the flat zone, not stage 4


def stages(close):
    """Frame per week: confirmed stage, sub-stage code, weeks in the stage, ext, bounce (stage 4 above the SMA).
    v3: a flat or turning zone (raw 1 or 3) is a top (3) after a stage 2, a base (1) after a stage 4, and sideways (5)
    when neither was confirmed in the last MEMORY weeks. Every value uses that week's close and earlier."""
    close = pd.Series(close, dtype=float)
    sma = close.rolling(SMA_WEEKS).mean()
    before = sma.shift(SLOPE_WEEKS)
    c, s, b = close.to_numpy(), sma.to_numpy(), before.to_numpy()
    out = {'stage': [], 'code': [], 'weeks': [], 'ext': [], 'bounce': []}
    stage = run = None
    pending, pending_n = None, 0
    trend, trend_i = None, None                 # last confirmed stage 2 or 4 and the week it was last seen
    for i in range(len(c)):
        raw = raw_stage(c[i], s[i], b[i])
        if raw in (1, 3):                       # flat or turning zone: named by the trend that came before it
            recent = trend is not None and i - trend_i <= MEMORY
            raw = (3 if trend == 2 else 1) if recent else 5
        if raw is None:
            stage = run = None
            pending, pending_n = None, 0
            trend = trend_i = None
        elif stage is None:
            stage, run = raw, 1
        elif raw == stage:
            run += 1
            pending, pending_n = None, 0
        else:
            pending_n = pending_n + 1 if raw == pending else 1
            pending = raw
            if pending_n >= CONFIRM:
                stage, run = raw, pending_n
                pending, pending_n = None, 0
            else:
                run += 1
        if stage in (2, 4):
            trend, trend_i = stage, i
        ext = c[i] / s[i] - 1 if stage is not None else np.nan
        late = stage is not None and (run > EARLY_WEEKS or (stage == 2 and ext > EXTENDED))
        out['stage'].append(stage)
        out['code'].append(None if stage is None else f"{stage}{'l' if late else 'e'}")
        out['weeks'].append(run)
        out['ext'].append(ext)
        out['bounce'].append(bool(stage == 4 and c[i] > s[i]))
    return pd.DataFrame(out, index=close.index)


def substages(close):
    """Series of sub-stage codes ('2e', '4l', ...) or None per week."""
    return stages(close)['code']


def volatility(close):
    """26-week standard deviation of weekly log returns."""
    return np.log(pd.Series(close, dtype=float)).diff().rolling(VOL_WEEKS).std()


def up_down(close, volume):
    """13-week up/down volume ratio: summed volume of weeks that closed up over that of weeks that closed down."""
    close, volume = pd.Series(close, dtype=float), pd.Series(volume, dtype=float).reindex(close.index)
    move = close.diff()
    up = volume.where(move > 0, 0.0).rolling(UD_WEEKS).sum()
    down = volume.where(move < 0, 0.0).rolling(UD_WEEKS).sum()
    ratio = up / down
    ratio[(down == 0) & (up > 0)] = np.inf
    ratio[(up == 0) & (down == 0)] = np.nan
    return ratio


def ad_label(ratio):
    """'A' accumulation, 'D' distribution, 'N' neither, None without volume."""
    if ratio is None or not (np.isfinite(ratio) or ratio == np.inf):
        return None
    return 'A' if ratio >= ACC else 'D' if ratio <= DIST else 'N'


def terciles(values):
    """'L'/'M'/'H' by rank within one cross-section; None where the value is missing or fewer than 3 values."""
    v = pd.Series(values, dtype=float)
    ok = v.notna()
    out = pd.Series([None] * len(v), index=v.index, dtype=object)
    if ok.sum() < 3:
        return out
    r = v[ok].rank(method='first', pct=True)
    out[ok] = np.where(r <= 1 / 3, 'L', np.where(r <= 2 / 3, 'M', 'H'))
    return out


def panel(weeklies, volumes=None):
    """Long frame: date, symbol, sub-stage, volatility tercile, accumulation/distribution, forward returns, forward
    13-week worst close. `volumes` maps a symbol to its weekly volume; without it the ad column stays empty."""
    rows = []
    volumes = volumes or {}
    for sym, c in weeklies.items():
        c = c.dropna()
        if len(c) < SMA_WEEKS + SLOPE_WEEKS + max(HORIZONS):
            continue
        st = stages(c)
        a = c.to_numpy(float)
        low = np.full(len(a), np.nan)
        for i in range(len(a) - 13):
            low[i] = np.min(a[i + 1:i + 14]) / a[i] - 1
        f = pd.DataFrame({'date': c.index, 'sym': sym, 'sub': st['code'].to_numpy(), 'low13': low,
                          'vol': volatility(c).to_numpy()})
        v = volumes.get(sym)
        f['ad'] = ([ad_label(x) for x in up_down(c, v).to_numpy()] if v is not None else None)
        for hz in HORIZONS:
            f[f'fwd{hz}'] = (c.shift(-hz) / c - 1).to_numpy()
        rows.append(f[f['sub'].notna()])
    p = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if len(p):
        p['vb'] = p.groupby('date', group_keys=False)['vol'].apply(terciles)
        for hz in HORIZONS:
            p[f'ex{hz}'] = p[f'fwd{hz}'] - p.groupby('date')[f'fwd{hz}'].transform('mean')
    return p


def _t(xs):
    xs = [x for x in xs if np.isfinite(x)]
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd else None


def spearman(a, b):
    ra, rb = pd.Series(a).rank(), pd.Series(b).rank()
    return float(np.corrcoef(ra, rb)[0, 1]) if len(a) >= 3 and ra.std() and rb.std() else None


def judge(p, lo, hi, hz):
    """Per sub-stage stats and the top-minus-bottom spread at one horizon inside [lo, hi)."""
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p[f'ex{hz}'].notna()]
    dates = sorted(q['date'].unique())
    keep = set(dates[::hz])                                   # one week in every `hz`: no overlapping windows
    per_week = q.groupby(['date', 'sub'])[f'ex{hz}'].mean().unstack()
    out = {}
    for s in ALL:
        g = q[q['sub'] == s]
        col = per_week[s].dropna() if s in per_week else pd.Series(dtype=float)
        crash = g['low13'].dropna()
        out[s] = dict(obs=int(len(g)), share=float(len(g) / len(q)) if len(q) else None,
                      excess=float(col.mean()) if len(col) else None,
                      t=_t([v for d, v in col.items() if d in keep]),
                      crash=float((crash <= CRASH).mean()) if len(crash) and hz == HORIZONS[0] else None)
    top = per_week[[s for s in TOP if s in per_week]].mean(axis=1)
    bottom = per_week[[s for s in BOTTOM if s in per_week]].mean(axis=1)
    spread = (top - bottom).dropna()
    ex = [out[s]['excess'] for s in ORDER]
    rho = spearman([-i for i in range(len(ORDER))], ex) if all(x is not None for x in ex) else None
    return dict(subs=out, spread=float(spread.mean()) if len(spread) else None,
                spread_t=_t([v for d, v in spread.items() if d in keep]), rho=rho,
                weeks=int(len(dates)), names=int(q['sym'].nunique()))


def crash_grid(p, lo, hi):
    """{sub: {bucket: {obs, crash}}} and the high-minus-low per-week crash spread inside [lo, hi)."""
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p['low13'].notna() & p['vb'].notna()].copy()
    q['crashed'] = (q['low13'] <= CRASH).astype(float)
    grid = {}
    for s in ALL:
        grid[s] = {}
        for b in BUCKETS:
            g = q[(q['sub'] == s) & (q['vb'] == b)]
            grid[s][b] = dict(obs=int(len(g)), crash=float(g['crashed'].mean()) if len(g) else None)
    per_week = q.groupby(['date', 'vb'])['crashed'].mean().unstack()
    diff = (per_week.get('H') - per_week.get('L')).dropna() if {'H', 'L'} <= set(per_week) else pd.Series(dtype=float)
    keep = set(sorted(diff.index)[::13])
    buckets = {b: float(q[q['vb'] == b]['crashed'].mean()) if (q['vb'] == b).any() else None for b in BUCKETS}
    return dict(grid=grid, buckets=buckets, spread=float(diff.mean()) if len(diff) else None,
                spread_t=_t([v for d, v in diff.items() if d in keep]))


def vol_cutoffs(p, lo, hi):
    """Median over the weeks in [lo, hi) of the cross-section's 1/3 and 2/3 volatility quantiles, annualised."""
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p['vol'].notna()]
    if not len(q):
        return dict(low_mid=None, mid_high=None)
    g = q.groupby('date')['vol']
    f = math.sqrt(52)
    return dict(low_mid=float(g.quantile(1 / 3).median() * f), mid_high=float(g.quantile(2 / 3).median() * f))


def combos(p, lo, hi):
    """Every sub-stage x tercile cell inside [lo, hi): obs, crash rate, mean 13-week excess, median worst close."""
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p['low13'].notna() & p['vb'].notna()]
    out = {}
    for s in ALL:
        for b in BUCKETS:
            g = q[(q['sub'] == s) & (q['vb'] == b)]
            ex = g['ex13'].dropna()
            out[s + b] = dict(obs=int(len(g)), crash=float((g['low13'] <= CRASH).mean()) if len(g) else None,
                              excess=float(ex.mean()) if len(ex) else None,
                              worst=float(g['low13'].median()) if len(g) else None)
    return out


def combo_test(h1, h2):
    """Is the safety ranking of the cells stable? Rule fixed before the run: cells with >= MIN_CELL stock-weeks in
    both halves; Spearman of their crash rates 2010-17 vs 2018-now >= RHO_PASS, and the SAFE_N safest cells picked
    on 2010-17 crash less often in 2018-now than the SAFE_N riskiest picked on 2010-17 (pooled by stock-weeks)."""
    cells = [c for c in h1 if h1[c]['obs'] >= MIN_CELL and h2[c]['obs'] >= MIN_CELL]
    rho = spearman([h1[c]['crash'] for c in cells], [h2[c]['crash'] for c in cells]) if len(cells) >= 3 else None
    ranked = sorted(cells, key=lambda c: h1[c]['crash'])
    safe, risky = ranked[:SAFE_N], ranked[-SAFE_N:]

    def pooled(cs):
        n = sum(h2[c]['obs'] for c in cs)
        return sum(h2[c]['crash'] * h2[c]['obs'] for c in cs) / n if n else None
    a, b = pooled(safe), pooled(risky)
    return dict(cells=len(cells), rho=rho, safe=safe, risky=risky, safe_h2=a, risky_h2=b,
                passes=bool(rho is not None and rho >= RHO_PASS and a is not None and b is not None and a < b))


def ad_test(p, lo, hi):
    """Does accumulation/distribution add crash information beyond the sub-stage x volatility cell? Each stock-week's
    crash (0/1) minus its cell's crash rate in [lo, hi); per week the mean residual of D minus that of A, sampled one
    week in 13 for t. Also the crash rate and 13-week excess per class, and A vs D inside bases and tops."""
    q = p[(p['date'] >= lo) & (p['date'] < hi) & p['low13'].notna() & p['vb'].notna()].copy()
    q = q[q['ad'].notna()] if 'ad' in q else q.iloc[0:0]
    if not len(q):
        return dict(obs=0, spread=None, spread_t=None, classes={}, lift={}, zones={})
    q['crashed'] = (q['low13'] <= CRASH).astype(float)
    q['resid'] = q['crashed'] - q.groupby(['sub', 'vb'])['crashed'].transform('mean')
    per_week = q.groupby(['date', 'ad'])['resid'].mean().unstack()
    diff = (per_week.get('D') - per_week.get('A')).dropna() if {'A', 'D'} <= set(per_week) else pd.Series(dtype=float)
    keep = set(sorted(diff.index)[::13])
    classes, lift = {}, {}
    for a in ('A', 'N', 'D'):
        g = q[q['ad'] == a]
        ex = g['ex13'].dropna()
        classes[a] = dict(obs=int(len(g)), crash=float(g['crashed'].mean()) if len(g) else None,
                          excess=float(ex.mean()) if len(ex) else None)
        lift[a] = float(g['resid'].mean()) if len(g) else None
    zones = {}
    for z in ('1e', '1l', '3e', '3l', '2e', '2l', '4e', '4l'):
        zones[z] = {a: dict(obs=int(len(g)), crash=float(g['crashed'].mean()) if len(g) else None)
                    for a in ('A', 'N', 'D') for g in [q[(q['sub'] == z) & (q['ad'] == a)]]}
    return dict(obs=int(len(q)), spread=float(diff.mean()) if len(diff) else None,
                spread_t=_t([v for d, v in diff.items() if d in keep]), classes=classes, lift=lift, zones=zones)


def study(p):
    r = dict(schema='substage-v3', order=list(ORDER), assets=int(p['sym'].nunique()) if len(p) else 0,
             rule=dict(memory=MEMORY, deep=DEEP, flat=FLAT, confirm=CONFIRM, early_weeks=EARLY_WEEKS, extended=EXTENDED,
                       vol_weeks=VOL_WEEKS, min_cell=MIN_CELL))
    for hz in HORIZONS:
        r[f'test{hz}'] = judge(p, OOS, '2100-01-01', hz)
        r[f'design{hz}'] = judge(p, '1900-01-01', OOS, hz)
        r[f'h1_{hz}'] = judge(p, OOS, HALF, hz)
        r[f'h2_{hz}'] = judge(p, HALF, '2100-01-01', hz)
    checks = {}
    for hz in HORIZONS:
        t = r[f'test{hz}']
        checks[hz] = dict(a=(t['rho'] or -1) >= RHO_PASS,
                          b=(t['spread'] or 0) > 0 and (t['spread_t'] or 0) >= T_PASS,
                          c=(r[f'h1_{hz}']['spread'] or 0) > 0 and (r[f'h2_{hz}']['spread'] or 0) > 0)
    r['checks'] = checks
    r['passes'] = all(all(c.values()) for c in checks.values())
    r['risk'] = crash_grid(p, OOS, '2100-01-01')
    r['risk_h1'] = crash_grid(p, OOS, HALF)
    r['risk_h2'] = crash_grid(p, HALF, '2100-01-01')
    r['risk_design'] = crash_grid(p, '1900-01-01', OOS)
    k = r['risk']
    r['vol_passes'] = bool((k['spread'] or 0) > 0 and (k['spread_t'] or 0) >= T_PASS
                           and (r['risk_h1']['spread'] or 0) > 0 and (r['risk_h2']['spread'] or 0) > 0)
    r['cutoffs'] = vol_cutoffs(p, OOS, '2100-01-01')
    r['combos'] = combos(p, OOS, '2100-01-01')
    r['combos_h1'] = combos(p, OOS, HALF)
    r['combos_h2'] = combos(p, HALF, '2100-01-01')
    r['combos_design'] = combos(p, '1900-01-01', OOS)
    r['combo_test'] = combo_test(r['combos_h1'], r['combos_h2'])
    r['ad'] = ad_test(p, OOS, '2100-01-01')
    r['ad_h1'] = ad_test(p, OOS, HALF)
    r['ad_h2'] = ad_test(p, HALF, '2100-01-01')
    r['ad_design'] = ad_test(p, '1900-01-01', OOS)
    r['ad_passes'] = bool((r['ad']['spread'] or 0) > 0 and (r['ad']['spread_t'] or 0) >= T_PASS
                          and (r['ad_h1']['spread'] or 0) > 0 and (r['ad_h2']['spread'] or 0) > 0)
    r['rule']['ud_weeks'], r['rule']['acc'], r['rule']['dist'] = UD_WEEKS, ACC, DIST
    return r


def _p(x):
    return '—' if x is None else f'{100 * x:+.2f}%'


def _c(x):
    return '—' if x is None else f'{100 * x:.1f}%'


def _f(x, d=1):
    return '—' if x is None else f'{x:.{d}f}'


def combo_report(r):
    c, k, t = r['cutoffs'], r['combos'], r['combo_test']
    lines = ['## D. Safest combination of sub-stage and volatility', '',
             f"Volatility = standard deviation of weekly log returns over {VOL_WEEKS} weeks, annualised (x sqrt 52). "
             'Terciles are relative to the universe each week; in 2010-now the median cut-offs were '
             f"low/mid {_c(c['low_mid'])} and mid/high {_c(c['mid_high'])} a year.", '',
             '| Rank | Sub-stage | Volatility | Crash rate | 2010-17 | 2018-now | Before 2010 | Median worst close 13w '
             '| Mean 13w excess | Stock-weeks |', '|---:|---|---|---:|---:|---:|---:|---:|---:|---:|']
    cells = sorted((x for x in k if k[x]['obs'] >= MIN_CELL), key=lambda x: k[x]['crash'])
    for i, x in enumerate(cells, 1):
        lines.append(f"| {i} | {NAMES[x[:2]]} | {BUCKET_NAMES[x[2]]} | {_c(k[x]['crash'])} | "
                     f"{_c(r['combos_h1'][x]['crash'])} | {_c(r['combos_h2'][x]['crash'])} | "
                     f"{_c(r['combos_design'][x]['crash'])} | {_p(k[x]['worst'])} | {_p(k[x]['excess'])} | {k[x]['obs']} |")
    thin = [x for x in k if k[x]['obs'] < MIN_CELL]
    lines += ['', f"Cells under {MIN_CELL} stock-weeks left out: " + (', '.join(
        f"{NAMES[x[:2]]} {BUCKET_NAMES[x[2]]} ({k[x]['obs']})" for x in thin) or 'none') + '.', '',
              f"Stability test ({t['cells']} cells in both halves): Spearman 2010-17 vs 2018-now = {_f(t['rho'], 2)}; "
              f"the {SAFE_N} safest cells of 2010-17 crashed {_c(t['safe_h2'])} in 2018-now, the {SAFE_N} riskiest "
              f"{_c(t['risky_h2'])}.", '',
              f"**Safety ranking {'STABLE' if t['passes'] else 'NOT STABLE'}** (pass: Spearman ≥ {RHO_PASS} and safest "
              'below riskiest out of sample). Lower crash risk is not higher return: see the excess column.', '']
    return lines


def ad_report(r):
    a = r.get('ad') or {}
    if not a.get('obs'):
        return ['## E. Accumulation and distribution', '', 'No volume data.', '']
    c = a['classes']
    lines = ['## E. Accumulation and distribution (volume)', '',
             f'Up/down volume ratio over {UD_WEEKS} weeks: volume of weeks that closed up over volume of weeks that closed '
             f'down. Accumulation (A) at {ACC:.2f} or more, distribution (D) at {DIST:.2f} or less, neither (N) between. '
             'Test: crash minus the crash rate of the same sub-stage x volatility cell; per week D minus A.', '',
             '| Class | Stock-weeks | Crash rate | Crash vs its cell | Mean 13w excess |', '|---|---:|---:|---:|---:|']
    for k, name in (('A', 'accumulation'), ('N', 'neither'), ('D', 'distribution')):
        lines.append(f"| {name} | {c[k]['obs']} | {_c(c[k]['crash'])} | {_p(a['lift'][k])} | {_p(c[k]['excess'])} |")
    lines += ['', '| Sub-stage | Accumulation | Neither | Distribution |', '|---|---:|---:|---:|']
    for z in ('1e', '1l', '3e', '3l', '2e', '2l', '4e', '4l'):
        cell = lambda k: f"{_c(a['zones'][z][k]['crash'])} ({a['zones'][z][k]['obs']})"
        lines.append(f"| {NAMES[z]} | {cell('A')} | {cell('N')} | {cell('D')} |")
    lines += ['', f"D minus A per week {_p(a['spread'])} (t {_f(a['spread_t'])}); 2010-17 {_p(r['ad_h1']['spread'])}, "
              f"2018-now {_p(r['ad_h2']['spread'])}; before 2010 {_p(r['ad_design']['spread'])}.", '',
              f"**Distribution {'ADDS' if r['ad_passes'] else 'DOES NOT ADD'} crash information beyond stage and "
              f"volatility** (pass: t ≥ {T_PASS} and both halves positive)"
              + (': the site adds each class\'s measured difference to a stock\'s cell rate.' if r['ad_passes'] else
                 ': the site shows the A/D mark only as a description.'), '']
    return lines


def report(r):
    lines = ['# Weinstein sub-stages: ranking and crash risk (v3 stage rule)', '',
             f"{r['assets']} InvestorAce universe members, weekly bars since 1993. Stage from the 40-week SMA: stage 4 "
             f'when the close is more than {100 * DEEP:.0f}% below it or above a SMA that fell more than '
             f'{100 * FLAT:.0f}% in 4 weeks; a flat or turning zone (above a flat SMA, or below a rising one within '
             f'{100 * DEEP:.0f}%, or below a flat one) is a top (3) after a stage 2, a base (1) after a stage 4, sideways (5) when neither '
             f'was confirmed in the last {MEMORY} weeks; a new stage needs {CONFIRM} weekly closes. '
             f'Early = {EARLY_WEEKS} weeks or fewer. Excess = forward return minus the universe mean of the same week. '
             "Today's universe (survivorship risk). v1 results: git history, commit d92101a; v2 results: commit c73cea9.", '',
             '## B/C. Crash risk 2010-now (worst weekly close within 13 weeks at least 20% below entry)', '']
    k = r['risk']
    lines += ['| Sub-stage | All | Low vol | Mid vol | High vol |', '|---|---:|---:|---:|---:|']
    for s in sorted(ALL, key=lambda s: r['test13']['subs'][s]['crash'] if r['test13']['subs'][s]['crash'] is not None else 9):
        g = k['grid'][s]
        cell = lambda b: f"{_c(g[b]['crash'])} ({g[b]['obs']})"
        lines.append(f"| {NAMES[s]} | {_c(r['test13']['subs'][s]['crash'])} | {cell('L')} | {cell('M')} | {cell('H')} |")
    lines += ['', 'Cells: crash rate (stock-weeks).', '',
              f"All sub-stages: low vol {_c(k['buckets']['L'])}, mid {_c(k['buckets']['M'])}, high {_c(k['buckets']['H'])}. "
              f"High minus low per week {_p(k['spread'])} (t {_f(k['spread_t'])}); 2010-17 {_p(r['risk_h1']['spread'])}, "
              f"2018-now {_p(r['risk_h2']['spread'])}; before 2010 {_p(r['risk_design']['spread'])}.", '',
              f"**Volatility {'SEPARATES' if r['vol_passes'] else 'DOES NOT SEPARATE'} crash risk** "
              f"(pass: t ≥ {T_PASS} and both halves positive)"
              + (': the site shows a crash rate per stock (sub-stage x tercile).' if r['vol_passes'] else
                 ': the site shows the sub-stage rate only.'), '',
              *combo_report(r),
              *ad_report(r),
              '## A. The user\'s ranking order', '',
              'Priority tested: ' + ' > '.join(NAMES[s] for s in ORDER), '',
              f"**{'CONFIRMED' if r['passes'] else 'NOT CONFIRMED'}: "
              + ('the order ranks future returns as proposed.' if r['passes'] else
                 'the order does not rank future returns as proposed; nothing in the model changes.') + '**', '']
    for hz in HORIZONS:
        for key, title in ((f'test{hz}', '2010-now (decides)'), (f'design{hz}', 'before 2010 (reference)')):
            j = r[key]
            lines += [f'### {hz} weeks · {title}', '',
                      f"{j['weeks']} weeks, {j['names']} names. Spearman(priority, excess) = {_f(j['rho'], 2)}; "
                      f"top two minus bottom two = {_p(j['spread'])} (t {_f(j['spread_t'])}).", '',
                      '| Priority | Sub-stage | Share | Mean excess | t |', '|---:|---|---:|---:|---:|']
            for i, s in enumerate(ORDER, 1):
                x = j['subs'][s]
                share = '—' if x['share'] is None else f"{100 * x['share']:.1f}%"
                lines.append(f"| {i} | {NAMES[s]} | {share} | {_p(x['excess'])} | {_f(x['t'])} |")
            lines.append('')
        c = r['checks'][hz]
        lines += [f"Checks at {hz} weeks: a Spearman ≥ {RHO_PASS} {'✓' if c['a'] else '✗'} · b spread t ≥ {T_PASS} "
                  f"{'✓' if c['b'] else '✗'} · c both halves positive {'✓' if c['c'] else '✗'} "
                  f"(2010-17 {_p(r[f'h1_{hz}']['spread'])}, 2018-now {_p(r[f'h2_{hz}']['spread'])})", '']
    lines += ['Research only: no trading rule in InvestorAce reads this.', '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    import engine
    from weinstein_backtest import weekly
    syms = sorted({d['yf'] for d in engine.DATA.values() if d.get('yf')})
    raw = yf.download(syms, start='1993-01-01', auto_adjust=True, progress=False, threads=False, group_by='ticker')
    have = set(raw.columns.get_level_values(0))
    bars = {s: weekly(raw[s][['Open', 'High', 'Low', 'Close', 'Volume']]) for s in syms if s in have}
    weeklies = {s: w['Close'] for s, w in bars.items()}
    volumes = {s: w['Volume'] for s, w in bars.items()}
    r = study(panel(weeklies, volumes))
    r['missing'] = sorted(set(syms) - set(weeklies))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n',
                        encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    # Today's sub-stage per stock from the same bars (3 years, like risk_view.fetch), for the page preview.
    cut = {t: weeklies[d['yf']].iloc[-157:] for t, d in engine.DATA.items() if d.get('yf') in weeklies}
    vcut = {t: volumes[d['yf']].iloc[-157:] for t, d in engine.DATA.items() if d.get('yf') in volumes}
    (ROOT / 'backtests' / 'substage-now.json').write_text(
        json.dumps(risk_view.snapshot(cut, vcut), indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
