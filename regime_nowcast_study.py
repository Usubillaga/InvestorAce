"""Regime nowcast from market data (user's request, 1 Dec 2026): when official US data are missing (shutdown, an
unpublished month, a failed download), can copper, gold, oil, rates, inflation-protected bonds, staffing, transports
and consumer stocks estimate the economic inputs of the regime well enough to replace them?

Targets, monthly, as macro.classify uses them: the CPI level and CPI trend signals (inflation side) and the labour
and payroll signals (growth side), computed with macro.economic_signals from FRED (CPIAUCSL, UNRATE, PAYEMS) exactly
as the live regime does, plus the resulting regime.

Market features at each month end (known in real time; official data for that month come weeks later):
  copper, oil, gold, S&P 500 6-month change; 10-year yield 6-month change; TIP/IEF 6-month change (an inflation
  breakeven proxy); copper/gold 6-month change; RHI (staffing) and IYT (transports) against their 200-day mean;
  XLY/XLP 6-month change; the market growth and inflation impulses of the live regime (monthly means).

Each target signal is fitted by least squares (ridge 1.0 on standardised features) on 2004-2015 and tested on
2016-now. Two baselines, both available when data go missing:
  carry-forward: the last official signal 2 months earlier (a gap usually means the newest one or two releases)
  market-only:   the live classifier with no economic data (the old MARKET_ONLY quadrant)
The rule, fixed before the run: the nowcast may stand in for missing data only if, on 2016-now, its regime agrees
with the official regime more often than both baselines and at least 70% of the months. Research only.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import macro

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'regime_nowcast.json'
OUT_MD = ROOT / 'backtests' / 'regime_nowcast.md'
FRED = {'cpi': 'CPIAUCSL', 'unemployment': 'UNRATE', 'payrolls': 'PAYEMS'}
YAHOO = ['SPY', 'HG=F', 'CL=F', 'GC=F', '^TNX', 'TIP', 'IEF', 'RHI', 'IYT', 'XLY', 'XLP']
TRAIN = ('2004-01-01', '2015-12-31')
TEST = ('2016-01-01', '2100-01-01')
TARGETS = ('cpi_level', 'cpi_trend', 'labour', 'payrolls')
RIDGE = 1.0
CARRY = 2
PASS_SHARE = 0.70


# ------------------------------------------------------------------ data
def fred_rows(series_id, root=ROOT):
    """[{'date', 'value'}] from .cache/fred-<id>.csv (written by the workflow's curl step), or None."""
    path = Path(root) / '.cache' / f'fred-{series_id}.csv'
    try:
        frame = pd.read_csv(path)
    except (OSError, ValueError):
        return None
    if frame.shape[1] != 2 or len(frame) < 100:
        return None
    frame.columns = ['date', 'value']
    frame['value'] = pd.to_numeric(frame['value'], errors='coerce')
    return [dict(date=d, value=float(v)) for d, v in frame.dropna().itertuples(index=False)]


BLS = {'cpi': 'CUSR0000SA0', 'unemployment': 'LNS14000000', 'payrolls': 'CES0000000001'}


def bls_rows(start=2002, end=None, post=None):
    """{name: [{'date', 'value'}]} for the three series from the BLS API v2, ten years per request (the limit
    without a key). FRED did not answer GitHub's runners on 30 Nov and 1 Dec 2026."""
    import urllib.request
    from datetime import date
    end = end or date.today().year

    def _post(body):
        req = urllib.request.Request('https://api.bls.gov/publicAPI/v2/timeseries/data/', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'User-Agent': 'InvestorAce research'})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    post = post or _post
    out = {k: {} for k in BLS}
    names = {v: k for k, v in BLS.items()}
    for y0 in range(start, end + 1, 10):
        payload = post(dict(seriesid=list(BLS.values()), startyear=str(y0), endyear=str(min(end, y0 + 9))))
        if payload.get('status') != 'REQUEST_SUCCEEDED':
            raise RuntimeError('BLS: ' + str(payload.get('status')) + ' ' + str(payload.get('message')))
        for series in payload['Results']['series']:
            for item in series['data']:
                if not str(item['period']).startswith('M') or item['period'] == 'M13':
                    continue
                try:
                    value = float(str(item['value']).replace(',', ''))
                except ValueError:
                    continue
                out[names[series['seriesID']]][f"{int(item['year']):04d}-{int(item['period'][1:]):02d}-01"] = value
    return {k: [dict(date=d, value=v) for d, v in sorted(rows.items())] for k, rows in out.items()}


def official_series():
    """FRED when the curl step got it, else BLS; the source is reported."""
    fred = {k: fred_rows(v) for k, v in FRED.items()}
    if all(fred.values()):
        return fred, 'FRED'
    return bls_rows(), 'BLS API v2 (FRED unavailable)'


def official_signals(series, months):
    """{month (Timestamp, month start): {cpi_level, cpi_trend, labour, payrolls}} from the data published up to it."""
    out = {}
    for m in months:
        cut = m.strftime('%Y-%m-%d')
        data = {k: [r for r in rows if r['date'] <= cut] for k, rows in series.items()}
        s = macro.economic_signals(data)
        row = {}
        if s.get('cpi_yoy') is not None:
            row['cpi_level'] = macro._clip((s['cpi_yoy'] - 2.5) / 1.5)
            row['cpi_trend'] = macro._clip(s['cpi_yoy_3m_change'] / 0.5)
        if s.get('unemployment_gap') is not None:
            row['labour'] = macro.labour_signal(s['unemployment_gap'], s.get('unemployment_12m_change'))
        if s.get('payrolls_3m_avg_thousands') is not None:
            row['payrolls'] = macro._clip((s['payrolls_3m_avg_thousands'] - macro.PAYROLL_BREAKEVEN_THOUSANDS) / 75)
        out[m] = row
    return out


def features(close):
    """Monthly market features (month-start index for the month they describe) from daily closes."""
    c = close.ffill()
    roc = lambda s: s / s.shift(126) - 1
    daily = pd.DataFrame({
        'copper': roc(c['HG=F']), 'oil': roc(c['CL=F']), 'gold': roc(c['GC=F']), 'spx': roc(c['SPY']),
        'rates': c['^TNX'] - c['^TNX'].shift(126), 'breakeven': roc(c['TIP'] / c['IEF']),
        'cu_au': roc(c['HG=F'] / c['GC=F']), 'staffing': c['RHI'] / c['RHI'].rolling(200).mean() - 1,
        'transports': c['IYT'] / c['IYT'].rolling(200).mean() - 1, 'consumer': roc(c['XLY'] / c['XLP']),
        'g_market': 100 * (roc(c['SPY']) + roc(c['HG=F'])) / 2,
        'i_market': 100 * (roc(c['CL=F']) + roc(c['^TNX'])) / 2})
    monthly = daily.groupby(daily.index.to_period('M')).mean()
    monthly.index = monthly.index.to_timestamp()
    return monthly.dropna()


# ------------------------------------------------------------------ model
def fit(X, y, ridge=RIDGE):
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1
    Z = np.c_[np.ones(len(X)), (X - mu) / sd]
    reg = ridge * np.eye(Z.shape[1])
    reg[0, 0] = 0
    beta = np.linalg.solve(Z.T @ Z + reg, Z.T @ y)
    return lambda Xn: np.clip(np.c_[np.ones(len(Xn)), (Xn - mu) / sd] @ beta, -1, 1)


def _classify(g_market, i_market, sig):
    """macro.classify with the four signals given directly (same scores, same boundaries)."""
    g = [macro._clip(g_market / 10)] + [sig[k] for k in ('labour', 'payrolls') if sig.get(k) is not None]
    i = [macro._clip(i_market / 20)] + [sig[k] for k in ('cpi_level', 'cpi_trend') if sig.get(k) is not None]
    gs, is_ = sum(g) / len(g), sum(i) / len(i)
    return ('INFLATION' if is_ >= 0.5 else 'REFLATION' if is_ >= 0 else 'GOLDILOCKS') if gs >= 0 else \
        ('STAGFLATION' if is_ >= 0 else 'RECESSION')


def study(feat, official):
    cols = [c for c in feat.columns if c not in ('g_market', 'i_market')]
    months = [m for m in feat.index if all(k in official.get(m, {}) for k in TARGETS)]
    frame = feat.loc[months]
    y = pd.DataFrame({k: [official[m][k] for m in months] for k in TARGETS}, index=months)
    train = (frame.index >= TRAIN[0]) & (frame.index <= TRAIN[1])
    test = (frame.index >= TEST[0]) & (frame.index <= TEST[1])
    est = pd.DataFrame(index=months, columns=TARGETS, dtype=float)
    quality, models = {}, {}
    for k in TARGETS:
        models[k] = model = fit(frame.loc[train, cols].to_numpy(), y.loc[train, k].to_numpy())
        est[k] = model(frame[cols].to_numpy())
        a, b = est.loc[test, k], y.loc[test, k]
        carry = y[k].shift(CARRY).loc[test]
        quality[k] = dict(r=float(np.corrcoef(a, b)[0, 1]), mae=float((a - b).abs().mean()),
                          carry_mae=float((carry - b).abs().dropna().mean()))
    rows = []
    for m in frame.index[test]:
        gm, im = frame.loc[m, 'g_market'], frame.loc[m, 'i_market']
        off = _classify(gm, im, official[m])
        now = _classify(gm, im, est.loc[m].to_dict())
        i = months.index(m)
        carry = _classify(gm, im, official[months[i - CARRY]]) if i >= CARRY else None
        rows.append(dict(month=str(m.date())[:7], official=off, nowcast=now, carry=carry,
                         market_only=macro.quadrant_of(gm, im)))
    n = len(rows)
    agree = {k: sum(r[k] == r['official'] for r in rows) / n for k in ('nowcast', 'carry', 'market_only')}
    passes = agree['nowcast'] >= PASS_SHARE and agree['nowcast'] > agree['carry'] and agree['nowcast'] > agree['market_only']
    last = feat[cols].iloc[[-1]].to_numpy()
    now = dict(month=str(feat.index[-1].date())[:7], **{k: float(models[k](last)[0]) for k in TARGETS})
    return dict(schema='regime-nowcast-v1', months_test=n, features=cols, quality=quality, agreement=agree,
                passes=passes, recent=rows[-12:], now=now)


def report(r):
    p = lambda x: f'{100 * x:.0f}%'
    lines = ['# Regime nowcast from market data', '',
             f"Official data: {r.get('source', 'FRED')}. Test 2016-now, {r['months_test']} months. Signals fitted on 2004-2015 from: {', '.join(r['features'])}.", '',
             '| Signal | Correlation with official | Mean error | Mean error, carry-forward 2 months |', '|---|---:|---:|---:|']
    for k, q in r['quality'].items():
        lines.append(f"| {k} | {q['r']:.2f} | {q['mae']:.2f} | {q['carry_mae']:.2f} |")
    a = r['agreement']
    lines += ['', '| Regime from | Agrees with the official regime |', '|---|---:|',
              f"| Market nowcast of the economic data | {p(a['nowcast'])} |",
              f"| Official data carried forward 2 months | {p(a['carry'])} |",
              f"| Market only (no economic data) | {p(a['market_only'])} |", '',
              '| Month | Official | Nowcast | Carry-forward | Market only |', '|---|---|---|---|---|']
    for row in r['recent']:
        lines.append(f"| {row['month']} | {row['official']} | {row['nowcast']} | {row['carry'] or '—'} | {row['market_only']} |")
    n = r['now']
    lines += ['', f"Nowcast for {n['month']}: CPI level {n['cpi_level']:+.2f}, CPI trend {n['cpi_trend']:+.2f}, "
              f"labour {n['labour']:+.2f}, payrolls {n['payrolls']:+.2f} (signals from -1 to +1).", '',
              '**Verdict:** ' + ('passes: the nowcast may stand in for missing official data.' if r['passes'] else
                                 'does not pass: when official data are missing, carry the last official reading '
                                 'forward (or use the better baseline above) rather than this nowcast.'), '']
    return '\n'.join(lines)


def main():
    import yfinance as yf
    series, source = official_series()
    print('official data:', source, {k: len(v) for k, v in series.items()})
    raw = yf.download(YAHOO, start='2002-01-01', auto_adjust=True, progress=False, threads=False)['Close']
    raw.index = raw.index.tz_localize(None) if raw.index.tz is not None else raw.index
    feat = features(raw)
    official = official_signals(series, list(feat.index))
    r = study(feat, official)
    r['source'] = source
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    OUT_MD.write_text(report(r), encoding='utf-8')
    print(report(r))


if __name__ == '__main__':
    main()
