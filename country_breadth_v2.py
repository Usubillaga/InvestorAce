"""Global breadth buy signal, measured better (the owner's request, 22 Dec 2026, after country_breadth_study.py).
Fixed before the run.

Question: does the breadth signal add information beyond "buying after a fall"? Four additions to v1:

1. Control: days on which GLOBAL (60% SPY + 40% equal-weight country funds, USD) is at least 10% below its
   252-session high and the net breadth is under the threshold ("D10"). The signal is compared with those days.
2. Permutation test: 10,000 draws of as many dates as there are signals, at least 42 sessions apart, from (a) every
   day since 2001 and (b) the D10 days. p = share of draws whose mean 63-session return is at least the signal's.
3. Risk: the worst point within 63 sessions after the date (path drawdown), signal vs D10 days.
4. Threshold out of sample: the threshold among 80/85/88/90/95% with the best 63-session excess over all days in
   2001-2012 (at least 4 signals) is scored on 2013-now only, and the reverse.
Robustness: the same breadth from local-currency price indices on Yahoo (^GDAXI, ^N225, ...) instead of USD funds.

Pass rule (judged: USD funds, threshold 88%, 63 sessions): mean return above the D10 control in 2001-2012 and in
2013-now, permutation p <= 0.05 against D10 days, and the local-currency breadth also above the D10 control. Passing
makes it a context note on the site, never a trading rule. Research only.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import country_breadth_study as cb

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'country_breadth_v2.json'
OUT_MD = ROOT / 'backtests' / 'country_breadth_v2.md'
LOCAL = ('^GSPC', '^GDAXI', '^FTSE', '^FCHI', '^N225', '^HSI', '^KS11', '^TWII', '^BVSP', '^MXX', '^AXJO', '^GSPTSE',
         '^SSMI', '^AEX', '^IBEX', 'FTSEMIB.MI', '^STI', '^KLSE', '^JKSE', '^BSESN', '000001.SS', '^MERV', '^TA125.TA',
         '^NZ50', '^OMX', '^OSEAX', '^BFX', '^ATX', '^ISEQ', '^SET.BK', '^PSEI.PS', '^IPSA', 'XU100.IS', '^OMXC25',
         '^OMXH25', 'WIG20.WA', '^SPBLPGPT', '^CASE30', '^TASI.SR')
H = 63
DRAW = 0.10
DRAWS = 10_000
THRESHOLDS = (0.80, 0.85, 0.88, 0.90, 0.95)
P_PASS = 0.05
SEED = 20261222


def path_worst(level, h=H):
    """Worst level within the next h sessions over today's level, minus one."""
    a = level.to_numpy()
    out = np.full(len(a), np.nan)
    if len(a) > h:
        win = np.lib.stride_tricks.sliding_window_view(a[1:], h).min(axis=1)
        out[:len(win)] = win / a[:len(win)] - 1
    return pd.Series(out, index=level.index)


def draw_means(pool, values, n, rng, draws=DRAWS, gap=cb.GAP):
    """Mean of `values` at n random pool positions at least `gap` sessions apart, `draws` times."""
    pool = np.asarray(pool)
    out = np.full(draws, np.nan)
    if n == 0 or len(pool) < n:
        return out
    size = int(pool.max()) + gap + 1
    for k in range(draws):
        blocked = np.zeros(size, dtype=bool)
        chosen = []
        for p in rng.permutation(pool):
            if blocked[p]:
                continue
            chosen.append(p)
            blocked[max(0, p - gap + 1):p + gap] = True
            if len(chosen) == n:
                break
        if len(chosen) == n:
            out[k] = float(np.mean(values[chosen]))
    return out


def measure(level, net, threshold=0.88, rng=None, draws=DRAWS):
    """Signal statistics against all days and the D10 control for one breadth series."""
    rng = rng or np.random.default_rng(SEED)
    idx = level.index
    fwd = (level.shift(-H) / level - 1).to_numpy()
    worst = path_worst(level).to_numpy()
    dd = (level / level.rolling(252, min_periods=60).max() - 1).to_numpy()
    netv = net.reindex(idx).to_numpy()
    ok = (idx >= cb.FIRST) & np.isfinite(fwd)
    d10 = ok & (dd <= -DRAW) & ~(netv >= threshold)
    sig = [i for i in cb.signals(net.reindex(idx), threshold) if ok[i]]
    early = idx < cb.SPLIT
    res = dict(threshold=threshold, n=len(sig), dates=[idx[i].date().isoformat() for i in sig])
    if not sig:
        return res
    s_mean = float(np.mean(fwd[sig]))
    res.update(mean=s_mean, all_mean=float(np.nanmean(fwd[ok])), d10_mean=float(np.nanmean(fwd[d10])),
               d10_days=int(d10.sum()),
               up=float(np.mean(fwd[sig] >= 0)), all_up=float(np.mean(fwd[ok] >= 0)), d10_up=float(np.mean(fwd[d10] >= 0)),
               worst=float(np.nanmean(worst[sig])), d10_worst=float(np.nanmean(worst[d10])),
               worst_10=float(np.mean(worst[sig] <= -0.10)), d10_worst_10=float(np.nanmean(worst[d10] <= -0.10)),
               halves={})
    for name, m in (('2001-2012', early), ('2013-now', ~early)):
        si = [i for i in sig if m[i]]
        res['halves'][name] = dict(n=len(si), mean=float(np.mean(fwd[si])) if si else None,
                                   d10_mean=float(np.nanmean(fwd[d10 & m])) if (d10 & m).any() else None)
    all_draws = draw_means(np.flatnonzero(ok), fwd, len(sig), rng, draws)
    d10_draws = draw_means(np.flatnonzero(d10), fwd, len(sig), rng, draws)
    res['p_all'] = float(np.mean(all_draws[np.isfinite(all_draws)] >= s_mean)) if np.isfinite(all_draws).any() else None
    res['p_d10'] = float(np.mean(d10_draws[np.isfinite(d10_draws)] >= s_mean)) if np.isfinite(d10_draws).any() else None
    return res


def out_of_sample(level, net):
    """Best threshold by 63-session excess in one half, scored in the other."""
    idx = level.index
    fwd = (level.shift(-H) / level - 1)
    out = {}
    for fit, test in (('2001-2012', '2013-now'), ('2013-now', '2001-2012')):
        def part(name):
            return (idx < cb.SPLIT) if name == '2001-2012' else (idx >= cb.SPLIT)
        base_fit, base_test = fwd[part(fit) & (idx >= cb.FIRST)].mean(), fwd[part(test)].mean()
        best = None
        for x in THRESHOLDS:
            s = [i for i in cb.signals(net.reindex(idx), x) if part(fit)[i] and pd.notna(fwd.iloc[i])]
            if len(s) >= 4:
                ex = float(fwd.iloc[s].mean() - base_fit)
                if best is None or ex > best[1]:
                    best = (x, ex, len(s))
        if best is None:
            out[f'fit {fit}'] = None
            continue
        s = [i for i in cb.signals(net.reindex(idx), best[0]) if part(test)[i] and pd.notna(fwd.iloc[i])]
        out[f'fit {fit}'] = dict(threshold=best[0], fit_excess=best[1], fit_n=best[2], test=test, test_n=len(s),
                                 test_excess=float(fwd.iloc[s].mean() - base_test) if s else None)
    return out


def study(funds, local):
    funds = funds.sort_index()
    level = cb.global_index(funds)
    net_usd, n_usd = cb.breadth(funds)
    loc = local.sort_index().reindex(level.index).ffill(limit=5)
    net_loc, n_loc = cb.breadth(loc)
    usd = measure(level, net_usd)
    lcl = measure(level, net_loc)
    r = dict(usd=usd, local=lcl, oos=out_of_sample(level, net_usd),
             latest=dict(date=level.index[-1].date().isoformat(), usd=round(float(net_usd.iloc[-1]), 3),
                         local=None if pd.isna(net_loc.iloc[-1]) else round(float(net_loc.iloc[-1]), 3),
                         usd_countries=int(n_usd.iloc[-1]), local_countries=int(n_loc.iloc[-1])),
             local_by_year={str(y): int(v) for y, v in n_loc.groupby(n_loc.index.year).max().items()})
    h = usd.get('halves') or {}
    r['checks'] = dict(
        halves=bool(len(h) == 2 and all(v['mean'] is not None and v['d10_mean'] is not None and v['mean'] > v['d10_mean']
                                        for v in h.values())),
        permutation=bool(usd.get('p_d10') is not None and usd['p_d10'] <= P_PASS),
        local=bool(lcl.get('mean') is not None and lcl['mean'] > lcl['d10_mean']))
    r['passes'] = all(r['checks'].values())
    return r


def report(r):
    p = lambda x: '–' if x is None else f'{100 * x:+.1f}%'
    q = lambda x: '–' if x is None else f'{100 * x:.0f}%'
    f = lambda x: '–' if x is None else f'{x:.3f}'
    L = ['# Global breadth signal, measured better (v2)', '', 'Fixed before the run (country_breadth_v2.py). Research only.', '',
         f"Latest {r['latest']['date']}: net breadth {p(r['latest']['usd'])} on {r['latest']['usd_countries']} USD funds, "
         f"{p(r['latest']['local'])} on {r['latest']['local_countries']} local indices.", '',
         f'Outcome: GLOBAL return over {H} sessions (three months). D10 = days with GLOBAL 10%+ below its 252-session high and no signal.', '',
         '| Breadth | signals | mean | all days | D10 days | p vs all days | p vs D10 | up | D10 up | worst in 3 m | D10 worst | fell 10%+ | D10 fell 10%+ |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key, name in (('usd', 'USD funds (judged)'), ('local', 'Local indices')):
        v = r[key]
        if not v.get('n'):
            L.append(f'| {name} | 0 |' + ' – |' * 11)
            continue
        L.append(f"| {name} | {v['n']} | {p(v['mean'])} | {p(v['all_mean'])} | {p(v['d10_mean'])} | {f(v['p_all'])} | "
                 f"{f(v['p_d10'])} | {q(v['up'])} | {q(v['d10_up'])} | {p(v['worst'])} | {p(v['d10_worst'])} | "
                 f"{q(v['worst_10'])} | {q(v['d10_worst_10'])} |")
    u = r['usd']
    if u.get('halves'):
        L += ['', 'USD funds by half: ' + '; '.join(f"{k}: {v['n']} signals, {p(v['mean'])} vs D10 {p(v['d10_mean'])}"
                                                   for k, v in u['halves'].items()) + '.',
              f"D10 days: {u['d10_days']}. Signal dates (USD): {', '.join(u['dates'])}.",
              f"Signal dates (local): {', '.join(r['local'].get('dates') or [])}."]
    L += ['', '## Threshold chosen in one half, scored in the other', '']
    for k, v in r['oos'].items():
        L.append(f"- {k}: " + ('no threshold with 4 signals' if v is None else
                              f"best {100 * v['threshold']:.0f}% ({v['fit_n']} signals, {p(v['fit_excess'])} over all days); "
                              f"in {v['test']}: {v['test_n']} signals, {p(v['test_excess'])}"))
    L += ['', f"Checks: {', '.join(f'{k} {chr(10003) if v else chr(10007)}' for k, v in r['checks'].items())} -> "
              f"**{'PASSES' if r['passes'] else 'NOT CONFIRMED'}**", '',
          f"Local indices counted by year (max): {r['local_by_year']}.",
          'Limits: country funds and Yahoo price indices, not MSCI; GLOBAL is a 60/40 stand-in for MSCI ACWI.']
    return '\n'.join(L) + '\n'


def main():
    import yfinance as yf
    funds = yf.download([cb.US, *cb.COUNTRIES], start=cb.START, auto_adjust=True, progress=False, threads=True)['Close']
    local = yf.download(list(LOCAL), start=cb.START, auto_adjust=True, progress=False, threads=True)['Close']
    funds = funds.dropna(axis=1, how='all').where(lambda x: x > 0)
    local = local.dropna(axis=1, how='all').where(lambda x: x > 0)
    r = study(funds, local)
    r['tickers'] = dict(funds=sorted(funds.columns), local=sorted(local.columns))
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
