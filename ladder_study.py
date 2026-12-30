"""InvestorAce™ study: buying a fallen stock in six lots of 10 shares, only downwards (owner, 30 Dec 2026: "positions of
10 shares around the ideal entry until 50 to 60 shares, without exceeding the entry", then "yes, with all, and repair the
objections"). Written after a first look at 34 large US stocks (151 cases), which the owner has seen: there the ladder
earned less than 60 shares at once and about as much as buying its average share count at once.

Universe: NYSE and Nasdaq companies listed today plus every S&P 500 member since 1996 that Yahoo still serves, delisted ones
included; Yahoo bars adjusted for splits and dividends; close >= $5 and 20-day dollar volume >= $1M at the signal.

Fixed before the run:
  signal     close under an SMA 200 that is lower than 20 sessions ago, >= 30% under the 252-session high, RSI(14) <= 30;
             one per stock per 126 sessions
  plans      60 shares, P0 = next open, limits valid 126 sessions, fill at the lower of open and limit
             once: 60 at P0; ladder: 10 at P0 and at -5, -10, -15, -20, -25%; below: 10 at -5 to -30%;
             monthly: 10 every 21 sessions; wait: 60 at the open after a close above a rising SMA 200
  value      close of session 252, or the last close when the series ends earlier (delisting); capped at 4x P0
  returns    in % of the planned capital (60 x P0), idle cash earns 0; costs 0.1% per purchase and 0.1% on the final value
  repairs    dividends and costs in; ended series kept; same share count at once as the fair comparison; the same money
             into SPY on the same days as the market comparison; and the share of extra total losses that would take each
             mean to zero, because most bankrupt stocks are missing and no price feed here has them
  passes     ladder minus (its average share count at once) above zero in all cases, to 2012 and from 2013, and t >= 1.5
             (monthly means, Newey-West, 12 months)
  beside     liquid stocks like Salesforce (20-day dollar volume >= $100M) and S&P 500 members at the signal

Research only: no rule in InvestorAce reads this.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_allus_study as ha
import hammer_volume_study as hv
import volume_day_direction_study as dd
import volume_day_study as vd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'ladder.json'
OUT_MD = ROOT / 'backtests' / 'ladder.md'
HOLD, LIFE, GAP, CAP, COST, T_PASS = 252, 126, 126, 4.0, 0.001, 1.5
LARGE = 1e8
SPLIT = pd.Timestamp('2013-01-01')
STEPS = {'ladder': (0, 5, 10, 15, 20, 25), 'below': (5, 10, 15, 20, 25, 30)}
DEPTHS = (5, 10, 15, 20, 25, 30)
PLANS = {'once': '60 shares at once', 'ladder': 'Ladder: 10 now, 10 at each −5% down to −25%',
         'below': 'Ladder without buying now (−5% to −30%)', 'monthly': '10 a month at any price',
         'wait': 'Wait: 60 after a close above a rising SMA 200'}
GROUPS = {'all': 'All stocks (decides)', 'large': 'Dollar volume ≥ $100M a day', 'member': 'S&P 500 members at the signal'}


def signals(f):
    c = f['Close']
    sma = c.rolling(200).mean()
    dollar = (c * f['Volume']).rolling(20).mean()
    rsi = dd.rsi(c.to_numpy(float))
    ok = ((c < sma) & (sma < sma.shift(20)) & (c <= 0.7 * f['High'].rolling(252).max()) & (rsi <= 30)
          & (c >= ha.MIN_PRICE) & (dollar >= ha.MIN_DOLLAR_VOL)).to_numpy()
    out, last = [], -GAP
    for i in np.flatnonzero(ok):
        if i - last >= GAP:
            out.append(int(i))
            last = i
    return out, sma.to_numpy(), (sma > sma.shift(20)).to_numpy(), dollar.to_numpy()


def fills(plan, o, low, c, sma, up, i, end):
    """[(session, price, shares)] of a plan whose first session is i; nothing after `end` (last session held)."""
    p0 = o[i]
    if plan == 'once':
        return [(i, p0, 60)]
    if plan == 'monthly':
        return [(j, o[j], 10) for j in range(i, i + 6 * 21, 21) if j <= end]
    if plan == 'wait':
        hit = np.flatnonzero((c[i:end] > sma[i:end]) & up[i:end])
        return [(i + hit[0] + 1, o[i + hit[0] + 1], 60)] if hit.size else []
    out = []
    for s in STEPS[plan]:
        if s == 0:
            out.append((i, p0, 10))
            continue
        k = p0 * (1 - s / 100)
        hit = np.flatnonzero(low[i:min(i + LIFE, end + 1)] <= k)
        if hit.size:
            j = i + int(hit[0])
            out.append((j, min(o[j], k), 10))
    return out


def outcome(got, low, c, i, end, spy_o, spy_c):
    """Return and worst point on the planned capital, shares, average price vs P0, and the same money in SPY."""
    p0 = got['p0']
    cap, n = 60 * p0, end - i + 1
    top = CAP * p0
    shares, paid = np.zeros(n), np.zeros(n)
    index = 0.0
    for j, price, q in got['fills']:
        shares[j - i:] += q
        paid[j - i:] += q * price * (1 + COST)
        index += q * price * (spy_c[end] / spy_o[j] - 1)
    ret = (shares[-1] * min(c[end], top) * (1 - COST) - paid[-1]) / cap
    worst = min(0.0, float(((shares * np.minimum(low[i:end + 1], top) - paid) / cap).min()))
    held = shares[-1]
    return ret, worst, held, (paid[-1] / (1 + COST) / held / p0 - 1) if held else np.nan, index / cap


def scan(t, f, spy, spans):
    f = f.dropna(subset=['Open', 'High', 'Low', 'Close', 'Volume'])
    f = f[(f['Open'] > 0) & (f['Low'] > 0) & (f['Close'] > 0)]
    f = f[f.index.isin(spy.index)]
    if len(f) < 260:
        return []
    ix = spy.reindex(f.index)
    spy_o, spy_c = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    o, low, c = (f[k].to_numpy(float) for k in ('Open', 'Low', 'Close'))
    found, sma, up, dollar = signals(f)
    ended = f.index[-1] < spy.index[-1] - pd.Timedelta('30D')
    rows = []
    for s in found:
        i, end = s + 1, s + HOLD
        if f.index[s] < ha.START or i >= len(f):
            continue
        cut = end >= len(f)
        if cut and not ended:                    # the year is not over yet
            continue
        end = min(end, len(f) - 1)
        day = f.index[s]
        row = {'t': t, 'date': day, 'large': dollar[s] >= LARGE, 'cut': cut,
               'member': any(a <= day and (b is None or day < b) for a, b in spans),
               'depth': low[i:min(i + LIFE, end + 1)].min() / o[i] - 1}
        for p in PLANS:
            got = {'p0': o[i], 'fills': fills(p, o, low, c, sma, up, i, end)}
            for k, v in zip(('ret', 'worst', 'n', 'avg', 'spy'), outcome(got, low, c, i, end, spy_o, spy_c)):
                row[f'{p}_{k}'] = v
        rows.append(row)
    return rows


def tstat(d, x):
    m = x.groupby(d['date'].dt.to_period('M')).mean()
    return None if len(m) < 24 else vd.nw_t(m, 12)


def table(d):
    """One row per plan; `fair` is the plan minus its average share count bought at once."""
    out = {}
    for p in PLANS:
        r = d[f'{p}_ret']
        share = d[f'{p}_n'].mean() / 60
        fair, ex = r - share * d['once_ret'], r - d[f'{p}_spy']
        lost = sum(1 - k / 100 for k in STEPS[p]) / 6 if p in STEPS else 1.0    # a total loss fills every limit first
        early = d['date'] < SPLIT

        def half(m):                             # the same share count within the half itself
            return r[m].mean() - d.loc[m, f'{p}_n'].mean() / 60 * d.loc[m, 'once_ret'].mean()
        out[p] = {'mean': r.mean(), 'median': r.median(), 'win': (r > 0).mean(), 'p10': r.quantile(.1),
                  'worst': d[f'{p}_worst'].mean(), 'shares': share * 60, 'full': (d[f'{p}_n'] == 60).mean(),
                  'none': (d[f'{p}_n'] == 0).mean(), 'avg': d[f'{p}_avg'].mean(),
                  'fair': fair.mean(), 'fair_early': half(early), 'fair_late': half(~early),
                  'fair_t': None if p == 'once' else tstat(d, fair), 'spy': ex.mean(), 'spy_early': ex[early].mean(),
                  'spy_late': ex[~early].mean(), 'spy_t': tstat(d, ex),
                  'zero': max(0.0, r.mean() / (r.mean() + lost)) if p != 'wait' else None}
    return out


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (float, np.floating)):
        return float(x) if np.isfinite(x) else None
    return x.item() if isinstance(x, np.generic) else x


def summarize(d):
    out = {}
    for g in GROUPS:
        x = d if g == 'all' else d[d[g]]
        if len(x) < 30:
            out[g] = {'n': len(x)}
            continue
        out[g] = {'n': len(x), 'stocks': x['t'].nunique(), 'cut': int(x['cut'].sum()),
                  'touch': {str(k): (x['depth'] <= -k / 100).mean() for k in DEPTHS}, 'plans': table(x)}
    a = clean(out)
    v = a['all'].get('plans', {}).get('ladder')
    a['passes'] = bool(v and v['fair'] > 0 and (v['fair_early'] or 0) > 0 and (v['fair_late'] or 0) > 0
                       and (v['fair_t'] or 0) >= T_PASS)
    return a


def report(r, meta):
    p, s, t = vd._p, vd._s, vd._t
    L = [f'# InvestorAce™ — buying a fallen stock in lots of 10 shares ({meta["asof"]})', '',
         f'{meta["stocks"]:,} stocks with prices. Signal: under a falling SMA 200, ≥ 30% under the 252-session high, RSI ≤ 30. '
         'Results after 252 sessions in % of the capital planned for 60 shares, dividends and costs included. Fair = the plan '
         'minus its average share count bought at once; SPY = minus the same money in SPY on the same days. Rules fixed before '
         'the run; research only.', '']
    for g, name in GROUPS.items():
        x = r[g]
        if 'plans' not in x:
            continue
        L += [f'## {name}: {x["n"]:,} cases, {x["stocks"]:,} stocks, {x["cut"]} delisted within the year', '',
              '| Plan | Shares | All 60 | Average price vs P0 | Mean | Median | Up | Worst 10% | Average worst point | Fair | '
              '2000–12 | 2013–now | t | vs SPY | t | Total losses that take the mean to zero |',
              '|---|' + '---:|' * 15]
        for k, label in PLANS.items():
            c = x['plans'][k]
            L.append(f'| {label} | {c["shares"]:.0f} | {s(c["full"])} | {p(c["avg"])} | {p(c["mean"])} | {p(c["median"])} | '
                     f'{s(c["win"])} | {p(c["p10"])} | {p(c["worst"])} | {p(c["fair"])} | {p(c["fair_early"])} | '
                     f'{p(c["fair_late"])} | {t(c["fair_t"])} | {p(c["spy"])} | {t(c["spy_t"])} | {s(c["zero"])} |')
        L += ['', 'Reached within 126 sessions: ' + ', '.join(f'−{k}% {s(v)}' for k, v in x['touch'].items()) + '.', '']
    L += [f'**Verdict:** the ladder {"beats" if r["passes"] else "does not beat"} buying the same number of shares at once '
          '(all stocks, both halves, t ≥ 1.5).', '',
          'Limits: most bankrupt or delisted stocks outside the S&P 500 are missing, which flatters every mean; the last column '
          'shows how many extra total losses it would take to erase it. No flat fee per order and no currency moves.', '']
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
