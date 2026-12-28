"""InvestorAce™ study: hammer candle on high volume (owner question, 26 Dec 2026): how far and how long does a stock
rise after it?

Universe: every stock in the S&P 500 on the signal day (point-in-time members from the fja05680/sp500 history,
including companies that later left the index; panic_backtest.fetch_members tries the file's current and old names), daily Yahoo bars adjusted for splits and dividends, signals from
2000. Members without Yahoo prices (mostly long delisted) are left out, which favours survivors; the report counts
them.

Fixed before the run:
  hammer     range > 0, lower shadow >= 2 x |body|, lower shadow >= 50% of the range, upper shadow <= |body|
  green      close > open
  volume     volume >= 1.5 x the average of the previous 20 sessions ("positive volume")
  decline    close below the close 10 sessions earlier (a hammer after a fall)
  main       green hammer + volume + decline; variants are reported beside it
  entry      next session's open; returns to the close 1, 5, 10, 20 and 60 sessions later
  excess     return minus the S&P 500 (^GSPC) over the same open-to-close window
  baseline   the same measures after every member day (all stocks, all days), so a "rise" is compared with what any
             day gives
  rise       from entry until the first close below the hammer's low or 60 sessions: highest close (max gain), the
             session it came (days to the peak) and whether the stop hit
  uptrend    a second run keeps only days with the close above the stock's SMA 200, for signals and baseline
             (backtests/hammer_volume_sma200.md)
  passes     mean and median 20-session excess above the baseline's in both halves (2000-2012, 2013-now) and
             t >= 2.0 on monthly means of the excess

Research only: no rule in InvestorAce reads this.
"""
import json
import math
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'hammer_volume.json'
OUT_MD = ROOT / 'backtests' / 'hammer_volume.md'
OUT_JSON_TREND = ROOT / 'backtests' / 'hammer_volume_sma200.json'
OUT_MD_TREND = ROOT / 'backtests' / 'hammer_volume_sma200.md'
START = pd.Timestamp('2000-01-01')
SPLIT = pd.Timestamp('2013-01-01')
HORIZONS = (1, 5, 10, 20, 60)
JUDGE = 20
RISE_CAP = 60
VOL_MULT, VOL_WINDOW, DECLINE = 1.5, 20, 10
T_PASS = 2.0
CHUNK, RETRIES, PAUSE = 80, 4, 30
VARIANTS = {
    'hammer': 'Any hammer',
    'hammer_vol': 'Hammer + volume >= 1.5x',
    'green_vol': 'Green hammer + volume >= 1.5x',
    'main': 'Green hammer + volume >= 1.5x after a 10-day fall (main)',
    'main_vol2': 'Main, volume >= 2x',
    'main_sma200': 'Main, above the SMA 200',
}


def features(o, h, l, c, v, sma_window=200):
    """Boolean signal arrays for one stock (numpy, same length); every value uses the day's own bar and earlier."""
    body = c - o
    rng = h - l
    lower = np.minimum(o, c) - l
    upper = h - np.maximum(o, c)
    ab = np.abs(body)
    with np.errstate(invalid='ignore'):
        hammer = (rng > 0) & (lower >= 2 * ab) & (lower >= 0.5 * rng) & (upper <= ab)
    green = body > 0
    avg = pd.Series(v).shift(1).rolling(VOL_WINDOW, min_periods=VOL_WINDOW).mean().to_numpy()
    with np.errstate(invalid='ignore'):
        vol = v >= VOL_MULT * avg
        vol2 = v >= 2 * avg
        prior = pd.Series(c).shift(DECLINE).to_numpy()
        decline = c < prior
        sma = pd.Series(c).rolling(sma_window, min_periods=sma_window).mean().to_numpy()
        above = c > sma
    main = hammer & green & vol & decline
    return {'hammer': hammer, 'hammer_vol': hammer & vol, 'green_vol': hammer & green & vol, 'main': main,
            'main_vol2': main & vol2, 'main_sma200': main & above, 'above': above}


def forward(o, c, idx_o, idx_c, horizons=HORIZONS):
    """{h: (stock return, excess)} from the next open to the close h sessions later, for every day (NaN at the end)."""
    n = len(c)
    out = {}
    entry = np.full(n, np.nan)
    entry[:-1] = o[1:]
    ientry = np.full(n, np.nan)
    ientry[:-1] = idx_o[1:]
    for k in horizons:
        exit_ = np.full(n, np.nan)
        iexit = np.full(n, np.nan)
        if n > k:
            exit_[:-k] = c[k:]
            iexit[:-k] = idx_c[k:]
        with np.errstate(invalid='ignore', divide='ignore'):
            r = exit_ / entry - 1
            ri = iexit / ientry - 1
        r[~np.isfinite(r)] = np.nan
        ex = r - ri
        ex[~np.isfinite(ex)] = np.nan
        out[k] = (r, ex)
    return out


def window_extremes(o, c, cap=RISE_CAP):
    """(max gain, max loss) of the closes over the next `cap` sessions vs the next open, for every day."""
    n = len(c)
    s = pd.Series(c)
    fmax = s[::-1].rolling(cap, min_periods=1).max()[::-1].shift(-1).to_numpy()
    fmin = s[::-1].rolling(cap, min_periods=1).min()[::-1].shift(-1).to_numpy()
    entry = np.full(n, np.nan)
    entry[:-1] = o[1:]
    valid = np.arange(n) + cap < n
    with np.errstate(invalid='ignore', divide='ignore'):
        up = np.where(valid, fmax / entry - 1, np.nan)
        down = np.where(valid, fmin / entry - 1, np.nan)
    return up, down


def rise(o, l, c, i, cap=RISE_CAP):
    """The rise after a signal on day i: (max gain, sessions to the peak, sessions held, stopped) or None."""
    if i + 1 >= len(c):
        return None
    entry, stop = o[i + 1], l[i]
    if not entry > 0:
        return None
    best, best_day, held, stopped = -math.inf, 0, 0, False
    for k in range(1, cap + 1):
        j = i + k
        if j >= len(c):
            return None if k == 1 else (best / entry - 1, best_day, held, stopped)
        held = k
        if c[j] > best:
            best, best_day = c[j], k
        if c[j] < stop:
            stopped = True
            break
    return best / entry - 1, best_day, held, stopped


def _stats(values):
    vals = [x for x in values if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not vals:
        return {'n': 0}
    return {'n': len(vals), 'mean': statistics.fmean(vals), 'median': statistics.median(vals),
            'pos': sum(x > 0 for x in vals) / len(vals)}


def monthly_t(dates, values):
    """t of the mean of monthly mean values (signals in the same month are not independent)."""
    s = pd.Series(values, index=pd.DatetimeIndex(dates)).dropna()
    if s.empty:
        return None
    m = s.groupby(s.index.to_period('M')).mean()
    if len(m) < 3 or m.std(ddof=1) == 0:
        return None
    return float(m.mean() / (m.std(ddof=1) / math.sqrt(len(m))))


def study(frames, idx, members, start=START, split=SPLIT, trend=False):
    """frames: {ticker: DataFrame Open/High/Low/Close/Volume}; idx: ^GSPC frame; members: dates x tickers bool.

    trend: only days with the close above the stock's SMA 200, for the signals and for the baseline alike (owner's
    question, 26 Dec 2026), so a signal is compared with any other day in the same uptrend."""
    names = [k for k in VARIANTS if not (trend and k == 'main_sma200')]
    events = {k: [] for k in names}
    base = {'all': {h: [] for h in HORIZONS}, 'early': {h: [] for h in HORIZONS}, 'late': {h: [] for h in HORIZONS}}
    base_up, base_down = [], []
    rng = np.random.default_rng(7)
    for t, f in frames.items():
        f = f.dropna(subset=['Open', 'High', 'Low', 'Close'])
        f = f[(f['Open'] > 0) & (f['Close'] > 0)]
        if len(f) < 260 or t not in members.columns:
            continue
        ix = idx.reindex(f.index)
        o, h, l, c = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close'))
        v = f['Volume'].to_numpy(float)
        flags = features(o, h, l, c, v)
        fw = forward(o, c, ix['Open'].to_numpy(float), ix['Close'].to_numpy(float))
        up, down = window_extremes(o, c)
        mem = members[t].reindex(f.index).fillna(False).to_numpy(bool)
        dates = f.index
        ok = mem & (dates >= start)
        if trend:
            ok = ok & flags['above']
        late = dates >= split
        for k in HORIZONS:
            ex = fw[k][1]
            m = ok & ~np.isnan(ex)
            base['all'][k].append(ex[m])
            base['early'][k].append(ex[m & ~late])
            base['late'][k].append(ex[m & late])
        m = ok & ~np.isnan(up)
        pick = np.flatnonzero(m)
        if len(pick) > 400:
            pick = rng.choice(pick, 400, replace=False)
        base_up.extend(up[pick].tolist())
        base_down.extend(down[pick].tolist())
        for name in names:
            for i in np.flatnonzero(flags[name] & ok):
                row = {'ticker': t, 'date': str(dates[i].date())}
                for k in HORIZONS:
                    r, ex = fw[k][0][i], fw[k][1][i]
                    row[f'r{k}'] = None if math.isnan(r) else float(r)
                    row[f'x{k}'] = None if math.isnan(ex) else float(ex)
                row['up60'] = None if math.isnan(up[i]) else float(up[i])
                row['down60'] = None if math.isnan(down[i]) else float(down[i])
                if name == 'main':
                    rr = rise(o, l, c, i)
                    if rr:
                        row['rise'], row['peak_day'], row['held'], row['stopped'] = rr
                events[name].append(row)
    baseline = {}
    for part in ('all', 'early', 'late'):
        baseline[part] = {}
        for k in HORIZONS:
            arr = np.concatenate(base[part][k]) if base[part][k] else np.array([])
            baseline[part][k] = {'n': int(arr.size), 'mean': float(arr.mean()) if arr.size else None,
                                 'median': float(np.median(arr)) if arr.size else None,
                                 'pos': float((arr > 0).mean()) if arr.size else None}
    baseline['up60'] = _stats(base_up)
    baseline['down60'] = _stats(base_down)
    return summarize(events, baseline, split)


def summarize(events, baseline, split=SPLIT):
    out = {'baseline': baseline, 'variants': {}, 'recent': []}
    for name, rows in events.items():
        res = {'label': VARIANTS[name], 'n': len(rows), 'stocks': len({r['ticker'] for r in rows})}
        for part, sel in (('all', rows), ('early', [r for r in rows if pd.Timestamp(r['date']) < split]),
                          ('late', [r for r in rows if pd.Timestamp(r['date']) >= split])):
            p = {'n': len(sel)}
            for k in HORIZONS:
                p[f'r{k}'] = _stats([r[f'r{k}'] for r in sel])
                p[f'x{k}'] = _stats([r[f'x{k}'] for r in sel])
            p['t20'] = monthly_t([r['date'] for r in sel if r['x20'] is not None],
                                 [r['x20'] for r in sel if r['x20'] is not None])
            p['up60'] = _stats([r['up60'] for r in sel])
            p['down60'] = _stats([r['down60'] for r in sel])
            res[part] = p
        if name == 'main':
            rs = [r for r in rows if 'rise' in r]
            res['rise'] = {'n': len(rs), 'gain': _stats([r['rise'] for r in rs]),
                           'peak_day': _stats([r['peak_day'] for r in rs]),
                           'held': _stats([r['held'] for r in rs]),
                           'stopped': (sum(r['stopped'] for r in rs) / len(rs)) if rs else None,
                           'peak_day_buckets': buckets([r['peak_day'] for r in rs])}
            last = sorted(rows, key=lambda r: r['date'])[-15:]
            out['recent'] = [{'ticker': r['ticker'], 'date': r['date']} for r in last]
        res['passes'] = passes(res, baseline)
        out['variants'][name] = res
    out['main_passes'] = out['variants']['main']['passes']
    return out


def buckets(days):
    edges = [(1, 1), (2, 5), (6, 10), (11, 20), (21, 40), (41, 60)]
    n = len(days) or 1
    return [{'from': a, 'to': b, 'share': sum(a <= d <= b for d in days) / n} for a, b in edges]


def passes(res, baseline):
    for part in ('early', 'late'):
        p = res[part]
        x = p[f'x{JUDGE}']
        b = baseline[part][JUDGE]
        if not x.get('n') or b['mean'] is None:
            return False
        if not (x['mean'] > b['mean'] and x['median'] > b['median']):
            return False
    t = res['all']['t20']
    return t is not None and t >= T_PASS


def _p(x, digits=2):
    return '—' if x is None else f'{x * 100:+.{digits}f}%'


def report(r, meta):
    b = r['baseline']
    trend = meta.get('trend')
    title = 'hammer candle on high volume, stocks above their SMA 200' if trend else 'hammer candle on high volume'
    lines = [f'# InvestorAce™ — {title}: what follows ({meta["asof"]})', '',
             f'S&P 500 members on the signal day (point in time), {meta["stocks"]} stocks with Yahoo prices '
             f'({meta["missing"]} former members without prices are left out), signals {START.year}–{meta["asof"][:4]}. '
             'Entry at the next open. Excess = return minus the S&P 500 over the same window. Baseline = the same '
             'measure after every member day' + (' with the close above the stock\'s SMA 200 (signals too)'
                                                 if trend else '') + '. Rules fixed before the run; research only.', '',
             '## Main signal: green hammer, volume ≥ 1.5× its 20-day average, after a 10-day fall', '']
    m = r['variants']['main']
    a = m['all']
    lines += ['| Sessions after entry | Signals | Mean return | Median | Up | Mean vs S&P | Median vs S&P | '
              'Beat S&P | Any day vs S&P (mean / median) |',
              '|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k in HORIZONS:
        ra, xa, bb = a[f'r{k}'], a[f'x{k}'], b['all'][k]
        lines.append(f'| {k} | {ra.get("n", 0):,} | {_p(ra.get("mean"))} | {_p(ra.get("median"))} | '
                     f'{ra.get("pos", 0) * 100:.0f}% | {_p(xa.get("mean"))} | {_p(xa.get("median"))} | '
                     f'{xa.get("pos", 0) * 100:.0f}% | {_p(bb["mean"])} / {_p(bb["median"])} |')
    rs = m.get('rise', {})
    if rs.get('n'):
        lines += ['', '### How far and how long the rise runs', '',
                  f'From the entry until the first close below the hammer\'s low, at most {RISE_CAP} sessions '
                  f'({rs["n"]:,} signals).', '',
                  '| Measure | Mean | Median |', '|---|---:|---:|',
                  f'| Highest close vs entry | {_p(rs["gain"]["mean"])} | {_p(rs["gain"]["median"])} |',
                  f'| Sessions to that peak | {rs["peak_day"]["mean"]:.1f} | {rs["peak_day"]["median"]:.0f} |',
                  f'| Sessions until the stop or {RISE_CAP} | {rs["held"]["mean"]:.1f} | {rs["held"]["median"]:.0f} |',
                  '', f'Stop (close below the hammer low) hit within {RISE_CAP} sessions: {rs["stopped"] * 100:.0f}%.',
                  '', '| Peak came after | Share of signals |', '|---|---:|']
        for bk in rs['peak_day_buckets']:
            span = f'{bk["from"]}' if bk['from'] == bk['to'] else f'{bk["from"]}–{bk["to"]}'
            lines.append(f'| {span} sessions | {bk["share"] * 100:.0f}% |')
        lines += ['', f'Next {RISE_CAP} sessions, no stop: highest close vs entry {_p(a["up60"].get("median"))} '
                  f'(median) after the signal vs {_p(b["up60"].get("median"))} after any day; lowest close '
                  f'{_p(a["down60"].get("median"))} vs {_p(b["down60"].get("median"))}.']
    lines += ['', '## All variants: 20 sessions after entry', '',
              '| Variant | Signals | Stocks | Mean vs S&P | Median vs S&P | Beat S&P | 2000–12 mean | 2013–now mean | '
              't (monthly) | Passes |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for name, v in r['variants'].items():
        x = v['all'][f'x{JUDGE}']
        tt = '—' if v['all']['t20'] is None else f"{v['all']['t20']:.1f}"
        lines.append(f'| {v["label"]} | {v["n"]:,} | {v["stocks"]} | {_p(x.get("mean"))} | {_p(x.get("median"))} | '
                     f'{(x.get("pos") or 0) * 100:.0f}% | {_p(v["early"][f"x{JUDGE}"].get("mean"))} | '
                     f'{_p(v["late"][f"x{JUDGE}"].get("mean"))} | '
                     f'{tt} | '
                     f'{"yes" if v["passes"] else "no"} |')
    lines += ['', f'Any {"uptrend " if trend else ""}member day, 20 sessions, vs S&P: 2000–12 {_p(b["early"][JUDGE]["mean"])}, '
              f'2013–now {_p(b["late"][JUDGE]["mean"])} (mean).', '',
              f'**Verdict:** the main signal {"passes" if r["main_passes"] else "does not pass"} '
              '(mean and median 20-session excess above any day in both halves, t ≥ 2.0 on monthly means).', '']
    if r['recent']:
        lines += ['## Latest main signals', '', ', '.join(f'{x["ticker"]} {x["date"]}' for x in r['recent']), '']
    return '\n'.join(lines)


def _yahoo(tickers):
    import yfinance as yf
    raw = yf.download(sorted(tickers), start='1998-01-01', auto_adjust=True, progress=False, threads=True,
                      group_by='ticker')
    errors = ' '.join(str(e) for e in getattr(yf.shared, '_ERRORS', {}).values())
    return raw, ('RateLimit' in errors or 'Too Many Requests' in errors)


def download(tickers, fetch=_yahoo, sleep=None):
    import time
    sleep = sleep or time.sleep
    frames = {}
    tickers = sorted(tickers)
    for i in range(0, len(tickers), CHUNK):
        batch = tickers[i:i + CHUNK]
        raw = None
        for attempt in range(RETRIES):
            raw, throttled = fetch(batch)
            if not throttled or attempt == RETRIES - 1:
                break
            sleep(PAUSE * (attempt + 1))
        if raw is None or not len(raw):
            continue
        for t in batch:
            try:
                # yfinance returns (ticker, field) columns even for one ticker (CI run 52009294662)
                f = raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw
            except KeyError:
                continue
            f = f[['Open', 'High', 'Low', 'Close', 'Volume']].astype('float64').dropna(subset=['Close'])
            if len(f):
                f.index = f.index.tz_localize(None) if f.index.tz is not None else f.index
                frames[t] = f
        sleep(2)
    return frames


def main():
    import panic_backtest as pb
    import panic_history as ph
    rows = pb.fetch_members()
    tickers = sorted({pb.yahoo(t) for d, m in rows if d >= START - pd.Timedelta(days=400) for t in m})
    frames = download(tickers + ['^GSPC'])
    idx = frames.pop('^GSPC')
    members = ph.membership(rows, idx.index, list(frames))
    OUT_JSON.parent.mkdir(exist_ok=True)
    for trend, out_json, out_md in ((False, OUT_JSON, OUT_MD), (True, OUT_JSON_TREND, OUT_MD_TREND)):
        result = study(frames, idx, members, trend=trend)
        meta = {'asof': str(idx.index[-1].date()), 'stocks': len(frames), 'missing': len(tickers) - len(frames),
                'trend': trend}
        result['meta'] = meta
        out_json.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
        out_md.write_text(report(result, meta), encoding='utf-8')
        print(report(result, meta))


if __name__ == '__main__':
    main()
