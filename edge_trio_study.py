"""InvestorAce™ study: three published stock effects on all US stocks, by trend, with probability models
(owner, 26 Dec 2026: "let's test them all with probabilistic models and in relation to trends").

The three effects, each from the literature, each a rule fixed here before the first run:
  vol      high-volume premium (Gervais, Kaniel and Mingelgrin 2001): the 5-session mean volume is >= 2x the mean of
           the 50 sessions before, while the price moved at most 5% over those 5 sessions; first day of such a
           stretch, at most one signal per 20 sessions; stretches that contain an earnings window are left out
  high52   52-week-high nearness (George and Hwang 2004): the close crosses to >= 95% of the highest high of the
           last 252 sessions; at most one signal per 20 sessions
  pead     post-earnings drift (Ball and Brown 1968, Bernard and Thomas 1989): an earnings 8-K (item 2.02, before
           Aug 2004 item 12) with a 2-session reaction (close of the session after the filing day vs the close
           before it) >= +5% above the S&P 500 and volume >= 2x its 20-session mean on one of the two sessions;
           the signal is the second session. pead_down is the mirror (<= -5%) and should drift down.
Entry at the next open; excess = return minus the S&P 500 (^GSPC) to the close 5, 20 and 60 sessions later.

Trend: the stage of each stock on the signal day from the daily SMA 200 and its change over 20 sessions (stage 1 above a
falling SMA, 2 above a rising, 3 below a rising, 4 below a falling; the cards use 40 weekly closes, which is close
to this) and the market (S&P 500 above or below its own SMA 200).

Probabilities: P(20-session excess > 0) with a Beta(1,1) posterior and its ~90% interval for every signal and stage,
next to the same number for all days in that stage. Two logistic models on a 1-in-10 sample of all liquid days:
A trend only (stage, market, 12-1 momentum, last month), B = A + the three effects and their stage-2 interactions.
Both are fitted on S&P 500 members 2000-2012 and judged on stocks never in the S&P 500 from 2013 (new stocks, new
years): AUC, calibration by decile and the top decile's excess.

Universe and data as hammer_allus_study.py: NYSE and Nasdaq companies in the SEC ticker file today, Yahoo daily bars,
close >= $5 and 20-day dollar volume >= $1M; survivors only (returns flattered, comparisons less so). Earnings 8-K
dates from SEC EDGAR submissions (data.sec.gov); a company without them simply has no pead signals.

Passes (fixed before the run), in the never-in-S&P group:
  signal   mean and median 20-session excess above the same group's baseline (all liquid days) in 2000-2012 and in
           2013-now, and t >= 2.0 on monthly means; pead_down mirrored (below). Also judged inside stage 2 alone
           against stage-2 days.
  model    B's out-of-sample AUC above A's, and B's top decile beating all days by t >= 2.0 on monthly means.
Research only: no rule in InvestorAce reads this.
"""
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_volume_study as hv

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'edge_trio.json'
OUT_MD = ROOT / 'backtests' / 'edge_trio.md'
CACHE = ROOT / '.cache' / 'earnings_8k.json'
TICKERS_URL = 'https://www.sec.gov/files/company_tickers_exchange.json'
SUBMISSIONS = 'https://data.sec.gov/submissions/{}'
AGENT = os.environ.get('SEC_USER_AGENT') or 'InvestorAce research bot research@example.com'
START, SPLIT = pd.Timestamp('2000-01-01'), pd.Timestamp('2013-01-01')
HORIZONS = (5, 20, 60)
JUDGE = 20
MIN_PRICE, MIN_DOLLAR_VOL = 5.0, 1e6
T_PASS = 2.0
GAP = 20                          # sessions between two signals of one kind in one stock
SAMPLE_EVERY = 10                 # model panel: one day in ten per stock
SEC_RATE = 8.0                    # requests per second (SEC fair access allows 10)
SIGNALS = {'vol': 'High volume, price flat (5 d volume >= 2x, |move| <= 5%)',
           'high52': 'Close crosses to >= 95% of the 52-week high',
           'pead': 'Earnings reaction >= +5% vs S&P 500 with 2x volume',
           'pead_down': 'Earnings reaction <= -5% vs S&P 500 with 2x volume (should drift down)'}
GROUPS = {'never': 'Never in the S&P 500 (decides)', 'ever': 'Ever in the S&P 500'}
STAGES = (1, 2, 3, 4)
FUND = re.compile(r'\b(ETF|ETN|ETFS|FUND|PROSHARES|ISHARES|SPDR|INVESCO DB)\b', re.I)
TREND_X = ['stage2', 'stage3', 'stage4', 'mkt_up', 'mom', 'rev']
EFFECT_X = ['vol_ratio', 'near_high', 'pead_up', 'pead_dn', 'vol_s2', 'near_s2', 'pead_s2']


# ---------- universe and earnings dates ----------

def universe(data):
    """[(ticker, cik)] from the SEC rows [cik, name, ticker, exchange]: NYSE and Nasdaq, one per company, no funds."""
    seen, out = set(), []
    for cik, name, ticker, exchange in data:
        if exchange not in ('NYSE', 'Nasdaq') or cik in seen or not ticker:
            continue
        if not re.fullmatch(r'[A-Z]{1,5}(-[A-Z])?', ticker) or FUND.search(name or ''):
            continue
        seen.add(cik)
        out.append((ticker, int(cik)))
    return out


def _get(url):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': AGENT, 'Accept-Encoding': 'identity'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode('utf-8'))


def earnings_dates(block):
    """Filing dates of earnings 8-Ks (item 2.02, or item 12 before Aug 2004) in one submissions block."""
    out = []
    for form, day, items in zip(block.get('form', []), block.get('filingDate', []), block.get('items', [])):
        if form not in ('8-K', '8-K/A') or not items:
            continue
        tokens = {s.strip() for s in str(items).split(',')}
        if '2.02' in tokens or '12' in tokens:
            out.append(day)
    return out


def fetch_earnings(ciks, get=_get, rate=SEC_RATE, clock=time.monotonic, sleep=time.sleep, parse=None):
    """{cik: sorted filing dates} from data.sec.gov; a company that fails is left out (no pead signals)."""
    out, last, failed = {}, [0.0], 0
    parse = parse or earnings_dates

    def call(url):
        wait = 1.0 / rate - (clock() - last[0])
        if wait > 0:
            sleep(wait)
        last[0] = clock()
        return get(url)

    for n, cik in enumerate(ciks, 1):
        try:
            sub = call(SUBMISSIONS.format(f'CIK{cik:010d}.json'))
            days = parse(sub.get('filings', {}).get('recent', {}))
            for extra in sub.get('filings', {}).get('files', []):
                days += parse(call(SUBMISSIONS.format(extra['name'])))
            out[cik] = sorted(set(days))
        except Exception:                                   # noqa: BLE001 - one company must not stop the study
            failed += 1
            if failed >= 50 and not out:
                print('SEC submissions do not answer: the study runs without pead', file=sys.stderr, flush=True)
                return out
        if n % 500 == 0:
            print(f'earnings dates: {n}/{len(ciks)} companies, {failed} failed', file=sys.stderr, flush=True)
    return out


# ---------- per-stock features ----------

def _first_events(raw, gap=GAP):
    """Indices where `raw` turns true (false the day before), at least `gap` sessions after the previous one."""
    raw = np.asarray(raw, bool)
    prev = np.zeros_like(raw)
    prev[1:] = raw[:-1]
    out, last = [], -10 ** 9
    for i in np.flatnonzero(raw & ~prev):
        if i - last >= gap:
            out.append(i)
            last = i
    return np.array(out, int)


def stage_of(c, window=200, slope=20):
    sma = pd.Series(c).rolling(window, min_periods=window).mean().to_numpy()
    prev = np.full_like(sma, np.nan)
    prev[slope:] = sma[:-slope]
    rising = sma > prev
    st = np.where(c > sma, np.where(rising, 2, 1), np.where(rising, 3, 4)).astype(float)
    st[np.isnan(sma) | np.isnan(prev)] = np.nan
    return st


def session_index(dates, days):
    """Index of the first session on or after each filing day (None-free, inside the data only)."""
    if not len(days):
        return np.array([], int)
    pos = dates.searchsorted(pd.DatetimeIndex(days))
    return np.unique(pos[pos < len(dates)])


def features(o, h, l, c, v, ic, earn):
    """Signals (index arrays) and model features (arrays) for one stock; ic = S&P 500 closes on the same days."""
    n = len(c)
    sv = pd.Series(v)
    with np.errstate(invalid='ignore', divide='ignore'):
        v5 = sv.rolling(5, min_periods=5).mean().to_numpy()
        v50 = sv.shift(5).rolling(50, min_periods=50).mean().to_numpy()
        vr = v5 / v50
        c5 = np.full(n, np.nan)
        c5[5:] = c[:-5]
        r5 = c / c5 - 1
        hi = pd.Series(h).rolling(252, min_periods=252).max().to_numpy()
        near = c / hi
        v20 = sv.shift(1).rolling(20, min_periods=20).mean().to_numpy()
    # earnings windows: filing session d0 and the next
    up, dn, window = [], [], np.zeros(n, bool)
    for d0 in earn:
        if d0 < 1 or d0 + 1 >= n:
            continue
        window[d0:d0 + 2] = True
        with np.errstate(invalid='ignore', divide='ignore'):
            react = (c[d0 + 1] / c[d0 - 1] - 1) - (ic[d0 + 1] / ic[d0 - 1] - 1)
        loud = max(v[d0], v[d0 + 1]) >= 2 * v20[d0] if v20[d0] > 0 else False
        if not (loud and np.isfinite(react)):
            continue
        if react >= 0.05:
            up.append(d0 + 1)
        elif react <= -0.05:
            dn.append(d0 + 1)
    near_earn = pd.Series(window.astype(float)).rolling(5, min_periods=1).max().to_numpy() > 0
    with np.errstate(invalid='ignore'):
        vol_raw = (vr >= 2) & (np.abs(r5) <= 0.05) & ~near_earn
        high_raw = near >= 0.95
    sig = {'vol': _first_events(vol_raw), 'high52': _first_events(high_raw),
           'pead': np.array(up, int), 'pead_down': np.array(dn, int)}

    def recent(idx):
        out = np.zeros(n)
        for i in idx:
            out[i:i + GAP + 1] = 1.0                     # the signal day and the 20 sessions after it
        return out

    st = stage_of(c)
    c21, c252 = np.full(n, np.nan), np.full(n, np.nan)
    c21[21:] = c[:-21]
    c252[252:] = c[:-252]
    with np.errstate(invalid='ignore', divide='ignore'):
        mom = np.clip(c21 / c252 - 1, -0.9, 3.0)
        rev = np.clip(c / c21 - 1, -0.6, 1.0)
        lvr = np.clip(np.log(vr), -2.0, 2.5)
    s2 = (st == 2).astype(float)
    x = {'stage2': s2, 'stage3': (st == 3).astype(float), 'stage4': (st == 4).astype(float),
         'mom': mom, 'rev': rev, 'vol_ratio': lvr, 'near_high': np.clip(near, 0.3, 1.0),
         'pead_up': recent(sig['pead']), 'pead_dn': recent(sig['pead_down'])}
    x['vol_s2'] = x['vol_ratio'] * s2
    x['near_s2'] = x['near_high'] * s2
    x['pead_s2'] = x['pead_up'] * s2
    x['stage'] = st
    return sig, x


# ---------- accumulation ----------

class Base:
    """Baseline excess returns per key: exact mean and hit rate from sums, median from a per-stock sample."""

    def __init__(self, seed=7, keep=120):
        self.s, self.n, self.pos, self.sample = {}, {}, {}, {}
        self.rng, self.keep = np.random.default_rng(seed), keep

    def add(self, key, values):
        values = values[~np.isnan(values)]
        if not values.size:
            return
        self.s[key] = self.s.get(key, 0.0) + float(values.sum())
        self.n[key] = self.n.get(key, 0) + int(values.size)
        self.pos[key] = self.pos.get(key, 0) + int((values > 0).sum())
        pick = values if values.size <= self.keep else self.rng.choice(values, self.keep, replace=False)
        self.sample.setdefault(key, []).append(pick.astype(np.float32))

    def stats(self, *keys):
        n = sum(self.n.get(k, 0) for k in keys)
        if not n:
            return {'n': 0}
        samples = [a for k in keys for a in self.sample.get(k, [])]
        k_pos = sum(self.pos.get(k, 0) for k in keys)
        return {'n': n, 'mean': sum(self.s.get(k, 0.0) for k in keys) / n,
                'median': float(np.median(np.concatenate(samples))), **posterior(k_pos, n)}


def posterior(k, n):
    """Beta(1,1) posterior of a hit rate: mean and ~90% interval (normal approximation)."""
    p = (k + 1) / (n + 2)
    sd = math.sqrt(p * (1 - p) / (n + 3))
    return {'p': p, 'lo': max(0.0, p - 1.645 * sd), 'hi': min(1.0, p + 1.645 * sd)}


def scan(t, f, idx, group, earn_days, base, events, panel, start=START, split=SPLIT):
    """Add one stock's baseline days, signals and model rows."""
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
    f = f[(f['Open'] > 0) & (f['Close'] > 0)]
    if len(f) < 300:
        return
    ix = idx.reindex(f.index)
    o, h, l, c = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close'))
    v = f['Volume'].to_numpy(float)
    ic = ix['Close'].to_numpy(float)
    dates = f.index
    sig, x = features(o, h, l, c, v, ic, session_index(dates, earn_days))
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        liquid = (c >= MIN_PRICE) & (dollar >= MIN_DOLLAR_VOL)
    mkt = ix['mkt_up'].to_numpy(float)
    ok = (dates >= start) & liquid & ~np.isnan(x['stage']) & ~np.isnan(mkt)
    late = dates >= split
    fw = hv.forward(o, c, ix['Open'].to_numpy(float), ic, horizons=HORIZONS)
    st = x['stage']
    for k in HORIZONS:
        ex = fw[k][1]
        for half, m in (('early', ok & ~late), ('late', ok & late)):
            base.add((group, half, 'all', k), ex[m])
            for s in STAGES:
                base.add((group, half, s, k), ex[m & (st == s)])
    for name, ii in sig.items():
        ii = ii[ok[ii]] if len(ii) else ii
        if not len(ii):
            continue
        events[name].append({'t': [t] * len(ii), 'date': dates[ii].to_numpy('datetime64[D]'),
                             'group': [group] * len(ii), 'stage': st[ii], 'mkt': mkt[ii],
                             **{f'x{k}': fw[k][1][ii] for k in HORIZONS}})
    offset = sum(map(ord, t)) % SAMPLE_EVERY
    pick = np.flatnonzero(ok)
    pick = pick[pick % SAMPLE_EVERY == offset]
    y = fw[JUDGE][1][pick]
    keep = ~np.isnan(y)
    for name in TREND_X + EFFECT_X:
        arr = mkt if name == 'mkt_up' else x[name]
        keep &= ~np.isnan(arr[pick])
    pick, y = pick[keep], y[keep]
    if len(pick):
        cols = [mkt[pick] if n == 'mkt_up' else x[n][pick] for n in TREND_X + EFFECT_X]
        panel.append({'X': np.column_stack(cols).astype(np.float32), 'y': y.astype(np.float32),
                      'date': dates[pick].to_numpy('datetime64[D]'), 'never': group == 'never'})


def collect(events):
    """events[name] (list of per-stock dicts) -> one DataFrame per signal."""
    out = {}
    for name in SIGNALS:
        parts = events.get(name, [])
        if not parts:
            out[name] = pd.DataFrame(columns=['t', 'date', 'group', 'stage', 'mkt'] + [f'x{k}' for k in HORIZONS])
            continue
        out[name] = pd.concat([pd.DataFrame(p) for p in parts], ignore_index=True)
        out[name]['date'] = pd.to_datetime(out[name]['date'])
    return out


# ---------- statistics ----------

def stats(values):
    a = np.asarray(values, float)
    a = a[~np.isnan(a)]
    if not a.size:
        return {'n': 0}
    return {'n': int(a.size), 'mean': float(a.mean()), 'median': float(np.median(a)),
            **posterior(int((a > 0).sum()), int(a.size))}


def monthly_t(dates, values):
    s = pd.Series(np.asarray(values, float), index=pd.DatetimeIndex(dates)).dropna()
    if s.empty:
        return None
    m = s.groupby(s.index.to_period('M')).mean()
    if len(m) < 3 or m.std(ddof=1) == 0:
        return None
    return float(m.mean() / (m.std(ddof=1) / math.sqrt(len(m))))


def judge(df, base, group, stage='all', down=False):
    """The pass rule for one signal, group and stage (all or 2)."""
    sel = df[df['group'] == group]
    if stage != 'all':
        sel = sel[sel['stage'] == stage]
    res = {'n': int(len(sel)), 'stocks': int(sel['t'].nunique()) if len(sel) else 0}
    for half, m in (('all', None), ('early', sel['date'] < SPLIT), ('late', sel['date'] >= SPLIT)):
        part = sel if m is None else sel[m]
        res[half] = {f'x{k}': stats(part[f'x{k}']) for k in HORIZONS}
        keys = [(group, h, stage, JUDGE) for h in (('early', 'late') if half == 'all' else (half,))]
        res[half]['base'] = base.stats(*keys)
    j = sel.dropna(subset=[f'x{JUDGE}'])
    res['t'] = monthly_t(j['date'], j[f'x{JUDGE}'])
    ok = res['t'] is not None and (res['t'] <= -T_PASS if down else res['t'] >= T_PASS)
    for half in ('early', 'late'):
        x, b = res[half][f'x{JUDGE}'], res[half]['base']
        if not x.get('n') or not b.get('n'):
            ok = False
            continue
        better = (x['mean'] < b['mean'] and x['median'] < b['median']) if down else \
                 (x['mean'] > b['mean'] and x['median'] > b['median'])
        ok = ok and better
    res['passes'] = bool(ok)
    return res


def by_trend(df, base, group):
    """Hit rate and excess of one signal per stage and per market regime, next to the stage baseline."""
    sel = df[df['group'] == group]
    rows = {}
    for s in STAGES:
        part = sel[sel['stage'] == s]
        rows[f'stage{s}'] = {'signal': stats(part[f'x{JUDGE}']),
                             'base': base.stats(*[(group, h, s, JUDGE) for h in ('early', 'late')])}
    for label, val in (('market_up', 1.0), ('market_down', 0.0)):
        rows[label] = {'signal': stats(sel.loc[sel['mkt'] == val, f'x{JUDGE}'])}
    return rows


# ---------- probability models ----------

def logit_fit(X, y, iters=25, ridge=1e-6):
    """Logistic regression by Newton steps; returns coefficients (intercept first) and standard errors."""
    X1 = np.column_stack([np.ones(len(X)), X]).astype(float)
    b = np.zeros(X1.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X1 @ b, -30, 30)))
        w = p * (1 - p)
        H = (X1 * w[:, None]).T @ X1 + ridge * np.eye(len(b))
        step = np.linalg.solve(H, X1.T @ (y - p))
        b += step
        if np.max(np.abs(step)) < 1e-8:
            break
    p = 1 / (1 + np.exp(-np.clip(X1 @ b, -30, 30)))
    H = (X1 * (p * (1 - p))[:, None]).T @ X1 + ridge * np.eye(len(b))
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return b, se


def predict(b, X):
    return 1 / (1 + np.exp(-np.clip(b[0] + X @ b[1:], -30, 30)))


def auc(score, y):
    """Area under the ROC curve (Mann-Whitney, ties averaged)."""
    y = np.asarray(y, bool)
    npos, nneg = int(y.sum()), int((~y).sum())
    if not npos or not nneg:
        return None
    ranks = pd.Series(score).rank().to_numpy()
    return float((ranks[y].sum() - npos * (npos + 1) / 2) / (npos * nneg))


def evaluate(p, excess, dates):
    """AUC, Brier score vs the base rate, calibration by decile and the top decile vs all days."""
    y = excess > 0
    rate = float(y.mean())
    dec = pd.qcut(pd.Series(p).rank(method='first'), 10, labels=False).to_numpy()
    cal = [{'decile': int(d) + 1, 'pred': float(p[dec == d].mean()), 'hit': float(y[dec == d].mean()),
            'excess': float(excess[dec == d].mean())} for d in range(10)]
    top = dec == 9
    s = pd.DataFrame({'m': pd.DatetimeIndex(dates).to_period('M'), 'x': excess, 'top': top})
    diff = (s[s['top']].groupby('m')['x'].mean() - s.groupby('m')['x'].mean()).dropna()
    t = float(diff.mean() / (diff.std(ddof=1) / math.sqrt(len(diff)))) if len(diff) > 2 and diff.std(ddof=1) else None
    return {'n': int(len(y)), 'auc': auc(p, y), 'brier': float(np.mean((p - y) ** 2)),
            'brier_base': float(rate * (1 - rate)), 'rate': rate, 'all_excess': float(excess.mean()),
            'top_excess': float(excess[top].mean()), 'top_hit': float(y[top].mean()), 't_top': t,
            'calibration': cal}


def models(panel, split=SPLIT):
    if not panel:
        return None
    X = np.concatenate([p['X'] for p in panel]).astype(float)
    y = np.concatenate([p['y'] for p in panel]).astype(float)
    d = pd.DatetimeIndex(np.concatenate([p['date'] for p in panel]))
    never = np.concatenate([np.full(len(p['y']), p['never']) for p in panel])
    late = np.asarray(d >= split)
    names = TREND_X + EFFECT_X
    nt = len(TREND_X)
    train = ~never & ~late
    sets = {'ever_late': ~never & late, 'never_early': never & ~late, 'never_late': never & late}
    out = {'n_train': int(train.sum()), 'features': names}
    for label, cols in (('A', slice(0, nt)), ('B', slice(0, len(names)))):
        if train.sum() < 100:
            return None
        b, se = logit_fit(X[train][:, cols], (y[train] > 0).astype(float))
        res = {'coef': {n: {'b': float(bb), 'z': float(bb / s)} for n, bb, s in
                        zip(['const'] + names[cols], b, se)}}
        for s_name, m in sets.items():
            if m.sum() >= 1000:
                res[s_name] = evaluate(predict(b, X[m][:, cols]), y[m], d[m])
        out[label] = res
    a, bm = out['A'].get('never_late'), out['B'].get('never_late')
    out['passes'] = bool(a and bm and bm['auc'] > a['auc'] and bm['t_top'] is not None and bm['t_top'] >= T_PASS)
    return out


# ---------- report ----------

def _p(x, d=2):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def _hit(s):
    return '—' if not s.get('n') else f'{s["p"] * 100:.0f}% ({s["lo"] * 100:.0f}–{s["hi"] * 100:.0f})'


def summarize(ev, base, panel, earn_cover):
    out = {'signals': {}, 'earnings_coverage': earn_cover}
    for name in SIGNALS:
        df, down = ev[name], name == 'pead_down'
        out['signals'][name] = {
            g: {'all': judge(df, base, g, down=down), 'stage2': judge(df, base, g, 2, down=down),
                'trend': by_trend(df, base, g)} for g in GROUPS}
        recent = df.sort_values('date').tail(10)
        out['signals'][name]['recent'] = [f'{r.t} {r.date.date()}' for r in recent.itertuples()]
    out['models'] = models(panel)
    out['decides'] = {n: out['signals'][n]['never']['all']['passes'] for n in SIGNALS}
    out['decides_stage2'] = {n: out['signals'][n]['never']['stage2']['passes'] for n in SIGNALS}
    return out


def report(r, meta):
    L = [f'# InvestorAce™ — three published effects, by trend, with probability models ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices ({meta["never"]:,} of the {meta["tickers"]:,} '
         f'tickers never in the S&P 500 since 1996); earnings 8-K dates for {r["earnings_coverage"]:,} companies. '
         f'Signals 2000–{meta["asof"][:4]}, close ≥ ${MIN_PRICE:.0f}, 20-day dollar volume ≥ $1M; survivors only. '
         'Entry at the next open; excess vs the S&P 500 over 20 sessions unless named. Hit = P(excess > 0), '
         'Beta posterior with ~90% interval. Rules fixed before the run; research only.', '',
         '## Verdicts (never in the S&P 500)', '', '| Signal | All stages | Inside stage 2 |', '|---|---|---|']
    for n, label in SIGNALS.items():
        L.append(f'| {label} | {"passes" if r["decides"][n] else "does not pass"} | '
                 f'{"passes" if r["decides_stage2"][n] else "does not pass"} |')
    m = r['models']
    if m:
        L.append(f'| Model B (trend + effects) over A (trend only) | {"passes" if m["passes"] else "does not pass"} | |')
    L.append('')
    for n, label in SIGNALS.items():
        L += [f'## {label}', '',
              '| Group | Set | Signals | 5 d | 20 d | 60 d | Median 20 d | Hit 20 d | Base 20 d (mean / median) | '
              'Base hit | 2000–12 vs base | 2013– vs base | t | Passes |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for g, glabel in GROUPS.items():
            for setname in ('all', 'stage2'):
                v = r['signals'][n][g][setname]
                a, b = v['all'], v['all']['base']
                e = []
                for h in ('early', 'late'):
                    x, bb = v[h][f'x{JUDGE}'], v[h]['base']
                    e.append(_p(x['mean'] - bb['mean']) if x.get('n') and bb.get('n') else '—')
                t = '—' if v['t'] is None else f'{v["t"]:.1f}'
                L.append(f'| {glabel} | {"all stages" if setname == "all" else "stage 2"} | {v["n"]:,} | '
                         f'{_p(a["x5"].get("mean"))} | {_p(a["x20"].get("mean"))} | {_p(a["x60"].get("mean"))} | '
                         f'{_p(a["x20"].get("median"))} | {_hit(a["x20"])} | {_p(b.get("mean"))} / '
                         f'{_p(b.get("median"))} | {_hit(b)} | {e[0]} | {e[1]} | {t} | '
                         f'{"yes" if v["passes"] else "no"} |')
        L += ['', '**By trend (never in the S&P 500, 20 d):**', '',
              '| Trend | Signals | Mean | Hit | Stage days mean | Stage days hit |', '|---|---:|---:|---:|---:|---:|']
        tr = r['signals'][n]['never']['trend']
        for key, label in (('stage1', 'Stage 1'), ('stage2', 'Stage 2'), ('stage3', 'Stage 3'), ('stage4', 'Stage 4'),
                           ('market_up', 'S&P above SMA 200'), ('market_down', 'S&P below SMA 200')):
            s, b = tr[key]['signal'], tr[key].get('base', {})
            L.append(f'| {label} | {s.get("n", 0):,} | {_p(s.get("mean"))} | {_hit(s)} | '
                     f'{_p(b.get("mean")) if b else "—"} | {_hit(b) if b else "—"} |')
        if r['signals'][n]['recent']:
            L += ['', 'Latest: ' + ', '.join(r['signals'][n]['recent'])]
        L.append('')
    if m:
        L += ['## Probability models (logistic, P(20 d excess > 0))', '',
              f'Fitted on {m["n_train"]:,} sampled days of S&P 500 members 2000–2012. A = trend only, B = trend + the '
              'three effects. z values overstate certainty (overlapping 20-day windows); the monthly t does not.', '',
              '| Model | Set | Days | AUC | Brier (base) | Hit all | Hit top decile | Excess all | Excess top decile | t top |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for label in ('A', 'B'):
            for s_name, s_label in (('ever_late', 'S&P members 2013–'), ('never_early', 'never in S&P 2000–12'),
                                    ('never_late', 'never in S&P 2013– (decides)')):
                e = m[label].get(s_name)
                if not e:
                    continue
                t = '—' if e['t_top'] is None else f'{e["t_top"]:.1f}'
                L.append(f'| {label} | {s_label} | {e["n"]:,} | {e["auc"]:.3f} | {e["brier"]:.4f} '
                         f'({e["brier_base"]:.4f}) | {e["rate"] * 100:.1f}% | {e["top_hit"] * 100:.1f}% | '
                         f'{_p(e["all_excess"])} | {_p(e["top_excess"])} | {t} |')
        L += ['', '| Feature | A: coef (z) | B: coef (z) |', '|---|---:|---:|']
        for f in ['const'] + m['features']:
            a, b = m['A']['coef'].get(f), m['B']['coef'].get(f)
            L.append(f'| {f} | {"" if not a else format(a["b"], "+.3f") + " (" + format(a["z"], ".1f") + ")"} | '
                     f'{"" if not b else format(b["b"], "+.3f") + " (" + format(b["z"], ".1f") + ")"} |')
        e = m['B'].get('never_late')
        if e:
            L += ['', '**Calibration, model B, never in the S&P 500 2013–:**', '',
                  '| Decile | Predicted hit | Real hit | Mean excess |', '|---:|---:|---:|---:|']
            for c in e['calibration']:
                L.append(f'| {c["decile"]} | {c["pred"] * 100:.1f}% | {c["hit"] * 100:.1f}% | {_p(c["excess"])} |')
        L.append('')
    return '\n'.join(L)


# ---------- run ----------

def load_earnings(ciks):
    if CACHE.exists():
        cached = {int(k): v for k, v in json.loads(CACHE.read_text()).items()}
        if set(ciks) <= set(cached):
            return cached
    got = fetch_earnings(ciks)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({str(k): v for k, v in got.items()}))
    return got


def main():
    import panic_backtest as pb
    pairs = universe(_get(TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    earn = load_earnings([c for _, c in pairs])
    cik_of = dict(pairs)
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    idx = idx.copy()
    sma = idx['Close'].rolling(200, min_periods=200).mean()
    idx['mkt_up'] = np.where(sma.isna(), np.nan, (idx['Close'] > sma).astype(float))
    base, events, panel = Base(), {k: [] for k in SIGNALS}, []
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            scan(t, f, idx, 'ever' if t in ever else 'never', earn.get(cik_of[t], []), base, events, panel)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices, '
              + ', '.join(f'{k} {sum(len(p["t"]) for p in v)}' for k, v in events.items()), file=sys.stderr, flush=True)
    result = summarize(collect(events), base, panel, sum(1 for v in earn.values() if v))
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got,
            'never': sum(1 for t in tickers if t not in ever)}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
