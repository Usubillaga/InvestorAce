"""Backtest of the TradingView indicator "Light Change Tendency" v4.0 (the user's script, reviewed 29 Nov 2026).

The indicator marks an EMA 9/21 cross and scores it 0-3 in the direction of the change: price vs SMA 200, SMA 50 vs
SMA 200, ADX 14 >= 20 (HIGH 3, MEDIUM 2, LOW 0-1). Its author tested 6 assets and found that only BEARISH tiers
separate outcomes. This replicates the logic on daily bars of 30 assets and asks two questions the indicator's own
table cannot answer:

1. Event study: is the 20-day return after a bearish MEDIUM/HIGH change lower than after an ordinary day IN THE SAME
   REGIME (below the SMA 200 with SMA 50 < SMA 200)? A bearish HIGH change can only happen in that regime, so a
   comparison with "any bar" mixes the regime with the cross.
2. Trading test (long only, daily close, 0.1% per switch, cash earns the 13-week T-bill): hold the asset and go to
   cash after a bearish MEDIUM/HIGH change, back in at the next bullish EMA cross; against buy and hold and against
   the regime rule alone (in cash below the SMA 200). Each period 2000-2009, 2010-2019, 2020-now and 20 start dates.
Research only; nothing here changes an account.
"""
import json
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'light_ct.json'
OUT_MD = ROOT / 'backtests' / 'light_ct.md'
ASSETS = ('SPY', 'QQQ', 'IWM', 'DIA', 'EFA', 'EEM', 'GLD', 'TLT', 'XLK', 'XLF', 'XLE', 'XLV', 'XLY', 'XLP', 'XLI',
          'XLU', 'XLB', 'AAPL', 'MSFT', 'JPM', 'XOM', 'JNJ', 'PG', 'KO', 'WMT', 'AMZN', 'NVDA', 'INTC', 'CSCO', 'IBM')
AUTHOR = ('SPY', 'QQQ', 'IWM', 'GLD', 'AAPL', 'JPM')      # the 6 assets of the indicator's own test
FWD, COST = 20, 0.001
PERIODS = (('2000-2009', '2000-01-01', '2009-12-31'), ('2010-2019', '2010-01-01', '2019-12-31'),
           ('2020-now', '2020-01-01', '2100-01-01'))


def rma(x, n):
    return x.ewm(alpha=1 / n, adjust=False).mean()


def indicators(h, l, c):
    """EMA 9/21, SMA 50/200 and ADX 14 as Pine's ta.ema / ta.sma / ta.dmi(14, 14)."""
    ef, es = c.ewm(span=9, adjust=False).mean(), c.ewm(span=21, adjust=False).mean()
    up, dn = h.diff(), -l.diff()
    plus = pd.Series(np.where((up > dn) & (up > 0), up, 0.), index=c.index)
    minus = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.), index=c.index)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = rma(tr, 14)
    pdi, mdi = 100 * rma(plus, 14) / atr, 100 * rma(minus, 14) / atr
    adx = rma(100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan), 14)
    return dict(ef=ef, es=es, s50=c.rolling(50).mean(), s200=c.rolling(200).mean(), adx=adx, pdi=pdi, mdi=mdi)


def signals(h, l, c, adx_min=20):
    """DataFrame: up/dn cross flags, bull and bear score, regime flags."""
    i = indicators(h, l, c)
    upx = (i['ef'] > i['es']) & (i['ef'].shift() <= i['es'].shift())
    dnx = (i['ef'] < i['es']) & (i['ef'].shift() >= i['es'].shift())
    ok = i['s200'].notna()
    reg_up, lt_up = ok & (c >= i['s200']), ok & (i['s50'] >= i['s200'])
    strong = i['adx'] >= adx_min
    b = reg_up.astype(int) + lt_up.astype(int) + strong.astype(int)
    d = (ok & ~reg_up).astype(int) + (ok & ~lt_up).astype(int) + strong.astype(int)
    tier = lambda s: np.where(s >= 3, 'HIGH', np.where(s == 2, 'MEDIUM', 'LOW'))
    # variant for v4.1: the ADX point only when the directional index agrees with the change (DI- > DI+ for bearish)
    d_di = (ok & ~reg_up).astype(int) + (ok & ~lt_up).astype(int) + (strong & (i['mdi'] > i['pdi'])).astype(int)
    b_di = reg_up.astype(int) + lt_up.astype(int) + (strong & (i['pdi'] > i['mdi'])).astype(int)
    return pd.DataFrame(dict(upx=upx & ok, dnx=dnx & ok, up_tier=tier(b), dn_tier=tier(d),
                             up_tier_di=tier(b_di), dn_tier_di=tier(d_di),
                             bear_regime=ok & ~reg_up & ~lt_up, below200=ok & ~reg_up), index=c.index)


def event_study(c, sig):
    fwd = c.shift(-FWD) / c - 1
    base, regime = fwd.mean(), fwd[sig['bear_regime']].mean()
    num = lambda x: None if x is None or x != x else float(x)
    out = dict(any_bar=num(base), bear_regime_bar=num(regime))
    for side, flag, col in (('bull', 'upx', 'up_tier'), ('bear', 'dnx', 'dn_tier'),
                            ('bullDI', 'upx', 'up_tier_di'), ('bearDI', 'dnx', 'dn_tier_di')):
        for t in ('HIGH', 'MEDIUM', 'LOW'):
            r = fwd[sig[flag] & (sig[col] == t)].dropna()
            out[f'{side}_{t}'] = dict(n=int(len(r)), mean=num(r.mean()) if len(r) else None)
    return out


def strategies(c, sig, cash):
    """Daily equity of buy and hold, the regime rule and the Light CT exit (position decided at the close, held
    from the next session; 0.1% per switch)."""
    ret = c.pct_change().fillna(0.)
    pos_ct, inside = [], True
    for up, dn, t in zip(sig['upx'], sig['dnx'], sig['dn_tier']):
        if dn and t in ('HIGH', 'MEDIUM'):
            inside = False
        elif up:
            inside = True
        pos_ct.append(1. if inside else 0.)
    pos = dict(buy_hold=pd.Series(1., index=c.index), regime=(~sig['below200']).astype(float),
               light_ct=pd.Series(pos_ct, index=c.index))
    out = {}
    for name, p in pos.items():
        held = p.shift().fillna(1.)
        daily = held * ret + (1 - held) * cash.reindex(c.index).ffill().fillna(0.) - p.diff().abs().fillna(0.) * COST
        out[name] = (1 + daily).cumprod()
    return out


OOS = '2010-01-01'        # candle variants: fixed before the run (1993-2009 for design), judged only from here on
CANDLE_WINDOW = 3


def candle_exits(o, h, l, c, sig, kind):
    """Exit days of the pre-registered candle variants (user's request, 29 Nov 2026): after a bearish MEDIUM/HIGH
    change, exit at the close of the first of the next CANDLE_WINDOW bars (the cross bar included) that confirms:
    'engulf' a bearish engulfing candle, 'low' a close below the cross bar's low, 'body' a red body over 1.5 ATR 14,
    'any' any of the three. Returns a boolean Series."""
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = rma(tr, 14)
    engulf = (c < o) & (c.shift() > o.shift()) & (o >= c.shift()) & (c <= o.shift())
    body = (o - c) > 1.5 * atr
    trig = sig['dnx'] & sig['dn_tier'].isin(['HIGH', 'MEDIUM'])
    out = pd.Series(False, index=c.index)
    pos = np.flatnonzero(trig.to_numpy())
    for i in pos:
        for j in range(i, min(i + CANDLE_WINDOW, len(c))):
            ok = dict(engulf=engulf.iat[j], low=j > i and c.iat[j] < l.iat[i], body=body.iat[j])
            hit = any(ok.values()) if kind == 'any' else ok[kind]
            if hit:
                out.iat[j] = True
                break
    return out


PIVOT = 10                # the indicator's pivot length
STOCKS = ('AAPL', 'MSFT', 'JPM', 'XOM', 'JNJ', 'PG', 'KO', 'WMT', 'AMZN', 'NVDA', 'INTC', 'CSCO', 'IBM')


def confirmed_pivots(x, find_low=True, n=PIVOT):
    """Series of the last pivot value known on each day (a pivot at k is known at k + n, as ta.pivotlow/high),
    and of the one before it."""
    roll = x.rolling(2 * n + 1, center=True)
    piv = (x == (roll.min() if find_low else roll.max()))
    vals = x.where(piv).shift(n)                     # value appears on the day it is confirmed
    last = vals.ffill()
    prev = vals.dropna().shift().reindex(x.index).ffill()
    return last, prev


def structure_exits(o, h, l, c, v, sig, kind):
    """Pre-registered volume and structure filters (user's request, 29 Nov 2026), on a bearish MEDIUM/HIGH change:
    'volume' a day with volume over 1.5x its 20-day mean within the cross day and the next 2;
    'support' a close below the last confirmed pivot low within the cross day and the next 4;
    'lowerhigh' the last confirmed pivot high below the one before it on the cross day."""
    trig = sig['dnx'] & sig['dn_tier'].isin(['HIGH', 'MEDIUM'])
    out = pd.Series(False, index=c.index)
    vmean = v.rolling(20).mean().shift()
    pl, _ = confirmed_pivots(l, True)
    ph, ph_prev = confirmed_pivots(h, False)
    for i in np.flatnonzero(trig.to_numpy()):
        if kind == 'lowerhigh':
            if ph.iat[i] == ph.iat[i] and ph_prev.iat[i] == ph_prev.iat[i] and ph.iat[i] < ph_prev.iat[i]:
                out.iat[i] = True
            continue
        span = 3 if kind == 'volume' else 5
        for j in range(i, min(i + span, len(c))):
            hit = (v.iat[j] > 1.5 * vmean.iat[j]) if kind == 'volume' else (c.iat[j] < pl.iat[j])
            if hit:
                out.iat[j] = True
                break
    return out


def rule_equity(c, exits, entries, cash):
    """Long-only equity: out after an exit day, back in after an entry day (decided at the close)."""
    ret = c.pct_change().fillna(0.)
    p, inside = [], True
    for x, e in zip(exits, entries):
        if x:
            inside = False
        elif e:
            inside = True
        p.append(1. if inside else 0.)
    p = pd.Series(p, index=c.index)
    held = p.shift().fillna(1.)
    daily = held * ret + (1 - held) * cash.reindex(c.index).ffill().fillna(0.) - p.diff().abs().fillna(0.) * COST
    return (1 + daily).cumprod()


def weekly(f):
    w = f.resample('W-FRI').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    return w


def candle_study(frames, cash):
    """Out-of-sample (2010-now) CAGR per asset: buy and hold, v4.0 exit, the candle variants and weekly bars."""
    rows = {}
    for sym, f in frames.items():
        f = f.dropna()
        if len(f) < 600 or 'Open' not in f:
            continue
        o, h, l, c = f['Open'], f['High'], f['Low'], f['Close']
        sig = signals(h, l, c)
        v40 = sig['dnx'] & sig['dn_tier'].isin(['HIGH', 'MEDIUM'])
        eq = dict(buy_hold=(1 + c.pct_change().fillna(0.)).cumprod(), v40=rule_equity(c, v40, sig['upx'], cash))
        for kind in ('engulf', 'low', 'body', 'any'):
            eq[kind] = rule_equity(c, candle_exits(o, h, l, c, sig, kind), sig['upx'], cash)
        if 'Volume' in f and f['Volume'].sum() > 0:
            eq['volume'] = rule_equity(c, structure_exits(o, h, l, c, f['Volume'], sig, 'volume'), sig['upx'], cash)
        for kind in ('support', 'lowerhigh'):
            eq[kind] = rule_equity(c, structure_exits(o, h, l, c, f.get('Volume', c * 0), sig, kind), sig['upx'], cash)
        w = weekly(f)
        if len(w) > 260:
            ws = signals(w['High'], w['Low'], w['Close'])
            wexit = (ws['dnx'] & ws['dn_tier'].isin(['HIGH', 'MEDIUM'])).reindex(c.index).fillna(False)
            went = ws['upx'].reindex(c.index).fillna(False)
            eq['weekly'] = rule_equity(c, wexit.astype(bool), went.astype(bool), cash)
        rows[sym] = {k: dict(oos=cagr(v[v.index >= OOS]), design=cagr(v[v.index < OOS]), maxdd_oos=maxdd(v[v.index >= OOS]))
                     for k, v in eq.items()}
    variants = ('v40', 'engulf', 'low', 'body', 'any', 'weekly', 'volume', 'support', 'lowerhigh')
    summary = {}
    for k in variants:
        got = [r for r in rows.values() if k in r and None not in (r[k]['oos'], r['buy_hold']['oos'], r['v40']['oos'])]
        summary[k] = dict(assets=len(got),
                          beats_bh_oos=sum(r[k]['oos'] > r['buy_hold']['oos'] for r in got),
                          stocks=sum(1 for s_, r in rows.items() if r in got and s_ in STOCKS),
                          beats_bh_oos_stocks=sum(r[k]['oos'] > r['buy_hold']['oos'] for s_, r in rows.items()
                                                  if r in got and s_ in STOCKS),
                          beats_v40_oos=sum(r[k]['oos'] > r['v40']['oos'] for r in got) if k != 'v40' else None,
                          median_oos=statistics.median(r[k]['oos'] for r in got) if got else None,
                          median_design=statistics.median(r[k]['design'] for r in got if r[k]['design'] is not None)
                          if got else None,
                          median_dd_oos=statistics.median(r[k]['maxdd_oos'] for r in got) if got else None)
    bh = [r['buy_hold'] for r in rows.values() if r['buy_hold']['oos'] is not None]
    summary['buy_hold'] = dict(median_oos=statistics.median(x['oos'] for x in bh) if bh else None,
                               median_dd_oos=statistics.median(x['maxdd_oos'] for x in bh) if bh else None)
    return dict(assets=rows, summary=summary)


def cagr(eq):
    if len(eq) < 2:
        return None
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    return float((eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1) if years > 0.5 else None


def maxdd(eq):
    return float((eq / eq.cummax() - 1).min())


def trading_study(eqs, starts):
    res = dict(full={k: dict(cagr=cagr(v), maxdd=maxdd(v)) for k, v in eqs.items()})
    res['periods'] = {name: {k: cagr(v[(v.index >= lo) & (v.index <= hi)]) for k, v in eqs.items()}
                      for name, lo, hi in PERIODS}
    res['starts'] = [{k: cagr(v[v.index >= s]) for k, v in eqs.items()} for s in starts]
    return res


def study(frames, cash):
    per, trade = {}, {}
    starts = [str(d.date()) for d in pd.date_range('2000-01-01', '2004-12-31', freq='QS')][:20]
    for sym, f in frames.items():
        f = f.dropna()
        if len(f) < 600:
            continue
        sig = signals(f['High'], f['Low'], f['Close'])
        per[sym] = event_study(f['Close'], sig)
        trade[sym] = trading_study(strategies(f['Close'], sig, cash), starts)
    return dict(schema='light-ct-v1', assets=per, trading=trade, summary=summarize(per, trade),
                candles=candle_study(frames, cash))


def summarize(per, trade):
    s = {}
    for key in ('bear_HIGH', 'bear_MEDIUM', 'bear_LOW', 'bull_HIGH', 'bull_MEDIUM', 'bull_LOW',
                'bearDI_HIGH', 'bearDI_MEDIUM', 'bullDI_HIGH', 'bullDI_MEDIUM'):
        rows = [(v[key]['mean'], v['any_bar'], v['bear_regime_bar']) for v in per.values()
                if None not in (v[key]['mean'], v['any_bar'], v['bear_regime_bar'])]
        s[key] = dict(assets=len(rows), n=sum(per[a][key]['n'] for a in per),
                      vs_any_below=sum(m < a for m, a, _ in rows),
                      vs_regime_below=sum(m < r for m, _, r in rows),
                      mean_edge_any=statistics.fmean(m - a for m, a, _ in rows) if rows else None,
                      mean_edge_regime=statistics.fmean(m - r for m, _, r in rows) if rows else None)
    beats = {k: dict(full=0, periods=0, starts=0) for k in ('light_ct', 'regime')}
    for t in trade.values():
        bh = t['full']['buy_hold']['cagr']
        for k in beats:
            beats[k]['full'] += t['full'][k]['cagr'] > bh
            beats[k]['periods'] += all(p[k] is not None and p['buy_hold'] is not None and p[k] > p['buy_hold']
                                       for p in t['periods'].values())
            beats[k]['starts'] += sum(x[k] is not None and x['buy_hold'] is not None and x[k] > x['buy_hold']
                                      for x in t['starts']) >= 15
    s['trading'] = dict(assets=len(trade), beats=beats,
                        median_cagr={k: statistics.median(t['full'][k]['cagr'] for t in trade.values())
                                     for k in ('buy_hold', 'regime', 'light_ct')},
                        median_maxdd={k: statistics.median(t['full'][k]['maxdd'] for t in trade.values())
                                      for k in ('buy_hold', 'regime', 'light_ct')})
    return s


def _p(x, d=2):
    return '—' if x is None else f'{100 * x:+.{d}f}%'


def report(r):
    s = r['summary']
    lines = ['# Light Change Tendency v4.0: backtest on 30 assets', '',
             'Event study: 20-day return after each signal minus the mean of (a) any day and (b) days in the bearish '
             'regime (below SMA 200 and SMA 50 < SMA 200). "Below" counts assets where the signal was worse.', '',
             '| Signal | Assets | Signals | Below any day | Mean edge vs any day | Below bear-regime day | '
             'Mean edge vs bear-regime day |', '|---|---:|---:|---:|---:|---:|---:|']
    for k in ('bear_HIGH', 'bear_MEDIUM', 'bear_LOW', 'bull_HIGH', 'bull_MEDIUM', 'bull_LOW',
              'bearDI_HIGH', 'bearDI_MEDIUM', 'bullDI_HIGH', 'bullDI_MEDIUM'):
        c = s[k]
        lines.append(f"| {k.replace('_', ' ')} | {c['assets']} | {c['n']} | {c['vs_any_below']}/{c['assets']} | "
                     f"{_p(c['mean_edge_any'])} | {c['vs_regime_below']}/{c['assets']} | {_p(c['mean_edge_regime'])} |")
    t = s['trading']
    lines += ['', '## Trading test (long only, 0.1% per switch, cash at the T-bill rate)', '',
              '| Rule | Median CAGR | Median max drawdown | Beats buy and hold (full) | In all 3 periods | From 15+ of 20 starts |',
              '|---|---:|---:|---:|---:|---:|']
    for k, label in (('buy_hold', 'Buy and hold'), ('regime', 'Cash below SMA 200'),
                     ('light_ct', 'Light CT: out on bearish MEDIUM/HIGH, in on bullish cross')):
        b = t['beats'].get(k)
        lines.append(f"| {label} | {_p(t['median_cagr'][k])} | {_p(t['median_maxdd'][k], 1)} | "
                     + (f"{b['full']}/{t['assets']} | {b['periods']}/{t['assets']} | {b['starts']}/{t['assets']} |"
                        if b else '— | — | — |'))
    cs = r.get('candles', {}).get('summary')
    if cs:
        bh = cs['buy_hold']
        lines += ['', '## Candle confirmation and weekly bars (fixed in advance; judged on 2010-now only)', '',
                  f"Buy and hold 2010-now: median CAGR {_p(bh['median_oos'])}, median max drawdown "
                  f"{_p(bh['median_dd_oos'], 1) if bh['median_dd_oos'] is not None else '—'}.", '',
                  '| Exit rule | Assets | Median CAGR 1993-2009 | Median CAGR 2010-now | Median max DD 2010-now | '
                  'Beats buy and hold 2010-now | of them single stocks | Beats v4.0 exit 2010-now |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|']
        names = dict(v40='v4.0: bearish MEDIUM/HIGH change', engulf='+ bearish engulfing within 3 bars',
                     low='+ close below the cross-bar low within 3 bars', body='+ red body > 1.5 ATR within 3 bars',
                     any='+ any of the three', weekly='v4.0 logic on weekly bars',
                     volume='+ volume > 1.5x 20-day mean within 3 days',
                     support='+ close below the last pivot low within 5 days',
                     lowerhigh='+ last pivot high below the previous one')
        for k, label in names.items():
            c = cs.get(k)
            if not c or not c['assets']:
                continue
            lines.append(f"| {label} | {c['assets']} | {_p(c['median_design'])} | {_p(c['median_oos'])} | "
                         f"{_p(c['median_dd_oos'], 1) if c['median_dd_oos'] is not None else '—'} | {c['beats_bh_oos']}/{c['assets']} | "
                         f"{c['beats_bh_oos_stocks']}/{c['stocks']} | "
                         f"{'—' if c['beats_v40_oos'] is None else str(c['beats_v40_oos']) + '/' + str(c['assets'])} |")
    lines += ['', '## Per asset (20-day mean after the signal vs any day; author\'s 6 assets marked *)', '',
              '| Asset | Any day | Bear-regime day | Bear HIGH (n) | Bear MEDIUM (n) | Bull HIGH (n) | CAGR B&H / regime / Light CT |',
              '|---|---:|---:|---:|---:|---:|---|']
    for sym, v in r['assets'].items():
        f = r['trading'][sym]['full']
        cell = lambda k: f"{_p(v[k]['mean'])} ({v[k]['n']})"
        lines.append(f"| {sym}{'*' if sym in AUTHOR else ''} | {_p(v['any_bar'])} | {_p(v['bear_regime_bar'])} | "
                     f"{cell('bear_HIGH')} | {cell('bear_MEDIUM')} | {cell('bull_HIGH')} | "
                     f"{_p(f['buy_hold']['cagr'], 1)} / {_p(f['regime']['cagr'], 1)} / {_p(f['light_ct']['cagr'], 1)} |")
    return '\n'.join(lines) + '\n'


def main():
    import yfinance as yf
    raw = yf.download(list(ASSETS) + ['^IRX'], start='1993-01-01', auto_adjust=True, progress=False,
                      threads=True, group_by='ticker')
    cash = (raw['^IRX']['Close'] / 100 / 252).dropna()
    frames = {s: raw[s][['Open', 'High', 'Low', 'Close', 'Volume']] for s in ASSETS if s in raw.columns.get_level_values(0)}
    r = study(frames, cash)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1, allow_nan=False, default=lambda o: o.item()) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
