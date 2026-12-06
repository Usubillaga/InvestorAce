"""Backtest of the technical trading rules on the InvestorAce universe.

What it can and cannot answer
-----------------------------
* It tests the TECHNICAL rules only. The InvestorAce label cannot be replayed:
  there is no history of labels, and using today's labels for past dates would
  look into the future. Every variant therefore trades the same universe without
  the label filter, so the variants differ only by the rule being tested.
* The universe is today's members, which were partly chosen for doing well
  (survivorship bias). This lifts all variants alike; compare variants with each
  other, not with the S&P 500.
* One five-year window is one market regime. Overlapping forward returns in the
  event study make naive t-statistics too optimistic, so none are reported.

Two parts:
1. Event study (the user's claims as stated): forward returns after a stock
   closes 30% or more above its 36-day average, and after breakouts above the
   prior high, split into breakouts that fail and those that hold.
2. Portfolio simulation: rules v1.5 (technical part) against variants that add
   the user's rules, with costs.

Runs in GitHub Actions (.github/workflows/backtest.yml), where Yahoo is reachable.
"""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'backtests'
YEARS = 5
HISTORY_YEARS = 14
WINDOWS = (('2014-01-01', '2018-01-01'), ('2018-01-01', '2022-01-01'), ('2022-01-01', None))
WARMUP = 260
COST = 0.001
CAPITAL = 10000.
RESISTANCE_SESSIONS, BREAKOUT_GAP = 60, 5
EXT_LIMIT = 0.30            # the user's "more than 30% above the 36-day average"
BASE_SESSIONS, BASE_MAX_RANGE, BREAK_VOLUME, POP_VOLUME = 10, 0.12, 1.5, 1.2
FAIL_WINDOW = 10            # a breakout fails if it closes 3% under the old high within 10 sessions
HORIZONS = (5, 21, 63)


# ---------------------------------------------------------------- indicators
def indicators(close, high, low, volume=None):
    """Per-symbol frame of the levels the rules use; every value uses data up to that close only."""
    out = pd.DataFrame({'close': close})
    out['sma36'] = close.rolling(36).mean()
    out['sma50'] = close.rolling(50).mean()
    out['sma200'] = close.rolling(200).mean()
    out['sma21'] = close.rolling(21).mean()
    out['ema21'] = close.ewm(span=21, adjust=False).mean()
    out['ema10'] = close.ewm(span=10, adjust=False).mean()          # Oliver Kell's 10/20 EMAs
    out['ema20'] = close.ewm(span=20, adjust=False).mean()
    out['base_high'] = close.shift(1).rolling(BASE_SESSIONS).max()   # Kell's base: the prior 10 closes
    out['base_low'] = close.shift(1).rolling(BASE_SESSIONS).min()
    out['vol_ratio'] = (volume / volume.shift(1).rolling(50).mean()) if volume is not None else np.nan
    prev = close.shift(1)
    tr = pd.concat([high - low, (high - prev).abs(), (low - prev).abs()], axis=1).max(axis=1)
    out['atr'] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    out['res'] = close.shift(BREAKOUT_GAP).rolling(RESISTANCE_SESSIONS).max()
    out['ext36'] = close / out['sma36'] - 1
    out['ext_atr'] = (close - out['ema21']) / out['atr']
    out['mad'] = out['sma21'] / out['sma200']
    above = close > out['res']
    out['prev_above'] = above.shift(1, fill_value=False)
    out['prev_below200'] = (close < out['sma200']).shift(1, fill_value=False)
    over = (close > out['ema10']) & (close > out['ema20'])
    out['ema_pop'] = over & ~over.shift(1, fill_value=False)        # Kell's wedge pop: back over both EMAs
    return out


# ---------------------------------------------------------------- event study
def _fwd(close, n):
    return close.shift(-n) / close - 1


def _drawdown_within(close, n):
    """Worst close in the next n sessions relative to today's close."""
    future = pd.concat([close.shift(-k) for k in range(1, n + 1)], axis=1)
    return future.min(axis=1) / close - 1


def event_study(frames, spx, start, end=None):
    rows = []
    spx_fwd = {n: _fwd(spx, n) for n in HORIZONS}
    for symbol, f in frames.items():
        d = f.loc[(f.index >= start) & ((f.index < end) if end is not None else True)].copy()
        if d.empty:
            continue
        for n in HORIZONS:
            d[f'fwd{n}'] = _fwd(f['close'], n).reindex(d.index)
            d[f'xs{n}'] = d[f'fwd{n}'] - spx_fwd[n].reindex(d.index)
        d['dd21'] = _drawdown_within(f['close'], 21).reindex(d.index)
        above = f['close'] > f['res']
        d['breakout'] = (above & ~above.shift(1, fill_value=False)).reindex(d.index)
        d['confirmed'] = (above & above.shift(1, fill_value=False)
                          & ~above.shift(2, fill_value=False)).reindex(d.index)
        lows = pd.concat([f['close'].shift(-k) for k in range(1, FAIL_WINDOW + 1)], axis=1).min(axis=1)
        d['failed'] = (lows < f['res'] * 0.97).reindex(d.index)
        d['near_res'] = ((f['close'] >= f['res'] * 0.97) & (f['close'] < f['res'])).reindex(d.index)
        d['uptrend'] = ((f['close'] > f['sma200']) & (f['close'] > f['sma50'])).reindex(d.index)
        d['symbol'] = symbol
        rows.append(d)
    data = pd.concat(rows).dropna(subset=['ext36', 'fwd63', 'sma200'])

    def summary(mask):
        s = data.loc[mask]
        out = dict(n=int(len(s)), stocks=int(s['symbol'].nunique()))
        for n in HORIZONS:
            out[f'fwd{n}_mean'] = _pct(s[f'fwd{n}'].mean())
            out[f'fwd{n}_median'] = _pct(s[f'fwd{n}'].median())
            out[f'xs{n}_mean'] = _pct(s[f'xs{n}'].mean())
        out['p_drop10_in_21'] = _pct((s['dd21'] <= -0.10).mean())
        out['p_negative_63'] = _pct((s['fwd63'] < 0).mean())
        return out

    bins = [(-1, 0), (0, .10), (.10, .20), (.20, .30), (.30, 10)]
    extension = {f'{int(lo * 100)}..{int(hi * 100) if hi < 10 else "+"}%': summary(
        (data['ext36'] > lo) & (data['ext36'] <= hi)) for lo, hi in bins}
    up = data['uptrend']
    breakouts = dict(
        all_uptrend_days=summary(up),
        breakout_day=summary(up & data['breakout']),
        breakout_failed=summary(up & data['breakout'] & data['failed']),
        breakout_held=summary(up & data['breakout'] & ~data['failed'].astype(bool)),
        confirmed_second_close=summary(up & data['confirmed']),
        just_under_resistance=summary(up & data['near_res']),
    )
    b = data.loc[up & data['breakout']]
    breakouts['failure_rate'] = _pct(b['failed'].mean()) if len(b) else None
    return dict(extension_36=extension, breakouts=breakouts)


def _pct(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(100 * float(x), 2)


# ---------------------------------------------------------------- portfolio simulation
BASE = 'base_v1_6'
VARIANTS = {
    'base_v1_6': dict(sell_failed_breakout=True),
    'base_v1_5': dict(),
    'no_buy_above_30pct_36d': dict(skip_extended=True),
    'sell_above_30pct_36d': dict(sell_extended=True),
    'wait_under_resistance': dict(skip_near_res=True),
    'two_closes_above_resistance': dict(confirm_breakout=True),
    'sell_failed_breakout': dict(sell_failed_breakout=True),
    'two_closes_and_sell_failed': dict(confirm_breakout=True, sell_failed_breakout=True),
    'wait_res_and_sell_failed': dict(skip_near_res=True, sell_failed_breakout=True),
    'kell_crossback_exit': dict(sell_failed_breakout=True, ema_crossback=True),
    'kell_base_n_break_entry': dict(sell_failed_breakout=True, base_break=True),
    'kell_wedge_pop_entry': dict(sell_failed_breakout=True, wedge_pop=True),
    'kell_full': dict(sell_failed_breakout=True, base_break=True, wedge_pop=True, ema_crossback=True),
    # A new entry right at the 200-day average can be sold by the TREND exit on the next small dip
    # (CNX on 16 Nov 2026: 0.5% above it). Require a buffer above the average before buying.
    'buffer_200d_1pct': dict(sell_failed_breakout=True, sma200_buffer=0.01),
    'buffer_200d_2pct': dict(sell_failed_breakout=True, sma200_buffer=0.02),
    'buffer_200d_3pct': dict(sell_failed_breakout=True, sma200_buffer=0.03),
    # CMCSA, 2-4 Dec 2026: bought 1.4% above the 200-day average, sold two sessions later on one close below it.
    # Entry buffers above fail (1/3 windows); these test a slower TREND exit instead (audit of 6 Dec 2026).
    'trend_exit_two_closes': dict(sell_failed_breakout=True, trend_exit_two_closes=True),
    'trend_exit_1pct_below': dict(sell_failed_breakout=True, trend_exit_buffer=0.01),
    # User's idea (18 Nov 2026): when the S&P 500 closes below its 200-day average, sell everything.
    'sell_all_in_correction': dict(sell_failed_breakout=True, exit_on_correction=True),
    # Breadth: share of the universe above its own 200-day average (live value on 18 Nov 2026: 33%).
    'sell_all_weak_breadth': dict(sell_failed_breakout=True, exit_breadth=0.40),
    'sell_all_correction_and_weak_breadth': dict(sell_failed_breakout=True, exit_on_correction=True,
                                                 exit_breadth=0.40, need_both=True),
    # User's request (21 Nov 2026): the account may also sell short. Technical shorts: close below the
    # 36/50/200-day averages, 0-3 ATR below the 21-day EMA, weakest first; 1% risk, 8% stop, at most 10%
    # of equity each and 40% in total, 2% a year borrow cost; covered above the 50-day average.
    'shorts_in_correction': dict(sell_failed_breakout=True, shorts=4, short_regime='correction'),
    'shorts_always': dict(sell_failed_breakout=True, shorts=4, short_regime='always'),
    # User's request (22 Nov 2026): GARCH volatility models, with EWMA as the simpler control (volatility.py).
    # Size: each new position weighs 12.5% x 30% / forecast volatility (12.5% is v1.6's size at an 8% stop,
    # 30% a typical stock volatility), at most 20%. Exposure: v1.6 sizes scaled by 15% / forecast S&P 500
    # volatility (at most 1), and no new buys while the invested share is at or above that scale.
    'garch_position_size': dict(sell_failed_breakout=True, vol_sizing='garch'),
    'ewma_position_size': dict(sell_failed_breakout=True, vol_sizing='ewma'),
    'garch_exposure': dict(sell_failed_breakout=True, vol_exposure='garch'),
    'ewma_exposure': dict(sell_failed_breakout=True, vol_exposure='ewma'),
    # User's request (23 Nov 2026, after NVDA's +28%): buy the oversold dip to sell the rebound. A sleeve on top
    # of v1.6, allowed in corrections too: three red closes and at least 3 ATR under the 21-day EMA; out at the
    # first close above the 10-day EMA, after 10 sessions, or at an 8% stop (close); 1% risk (12.5% of equity)
    # each, at most 3 at a time, most oversold first. rebound_backtest.py tests the same signal trade by trade.
    'rebound_sleeve': dict(sell_failed_breakout=True, rebound='all'),
    'rebound_sleeve_below_200d': dict(sell_failed_breakout=True, rebound='below'),
    'rebound_sleeve_no_stop': dict(sell_failed_breakout=True, rebound='all', rebound_stop=False),
}
REBOUND_SLOTS, REBOUND_STOP, REBOUND_HOLD, REBOUND_OVERSOLD = 3, 0.08, 10, 3.0
VOL_WEIGHT, VOL_TYPICAL, VOL_FLOOR, VOL_TARGET = 0.125, 0.30, 0.05, 0.15
SHORT_STOP, SHORT_SIZE, SHORT_TOTAL, BORROW = 0.08, 0.10, 0.40, 0.02


def portfolio_inputs(frames):
    """Prepare the same dated signals once for all rule variants."""
    close = pd.DataFrame({s: f['close'] for s, f in frames.items()})
    sma = pd.DataFrame({s: f['sma200'] for s, f in frames.items()})
    breadth = ((close > sma) & sma.notna()).sum(axis=1) / sma.notna().sum(axis=1).replace(0, np.nan)
    candidates, shorts, rows = {}, {}, {}
    for symbol, frame in frames.items():
        rows[symbol] = {}
        for row in frame.itertuples():
            rows[symbol][row.Index] = row
            if (row.close > row.sma36 and row.close > row.sma50 and row.close > row.sma200
                    and 0 <= row.ext_atr <= 3):
                candidates.setdefault(row.Index, []).append((symbol, row))
            if (row.close < row.sma36 and row.close < row.sma50 and row.close < row.sma200
                    and -3 <= row.ext_atr <= 0):
                shorts.setdefault(row.Index, []).append((symbol, row))
    return close, close.ffill(), breadth, candidates, rows, shorts


def simulate(frames, spx, sectors, start, end=None, prepared=None, trace=None, precise=False, **rule):
    """Daily decisions on close t, fills at close t+1 (the live system: last night's build, today's close)."""
    dates = spx.index[(spx.index >= start) & ((spx.index < end) if end is not None else True)]
    spx_sma = spx.rolling(200).mean()
    cash, pos, trades, curve, cooldown = CAPITAL, {}, [], [], {}
    close, marks, breadth, candidates, rows, short_cands = prepared or portfolio_inputs(frames)
    stock_vol = market_vol = None
    if rule.get('vol_sizing'):
        import volatility
        stock_vol = volatility.panel(rule['vol_sizing'], close)
    if rule.get('vol_exposure'):
        import volatility
        market_vol = volatility.series(rule['vol_exposure'], spx)
    short_pos = {}
    stale_sessions = {}
    reb_pos, reb_signal = {}, None
    weekly = rule.get('weekly_sleeve')
    weekly_fills = 0
    if rule.get('rebound'):
        ext = pd.DataFrame({s: f['ext_atr'] for s, f in frames.items()}).reindex(close.index)
        sma200 = pd.DataFrame({s: f['sma200'] for s, f in frames.items()}).reindex(close.index)
        red3 = ((close < close.shift(1)) & (close.shift(1) < close.shift(2)) & (close.shift(2) < close.shift(3)))
        reb_signal = red3 & (ext <= -REBOUND_OVERSOLD)
        if rule['rebound'] == 'below':
            reb_signal &= close < sma200
        reb_ext = ext
    for i, day in enumerate(dates):
        px = close.loc[day]
        for s, p in pos.items():
            p['stale'] = p.get('stale', 0) + 1 if pd.isna(px[s]) else 0
            if p['stale']:
                stale_sessions[s] = max(stale_sessions.get(s, 0), p['stale'])
        liability = sum(p['shares'] * marks.at[day, s] for s, p in short_pos.items())
        cash -= liability * BORROW / 252
        equity = (cash + sum(p['shares'] * marks.at[day, s] for s, p in pos.items()) - liability
                  + sum(p['shares'] * marks.at[day, s] for s, p in reb_pos.items()))
        curve.append((day, equity))
        if i == len(dates) - 1:
            break
        nxt = dates[i + 1]
        buying_cash = cash - CAPITAL * .03 - liability     # short proceeds are collateral, not buying power
        regime_up = spx.loc[day] > spx_sma.loc[day]
        stop = 0.08 if regime_up else 0.05
        sells = []
        for s, p in pos.items():
            f = rows[s][day]
            c = f.close
            if np.isnan(c):
                continue
            p['held'] += 1
            p['peak'] = max(p['peak'], c)
            e = p['entry']
            if p['held'] <= 15 and c >= e * 1.20:
                p['fast'] = True
            holding = p['fast'] and p['held'] <= 40
            floor = e * (1 - stop)
            if p['peak'] >= e * 1.10:
                floor = max(floor, e)
            if p['peak'] >= e * 1.20 and not holding:
                floor = max(floor, p['peak'] * 0.90)
            why = None
            weak = rule.get('exit_breadth') is not None and breadth.get(day, np.nan) < rule['exit_breadth']
            down = rule.get('exit_on_correction') and not regime_up
            if (down and weak) if rule.get('need_both') else (down or weak):
                why = 'MARKET_EXIT'
            elif c <= floor:
                why = 'STOP'
            elif rule.get('sell_extended') and f.ext36 > EXT_LIMIT:
                why = 'EXTENDED'
            elif holding:
                why = None
            elif (rule.get('sell_failed_breakout') and p.get('res') and p['held'] <= FAIL_WINDOW
                  and c < p['res'] * 0.97):
                why = 'FAILED_BREAKOUT'
            elif rule.get('ema_crossback') and c < f.ema10 and c < f.ema20:
                why = 'EMA_CROSSBACK'
            elif (c < f.sma200 * (1 - rule.get('trend_exit_buffer', 0.))
                  and (not rule.get('trend_exit_two_closes') or f.prev_below200)):
                why = 'TREND'
            elif c < f.sma50 and c < e:
                why = 'SMA50'
            elif p['held'] >= 252:
                why = 'MAX_HOLD'
            if why:
                sells.append((s, why))
        remaining = set(pos) - {s for s, _ in sells}
        slots = 8 - len(remaining) if regime_up else 0
        sector_count = {}
        for s in remaining:
            sector_count[sectors.get(s)] = sector_count.get(sectors.get(s), 0) + 1
        cands = []
        for s, f in candidates.get(day, ()):
            if s in pos or s in reb_pos or (s in cooldown and i - cooldown[s] <= 10):
                continue
            c = f.close
            if c < f.sma200 * (1 + rule.get('sma200_buffer', 0.)):
                continue
            if rule.get('skip_extended') and f.ext36 > EXT_LIMIT:
                continue
            res = f.res
            if rule.get('skip_near_res') and not np.isnan(res) and res * 0.97 <= c < res:
                continue
            if rule.get('confirm_breakout') and not np.isnan(res) and c > res and not f.prev_above:
                continue                       # first close above the old high: wait for a second one
            if rule.get('base_break') or rule.get('wedge_pop'):
                above_emas = c > f.ema10 and c > f.ema20
                vol = f.vol_ratio
                tight = f.base_high / f.base_low - 1 <= BASE_MAX_RANGE
                breaks = (rule.get('base_break') and above_emas and c > f.base_high and tight
                          and vol >= BREAK_VOLUME)
                pops = rule.get('wedge_pop') and f.ema_pop and vol >= POP_VOLUME
                if not (breaks or pops):
                    continue
            cands.append((-f.mad, s, c, res))
        planned = []
        scale = 1.
        if market_vol is not None:
            v = market_vol.get(day)
            scale = min(1., VOL_TARGET / v) if v is not None and np.isfinite(v) and v > 0 else 1.
            invested = sum(p['shares'] * marks.at[day, s] for s, p in pos.items())
            if equity > 0 and invested / equity >= scale:
                slots = 0                      # already at or above the volatility-scaled exposure
        for _, s, c, res in sorted(cands):
            if len(planned) >= slots:
                break
            if sectors.get(s) and sector_count.get(sectors.get(s), 0) >= 2:
                continue
            eq = equity
            if stock_vol is not None:
                v = stock_vol.at[day, s]
                if not np.isfinite(v):
                    continue                   # no forecast yet: no size, no entry
                size = eq * min(0.20, VOL_WEIGHT * VOL_TYPICAL / max(v, VOL_FLOOR)) / c
            else:
                size = min(eq * 0.01 / (stop * c), eq * 0.20 / c) * scale
            shares = math.floor(min(size, buying_cash / (c * (1 + COST))))
            if shares < 1 or shares * c < 50:
                continue
            buying_cash -= shares * c * (1 + COST)
            planned.append((s, shares, res if c > res else None))
            sector_count[sectors.get(s)] = sector_count.get(sectors.get(s), 0) + 1
        covers, short_plan = [], []
        if rule.get('shorts'):
            for s, p in short_pos.items():
                f = rows[s][day]
                c = f.close
                if np.isnan(c):
                    continue
                p['held'] += 1
                p['trough'] = min(p['trough'], c)
                e = p['entry']
                ceiling = e * (1 + SHORT_STOP)
                if p['trough'] <= e * 0.90:
                    ceiling = min(ceiling, e)
                if p['trough'] <= e * 0.80:
                    ceiling = min(ceiling, p['trough'] * 1.10)
                why = ('STOP' if c >= ceiling else 'TREND' if c > f.sma50
                       else 'MARKET_UP' if rule['short_regime'] == 'correction' and regime_up
                       else 'MAX_HOLD' if p['held'] >= 126 else None)
                if why:
                    covers.append((s, why))
            open_shorts = set(short_pos) - {s for s, _ in covers}
            allowed = rule['short_regime'] == 'always' or not regime_up
            room = equity * SHORT_TOTAL - sum(short_pos[s]['shares'] * marks.at[day, s] for s in sorted(open_shorts))
            picks = sorted((f.mad, s, f.close) for s, f in short_cands.get(day, ())
                           if s not in pos and s not in short_pos and not (s in cooldown and i - cooldown[s] <= 10))
            for _, s, c in picks if allowed else ():
                if len(open_shorts) + len(short_plan) >= rule['shorts']:
                    break
                shares = math.floor(min(equity * 0.01 / (SHORT_STOP * c), equity * SHORT_SIZE / c, room / c))
                if shares < 1 or shares * c < 50:
                    continue
                room -= shares * c
                short_plan.append((s, shares))
            planned = [x for x in planned if x[0] not in {s for s, _ in short_plan}]
        reb_sells, reb_plan = [], []
        if reb_signal is not None or weekly is not None:
            for s, p in reb_pos.items():
                f = rows[s][day]
                c = f.close
                if weekly is not None:
                    # Latch an exit decision across a missing fill, including holidays and suspensions.
                    why = p.get('exit_reason') or weekly.exit_reason(s, day, c, p)
                    if why:
                        p['exit_reason'] = why
                    p['held'] += 1
                else:
                    if np.isnan(c):
                        continue
                    p['held'] += 1
                    why = ('STOP' if rule.get('rebound_stop', True) and c <= p['entry'] * (1 - REBOUND_STOP)
                           else 'REBOUND' if c > f.ema10 else 'MAX_HOLD' if p['held'] >= REBOUND_HOLD else None)
                if why:
                    reb_sells.append((s, why))
            open_reb = len(reb_pos) - len(reb_sells)
            if weekly is None:
                today = reb_signal.loc[day]
                signals = ((reb_ext.at[day, s], s) for s in today.index[today.to_numpy(bool)])
            else:
                signals = weekly.entries.get(day, ())
            planned_symbols = {x[0] for x in planned}
            picks = sorted((rank, s) for rank, s in signals if s not in pos and s not in reb_pos
                           and s not in short_pos and s not in planned_symbols)
            for _, s in picks:
                if open_reb + len(reb_plan) >= REBOUND_SLOTS:
                    break
                c = close.at[day, s]
                shares = math.floor(min(equity * 0.01 / (REBOUND_STOP * c), buying_cash / (c * (1 + COST))))
                if shares < 1 or shares * c < 50:
                    continue
                buying_cash -= shares * c * (1 + COST)
                reb_plan.append((s, shares))
        for s, why in reb_sells:
            fill = close.at[nxt, s]
            if np.isnan(fill):
                continue
            p = reb_pos.pop(s)
            cash += p['shares'] * fill * (1 - COST)
            trades.append(dict(symbol=s, side='REBOUND', ret=fill * (1 - COST) / (p['entry'] * (1 + COST)) - 1,
                               held=p['held'], why=why))
        for s, shares in (reb_plan if weekly is None else ()):
            fill = close.at[nxt, s]
            if np.isnan(fill) or s in pos or shares * fill * (1 + COST) > cash:
                continue
            cash -= shares * fill * (1 + COST)
            reb_pos[s] = dict(shares=shares, entry=fill, held=0)
        if trace is not None and (sells or planned):
            trace.decisions[str(day.date())] = ([('SELL', s, pos[s]['shares']) for s, _ in sells] +
                                                [('BUY', s, n) for s, n, _ in planned])
        for s, why in covers:
            fill = close.at[nxt, s]
            if np.isnan(fill):
                continue
            p = short_pos.pop(s)
            cash -= p['shares'] * fill * (1 + COST)
            trades.append(dict(symbol=s, side='SHORT', ret=(p['entry'] * (1 - COST) - fill * (1 + COST)) / p['entry'],
                               held=p['held'], why=why))
            cooldown[s] = i
        for s, shares in short_plan:
            fill = close.at[nxt, s]
            if np.isnan(fill) or s in pos:
                continue
            cash += shares * fill * (1 - COST)
            short_pos[s] = dict(shares=shares, entry=fill, trough=fill, held=0)
        for s, why in sells:
            fill = close.at[nxt, s]
            if np.isnan(fill):
                continue
            if trace is not None:
                trace.mark(s, nxt, fill, why, COST)
            p = pos.pop(s)
            cash += p['shares'] * fill * (1 - COST)
            trades.append(dict(symbol=s, ret=fill * (1 - COST) / (p['entry'] * (1 + COST)) - 1,
                               held=p['held'], why=why))
            cooldown[s] = i
        for s, shares, resistance in planned:
            fill = close.at[nxt, s]
            if np.isnan(fill) or len(pos) >= 8 or s in reb_pos:
                continue
            sector = sectors.get(s)
            if sector and sum(sectors.get(t) == sector for t in pos) >= 2:
                continue
            cost = shares * fill * (1 + COST)
            if cost > cash:
                continue
            cash -= cost
            if trace is not None:
                f = rows[s][day]
                trace.buy(s, day, nxt, shares, fill, 100 * (f.close / f.sma200 - 1), COST)
            pos[s] = dict(shares=shares, entry=fill, peak=fill, held=0, fast=False, res=resistance)
        if weekly is not None:
            # Base orders have first claim on cash. A failed exit never creates a fourth slot.
            for s, shares in reb_plan:
                fill = close.at[nxt, s]
                if not np.isfinite(fill) or fill <= 0 or s in pos or len(reb_pos) >= REBOUND_SLOTS:
                    continue
                available = max(0, cash - CAPITAL * .03)
                shares = min(shares, math.floor(available / (fill * (1 + COST))),
                             math.floor(equity * .125 / fill))
                if shares < 1 or shares * fill < 50:
                    continue
                cash -= shares * fill * (1 + COST)
                reb_pos[s] = dict(shares=shares, entry=fill, entered=nxt, held=0)
                weekly_fills += 1
    curve = pd.Series(dict(curve)).sort_index()
    if trace is not None:
        trace.final = float(curve.iloc[-1])
        for s in pos:
            trace.mark(s, dates[-1], marks.at[dates[-1], s], 'OPEN_MARK', 0)
    result = _metrics(curve, trades, precise=precise)
    if weekly is not None:
        result['weekly_fills'] = weekly_fills
        result['weekly_open'] = len(reb_pos)
        result['weekly_exits'] = {reason: sum(t.get('side') == 'REBOUND' and t['why'] == reason for t in trades)
                                  for reason in ('STOP', 'WEEKLY_BREAK', 'MAX_HOLD')}
    result['longest_carried_mark'] = stale_sessions
    result['unpriced_at_end'] = sorted(s for s in pos if pos[s].get('stale'))
    return result


def _metrics(curve, trades, precise=False):
    rets = curve.pct_change().dropna()
    years = max((curve.index[-1] - curve.index[0]).days / 365.25, 1e-9)
    peak = curve.cummax()
    out = dict(final=round(float(curve.iloc[-1]), 0),
               cagr=_pct((curve.iloc[-1] / curve.iloc[0]) ** (1 / years) - 1),
               vol=_pct(rets.std() * math.sqrt(252)),
               sharpe=round(float(rets.mean() / rets.std() * math.sqrt(252)), 2) if rets.std() > 0 else None,
               max_drawdown=_pct((curve / peak - 1).min()),
               trades=len(trades))
    if precise:
        out.update(final=float(curve.iloc[-1]),
                   cagr=100 * ((curve.iloc[-1] / curve.iloc[0]) ** (1 / years) - 1),
                   max_drawdown=100 * (curve / peak - 1).min(),
                   sharpe=float(rets.mean() / rets.std() * math.sqrt(252)) if rets.std() > 0 else None)
    if trades:
        r = pd.Series([t['ret'] for t in trades])
        out.update(win_rate=_pct((r > 0).mean()), avg_trade=_pct(r.mean()),
                   avg_held=round(float(np.mean([t['held'] for t in trades])), 1),
                   exits={k: sum(t['why'] == k for t in trades) for k in sorted({t['why'] for t in trades})})
    return out


# ---------------------------------------------------------------- report
def portfolio_comparison(frames, spx, sectors, start, end, prepared):
    from buffer_attribution import Trace, compare
    traces = {name: Trace() for name in (BASE, 'buffer_200d_1pct', 'buffer_200d_2pct', 'buffer_200d_3pct')}
    results = {name: simulate(frames, spx, sectors, start, end, prepared, trace=traces.get(name), **rule)
               for name, rule in VARIANTS.items()}
    one = traces['buffer_200d_1pct']
    audit = compare(traces[BASE], one, CAPITAL)
    audit['thresholds'] = {name: dict(plans_identical=one.decisions == traces[name].decisions,
                                       positions_identical=one.lots == traces[name].lots)
                           for name in ('buffer_200d_2pct', 'buffer_200d_3pct')}
    return results, audit


def windows(frames, spx, sectors, prepared=None):
    """The same variants in separate periods: a rule is only trusted if it helps in each of them."""
    out = []
    for lo, hi in WINDOWS:
        start, end = pd.Timestamp(lo), (pd.Timestamp(hi) if hi else None)
        sel = spx[(spx.index >= start) & ((spx.index < end) if end is not None else True)]
        if len(sel) < 250:
            continue
        active = sum(1 for f in frames.values() if f.loc[sel.index[0]:sel.index[-1], 'sma200'].notna().any())
        es = event_study(frames, spx, start, end)
        portfolio, audit = portfolio_comparison(frames, spx, sectors, start, end, prepared)
        out.append(dict(window=f'{sel.index[0].date()} → {sel.index[-1].date()}', symbols=active,
                        spx=_metrics(sel / sel.iloc[0] * CAPITAL, []),
                        breakouts={k: es['breakouts'][k] for k in ('failure_rate', 'all_uptrend_days', 'breakout_failed',
                                                                    'just_under_resistance')},
                        extension_30=es['extension_36']['30..+%'],
                        portfolio=portfolio, buffer_attribution=audit))
    return out


def robustness(wins):
    """Per variant: in how many windows it beat the base on return, drawdown and Sharpe."""
    out = {}
    for name in VARIANTS:
        if name in (BASE, 'base_v1_5'):
            continue
        better = dict(cagr=0, max_drawdown=0, sharpe=0)
        for w in wins:
            if name not in w['portfolio']:
                continue                       # results written by an older version
            base = w['portfolio'].get(BASE) or w['portfolio']['base_v1_5']
            var = w['portfolio'][name]
            for k in better:
                if None not in (base.get(k), var.get(k)) and var[k] > base[k]:
                    better[k] += 1
        out[name] = dict(better, windows=sum(name in w['portfolio'] for w in wins))
    return out


def report(result):
    lines = [f"# Backtest of the technical rules · {result['window']}", '',
             'Technical rules on current members. Historical membership and full label history are unavailable. '
             'Survivorship bias may affect strategies differently. Decision on close t, fill at close t+1, 0.10% per fill. '
             'Historical technical simulation uses local quote units and excludes FX. Compare variants within this simulation.', '',
             '## 1 · After a close far above the 36-day average', '',
             '| Distance to 36-day avg | days | stocks | 21-day mean | 63-day mean | 63-day vs S&P | P(−10% within 21 d) | P(63 d < 0) |',
             '|---|---|---|---|---|---|---|---|']
    for k, v in result['event_study']['extension_36'].items():
        lines.append(f"| {k} | {v['n']} | {v['stocks']} | {v['fwd21_mean']}% | {v['fwd63_mean']}% | "
                     f"{v['xs63_mean']}% | {v['p_drop10_in_21']}% | {v['p_negative_63']}% |")
    b = result['event_study']['breakouts']
    lines += ['', f"## 2 · Breakouts above the prior 60-session high (in an uptrend) · failure rate {b['failure_rate']}%", '',
              '| Case | days | 5-day mean | 21-day mean | 63-day mean | 63-day vs S&P |', '|---|---|---|---|---|---|']
    for k in ('all_uptrend_days', 'breakout_day', 'breakout_failed', 'breakout_held', 'confirmed_second_close',
              'just_under_resistance'):
        v = b[k]
        lines.append(f"| {k} | {v['n']} | {v['fwd5_mean']}% | {v['fwd21_mean']}% | {v['fwd63_mean']}% | {v['xs63_mean']}% |")
    lines += ['', '"breakout_failed" and "breakout_held" use the next 10 sessions to sort the cases, so they are '
              'not tradable signals; they show how much a failure costs.', '',
              '## 3 · Portfolio simulation (10,000, max 8 positions)', '',
              '| Variant | CAGR | max drawdown | Sharpe | trades | win rate | avg trade | avg days |',
              '|---|---|---|---|---|---|---|---|']
    for k, v in result['portfolio'].items():
        lines.append(f"| {k} | {v['cagr']}% | {v['max_drawdown']}% | {v['sharpe']} | {v['trades']} | "
                     f"{v.get('win_rate')}% | {v.get('avg_trade')}% | {v.get('avg_held')} |")
    s = result['spx']
    lines += ['', f"S&P 500 buy and hold: CAGR {s['cagr']}%, max drawdown {s['max_drawdown']}%.", '']
    wins = result.get('windows') or []
    if wins:
        lines += ['## 4 · Separate periods (same variants)', '',
                  'Members enter a period once they have 200 days of prices, so early periods hold fewer stocks.', '']
        for w in wins:
            sp, b, x = w['spx'], w['breakouts'], w['extension_30']
            lines += [f"### {w['window']} · {w['symbols']} stocks · S&P CAGR {sp['cagr']}%, max drawdown {sp['max_drawdown']}%", '',
                      f"Breakout failure rate {b['failure_rate']}% · 63-day mean: uptrend days {b['all_uptrend_days']['fwd63_mean']}%, "
                      f"just under resistance {b['just_under_resistance']['fwd63_mean']}%, failed breakouts "
                      f"{b['breakout_failed']['fwd63_mean']}% · more than 30% above the 36-day average: n={x['n']}, "
                      f"63-day {x['fwd63_mean']}%, P(−10% in 21 d) {x['p_drop10_in_21']}%", '',
                      '| Variant | CAGR | max drawdown | Sharpe | trades |', '|---|---|---|---|---|']
            for k, v in w['portfolio'].items():
                lines.append(f"| {k} | {v['cagr']}% | {v['max_drawdown']}% | {v['sharpe']} | {v['trades']} |")
            lines.append('')
        lines += [f'### Robustness: windows in which a variant beat {BASE} (the current rules)', '',
                  '| Variant | CAGR | max drawdown (less deep) | Sharpe |', '|---|---|---|---|']
        for k, v in ((k, v) for k, v in robustness(wins).items() if v['windows']):
            lines.append(f"| {k} | {v['cagr']}/{v['windows']} | {v['max_drawdown']}/{v['windows']} | {v['sharpe']}/{v['windows']} |")
        lines.append('')
    lines += [
              f"Symbols: {result['symbols']} · generated {result['generated_at']}"
              + (f" · price data {result['price_fingerprint']}" if result.get('price_fingerprint') else '')]
    if result.get('schema') == 'backtest-v3':
        lines += ['', '## Valuation coverage', '',
                  'Positions carry their last observed close on missing dates. No execution at a carried price. '
                  'Extended gaps and terminal gaps leave delisting proceeds unresolved.', '',
                  '| Variant | Longest gap (sessions) | Missing on final date |', '|---|---|---|']
        for name, metrics in result['portfolio'].items():
            longest = max(metrics['longest_carried_mark'].values(), default=0)
            lines.append(f"| {name} | {longest} | {', '.join(metrics['unpriced_at_end']) or 'None'} |")
    comparison = result.get('previous_method', {})
    if comparison:
        lines += ['', '## Change from the prior simulation', '', 'Same window and universe count. '
                  'Ranks use published CAGR on the shared variants; ties share a rank. '
                  'Differences include data refresh, share sizing, execution and carried marks.', '',
                  '| Variant | Prior rank | Current rank | Prior CAGR | Current CAGR | Prior drawdown | Current drawdown |',
                  '|---|---|---|---|---|---|---|']
        for name, old in comparison.items():
            cur = result['portfolio'][name]
            rank = 1 + sum(result['portfolio'][k]['cagr'] > cur['cagr'] for k in comparison)
            old_rank = 1 + sum(m['cagr'] > old['cagr'] for m in comparison.values())
            lines.append(f"| {name} | {old_rank} | {rank} | {old['cagr']}% | {cur['cagr']}% | "
                         f"{old['max_drawdown']}% | {cur['max_drawdown']}% |")
    if result.get('buffer_attribution'):
        from buffer_attribution import summary
        lines += ['', '## SMA200 buffer divergence: v1.6 versus 1%', '',
                  'Contributions include entry and exit costs, size changes and ending marks on open positions. '
                  'Subsequent entries describe the portfolio path; an individual replacement is not necessarily causal.', '']
        for period in [result, *wins]:
            if period.get('buffer_attribution'):
                lines += summary(period['window'], period['buffer_attribution'])
    return '\n'.join(lines) + '\n'


PAGE = 'backtest.html'


def _md_to_html(md):
    """The report's own Markdown (headings, paragraphs, pipe tables) as HTML; nothing else is needed."""
    from html import escape
    out, table = [], []

    def flush():
        if table:
            head, *body = [r for r in table if not set(r.replace('|', '').strip()) <= set('-: ')]
            cells = lambda r: [c.strip() for c in r.strip().strip('|').split('|')]
            out.append('<div class="tw"><table><thead><tr>' + ''.join(f'<th>{escape(c)}</th>' for c in cells(head))
                       + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{escape(c)}</td>' for c in cells(r))
                                                          + '</tr>' for r in body) + '</tbody></table></div>')
            table.clear()
    for line in md.splitlines():
        if line.startswith('|'):
            table.append(line)
            continue
        flush()
        if line.startswith('### '):
            out.append(f'<h3>{escape(line[4:])}</h3>')
        elif line.startswith('## '):
            out.append(f'<h2>{escape(line[3:])}</h2>')
        elif line.startswith('# '):
            out.append(f'<h1>{escape(line[2:])}</h1>')
        elif line.strip():
            out.append(f'<p class="lead">{escape(line)}</p>')
    flush()
    return ''.join(out)


def complete_report(result):
    md = report(result)
    if result.get('start_offsets'):
        import start_offsets
        md += start_offsets.report(result['start_offsets'])
    elif result.get('start_offsets_error'):
        md += '\n## Start-date sensitivity\n\nNot computed: ' + result['start_offsets_error'] + '\n'
    if result.get('pairs'):
        import pairs_backtest
        md += pairs_backtest.report(result['pairs'])
    elif result.get('pairs_error'):
        md += '\n## Pairs trading\n\nNot computed: ' + result['pairs_error'] + '\n'
    if result.get('index_timing'):
        import index_backtest
        md += index_backtest.report(result['index_timing'])
    elif result.get('index_timing_error'):
        md += '\n## Index ETF timing\n\nNot computed: ' + result['index_timing_error'] + '\n'
    if result.get('rebound'):
        import rebound_backtest
        md += rebound_backtest.report(result['rebound'])
    elif result.get('rebound_error'):
        md += '\n## Buy the oversold dip, sell the rebound\n\nNot computed: ' + result['rebound_error'] + '\n'
    if result.get('panic'):
        import panic_backtest
        md += panic_backtest.report(result['panic'])
    elif result.get('panic_error'):
        md += '\n## Thermometer "Panic · buy"\n\nNot computed: ' + result['panic_error'] + '\n'
    return md


def site_pages(root, build=None):
    """backtest.html from the committed results; empty until a backtest has run."""
    from war_scenario import shell
    path = Path(root) / 'backtests' / 'latest.json'
    if not path.exists():
        return []
    result = json.loads(path.read_text(encoding='utf-8'))
    intro = ('<div class="note">Updated by the backtest workflow on the first day of each month and whenever '
             'a manual run is requested. See Codex active trading for the prospective comparison.</div>')
    if result.get('schema') != 'backtest-v3':
        intro += '<p class="note">Legacy simulation: missing quotes could understate equity. Corrected results pending.</p>'
    return [(Path(PAGE), shell('Backtest', intro + _md_to_html(complete_report(result))))]


def refill(raw, wanted, fetch):
    """Download each symbol missing from a threaded panel once more on its own. On 6 Dec 2026 the threaded
    download lost MELI to "database is locked" in yfinance's own cache, and the run stopped; a symbol that is
    still missing afterwards keeps that stop."""
    missing = [s for s in wanted if s not in raw.get('Close', {}) or raw['Close'][s].dropna().empty]
    for sym in missing:
        try:
            one = fetch(sym)
        except Exception:
            continue
        if one is None or one.empty or 'Close' not in one or one['Close'].dropna().empty:
            continue
        for field in raw.columns.get_level_values(0).unique():
            if field in one:
                raw[(field, sym)] = one[field].reindex(raw.index)
    return raw


def main():
    import yfinance as yf
    import engine
    symbols = {key: row.get('yf') or key for key, row in engine.DATA.items()}
    sectors = {key: row.get('sector') for key, row in engine.DATA.items()}
    period = f'{HISTORY_YEARS}y'
    import hashlib
    import os
    # One price panel per day: repeated runs on 22 Nov 2026 with the same code still differed, because two
    # Yahoo downloads minutes apart did not return the same panel. The workflow restores the day's panel from
    # its cache when it exists; the fingerprint below lets two reports show whether they used the same data.
    cache = os.environ.get('BACKTEST_PRICE_CACHE')
    if cache and Path(cache).is_file():
        raw = pd.read_pickle(cache)
    else:
        raw = yf.download(sorted(set(symbols.values())) + ['^GSPC'], period=period, auto_adjust=True,
                          progress=False, threads=True, group_by='column')
        raw = refill(raw, sorted(set(symbols.values()) | {'^GSPC'}),
                     lambda sym: yf.download(sym, period=period, auto_adjust=True, progress=False, threads=False,
                                             multi_level_index=False))
        if cache:
            Path(cache).parent.mkdir(parents=True, exist_ok=True)
            raw.to_pickle(cache)
    fingerprint = hashlib.sha256(pd.util.hash_pandas_object(raw['Close'].round(4), index=True).values.tobytes()).hexdigest()[:16]
    # Yahoo's dividend-adjusted prices change in the last decimals between downloads; in a path-dependent
    # simulation that noise alone flipped single start dates (22 Mar 2018: -2,982 vs +1,071 on two runs of
    # the same code). Prices are rounded to 4 decimals (volumes kept), so repeated runs match.
    for field in ('Close', 'High', 'Low'):
        raw[field] = raw[field].round(4)
    missing = [sym for sym in sorted(set(symbols.values()) | {'^GSPC'})
               if sym not in raw.get('Close', {}) or raw['Close'][sym].dropna().empty]
    if missing:
        raise ValueError('No price history for ' + ', '.join(missing) + '; retaining previous report')
    spx = raw['Close']['^GSPC'].dropna()
    spx.index = spx.index.tz_localize(None) if spx.index.tz is not None else spx.index
    # Yahoo can return a partial bar during a session. Use completed prior dates.
    cutoff = pd.Timestamp.now(tz='America/New_York').normalize().tz_localize(None)
    spx = spx[spx.index < cutoff]
    start = spx.index[-1] - pd.DateOffset(years=YEARS)
    frames = {}
    for key, sym in symbols.items():
        try:
            c, h, lo, v = (raw[k][sym] for k in ('Close', 'High', 'Low', 'Volume'))
        except KeyError:
            continue
        frame = pd.DataFrame({'c': c, 'h': h, 'l': lo, 'v': v}).dropna(subset=['c', 'h', 'l'])
        if len(frame) < WARMUP + 60:
            continue
        frame.index = frame.index.tz_localize(None) if frame.index.tz is not None else frame.index
        f = indicators(frame['c'], frame['h'], frame['l'], frame['v']).reindex(spx.index)
        frames[key] = f
    if not frames or spx.empty:
        raise ValueError('Missing price history; retaining the previous report')
    spx_curve = (spx[spx.index >= start] / spx[spx.index >= start].iloc[0]) * CAPITAL
    prepared = portfolio_inputs(frames)
    portfolio, audit = portfolio_comparison(frames, spx, sectors, start, None, prepared)
    result = dict(schema='backtest-v3', windows=windows(frames, spx, sectors, prepared), generated_at=datetime.now(timezone.utc).isoformat(timespec='minutes'),
                  window=f'{start.date()} → {spx.index[-1].date()}', symbols=len(frames),
                  event_study=event_study(frames, spx, start),
                  portfolio=portfolio, buffer_attribution=audit,
                  spx=_metrics(spx_curve, []), price_fingerprint=fingerprint)
    import start_offsets
    result['start_offsets'] = start_offsets.study(simulate, frames, spx, sectors, prepared, WINDOWS, VARIANTS, BASE)
    if len(result['start_offsets']) != len(WINDOWS):
        raise ValueError('Incomplete start-date study; retaining previous report')
    try:                                   # pairs study (pairs_backtest.py); a failure must not lose the main report
        import pairs_backtest
        result['pairs'] = pairs_backtest.study(prepared[0], sectors, spx, WINDOWS)
    except Exception as exc:               # pragma: no cover - reported in the results instead
        result['pairs_error'] = f'{type(exc).__name__}: {exc}'
    try:                                   # oversold-rebound study (rebound_backtest.py)
        import rebound_backtest
        result['rebound'] = rebound_backtest.study(frames, spx, WINDOWS)
    except Exception as exc:               # pragma: no cover - reported in the results instead
        result['rebound_error'] = f'{type(exc).__name__}: {exc}'
    try:                                   # thermometer panic signal (panic_backtest.py); separate VIX download
        import panic_backtest
        result['panic'] = panic_backtest.study(frames, spx, panic_backtest.download_vix(period))
        try:                               # leaders of the S&P 500 itself, members as on each signal day
            panic_backtest.index_study(result['panic'], panic_backtest.fetch_members(),
                                       lambda t: panic_backtest.download_closes(t, period), spx,
                                       shares=panic_backtest.yahoo_shares)
        except Exception as exc:           # pragma: no cover - reported in the results instead
            result['panic']['index_error'] = f'{type(exc).__name__}: {exc}'
    except Exception as exc:               # pragma: no cover - reported in the results instead
        result['panic_error'] = f'{type(exc).__name__}: {exc}'
    try:                                   # index ETF timing (index_backtest.py); separate small download
        import index_backtest
        index_close, index_ohlc = index_backtest.download(f'{HISTORY_YEARS}y')
        result['index_timing'] = index_backtest.study(index_close, WINDOWS, ohlc=index_ohlc)
    except Exception as exc:               # pragma: no cover - reported in the results instead
        result['index_timing_error'] = f'{type(exc).__name__}: {exc}'
    OUT.mkdir(exist_ok=True)
    previous_path = OUT / 'latest.json'
    if previous_path.exists():
        previous = json.loads(previous_path.read_text())
        if (previous.get('window'), previous.get('symbols')) == (result['window'], result['symbols']):
            if previous.get('schema') == 'backtest-v2':
                result['previous_method'] = {k: {m:v[m] for m in ('cagr','max_drawdown')} for k,v in
                                             previous['portfolio'].items() if k in result['portfolio']}
            elif previous.get('previous_method'):
                result['previous_method'] = previous['previous_method']
    (OUT / 'latest.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    md = complete_report(result)
    (OUT / 'latest.md').write_text(md, encoding='utf-8')
    print(md)


if __name__ == '__main__':
    main()
