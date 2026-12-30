#!/usr/bin/env python3
"""
macro.py &middot; what regime are we ACTUALLY in
=========================================
The engine's regime_scores() answers "which regime does this STOCK suit".
It never answered "which regime are we IN". That gap made the whole column
abstract. This closes it, and the good idea comes from the Streamlit macro
dashboard: read the regime off market data instead of guessing.

  GROWTH impulse    = 6-month rate of change of  SPY (earnings expectations)
                      and copper (global industrial demand), averaged
  INFLATION impulse = 6-month rate of change of  crude oil (cost push)
                      and the US 10-year yield (market expectations), averaged

     growth+  inflation+   REFLATION
     growth+  inflation-   GOLDILOCKS
     growth-  inflation+   STAGFLATION
     growth-  inflation-   RECESSION

Plus a recession score from four independent, checkable series:
  yield curve (^TNX - ^FVX)   banking credit stress
  RHI vs its 200d             staffing leads hiring and firing
  IYT vs its 200d             transports are physical GDP, not sentiment
  XLY / XLP vs its 50d        discretionary over staples is consumer nerve

And VIX, which matters directly: the tranche rule uses VIX > 25.

No inputs, no opinions. Everything here is a number off a price series.

The market quadrant alone cannot see the economy: a rising stock market reads
as "growth" even while hiring stalls, and the INFLATION regime was unreachable.
The live regime therefore also uses dated official US data from FRED (CPI,
unemployment, payrolls). Each input becomes a signal in [-1, 1]; a growth
score and an inflation score are their averages, and all five regimes are
reachable. Without economic data the legacy market quadrant is used and the
reading is marked MARKET_ONLY.

The classifier reads the market impulses as their mean over the last 21
common-date sessions, not the latest close (see REGIME_SMOOTHING_SESSIONS).
"""
import csv
import io
import json
import math
import time
import urllib.request
from datetime import datetime, timezone
from path_features import diagnostics as path_diagnostics

try:
    import yfinance as yf
except ImportError:
    yf = None

SERIES = ['SPY', 'HG=F', 'CL=F', '^TNX', '^VIX', '^FVX', 'RSP', 'IYT', 'RHI', 'XLY', 'XLP']

RETRY_PAUSES = (15, 60)   # seconds; without these series every company loses its label (29 Dec 2026)


def _closes(series=None, period='2y'):
    if yf is None: return {}
    out = {}
    for pause in (0, *RETRY_PAUSES):
        missing = [s for s in series or SERIES if s not in out]
        if not missing: break
        if pause:
            print(f'Macro series missing, trying again in {pause}s:', ', '.join(missing))
            time.sleep(pause)
        for s in missing:
            try:
                h = yf.Ticker(s).history(period=period, auto_adjust=False)
                if h is None or h.empty: continue
                c = h['Close'].dropna()
                if len(c): out[s] = c
            except Exception as exc:
                print('Macro series', s, 'failed:', type(exc).__name__)
    return out

# When Yahoo refuses the market series (rate limit, 29 Dec 2026: two builds without a single label), each missing
# series is read from the newest stored build. Only while its last close is at most this many calendar days old.
# VIX is a reading of the moment (tranche rule), so it stays unknown instead.
SERIES_MAX_DAYS = 5
NEVER_CARRIED = ('^VIX',)


def carry_series(closes, history_dir='history', today=None):
    """Return (closes with missing series filled from stored builds, {symbol: date of its last close})."""
    import glob
    out, carried = dict(closes or {}), {}
    missing = [s for s in SERIES if s not in out and s not in NEVER_CARRIED]
    today = today or datetime.now(timezone.utc).date()
    for path in sorted(glob.glob(f'{history_dir}/runs/20*.json'), reverse=True) if missing else ():
        try:
            built = datetime.strptime(path.replace('\\', '/').rsplit('/', 1)[-1][:8], '%Y%m%d').date()
        except ValueError:
            continue
        if not missing or (today - built).days > SERIES_MAX_DAYS:
            break
        try:
            with open(path, encoding='utf-8') as fh:
                macro = (json.load(fh).get('_evidence') or {}).get('macro') or {}
        except (OSError, ValueError, AttributeError):
            continue
        stored = (macro.get('input_series') or {}) if macro.get('ok') else {}
        for symbol in list(missing):
            rows = stored.get(symbol)
            if not rows:
                continue
            missing.remove(symbol)          # the newest stored copy decides; older builds only hold older closes
            last = rows[-1]['date'][:10]
            if (today - datetime.strptime(last, '%Y-%m-%d').date()).days > SERIES_MAX_DAYS:
                continue
            import pandas as pd
            index = pd.to_datetime([r['date'] for r in rows], utc=True).tz_convert('America/New_York')
            out[symbol] = pd.Series([float(r['close']) for r in rows], index=index)
            carried[symbol] = last
    if carried:
        print('Macro series carried from the last stored build:',
              ', '.join(f'{s} {d}' for s, d in carried.items()))
    return out, carried


def _roc(ser, days=126, back=0):
    """6-month rate of change as it stood `back` trading days ago.
       back=0 is today; back=63 is the same reading a quarter ago."""
    if ser is None or len(ser) < days + back + 1: return None
    a = float(ser.iloc[-1 - back]); b = float(ser.iloc[-days - back - 1])
    return None if not b else (a / b - 1)

def _vs_ma(ser, n=200):
    if ser is None or len(ser) < n: return None
    return float(ser.iloc[-1]) > float(ser.rolling(n).mean().iloc[-1])


def _point(c, back):
    gs = [x for x in (_roc(c.get('SPY'), back=back), _roc(c.get('HG=F'), back=back)) if x is not None]
    is_ = [x for x in (_roc(c.get('CL=F'), back=back), _roc(c.get('^TNX'), back=back)) if x is not None]
    if not gs or not is_: return None
    return (round(100*sum(gs)/len(gs), 2), round(100*sum(is_)/len(is_), 2))

def quadrant_of(g, i):
    return ('REFLATION'   if g >= 0 and i >= 0 else
            'GOLDILOCKS'  if g >= 0 and i <  0 else
            'STAGFLATION' if g <  0 and i >= 0 else 'RECESSION')

def trail(c=None):
    """Where the economy has been, as a path through the growth/inflation grid.
       Each point is the SAME 6-month impulse calculation evaluated at an earlier
       endpoint. The path is not a model and not a forecast -- it is one statistic
       read at six moments, which is the only honest way to show direction."""
    if c is None: c = _closes()
    if not c: return []
    out = []
    for back, label in ((252,'12m'), (189,'9m'), (126,'6m'), (63,'3m'), (21,'1m'), (0,'now')):
        p = _point(c, back)
        if p: out.append(dict(label=label, back=back, g=p[0], i=p[1],
                              quadrant=quadrant_of(p[0], p[1])))
    return out

def heading(tr):
    """Direction of travel from three readings ago to now. A DESCRIPTION of the
       path, not an extrapolation of it."""
    if len(tr) < 3: return None
    now, prev = tr[-1], tr[-3]
    dg, di = now['g'] - prev['g'], now['i'] - prev['i']
    if abs(dg) < 0.5 and abs(di) < 0.5:
        return dict(dg=round(dg,2), di=round(di,2), toward=now['quadrant'], note='stalled')
    tg = quadrant_of(now['g'] + dg, now['i'] + di)
    return dict(dg=round(dg,2), di=round(di,2), toward=tg,
                note=('holding' if tg == now['quadrant'] else 'crossing'))


# ---------------- official economic data ----------------
FRED_SERIES = {'cpi': 'CPIAUCSL', 'unemployment': 'UNRATE', 'payrolls': 'PAYEMS'}
FRED_URL = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id={}'
REGIME_BASIS = 'MARKET_AND_ECONOMIC_DATA'


def _fred(series_id, timeout=20):
    """Monthly observations [(YYYY-MM-DD, value)], oldest first; '.' rows skipped."""
    request = urllib.request.Request(FRED_URL.format(series_id),
                                     headers={'User-Agent': 'Mozilla/5.0 (InvestorAce macro research)',
                                              'Accept': 'text/csv,*/*'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        text = response.read().decode('utf-8')
    rows = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) != 2:
            continue
        try:
            value = float(row[1])
            datetime.strptime(row[0], '%Y-%m-%d')
        except ValueError:
            continue
        if math.isfinite(value):
            rows.append((row[0], value))
    return rows


# The same three BLS series, read from the BLS public API when FRED refuses.
BLS_SERIES = {'cpi': 'CUSR0000SA0', 'unemployment': 'LNS14000000', 'payrolls': 'CES0000000001'}
BLS_URL = 'https://api.bls.gov/publicAPI/v1/timeseries/data/{}'


def _bls(series_id, timeout=20):
    """Monthly observations [(YYYY-MM-01, value)], oldest first, from BLS API v1."""
    request = urllib.request.Request(BLS_URL.format(series_id),
                                     headers={'User-Agent': 'InvestorAce macro (research)'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode('utf-8'))
    if payload.get('status') != 'REQUEST_SUCCEEDED':
        raise ValueError('BLS status ' + str(payload.get('status')))
    rows = []
    for series in (payload.get('Results') or {}).get('series') or []:
        for item in series.get('data') or []:
            period = str(item.get('period', ''))
            if not period.startswith('M') or period == 'M13':
                continue
            try:
                value = float(str(item.get('value')).replace(',', ''))
                stamp = f"{int(item['year']):04d}-{int(period[1:]):02d}-01"
            except (KeyError, TypeError, ValueError):
                continue
            if math.isfinite(value):
                rows.append((stamp, value))
    return sorted(rows)


ECONOMIC_LOG = []


def economic_data(fetch=_fred, fallback=_bls, log=None):
    """Last 40 monthly observations per series; FRED first, BLS as fallback.

    A series both sources fail on is simply absent. Each outcome is logged so
    a build shows why the regime fell back to market data only."""
    out, notes = {}, []
    for key, series_id in FRED_SERIES.items():
        rows, source = [], 'FRED'
        try:
            rows = fetch(series_id)
        except Exception as exc:
            notes.append(f'{key}: FRED failed ({type(exc).__name__}: {str(exc)[:80]})')
        if not rows and fallback is not None:
            source = 'BLS'
            try:
                rows = fallback(BLS_SERIES[key])
            except Exception as exc:
                notes.append(f'{key}: BLS failed ({type(exc).__name__}: {str(exc)[:80]})')
        if rows:
            out[key] = [{'date': d, 'value': v} for d, v in rows[-40:]]
            notes.append(f'{key}: {source} ok, {len(rows)} rows, last {rows[-1][0]}')
    ECONOMIC_LOG[:] = notes
    (log or print)('Economic data: ' + '; '.join(notes))
    return out


def _month(date_text):
    year, month = int(date_text[:4]), int(date_text[5:7])
    return year * 12 + month - 1


def _by_month(rows):
    """{month index: value}; a month the agency never published simply is absent."""
    out = {}
    for row in rows or []:
        try:
            out[_month(row['date'])] = float(row['value'])
        except (KeyError, TypeError, ValueError):
            continue
    return out


def economic_signals(data):
    """Dated readings derived from official monthly data; short series are omitted.

    Every comparison is by calendar month, never by list position: BLS did
    not publish October 2025 (government shutdown), and a positional lookup
    then compared September 2026 with August 2025.
    """
    out = {}
    data = data or {}
    cpi = _by_month(data.get('cpi'))
    if cpi:
        last = max(cpi)
        bridged = []

        def level(m):
            # BLS never published October 2025 (shutdown). From November 2026 that hole is the year-ago base of the
            # newest CPI, and the whole inflation input dropped out of the regime (30 Nov 2026: inflation score
            # 0.01 on the market impulse alone, while CPI ran near 4%). A single unpublished month between two
            # published ones is bridged by their geometric mean, and the reading says so.
            if m in cpi:
                return cpi[m]
            if m - 1 in cpi and m + 1 in cpi:
                bridged.append(m)
                return math.sqrt(cpi[m - 1] * cpi[m + 1])
            return None

        def yoy(m):
            a, b = level(m), level(m - 12)
            return 100 * (a / b - 1) if a is not None and b is not None and b > 0 else None
        now, before = yoy(last), yoy(last - 3)
        if now is not None and before is not None:
            out.update(cpi_yoy=round(now, 2), cpi_yoy_3m_change=round(now - before, 2),
                       cpi_date=data['cpi'][-1]['date'])
            if bridged:
                out['cpi_bridged_months'] = sorted({f'{m // 12}-{m % 12 + 1:02d}' for m in bridged})
    unemployment = _by_month(data.get('unemployment'))
    if unemployment:
        last = max(unemployment)
        def avg3(m):
            values = [unemployment.get(m - k) for k in range(3)]
            known = [v for v in values if v is not None]
            return sum(known) / len(known) if len(known) >= 2 else None
        prior = [avg3(m) for m in range(last - 12, last)]
        prior = [v for v in prior if v is not None]
        current = avg3(last)
        if current is not None and len(prior) >= 10:
            # Sahm-type gap: 3-month average versus its low over the prior 12 months.
            out.update(unemployment=unemployment[last], unemployment_gap=round(current - min(prior), 2),
                       unemployment_date=data['unemployment'][-1]['date'])
            year_ago = avg3(last - 12)
            if year_ago is not None:
                out['unemployment_12m_change'] = round(current - year_ago, 2)
    payrolls = _by_month(data.get('payrolls'))
    if payrolls:
        last = max(payrolls)
        if last - 3 in payrolls:
            out.update(payrolls_3m_avg_thousands=round((payrolls[last] - payrolls[last - 3]) / 3, 1),
                       payrolls_date=data['payrolls'][-1]['date'])
    return out


def _clip(x):
    return max(-1.0, min(1.0, x))


# The 6-month impulse read at a single close is noise-dominated: the daily
# endpoint and the daily base date both move. Consecutive builds from 30 Oct
# to 3 Nov 2026 read the inflation impulse as 7.4, 4.4, 0.2, 0.4, 3.4 and 2.6%,
# and the regime flipped INFLATION -> REFLATION with no new economic data,
# moving NVDA's current fit from 8 to 62. The classifier therefore reads the
# mean of the last 21 common-date sessions, about one month, which is the
# cadence of the official CPI, unemployment and payroll data it is combined
# with. The single-close impulse stays on display, labelled as such.
REGIME_SMOOTHING_SESSIONS = 21


def smoothed_impulses(points, sessions=REGIME_SMOOTHING_SESSIONS):
    """Mean market growth/inflation impulse over the last `sessions` aligned points.

    `points` come from aligned_path: same dates for all four proxies, no
    forward filling. Fewer points than `sessions` returns None; the caller then
    falls back to the latest close and says so."""
    if not points or len(points) < sessions:
        return None
    window = points[-sessions:]
    values = [(finite(p.get('g')), finite(p.get('i'))) for p in window]
    if any(g is None or i is None for g, i in values):
        return None
    return dict(growth=sum(g for g, _ in values) / sessions,
                inflation=sum(i for _, i in values) / sessions,
                sessions=sessions, start=window[0]['date'], end=window[-1]['date'])


def finite(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def boundary_margin(reading):
    """Distance of the deciding scores from the nearest regime boundary.

    Growth splits at 0; with growth >= 0 inflation splits at 0 and 0.5, with
    growth < 0 at 0. A small margin means a small change in any input can move
    the regime, so the reading is shown with it."""
    gs, is_ = (reading or {}).get('growth_score'), (reading or {}).get('inflation_score')
    if gs is None or is_ is None:
        return None
    edges = [abs(gs), abs(is_)] + ([abs(is_ - 0.5)] if gs >= 0 else [])
    return round(min(edges), 2)


# Payroll growth that keeps unemployment steady. Estimates for 2026 range from
# under 10k (Federal Reserve FEDS Notes, 2 Apr 2026) through 15-68k
# (AEI-Brookings scenarios) to 87k (CBO, Jan 2026); the Blue Chip consensus was
# 55k (St. Louis Fed, Mar 2026). The former 75k sat near the top of that range
# and read 51k a month in Aug-Sep 2026 as a contraction signal.
PAYROLL_BREAKEVEN_THOUSANDS = 50.


def labour_signal(gap, change_12m):
    """Unemployment as a growth input: flat is neutral, not the maximum.

    The former (0.3 - gap) / 0.3 is a deterioration detector: a gap of 0 (no
    rise from the 12-month low) read +1, the strongest growth signal, for an
    unchanged unemployment rate. Now the signal is positive only if the rate
    fell over twelve months (-0.5pp = +1) and the detector still pulls it down
    as soon as the rate rises from its low (Sahm-type 0.5pp gap reads -0.67)."""
    detector = (0.3 - gap) / 0.3
    trend = -change_12m / 0.5 if change_12m is not None else 0.
    return _clip(min(trend, detector))


# One-month spread of the growth and inflation scores: sample standard deviation
# of the 16 month-to-month changes Jun 2025-Oct 2026, rebuilt from the archived
# inputs of the 2026-11-04 build with this classifier
# (tests/fixtures/regime_monthly_scores.json). The hard regime changed 10 times
# in those 16 months.
REGIME_SCORE_STEP = dict(growth=0.23, inflation=0.34)


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def regime_weights(gs, is_, step=None):
    """Weight of each regime: the share of a one-month move that leaves the reading on its side.

    The boundaries (growth 0; inflation 0 and 0.5) are lines through a noisy
    reading. Treating the next month's score as normal around today's with the
    observed one-month spread gives a weight per regime that varies smoothly:
    the 2026-11-04 reading, 0.09 inside INFLATION, is 59% INFLATION / 34% REFLATION, not 100/0.
    The weights are a statement about measurement noise, not a forecast."""
    step = step or REGIME_SCORE_STEP
    up = _phi(gs / step['growth'])
    hot, warm = _phi((is_ - 0.5) / step['inflation']), _phi(is_ / step['inflation'])
    return {'GOLDILOCKS': up * (1 - warm), 'REFLATION': up * (warm - hot), 'INFLATION': up * hot,
            'STAGFLATION': (1 - up) * warm, 'RECESSION': (1 - up) * (1 - warm)}


# Fallback when an official series is missing from today's download (shutdown, an unpublished month, FRED and BLS
# both down): the last stored reading of that input, at most CARRY_MAX_DAYS old, marked as carried. Tested in
# regime_nowcast_study.py on 2016-2026: the official inputs carried forward two months matched the official regime
# in 59% of months, a market-data nowcast of them in 46% and the market-only quadrant in 37%.
CARRY_MAX_DAYS = 120
CARRY_KEYS = {'cpi': ('cpi_yoy', 'cpi_yoy_3m_change', 'cpi_date'),
              'unemployment': ('unemployment', 'unemployment_gap', 'unemployment_12m_change', 'unemployment_date'),
              'payrolls': ('payrolls_3m_avg_thousands', 'payrolls_date')}


def carry_forward(signals, history_dir='history', today=None):
    """Fill each input missing from `signals` with its newest stored value in history/*.json (`_evidence.macro.
    economic`), if that is at most CARRY_MAX_DAYS older than today. Returns a new dict; 'carried' names what was filled."""
    import glob
    out = dict(signals or {})
    missing = [k for k, keys in CARRY_KEYS.items() if out.get(keys[0]) is None]
    if not missing:
        return out
    today = today or datetime.now(timezone.utc).date()
    carried = {}
    for path in sorted(glob.glob(f'{history_dir}/20??-??-??.json'), reverse=True):
        if not missing:
            break
        try:
            stamp = datetime.strptime(path[-15:-5], '%Y-%m-%d').date()
        except ValueError:
            continue
        if (today - stamp).days > CARRY_MAX_DAYS:
            break
        try:
            with open(path, encoding='utf-8') as fh:
                old = ((json.load(fh).get('_evidence') or {}).get('macro') or {}).get('economic') or {}
        except (OSError, ValueError, AttributeError):
            continue
        for k in list(missing):
            keys = CARRY_KEYS[k]
            if old.get(keys[0]) is not None:
                out.update({x: old[x] for x in keys if x in old})
                carried[k] = old.get(keys[-1]) or str(stamp)
                missing.remove(k)
    if carried:
        out['carried'] = carried
    return out


def classify(growth, inflation, signals=None):
    """Five-regime reading from market impulses (percent) and economic signals.

    growth score    = mean(market growth/10, labour signal (see labour_signal),
                           payrolls (avg - 50k)/75k)
    inflation score = mean(market inflation/20, CPI (yoy - 2.5)/1.5,
                           CPI trend change/0.5)
    growth >= 0: INFLATION if inflation >= 0.5, REFLATION if >= 0, else GOLDILOCKS
    growth <  0: STAGFLATION if inflation >= 0, else RECESSION
    `weights` spreads the reading over the five regimes (regime_weights).
    """
    signals = signals or {}
    g = {'market': _clip(growth / 10)}
    i = {'market': _clip(inflation / 20)}
    if signals.get('unemployment_gap') is not None:
        g['labour'] = labour_signal(signals['unemployment_gap'], signals.get('unemployment_12m_change'))
    if signals.get('payrolls_3m_avg_thousands') is not None:
        g['payrolls'] = _clip((signals['payrolls_3m_avg_thousands'] - PAYROLL_BREAKEVEN_THOUSANDS) / 75)
    if signals.get('cpi_yoy') is not None:
        i['cpi_level'] = _clip((signals['cpi_yoy'] - 2.5) / 1.5)
    if signals.get('cpi_yoy_3m_change') is not None:
        i['cpi_trend'] = _clip(signals['cpi_yoy_3m_change'] / 0.5)
    economic = len(g) + len(i) > 2
    if not economic:
        regime = quadrant_of(growth, inflation)
        return dict(regime=regime, basis='MARKET_ONLY', growth_score=None, inflation_score=None,
                    components=None, weights={regime: 1.0})
    gs, is_ = sum(g.values()) / len(g), sum(i.values()) / len(i)
    regime = (('INFLATION' if is_ >= 0.5 else 'REFLATION' if is_ >= 0 else 'GOLDILOCKS')
              if gs >= 0 else ('STAGFLATION' if is_ >= 0 else 'RECESSION'))
    return dict(regime=regime, basis=REGIME_BASIS, growth_score=round(gs, 2),
                inflation_score=round(is_, 2),
                components={'growth': {k: round(v, 2) for k, v in g.items()},
                            'inflation': {k: round(v, 2) for k, v in i.items()}},
                weights={k: round(v, 4) for k, v in regime_weights(gs, is_).items()})


def read_macro(closes=None):
    """Returns the live regime, the two impulses, a recession score and VIX.

    `closes` are series this build already downloaded. Only a missing one is asked for again: by the end of a
    build the universe has often used up Yahoo's limit, and the second download then lost the regime."""
    closes = dict(closes or {})
    if any(s not in closes for s in SERIES):
        closes = {**closes, **_closes([s for s in SERIES if s not in closes])}
    c, carried = carry_series(closes)
    if not c:
        return dict(ok=False, note='no market data')

    g_eq, g_cu = _roc(c.get('SPY')), _roc(c.get('HG=F'))
    i_oil, i_ty = _roc(c.get('CL=F')), _roc(c.get('^TNX'))
    gs = [x for x in (g_eq, g_cu) if x is not None]
    is_ = [x for x in (i_oil, i_ty) if x is not None]
    if not gs or not is_:
        return dict(ok=False, note='insufficient history for the impulses')

    growth = 100 * sum(gs) / len(gs)
    infl   = 100 * sum(is_) / len(is_)
    # Research observations require all four proxy series on exactly the same
    # dates, never positional alignment. The regime reads their 21-session mean.
    points = aligned_path(c)
    smooth = smoothed_impulses(points)
    if smooth:
        regime_input = dict(basis='MEAN_OF_SESSIONS', growth=round(smooth['growth'], 2),
                            inflation=round(smooth['inflation'], 2), sessions=smooth['sessions'],
                            start=smooth['start'], end=smooth['end'])
        regime_growth, regime_inflation = smooth['growth'], smooth['inflation']
    else:
        regime_input = dict(basis='LATEST_CLOSE', growth=round(growth, 2), inflation=round(infl, 2),
                            sessions=1, start=None, end=None)
        regime_growth, regime_inflation = growth, infl
    market_regime = quadrant_of(regime_growth, regime_inflation)
    economy = economic_data()
    signals = carry_forward(economic_signals(economy))
    reading = classify(regime_growth, regime_inflation, signals)
    regime = reading['regime']

    # recession score, 0-100, four independent legs
    score, legs = 0, []
    tnx, fvx = c.get('^TNX'), c.get('^FVX')
    if tnx is not None and fvx is not None:
        curve = float(tnx.iloc[-1]) - float(fvx.iloc[-1])
        if curve < 0:
            score += 35; legs.append(f'yield curve inverted ({curve:+.2f}pp) &mdash; banks lend less')
    if _vs_ma(c.get('RHI')) is False:
        score += 25; legs.append('staffing stocks below their 200-day &mdash; temp hiring slowing')
    if _vs_ma(c.get('IYT')) is False:
        score += 25; legs.append('transports below their 200-day &mdash; physical goods volume falling')
    xly, xlp = c.get('XLY'), c.get('XLP')
    if xly is not None and xlp is not None and len(xly) > 50 and len(xlp) > 50:
        ratio = (xly / xlp).dropna()
        if len(ratio) > 50 and float(ratio.iloc[-1]) < float(ratio.rolling(50).mean().iloc[-1]):
            score += 15; legs.append('staples beating discretionary &mdash; consumer defensive')

    vix = float(c['^VIX'].iloc[-1]) if '^VIX' in c else None
    vix_state = (None if vix is None else
                 'CRASH'        if vix > 28 else
                 'STRESSED'     if vix > 20 else
                 'COMPLACENT'   if vix < 12 else 'CALM')

    breadth = None
    if 'RSP' in c and 'SPY' in c and len(c['RSP']) > 50:
        r = (c['RSP'] / c['SPY']).dropna()
        if len(r) > 50:
            breadth = 'broadening' if float(r.iloc[-1]) > float(r.rolling(50).mean().iloc[-1]) else 'narrowing'

    tr = trail(c)
    raw = {sym: [{'date': idx.isoformat(), 'close': float(value)}
                  for idx, value in series.items()]
           for sym, series in c.items()}
    return dict(ok=True, regime=regime, market_regime=market_regime, carried_series=carried,
                regime_basis=reading['basis'], growth_score=reading['growth_score'],
                inflation_score=reading['inflation_score'], regime_components=reading['components'],
                regime_input=regime_input, regime_margin=boundary_margin(reading),
                regime_weights=reading.get('weights'),
                economic=signals, economic_series=economy,
                economic_source='FRED or BLS API (CPI-U, unemployment rate, nonfarm payrolls); monthly, latest vintage',
                economic_log=list(ECONOMIC_LOG),
                trail=tr, heading=heading(tr), growth=round(growth, 1), inflation=round(infl, 1),
                path_points=points, path_diagnostics=path_diagnostics(points),
                input_series=raw, source='Yahoo market-price proxies; unadjusted closes',
                source_vintage='retrieved-now; historical closes may be revised',
                recession_score=score, recession_legs=legs, vix=vix, vix_state=vix_state,
                breadth=breadth,
                detail={'SPY 6m': None if g_eq is None else round(100*g_eq,1),
                        'Copper 6m': None if g_cu is None else round(100*g_cu,1),
                        'Oil 6m': None if i_oil is None else round(100*i_oil,1),
                        '10Y 6m': None if i_ty is None else round(100*i_ty,1)},
                ts=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))

def aligned_path(closes, lookback=126, window=126):
    """Common-date proxy path, with no forward filling or future interpolation."""
    keys = ('SPY', 'HG=F', 'CL=F', '^TNX')
    if any(k not in closes for k in keys):
        return []
    series = {k: {idx.date().isoformat(): float(v) for idx, v in closes[k].items()
                  if math.isfinite(float(v))} for k in keys}
    dates = sorted(set.intersection(*(set(s) for s in series.values())))
    points = []
    for j in range(max(lookback, len(dates) - window), len(dates)):
        now, prev = dates[j], dates[j - lookback]
        if any(series[k][prev] == 0 for k in keys):
            continue
        roc = {k: 100 * (series[k][now] / series[k][prev] - 1) for k in keys}
        points.append({'date': now, 'g': (roc['SPY'] + roc['HG=F']) / 2,
                       'i': (roc['CL=F'] + roc['^TNX']) / 2,
                       'spy_close': series['SPY'][now]})
    return points


if __name__ == '__main__':
    print(json.dumps(read_macro(), indent=1))


# =====================================================================
# SECTOR PERFORMANCE
#
# The eleven SPDR sector ETFs, rebased and measured over 1/3/5/10 years.
# The point is not the league table. It is that the ordering IS a regime
# reading: a decade in which technology triples and energy goes nowhere
# is a decade of falling discount rates, and the framework's REFLATION
# affinities are a bet that the ordering inverts. Putting the two side
# by side is the only way to see whether that bet is contrarian or late.
# =====================================================================
SECTOR_ETF = {
    'XLK':  'Technology',      'XLV': 'Health Care',    'XLE': 'Energy',
    'XLF':  'Financials',      'XLP': 'Cons. Staples',  'XLY': 'Cons. Discretionary',
    'XLI':  'Industrials',     'XLB': 'Materials',      'XLU': 'Utilities',
    'XLRE': 'Real Estate',     'XLC': 'Comm. Services', 'SPY': 'S&P 500',
}
# how each maps onto the engine's affinity tables, so the two can be compared
SECTOR_TO_ENGINE = {
    'XLK':'Technology','XLV':'Healthcare','XLE':'Energy','XLF':'Info Svcs',
    'XLP':'Consumer Defensive','XLY':'Consumer Cyclical','XLI':'Industrials',
    'XLB':'Materials','XLU':'Utilities','XLRE':'REIT','XLC':'Communication Services',
}

def sector_performance(years=10):
    """Annualised total return over several windows, plus a rebased path."""
    if yf is None: return {}
    out, paths, dates = {}, {}, None
    for sym, name in SECTOR_ETF.items():
        try:
            h = yf.Ticker(sym).history(period=f'{years}y', auto_adjust=True)
            if h is None or h.empty: continue
            c = h['Close'].dropna()
            if len(c) < 260: continue
            row = {'name': name, 'sym': sym}
            for w, lbl in ((252,'1y'), (756,'3y'), (1260,'5y'), (2520,'10y')):
                if len(c) > w:
                    tot = float(c.iloc[-1]) / float(c.iloc[-w-1]) - 1
                    row[lbl] = round(100 * ((1 + tot) ** (252.0/w) - 1), 2)
                else:
                    row[lbl] = None
            out[sym] = row
            m = c.resample('ME').last().dropna()
            paths[sym] = [round(100 * float(x) / float(m.iloc[0]), 1) for x in m]
            if dates is None or len(m) > len(dates):
                dates = [str(i)[:7] for i in m.index]
        except Exception:
            continue
    n = min((len(v) for v in paths.values()), default=0)
    paths = {k: v[-n:] for k, v in paths.items()}
    return dict(rows=out, paths=paths, dates=(dates[-n:] if dates else []), years=years)
