"""InvestorAce™ study: ladder steps sized by each stock's own volatility (owner, 30 Dec 2026: "change the steps according to
volatility, backtest it", after IonQ fell 25% or more within six months from 64% of all days). Written after ladder_study.py,
whose fixed -5% steps did not beat buying the same number of shares at once; the owner and the author have seen that.

Universe, prices, costs, holding time and share counts are those of ladder_study.py.

Fixed before the run:
  volatility  standard deviation of the daily log returns of the last 63 sessions up to the signal, times sqrt(21): one month
  plans       60 shares, P0 = next open, limits valid 126 sessions, result after 252 sessions
              once: 60 at P0; fixed: 10 at P0 and at -5% ... -25%; wide: 10 at P0 and at -10% ... -50% (is it the volatility
              or only the width?); v25, v50, v75: 10 at P0 and at five steps of 0.25, 0.5 and 0.75 months of volatility, each
              step applied to the previous limit; v50 decides
  signals     crash (decides): that of ladder_study.py, RSI(14) <= 30; fallen (beside): the same without the RSI rule,
              which is where IonQ stands; one per stock per 126 sessions each
  fair        plan minus its average share count bought at once
  passes      on the crash signal, all stocks: v50 fair > 0 in all cases, to 2012 and from 2013, t >= 1.5, and v50's fair
              result above that of the fixed ladder in the same three periods, t >= 1.5 (monthly means, Newey-West, 12 months)
  beside      daily volatility under 2.5%, 2.5% to 4.5%, over 4.5%; S&P 500 members at the signal

Research only: no rule in InvestorAce reads this.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_allus_study as ha
import hammer_volume_study as hv
import ladder_study as ls
import volume_day_direction_study as dd
import volume_day_study as vd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'ladder-vol.json'
OUT_MD = ROOT / 'backtests' / 'ladder-vol.md'
WINDOW, MONTH, T_PASS = 63, 21, 1.5
MAIN, BASE = 'v50', 'fixed'
PLANS = {'once': '60 shares at once', 'fixed': 'Fixed steps: −5% to −25%', 'wide': 'Wide fixed steps: −10% to −50%',
         'v25': 'Steps of ¼ month of volatility', 'v50': 'Steps of ½ month of volatility (decides)',
         'v75': 'Steps of ¾ month of volatility'}
GROUPS = {'all': 'All stocks', 'low': 'Daily volatility under 2.5%', 'mid': 'Daily volatility 2.5% to 4.5%',
          'high': 'Daily volatility over 4.5% (IonQ)', 'member': 'S&P 500 members at the signal'}
SIGNALS = {'crash': 'Crash with RSI ≤ 30', 'fallen': 'Fallen, any RSI'}


def drops(plan, sigma):
    """Falls below P0 at which 10 more shares are bought; `sigma` is the daily volatility."""
    if plan == 'fixed':
        return [.05 * k for k in range(6)]
    if plan == 'wide':
        return [.10 * k for k in range(6)]
    step = int(plan[1:]) / 100 * sigma * np.sqrt(MONTH)
    return [1 - float(np.exp(-step * k)) for k in range(6)]


def fills(levels, o, low, i, end):
    out = []
    for d in levels:
        if d == 0:
            out.append((i, o[i], 10))
            continue
        k = o[i] * (1 - d)
        hit = np.flatnonzero(low[i:min(i + ls.LIFE, end + 1)] <= k)
        if hit.size:
            j = i + int(hit[0])
            out.append((j, min(o[j], k), 10))
    return out


def signals(f):
    """{signal: sessions}, daily volatility."""
    c = f['Close']
    sma = c.rolling(200).mean()
    fallen = ((c < sma) & (sma < sma.shift(20)) & (c <= .7 * f['High'].rolling(252).max()) & (c >= ha.MIN_PRICE)
              & ((c * f['Volume']).rolling(20).mean() >= ha.MIN_DOLLAR_VOL)).to_numpy()
    out = {}
    for name, ok in (('crash', fallen & (dd.rsi(c.to_numpy(float)) <= 30)), ('fallen', fallen)):
        out[name], last = [], -ls.GAP
        for i in np.flatnonzero(ok):
            if i - last >= ls.GAP:
                out[name].append(int(i))
                last = i
    return out, np.log(c).diff().rolling(WINDOW).std().to_numpy()


def scan(t, f, spy, spans):
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    f = f[(f['Open'] > 0) & (f['Low'] > 0) & (f['Close'] > 0)]
    f = f[f.index.isin(spy.index)]
    if len(f) < 260:
        return []
    ix = spy.reindex(f.index)
    spy_o, spy_c = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    o, low, c = (f[k].to_numpy(float) for k in ('Open', 'Low', 'Close'))
    found, vol = signals(f)
    ended = f.index[-1] < spy.index[-1] - pd.Timedelta('30D')
    rows = []
    for name, sessions in found.items():
        for s in sessions:
            i, end, day, sigma = s + 1, s + ls.HOLD, f.index[s], vol[s]
            if day < ha.START or i >= len(f) or not sigma > 0 or (end >= len(f) and not ended):
                continue
            end = min(end, len(f) - 1)
            row = {'t': t, 'signal': name, 'date': day, 'vol': sigma, 'low': sigma < .025, 'mid': .025 <= sigma <= .045,
                   'high': sigma > .045, 'member': any(a <= day and (b is None or day < b) for a, b in spans)}
            for p in PLANS:
                levels = drops(p, sigma) if p != 'once' else []
                got = {'p0': o[i], 'fills': fills(levels, o, low, i, end) if levels else [(i, o[i], 60)]}
                for k, v in zip(('ret', 'worst', 'n', 'avg', 'spy'), ls.outcome(got, low, c, i, end, spy_o, spy_c)):
                    row[f'{p}_{k}'] = v
                row[f'{p}_deep'] = levels[-1] if levels else 0.0
            rows.append(row)
    return rows


def fair(d, p):
    """Plan minus its average share count (of the cases in `d`) bought at once."""
    return d[f'{p}_ret'] - d[f'{p}_n'].mean() / 60 * d['once_ret']


def compare(d, series):
    early = d['date'] < ls.SPLIT
    return {'all': series(d).mean(), 'early': series(d[early]).mean() if early.any() else None,
            'late': series(d[~early]).mean() if (~early).any() else None, 't': ls.tstat(d, series(d))}


def table(d):
    out = {}
    for p in PLANS:
        r = d[f'{p}_ret']
        out[p] = {'mean': r.mean(), 'median': r.median(), 'win': (r > 0).mean(), 'p10': r.quantile(.1),
                  'worst': d[f'{p}_worst'].mean(), 'shares': d[f'{p}_n'].mean(), 'full': (d[f'{p}_n'] == 60).mean(),
                  'only': (d[f'{p}_n'] == 10).mean(), 'deep': d[f'{p}_deep'].mean(), 'spy': (r - d[f'{p}_spy']).mean()}
        if p != 'once':
            out[p]['fair'] = compare(d, lambda x, p=p: fair(x, p))
            out[p]['once_p10'] = d[f'{p}_n'].mean() / 60 * d['once_ret'].quantile(.1)
            out[p]['once_worst'] = d[f'{p}_n'].mean() / 60 * d['once_worst'].mean()
        if p not in ('once', BASE):
            out[p]['fixed'] = compare(d, lambda x, p=p: fair(x, p) - fair(x, BASE))
    return out


def beats(c):
    return bool(c and all((c[k] or 0) > 0 for k in ('all', 'early', 'late')) and (c['t'] or 0) >= T_PASS)


def summarize(d):
    out = {}
    for s in SIGNALS:
        out[s] = {}
        for g in GROUPS:
            x = d[d['signal'] == s]
            x = x if g == 'all' else x[x[g]]
            out[s][g] = {'n': len(x)}
            if len(x) >= 30:
                out[s][g].update(stocks=x['t'].nunique(), vol=x['vol'].median(), plans=table(x))
    out = ls.clean(out)
    v = out['crash']['all'].get('plans', {}).get(MAIN)
    out['beats_once'], out['beats_fixed'] = beats(v and v['fair']), beats(v and v['fixed'])
    out['passes'] = out['beats_once'] and out['beats_fixed']
    return out


def report(r, meta):
    p, s, t = vd._p, vd._s, vd._t
    L = [f'# InvestorAce™ — ladder steps by volatility ({meta["asof"]})', '',
         f'{meta["stocks"]:,} stocks with prices. Six lots of 10 shares, only downwards; result after 252 sessions in % of the '
         'capital planned for 60 shares, dividends and costs included. Fair = the plan minus its average share count bought at '
         'once. Rules fixed before the run; research only.', '']
    for sig, title in SIGNALS.items():
        for g, name in GROUPS.items():
            x = r[sig][g]
            if 'plans' not in x:
                continue
            L += [f'## {title} — {name}: {x["n"]:,} cases, {x["stocks"]:,} stocks, median daily volatility {x["vol"]:.1%}', '',
                  '| Plan | Last step | Shares | All 60 | Only 10 | Mean | Median | Up | Worst 10% | (same shares at once) | '
                  'Average worst point | (same shares at once) | Fair | 2000–12 | 2013–now | t | Fair vs fixed steps | t | vs SPY |',
                  '|---|' + '---:|' * 18]
            for k, label in PLANS.items():
                c = x['plans'][k]
                q, z = c.get('fair') or {}, c.get('fixed') or {}
                L.append(f'| {label} | {p(-c["deep"])} | {c["shares"]:.0f} | {s(c["full"])} | {s(c["only"])} | {p(c["mean"])} | '
                         f'{p(c["median"])} | {s(c["win"])} | {p(c["p10"])} | {p(c.get("once_p10"))} | {p(c["worst"])} | '
                         f'{p(c.get("once_worst"))} | {p(q.get("all"))} | {p(q.get("early"))} | {p(q.get("late"))} | '
                         f'{t(q.get("t"))} | {p(z.get("all"))} | {t(z.get("t"))} | {p(c["spy"])} |')
            L.append('')
    yes = lambda v: 'beats' if v else 'does not beat'
    L += [f'**Verdict:** steps of half a month of volatility: {yes(r["beats_once"])} the same number of shares at once and '
          f'{yes(r["beats_fixed"])} the fixed steps (crash signal, all stocks, both halves, t ≥ 1.5).', '',
          'Limits: most bankrupt or delisted stocks outside the S&P 500 are missing, which flatters every mean. No flat fee per '
          'order and no currency moves.', '']
    return '\n'.join(L)


def main():
    import panic_backtest as pb
    spans = {}
    members = [(pd.Timestamp(day), {pb.yahoo(t) for t in m}) for day, m in pb.fetch_members()]
    for k, (day, m) in enumerate(members):
        until = members[k + 1][0] if k + 1 < len(members) else None
        for t in m:
            spans.setdefault(t, []).append((day, until))
    tickers = sorted(set(ha.fetch_universe()) | set(spans))
    spy = hv.download(['SPY']).get('SPY')
    if spy is None or spy.empty:
        raise SystemExit('no SPY prices from Yahoo')
    rows, got = [], 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            rows += scan(t, f, spy, spans.get(t, []))
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr, flush=True)
    r = summarize(pd.DataFrame(rows))
    r['meta'] = {'asof': str(spy.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False) + '\n', encoding='utf-8')
    text = report(r, r['meta'])
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
