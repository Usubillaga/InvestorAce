"""Monthly absolute (time-series) momentum, the trend rule with the most academic support (Moskowitz, Ooi and
Pedersen 2012; Faber's 10-month moving average), tested at the user's request on 29 Nov 2026.

Rules, fixed before the run, checked on the last trading day of each month and held from the next day:
  tsmom12   hold the asset if its 12-month total return beats the 13-week T-bill over the same 12 months, else cash;
  sma10     hold the asset if its month-end close is above its 10-month average of month-end closes, else cash.
Cash earns the T-bill rate; 0.1% per switch. Assets: the 30 of light_ct_backtest.py, each alone, and a diversified
basket (SPY, EFA, EEM, TLT, GLD, a fifth each, rebalanced monthly, each sleeve with its own signal), where trend rules
are usually strongest. Judged like every rule here: CAGR against buy and hold in 2000-2009, 2010-2019 and 2020-now and
from 20 quarterly start dates in 2000-2004; max drawdown and return per unit of drawdown are shown because that is
what trend rules are for. Research only.
"""
import json
import statistics
from pathlib import Path

import pandas as pd

import light_ct_backtest as lc

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'tsmom.json'
OUT_MD = ROOT / 'backtests' / 'tsmom.md'
BASKET = ('SPY', 'EFA', 'EEM', 'TLT', 'GLD')
RULES = ('buy_hold', 'tsmom12', 'sma10')
COST = 0.001


def month_ends(c):
    return c.groupby([c.index.year, c.index.month]).tail(1)


def positions(c, cash_daily, rule):
    """Daily 0/1 position: decided at each month-end close, held from the next session."""
    if rule == 'buy_hold':
        return pd.Series(1., index=c.index)
    me = month_ends(c)
    if rule == 'tsmom12':
        growth = (1 + cash_daily.reindex(c.index).ffill().fillna(0.)).cumprod()
        g_me = growth.reindex(me.index)
        sig = (me / me.shift(12) - 1) > (g_me / g_me.shift(12) - 1)
        sig[me.shift(12).isna()] = True          # no history yet: hold, like buy and hold
    else:
        avg = me.rolling(10).mean()
        sig = (me > avg) | avg.isna()
    return sig.astype(float).reindex(c.index).ffill().fillna(1.)


def equity(c, cash_daily, pos):
    ret = c.pct_change().fillna(0.)
    held = pos.shift().fillna(1.)
    cash = cash_daily.reindex(c.index).ffill().fillna(0.)
    daily = held * ret + (1 - held) * cash - pos.diff().abs().fillna(0.) * COST
    return (1 + daily).cumprod()


def basket_equity(closes, cash_daily, rule):
    """Equal fifths rebalanced at each month end (no cost for the rebalance), each sleeve with its own signal."""
    idx = closes.dropna().index
    sleeves = []
    for s in BASKET:
        c = closes[s].reindex(idx)
        sleeves.append(equity(c, cash_daily, positions(c, cash_daily, rule)).pct_change().fillna(0.))
    daily = pd.concat(sleeves, axis=1).mean(axis=1)
    return (1 + daily).cumprod()


def stats(eq, starts):
    out = dict(cagr=lc.cagr(eq), maxdd=lc.maxdd(eq))
    out['mar'] = out['cagr'] / -out['maxdd'] if out['cagr'] is not None and out['maxdd'] < 0 else None
    out['periods'] = {name: lc.cagr(eq[(eq.index >= lo) & (eq.index <= hi)]) for name, lo, hi in lc.PERIODS}
    out['period_dd'] = {name: lc.maxdd(eq[(eq.index >= lo) & (eq.index <= hi)])
                        if len(eq[(eq.index >= lo) & (eq.index <= hi)]) > 1 else None for name, lo, hi in lc.PERIODS}
    out['starts'] = [lc.cagr(eq[eq.index >= s]) for s in starts]
    return out


def verdict(r, rule):
    """Passes the user's rule: beats buy and hold in all 3 periods and from 15+ of 20 starts."""
    bh, x = r['buy_hold'], r[rule]
    periods = all(x['periods'][p] is not None and bh['periods'][p] is not None and x['periods'][p] > bh['periods'][p]
                  for p in x['periods'])
    starts = sum(a is not None and b is not None and a > b for a, b in zip(x['starts'], bh['starts']))
    return dict(periods=periods, starts=starts, passes=periods and starts >= 15,
                lower_dd=x['maxdd'] > bh['maxdd'], better_mar=(x['mar'] or 0) > (bh['mar'] or 0))


def study(frames, cash_daily):
    starts = [str(d.date()) for d in pd.date_range('2000-01-01', '2004-12-31', freq='QS')][:20]
    assets = {}
    for sym, c in frames.items():
        c = c.dropna()
        if len(c) < 600:
            continue
        assets[sym] = {rule: stats(equity(c, cash_daily, positions(c, cash_daily, rule)), starts) for rule in RULES}
        for rule in RULES[1:]:
            assets[sym][rule]['verdict'] = verdict(assets[sym], rule)
    basket = None
    if all(s in frames for s in BASKET):
        closes = pd.DataFrame({s: frames[s] for s in BASKET})
        basket = {rule: stats(basket_equity(closes, cash_daily, rule), starts) for rule in RULES}
        for rule in RULES[1:]:
            basket[rule]['verdict'] = verdict(basket, rule)
    summary = {}
    for rule in RULES[1:]:
        v = [a[rule]['verdict'] for a in assets.values()]
        summary[rule] = dict(assets=len(v), passes=sum(x['passes'] for x in v), all_periods=sum(x['periods'] for x in v),
                             starts_15=sum(x['starts'] >= 15 for x in v), lower_dd=sum(x['lower_dd'] for x in v),
                             better_mar=sum(x['better_mar'] for x in v))
    for rule in RULES:
        summary.setdefault(rule, {}).update(
            median_cagr=statistics.median(a[rule]['cagr'] for a in assets.values()),
            median_maxdd=statistics.median(a[rule]['maxdd'] for a in assets.values()))
    return dict(schema='tsmom-v1', assets=assets, basket=basket, summary=summary)


def _p(x, d=1):
    return '—' if x is None else f'{100 * x:+.{d}f}%'


def report(r):
    s = r['summary']
    lines = ['# Monthly absolute momentum (12-month vs T-bill) and the 10-month average', '',
             'Checked at each month end, held from the next day; cash at the T-bill rate; 0.1% per switch. '
             "Passes the user's rule only by beating buy and hold in 2000-2009, 2010-2019 and 2020-now and from "
             '15+ of 20 start dates (2000-2004).', '',
             '## 30 assets, each alone', '',
             '| Rule | Median CAGR | Median max drawdown | Passes | All 3 periods | 15+ of 20 starts | '
             'Lower max drawdown | Better CAGR per drawdown |', '|---|---:|---:|---:|---:|---:|---:|---:|']
    for rule, label in (('buy_hold', 'Buy and hold'), ('tsmom12', '12-month momentum vs T-bill'),
                        ('sma10', 'Above the 10-month average')):
        c = s[rule]
        extra = (f"{c['passes']}/{c['assets']} | {c['all_periods']}/{c['assets']} | {c['starts_15']}/{c['assets']} | "
                 f"{c['lower_dd']}/{c['assets']} | {c['better_mar']}/{c['assets']} |") if 'passes' in c else '— | — | — | — | — |'
        lines.append(f"| {label} | {_p(c['median_cagr'], 2)} | {_p(c['median_maxdd'])} | {extra}")
    b = r.get('basket')
    if b:
        lines += ['', '## Diversified basket (SPY, EFA, EEM, TLT, GLD, a fifth each)', '',
                  '| Rule | CAGR | Max drawdown | 2000-2009 | 2010-2019 | 2020-now | Max DD 2000-09 / 10-19 / 20-now | '
                  'Starts beaten | Passes |', '|---|---:|---:|---:|---:|---:|---|---:|---:|']
        for rule, label in (('buy_hold', 'Buy and hold'), ('tsmom12', '12-month momentum'), ('sma10', '10-month average')):
            c = b[rule]
            v = c.get('verdict')
            lines.append(f"| {label} | {_p(c['cagr'], 2)} | {_p(c['maxdd'])} | "
                         + ' | '.join(_p(c['periods'][p], 2) for p in c['periods']) + ' | '
                         + ' / '.join(_p(c['period_dd'][p]) for p in c['period_dd'])
                         + f" | {'—' if not v else str(v['starts']) + '/20'} | {'—' if not v else ('yes' if v['passes'] else 'no')} |")
    lines += ['', '## Per asset (CAGR / max drawdown)', '', '| Asset | Buy and hold | 12-month momentum | 10-month average | '
              'Momentum: periods won, starts |', '|---|---|---|---|---|']
    for sym, a in r['assets'].items():
        v = a['tsmom12']['verdict']
        lines.append(f"| {sym} | " + ' | '.join(f"{_p(a[k]['cagr'])} / {_p(a[k]['maxdd'])}" for k in RULES)
                     + f" | {'all 3' if v['periods'] else 'not all'}, {v['starts']}/20 |")
    return '\n'.join(lines) + '\n'


def main():
    import yfinance as yf
    raw = yf.download(list(lc.ASSETS) + ['^IRX'], start='1993-01-01', auto_adjust=True, progress=False,
                      threads=True, group_by='ticker')
    cash = (raw['^IRX']['Close'] / 100 / 252).dropna()
    frames = {s: raw[s]['Close'] for s in lc.ASSETS if s in raw.columns.get_level_values(0)}
    r = study(frames, cash)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=lambda o: o.item()) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
