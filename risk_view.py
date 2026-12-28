"""Universe grouped by measured crash risk of its Weinstein sub-stage (asked for on 20 Dec 2026). Display only.

fetch   weekly closes (3 years of daily Yahoo bars folded into weeks ending Friday; the week in progress is dropped)
        for every universe member -> risk-view/substages.json with each stock's sub-stage and weeks in its stage.
render  site pages crash-risk.html (English), crash-risk.de.html, crash-risk.es.html: the eight sub-stages ordered by the crash rate measured in
        backtests/substage.md (2010-now, 13 weeks), each group sorted by the model score of the current build.

The backtest found no sub-stage that predicts returns (all |t| < 2), so this page ranks risk, not buy priority.
No label, score or trading rule reads these files.
"""
import argparse
import html
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import substage_backtest as sb

ROOT = Path(__file__).resolve().parent
DATA = Path('risk-view') / 'substages.json'
FAR_STUDY = ROOT / 'backtests' / 'far_high_risk.json'
FAR_WEEKS, FAR_DECILE = 52, 0.10   # far_high_risk_study.py: lowest 10% of close / 52-week high (passed, 27 Dec 2026)
BACKTEST = Path('backtests') / 'substage.json'
ALARM = Path('backtests') / 'top_bottom_v2.json'
ALARM_LOG = Path('risk-view') / 'top-alarm-log.jsonl'
ALARM_SINCE = '2026-12-21'      # prospective record starts with the owner's approval
PULLBACK = Path('backtests') / 'bottom_trend_combo.json'   # rule TB: the trend-base rule tested without the label
BASE_LOG = Path('risk-view') / 'trend-base-log.jsonl'
BASE_BAND = (0.0, 0.10)         # close 0-10% above the 10-month average: the base of the monthly uptrend
BASE_LABELS = ('Strong Buy', 'Buy')   # a positive model forecast (owner decision, 21 Dec 2026)
ALARM_MIN = 5                   # top score at or above which a stock is listed in the top alarm (owner decision)
NAME = {'2e': '2 early', '1l': '1 late', '1e': '1 early', '2l': '2 late', '4l': '4 late', '3e': '3 early',
        '4e': '4 early', '3l': '3 late', '5e': 'sideways early', '5l': 'sideways late'}
STAGE_COLOR = {'1': '#d29922', '2': '#3fb950', '3': '#db6d28', '4': '#e5534b', '5': '#8b949e'}
LABEL_COLOR = {'Strong Buy': '#2ea043', 'Buy': '#3fb950', 'Hold Positive': '#9aa0a6', 'Hold Negative': '#c38a4f',
               'Sell': '#e5534b'}
THIN = 0.01                     # sub-stages under 1% of the backtest's observations get a "few data" note


def current(close, volume=None):
    """dict(code, weeks, capped, bounce, vol, ud, ad) for the last completed week, or None without 44 weeks of data.
    ud/ad: 13-week up/down volume ratio and its class (A, N, D), None without volume.
    capped: the run starts with the series, so the stock may have been in the stage longer."""
    st = sb.stages(close)
    if not len(st) or st['code'].iloc[-1] is None:
        return None
    known = int(st['code'].notna().sum())
    weeks = int(st['weeks'].iloc[-1])
    vol = sb.volatility(close).iloc[-1]
    ud = sb.up_down(close, volume).iloc[-1] if volume is not None else None
    ad = sb.ad_label(ud) if ud is not None else None
    ud = None if ud is None or pd.isna(ud) else (99.0 if ud == float('inf') else round(float(ud), 3))
    return dict(code=st['code'].iloc[-1], weeks=weeks, capped=weeks >= known, bounce=bool(st['bounce'].iloc[-1]),
                vol=None if pd.isna(vol) else round(float(vol), 5), ud=ud, ad=ad)


def top_alarm(w):
    """(top score 0-7, conditions met) of the last completed week from weekly OHLCV (top_bottom_score_backtest), or
    (None, []) without 53 weeks of history."""
    import top_bottom_score_backtest as tb
    w = w.dropna(subset=['Close'])
    w = w[(w['Close'] > 0) & (w['Low'] > 0)]
    if len(w) < 60:
        return None, []
    s = tb.scores(w).iloc[-1]
    if pd.isna(s['top']):
        return None, []
    return int(s['top']), [f'T{i}' for i in range(1, 8) if bool(s[f'T{i}'])]


def monthly_trend(close):
    """(monthly uptrend, close vs 10-month average) from weekly closes, completed months only: the last month-end
    close above its 10-month average and that average higher than 3 months earlier (pullback_uptrend_backtest)."""
    close = close.dropna()
    if not len(close):
        return None, None
    m = close.resample('ME').last()
    if len(m) and m.index[-1] > close.index[-1]:      # the month in progress is not a completed month
        m = m.iloc[:-1]
    sma = m.rolling(10).mean()
    if len(sma.dropna()) < 4:
        return None, None
    up = bool(m.iloc[-1] > sma.iloc[-1] and sma.iloc[-1] > sma.iloc[-4])
    return up, round(float(close.iloc[-1] / sma.iloc[-1] - 1), 4)


def at_trend_base(row, record):
    """True when the stock is in a monthly uptrend, 0-10% above its 10-month average and labelled Buy or Strong Buy."""
    op = ((record or {}).get(row.get('t')) or {}).get('opportunity')
    label = op.get('label') if isinstance(op, dict) else None
    d = row.get('m10')
    return bool(row.get('mup') and d is not None and BASE_BAND[0] <= d <= BASE_BAND[1] and label in BASE_LABELS)


def log_alarms(path, out, closes):
    """Append this week's alarms to the prospective log (one JSON line per stock) unless the week is already in it.
    Each line keeps the close that week so the 13- and 26-week outcome can be checked later."""
    path = Path(path)
    week = out.get('week')
    if not week:
        return 0
    old = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    if any(json.loads(line).get('week') == week for line in old if line.strip()):
        return 0
    new = []
    for ticker, row in sorted(out['rows'].items()):
        c = closes.get(ticker)
        if (row.get('top') or 0) >= ALARM_MIN and c is not None and len(c):
            new.append(json.dumps(dict(week=week, ticker=ticker, top=row['top'], hits=row.get('top_hits') or [],
                                       vb=row.get('vb'), close=round(float(c.dropna().iloc[-1]), 4)), sort_keys=True))
    path.parent.mkdir(exist_ok=True)
    path.write_text('\n'.join(old + new) + ('\n' if old or new else ''), encoding='utf-8')
    return len(new)


def log_bases(path, out, closes, record):
    """Append this week's trend-base stocks (monthly uptrend, 0-10% above the 10-month average, Buy or Strong Buy)
    to their prospective log, once per week, with the close and the model label."""
    path = Path(path)
    week = out.get('week')
    if not week:
        return 0
    old = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    if any(json.loads(line).get('week') == week for line in old if line.strip()):
        return 0
    new = []
    for ticker, row in sorted(out['rows'].items()):
        c = closes.get(ticker)
        if at_trend_base(dict(row, t=ticker), record) and c is not None and len(c):
            op = (record.get(ticker) or {}).get('opportunity') or {}
            new.append(json.dumps(dict(week=week, ticker=ticker, label=op.get('label'), score=op.get('score'),
                                       m10=row.get('m10'), code=row.get('code'),
                                       close=round(float(c.dropna().iloc[-1]), 4)), sort_keys=True))
    path.parent.mkdir(exist_ok=True)
    path.write_text('\n'.join(old + new) + ('\n' if old or new else ''), encoding='utf-8')
    return len(new)


def nearness(close, high=None):
    """Last completed week's close / highest weekly high of the last FAR_WEEKS weeks (closes when no highs), or None."""
    c = pd.Series(close, dtype=float).dropna()
    h = pd.Series(high, dtype=float).reindex(c.index) if high is not None else c
    if len(c) < FAR_WEEKS:
        return None
    top = h.iloc[-FAR_WEEKS:].max()
    return None if not top or pd.isna(top) else round(float(c.iloc[-1] / top), 4)


def mark_far(rows):
    """Adds 'far' (True for the lowest FAR_DECILE of nearness this week, as in the study) to rows with a nearness."""
    vals = sorted(r['near'] for r in rows.values() if r.get('near') is not None)
    if len(vals) < 10:
        return
    cut = float(pd.Series(vals).quantile(FAR_DECILE))
    for r in rows.values():
        if r.get('near') is not None:
            r['far'] = bool(r['near'] <= cut)


def snapshot(weeklies, volumes=None, tops=None, highs=None):
    """{ticker: weekly closes} (+ weekly volumes) -> the risk-view file: each stock's sub-stage now, its volatility
    tercile and its accumulation/distribution class; `tops` ({ticker: (score, conditions)}) adds the top score;
    `highs` (weekly highs) the distance below the 52-week high and the far flag."""
    rows, missing, weeks = {}, [], set()
    volumes = volumes or {}
    tops = tops or {}
    highs = highs or {}
    for ticker, w in sorted(weeklies.items()):
        w = w.dropna() if w is not None else w
        now = current(w, volumes.get(ticker)) if w is not None and len(w) else None
        if now is None:
            missing.append(ticker)
            continue
        now['mup'], now['m10'] = monthly_trend(w)
        if ticker in tops and tops[ticker][0] is not None:
            now['top'], now['top_hits'] = tops[ticker]
        if ticker in highs:
            now['near'] = nearness(w, highs[ticker])
        rows[ticker] = now
        weeks.add(str(w.index[-1].date()))
    tickers = sorted(rows)
    for ticker, b in zip(tickers, sb.terciles([rows[t]['vol'] for t in tickers])):
        rows[ticker]['vb'] = b
    mark_far(rows)
    return dict(schema='risk-view-v4', fetched_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                week=max(weeks) if weeks else None, rows=rows, missing=missing)


def fetch(root=ROOT, log=print):
    import yfinance as yf
    import engine
    from weinstein_backtest import weekly
    symbols = {t: d['yf'] for t, d in engine.DATA.items() if d.get('yf')}
    raw = yf.download(sorted(set(symbols.values())), period='3y', auto_adjust=True, progress=False, threads=False,
                      group_by='ticker')
    have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
    bars = {t: weekly(raw[y][['Open', 'High', 'Low', 'Close', 'Volume']]) if y in have else None
            for t, y in symbols.items()}
    out = snapshot({t: None if b is None else b['Close'] for t, b in bars.items()},
                   {t: b['Volume'] for t, b in bars.items() if b is not None},
                   {t: top_alarm(b) for t, b in bars.items() if b is not None},
                   {t: b['High'] for t, b in bars.items() if b is not None})
    try:
        import breadth_view
        out['breadth'] = breadth_view.fetch()
    except Exception as exc:                            # the breadth panel must not stop the weekly snapshot
        log(f'risk-view: breadth skipped: {type(exc).__name__}: {exc}')
        out['breadth'] = None
    try:
        import sector_corr
        out['sector_corr'] = sector_corr.fetch()
    except Exception as exc:                            # the correlation panel must not stop the weekly snapshot
        log(f'risk-view: sector correlation skipped: {type(exc).__name__}: {exc}')
        out['sector_corr'] = None
    path = Path(root) / DATA
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    if out['breadth']:
        import breadth_view
        import breadth_report
        breadth_view.log(Path(root) / breadth_view.LOG, out['breadth'])
        try:                                            # weekly EN/DE/ES report, HTML + PDF
            breadth_report.write(root, out['breadth'], _load(Path(root) / breadth_report.V1),
                                 _load(Path(root) / breadth_view.STUDY))
        except Exception as exc:
            log(f'risk-view: breadth report skipped: {type(exc).__name__}: {exc}')
    if out['sector_corr']:
        import sector_corr
        sector_corr.log(Path(root) / sector_corr.LOG, out['sector_corr'])
    closes = {t: b['Close'] for t, b in bars.items() if b is not None}
    logged = log_alarms(Path(root) / ALARM_LOG, out, closes)
    try:
        from evidence import current_build
        record = current_build(Path(root) / 'history').get('record') or {}
    except Exception:                                   # no committed build: no labels, nothing to log
        record = {}
    based = log_bases(Path(root) / BASE_LOG, out, closes, record)
    log(f'risk-view: {len(out["rows"])} stocks, {len(out["missing"])} without data, week {out["week"]}, '
        f'{logged} top alarms and {based} trend-base stocks logged')
    return out


def _load(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


_FAR = {}


def far_lift(backtest):
    """Measured extra crash rate of far stocks above their cell (far_high_risk_study.py) when that test passed, else
    None. `backtest['far_high']` overrides the file (tests)."""
    if 'far_high' in backtest:
        f = backtest['far_high']
    else:
        if 'x' not in _FAR:
            _FAR['x'] = _load(FAR_STUDY) or {}
        f = _FAR['x']
    lift = (((f or {}).get('test') or {}).get('classes') or {}).get('F', {}).get('lift')
    return lift if (f or {}).get('passes') and lift is not None else None


def stock_risk(row, backtest):
    """(crash rate, source) for one stock: its sub-stage x volatility tercile cell when the backtest found that
    volatility separates crash risk and the cell is large enough, plus its accumulation/distribution class's measured
    difference when that test passed too, plus the far-below-the-52-week-high difference for a far stock when that
    test passed (owner decision 27 Dec 2026 after it passed, t 3.1); otherwise the sub-stage's rate."""
    rate, source = _cell_risk(row, backtest)
    lift = far_lift(backtest) if row.get('far') else None
    if rate is not None and source != 'stage' and lift is not None:
        return min(1.0, max(0.0, rate + lift)), source + '+far'
    return rate, source


def _cell_risk(row, backtest):
    subs = backtest.get('test13', {}).get('subs', {})
    code = row.get('code')
    base = (subs.get(code) or {}).get('crash')
    cell = ((backtest.get('risk') or {}).get('grid', {}).get(code) or {}).get(row.get('vb')) or {}
    min_cell = (backtest.get('rule') or {}).get('min_cell', sb.MIN_CELL)
    if backtest.get('vol_passes') and cell.get('crash') is not None and cell.get('obs', 0) >= min_cell:
        lift = ((backtest.get('ad') or {}).get('lift') or {}).get(row.get('ad'))
        if backtest.get('ad_passes') and lift is not None:
            return min(1.0, max(0.0, cell['crash'] + lift)), 'cell+ad'
        return cell['crash'], 'cell'
    return base, 'stage'


VB_COLOR = {'L': '#3fb950', 'M': '#d29922', 'H': '#f85149'}
LANGS = ('en', 'de', 'es')
LANG_NAME = {'en': 'English', 'de': 'Deutsch', 'es': 'Español'}
T = {
    'en': dict(
        tb_title='Base of the monthly uptrend, with a Buy forecast',
        tb_cols=('Stock', 'Model', 'Score', 'Above 10-month avg.', 'Stage'),
        tb_note='Approved by the owner, not a passed test (nicht getestet / manuelle Entscheidung, 21 Dec 2026); every stock listed is logged from {since} for a prospective check of whether the Buy label lifts the hit rate. Rule: monthly close above its 10-month average and the average higher than 3 months ago, price 0-10 % above that average, model label Buy or Strong Buy. Tested without the label (rule TB, 1995-now, {n} signals, all SEC-listed stocks): higher after 26 weeks in {hit} of cases vs {base} for any stock in a monthly uptrend, a 20 %+ fall within 13 weeks in {crash} vs {up_crash} ({all_crash} for all stocks), but {ctl} % return vs uptrend stocks at 26 weeks (t {t}). Less risk, slightly less return; the pass rule needs a 65 % hit rate and base + 10 points.',
        tb_none='No Buy-rated stock is at the base of a monthly uptrend this week.',
        al_title='Top alarm: top score ≥ {n} of 7',
        al_cols=('Stock', 'Top score', 'Volatility', 'Crash ≥20 % in 13 wk with alarm (vs without)'),
        al_note='Approved by the owner, not a passed test (nicht getestet / manuelle Entscheidung, 21 Dec 2026); every alarm is logged from {since} for a prospective check: among stocks of the same volatility, the alarm raised the 13-week crash rate by {diff} points, t {t} where 2.0 was required (2006–2017 {h1}, 2018–now {h2}). 26 weeks: {diff26} points, t {t26}. The column shows what happened in the past to alarm stocks of this volatility; most alarms did not end in a crash.',
        al_conds='Conditions: T1 price ≥ 2× its 52-week low, T2 ≥ 40 % above the 40-week average (8 wk), T3 volume climax closing weak (3 wk), T4 26-week high ≥ 4 wk old and ≥ 10 % below it, T5 weekly RSI was > 70 and is now < 60, T6 distribution, T7 40-week average flattening after a rise.',
        al_none='No stock has the alarm this week.',
        ad_title='Bases and tops with volume (accumulation / distribution)',
        base_acc='Base + accumulation',
        base_dist='Base + distribution',
        top_acc='Top + accumulation',
        top_dist='Top + distribution',
        none='none',
        ad_note='A = accumulation, D = distribution: volume of up weeks over volume of down weeks in the last 13 weeks, A at 1.2 or more, D at 0.83 or less. Base = stage 1, top = stage 3.',
        ad_pass='In the backtest, distribution adds crash risk beyond stage and volatility (D minus A {spread} points, t {t}); the risk column includes it.',
        ad_fail='In the backtest, distribution does not add crash risk beyond stage and volatility (D minus A {spread} points, t {t}); the mark is a description only and the risk column ignores it.',
        side='sideways',
        title='Universe by crash risk (Weinstein sub-stage)', tab='Crash risk',
        stage='Stage', early='early', late='late', few='few data', far='among the 10% farthest below their 52-week high: measured +5 pts crash risk (test passed, t 3.1)', no_label='no label',
        weeks='wk', cols=('Stock', 'Model', 'Score', 'Risk', 'Vol.', 'In stage'),
        group='Crashes ≥20 % within 13 weeks (group)',
        mx_title='Crashes ≥20 % within 13 weeks by sub-stage and volatility (2010–now)',
        mx_head=('Sub-stage', 'Low vol.', 'Mid vol.', 'High vol.'),
        stable='stable: the 2010–17 order held in 2018–now', unstable='not stable: the 2010–17 order did not hold in 2018–now',
        limits='Annual volatility: low up to ~{lo} %, mid up to ~{hi} %, high above (universe terciles each week; typical value 2010–now). ',
        today='This week the universe is more volatile: low up to {lo} %, mid up to {hi} %. ',
        safest='#1 = safest combination. Safety order {verdict} (Spearman {rho}). Lower risk does not mean higher return.',
        sub='{n} stocks · week to {week} · groups from lowest to highest measured risk · within each group: the stock\'s risk, then the model score',
        warn='This ranks by <b>risk</b>, not by expected return. In the backtest (2010–now) no sub-stage predicts returns reliably. The model still decides what to buy.',
        empty='No data yet: risk-view/substages.json or backtests/substage.json is missing.',
        note_cell='“Risk” per stock: crash rate of its sub-stage within its 26-week volatility tercile (low, mid or high within the universe that week). “Vol.”: the stock\'s annualised volatility (26-week standard deviation of weekly returns × √52), green, amber or red by tercile.',
        note_stage='“Risk”: the rate of its sub-stage; in the backtest volatility did not separate risk reliably, so no per-stock risk is shown.',
        foot_risk='Risk: share of stock-weeks, 2010–now, in which the weekly close fell at least 20 % within the next 13 weeks (backtests/substage.md; today\'s universe, so survivorship bias).',
        foot_stage='Stage (40-week average): stage 2 above a rising average; stage 4 more than 15 % below the average or below/above a falling one (↑ = bounce inside stage 4). A flat or turning zone is a top (3) after a stage 2, a base (1) after a stage 4, and sideways when neither came in the last 104 weeks. A stage change needs 2 weekly closes in a row. Early = 8 weeks or fewer in the stage; late = more than 8 (stage 2 is also late when the price is more than 25 % above the average). “≥” = the 3-year series already starts in that stage.',
        missing='Not enough data: {names}.', only='View only: no label, score or buy/sell rule reads this page.',
        desc={'5e': 'Flat range, no trend before it, recent', '5l': 'Flat range, no trend before it, long', '2e': 'Advance just started', '2l': 'Mature or extended advance', '1e': 'Base just formed', '1l': 'Long base',
              '3e': 'Top starting', '3l': 'Long top', '4e': 'Decline just started', '4l': 'Long decline'},
        vb={'L': 'low vol.', 'M': 'mid vol.', 'H': 'high vol.'}),
    'de': dict(
        tb_title='Basis des Monats-Aufwärtstrends, mit Kaufprognose',
        tb_cols=('Aktie', 'Modell', 'Score', 'Über 10-Monats-Schnitt', 'Stufe'),
        tb_note='Vom Eigentümer freigegeben, kein bestandener Test (nicht getestet / manuelle Entscheidung, 21.12.2026); jede gelistete Aktie wird ab {since} protokolliert, um prospektiv zu prüfen, ob das Buy-Label die Trefferquote hebt. Regel: Monatsschluss über dem 10-Monats-Durchschnitt, der Durchschnitt höher als vor 3 Monaten, Kurs 0-10 % über dem Durchschnitt, Modell-Label Buy oder Strong Buy. Ohne Label getestet (Regel TB, 1995-heute, {n} Signale, alle SEC-gelisteten Aktien): nach 26 Wochen höher in {hit} der Fälle gegenüber {base} bei jeder Aktie im Monats-Aufwärtstrend, ein Fall um 20 %+ binnen 13 Wochen in {crash} gegenüber {up_crash} ({all_crash} bei allen Aktien), aber {ctl} % Rendite gegenüber Trend-Aktien nach 26 Wochen (t {t}). Weniger Risiko, etwas weniger Rendite; bestanden wäre ab 65 % Trefferquote und Basis + 10 Punkte.',
        tb_none='Diese Woche liegt keine Aktie mit Buy-Label an der Basis eines Monats-Aufwärtstrends.',
        al_title='Top-Alarm: Top-Score ≥ {n} von 7',
        al_cols=('Aktie', 'Top-Score', 'Volatilität', 'Absturz ≥20 % in 13 Wo. mit Alarm (ohne)'),
        al_note='Vom Eigentümer freigegeben, kein bestandener Test (nicht getestet / manuelle Entscheidung, 21.12.2026); jeder Alarm wird ab {since} für eine prospektive Prüfung protokolliert: Unter Aktien gleicher Volatilität erhöhte der Alarm die Absturzquote über 13 Wochen um {diff} Punkte, t {t} bei verlangtem 2,0 (2006–2017 {h1}, 2018–heute {h2}). 26 Wochen: {diff26} Punkte, t {t26}. Die Spalte zeigt, was früher mit Alarm-Aktien dieser Volatilität geschah; die meisten Alarme endeten ohne Absturz.',
        al_conds='Bedingungen: T1 Kurs ≥ 2× 52-Wochen-Tief, T2 ≥ 40 % über dem 40-Wochen-Durchschnitt (8 Wo.), T3 Volumenhoch mit schwachem Schluss (3 Wo.), T4 26-Wochen-Hoch ≥ 4 Wo. alt und ≥ 10 % darunter, T5 Wochen-RSI war > 70 und ist < 60, T6 Distribution, T7 40-Wochen-Durchschnitt flacht nach Anstieg ab.',
        al_none='Diese Woche hat keine Aktie den Alarm.',
        ad_title='Basen und Tops mit Volumen (Akkumulation / Distribution)',
        base_acc='Basis + Akkumulation',
        base_dist='Basis + Distribution',
        top_acc='Top + Akkumulation',
        top_dist='Top + Distribution',
        none='keine',
        ad_note='A = Akkumulation, D = Distribution: Volumen der Aufwärtswochen geteilt durch Volumen der Abwärtswochen der letzten 13 Wochen, A ab 1,2, D bis 0,83. Basis = Phase 1, Top = Phase 3.',
        ad_pass='Im Backtest fügt Distribution über Phase und Volatilität hinaus Absturzrisiko hinzu (D minus A {spread} Punkte, t {t}); die Risikospalte berücksichtigt das.',
        ad_fail='Im Backtest fügt Distribution über Phase und Volatilität hinaus kein Absturzrisiko hinzu (D minus A {spread} Punkte, t {t}); die Markierung ist nur Beschreibung, die Risikospalte ignoriert sie.',
        side='seitwärts',
        title='Universum nach Absturzrisiko (Weinstein-Unterphase)', tab='Absturzrisiko',
        stage='Phase', early='früh', late='spät', few='wenige Daten', far='unter den 10 % am weitesten unter dem 52-Wochen-Hoch: gemessen +5 Pkt. Crash-Risiko (Test bestanden, t 3,1)', no_label='kein Label',
        weeks='Wo.', cols=('Aktie', 'Modell', 'Note', 'Risiko', 'Vol.', 'In Phase'),
        group='Abstürze ≥20 % in 13 Wochen (Gruppe)',
        mx_title='Abstürze ≥20 % in 13 Wochen nach Unterphase und Volatilität (2010–heute)',
        mx_head=('Unterphase', 'Vol. niedrig', 'Vol. mittel', 'Vol. hoch'),
        stable='stabil: die Reihenfolge von 2010–17 hielt 2018–heute', unstable='nicht stabil: die Reihenfolge von 2010–17 hielt 2018–heute nicht',
        limits='Volatilität pro Jahr: niedrig bis ~{lo} %, mittel bis ~{hi} %, hoch darüber (Drittel des Universums jede Woche; typischer Wert 2010–heute). ',
        today='Diese Woche ist das Universum unruhiger: niedrig bis {lo} %, mittel bis {hi} %. ',
        safest='#1 = sicherste Kombination. Sicherheitsreihenfolge {verdict} (Spearman {rho}). Weniger Risiko heißt nicht mehr Rendite.',
        sub='{n} Aktien · Woche bis {week} · Gruppen vom niedrigsten zum höchsten gemessenen Risiko · innerhalb der Gruppe: Risiko der Aktie, dann Modellnote',
        warn='Das ordnet nach <b>Risiko</b>, nicht nach erwarteter Rendite. Im Backtest (2010–heute) sagt keine Unterphase die Rendite verlässlich voraus. Über Käufe entscheidet weiter das Modell.',
        empty='Noch keine Daten: risk-view/substages.json oder backtests/substage.json fehlt.',
        note_cell='„Risiko“ je Aktie: Absturzrate ihrer Unterphase in ihrem 26-Wochen-Volatilitätsdrittel (niedrig, mittel oder hoch im Universum dieser Woche). „Vol.“: Volatilität der Aktie pro Jahr (Standardabweichung der Wochenrenditen über 26 Wochen × √52), grün, gelb oder rot nach Drittel.',
        note_stage='„Risiko“: die Rate ihrer Unterphase; im Backtest trennte die Volatilität das Risiko nicht verlässlich, daher kein eigenes Risiko je Aktie.',
        foot_risk='Risiko: Anteil der Aktienwochen 2010–heute, in denen der Wochenschluss in den folgenden 13 Wochen mindestens 20 % fiel (backtests/substage.md; heutiges Universum, also Survivorship-Bias).',
        foot_stage='Phase (40-Wochen-Durchschnitt): Phase 2 über einem steigenden Durchschnitt; Phase 4 mehr als 15 % darunter oder unter/über einem fallenden (↑ = Erholung innerhalb von Phase 4). Eine flache oder drehende Zone ist ein Top (3) nach einer Phase 2, eine Basis (1) nach einer Phase 4 und seitwärts, wenn keine von beiden in den letzten 104 Wochen kam. Ein Phasenwechsel braucht 2 Wochenschlüsse in Folge. Früh = 8 Wochen oder weniger in der Phase; spät = mehr als 8 (Phase 2 ist auch spät, wenn der Kurs mehr als 25 % über dem Durchschnitt liegt). „≥“ = die 3-Jahres-Reihe beginnt schon in dieser Phase.',
        missing='Zu wenig Daten: {names}.', only='Nur Ansicht: kein Label, keine Note und keine Kauf- oder Verkaufsregel liest diese Seite.',
        desc={'5e': 'Seitwärtszone ohne vorherigen Trend, jung', '5l': 'Lange Seitwärtszone ohne vorherigen Trend', '2e': 'Anstieg gerade begonnen', '2l': 'Reifer oder überdehnter Anstieg', '1e': 'Basis gerade gebildet',
              '1l': 'Lange Basis', '3e': 'Top beginnt', '3l': 'Langes Top', '4e': 'Abwärtstrend gerade begonnen',
              '4l': 'Langer Abwärtstrend'},
        vb={'L': 'Vol. niedrig', 'M': 'Vol. mittel', 'H': 'Vol. hoch'}),
    'es': dict(
        tb_title='Base de la tendencia mensual alcista, con pronóstico de compra',
        tb_cols=('Acción', 'Modelo', 'Score', 'Sobre media 10 meses', 'Fase'),
        tb_note='Aprobado por el propietario, no es un test superado (nicht getestet / manuelle Entscheidung, 21-12-2026); cada acción listada se registra desde {since} para comprobar de forma prospectiva si la etiqueta Buy sube el acierto. Regla: cierre mensual sobre su media de 10 meses, la media más alta que hace 3 meses, precio 0-10 % sobre esa media, etiqueta del modelo Buy o Strong Buy. Probado sin la etiqueta (regla TB, 1995-hoy, {n} señales, todas las acciones de la SEC): subió a 26 semanas en el {hit} de los casos frente al {base} de cualquier acción en tendencia mensual, una caída del 20 %+ en 13 semanas en el {crash} frente al {up_crash} ({all_crash} en todas las acciones), pero {ctl} % de rentabilidad frente a acciones en tendencia a 26 semanas (t {t}). Menos riesgo y algo menos de rentabilidad; para aprobar haría falta un 65 % de acierto y base + 10 puntos.',
        tb_none='Esta semana ninguna acción con etiqueta Buy está en la base de una tendencia mensual alcista.',
        al_title='Alarma de techo: score de techo ≥ {n} de 7',
        al_cols=('Acción', 'Score techo', 'Volatilidad', 'Desplome ≥20 % en 13 sem. con alarma (sin)'),
        al_note='Aprobada por el propietario, no es un test superado (nicht getestet / manuelle Entscheidung, 21-12-2026); cada alarma se registra desde {since} para un estudio prospectivo: entre acciones de igual volatilidad, la alarma subió la tasa de desplome a 13 semanas en {diff} puntos, t {t} cuando se exigía 2,0 (2006–2017 {h1}, 2018–hoy {h2}). A 26 semanas: {diff26} puntos, t {t26}. La columna muestra qué pasó antes con acciones en alarma de esa volatilidad; la mayoría de las alarmas no terminó en desplome.',
        al_conds='Condiciones: T1 precio ≥ 2× su mínimo de 52 semanas, T2 ≥ 40 % sobre la media de 40 semanas (8 sem.), T3 clímax de volumen con cierre débil (3 sem.), T4 máximo de 26 semanas con ≥ 4 sem. y ≥ 10 % por debajo, T5 RSI semanal estuvo > 70 y ahora < 60, T6 distribución, T7 media de 40 semanas aplanándose tras subir.',
        al_none='Ninguna acción tiene la alarma esta semana.',
        ad_title='Bases y techos con volumen (acumulación / distribución)',
        base_acc='Base + acumulación',
        base_dist='Base + distribución',
        top_acc='Techo + acumulación',
        top_dist='Techo + distribución',
        none='ninguna',
        ad_note='A = acumulación, D = distribución: volumen de las semanas alcistas entre volumen de las semanas bajistas de las últimas 13 semanas, A desde 1,2, D hasta 0,83. Base = fase 1, techo = fase 3.',
        ad_pass='En el backtest, la distribución añade riesgo de desplome más allá de fase y volatilidad (D menos A {spread} puntos, t {t}); la columna de riesgo lo incluye.',
        ad_fail='En el backtest, la distribución no añade riesgo de desplome más allá de fase y volatilidad (D menos A {spread} puntos, t {t}); la marca es solo descriptiva y la columna de riesgo no la usa.',
        side='lateral',
        title='Universo por riesgo de desplome (subfase de Weinstein)', tab='Riesgo de desplome',
        stage='Fase', early='inicial', late='final', few='pocos datos', far='entre el 10 % más lejos de su máximo de 52 semanas: +5 pts de riesgo de caída medidos (prueba superada, t 3,1)', no_label='sin etiqueta',
        weeks='sem', cols=('Acción', 'Modelo', 'Nota', 'Riesgo', 'Vol.', 'En fase'),
        group='Desplomes ≥20 % en 13 semanas (grupo)',
        mx_title='Desplomes ≥20 % en 13 semanas por subfase y volatilidad (2010–hoy)',
        mx_head=('Subfase', 'Vol. baja', 'Vol. media', 'Vol. alta'),
        stable='estable: el orden de 2010–17 se repitió en 2018–hoy', unstable='no estable: el orden de 2010–17 no se repitió en 2018–hoy',
        limits='Volatilidad anual: baja hasta ~{lo} %, media hasta ~{hi} %, alta por encima (tercios del universo cada semana; valor típico 2010–hoy). ',
        today='Esta semana el universo está más agitado: baja hasta {lo} %, media hasta {hi} %. ',
        safest='#1 = combinación más segura. Orden de seguridad {verdict} (Spearman {rho}). Menos riesgo no significa más rentabilidad.',
        sub='{n} acciones · semana al {week} · grupos de menor a mayor riesgo medido · dentro de cada grupo: riesgo de la acción, luego nota del modelo',
        warn='Esto ordena por <b>riesgo</b>, no por rentabilidad esperada. En el backtest (2010–hoy) ninguna subfase predice la rentabilidad de forma fiable. La compra la sigue decidiendo el modelo.',
        empty='Sin datos todavía: falta risk-view/substages.json o backtests/substage.json.',
        note_cell='«Riesgo» de cada acción: tasa de desplomes de su subfase en su tercio de volatilidad de 26 semanas (baja, media o alta dentro del universo esa semana). «Vol.»: volatilidad anualizada de la acción (desviación de los rendimientos semanales de 26 semanas × √52), en verde, ámbar o rojo según su tercio.',
        note_stage='«Riesgo»: la tasa de su subfase; en el backtest la volatilidad no separó el riesgo de forma fiable, así que no se muestra un riesgo propio por acción.',
        foot_risk='Riesgo: proporción de semanas-acción, 2010–hoy, en que el cierre semanal cayó al menos un 20 % en las 13 semanas siguientes (backtests/substage.md; universo actual, con sesgo de supervivencia).',
        foot_stage='Fase (media de 40 semanas): fase 2 sobre una media que sube; fase 4 más de un 15 % por debajo de la media o por debajo/encima de una media que cae (↑ = rebote dentro de la fase 4). Una zona plana o de giro es techo (3) después de una fase 2, base (1) después de una fase 4, y lateral si ninguna de las dos se dio en las últimas 104 semanas. Un cambio de fase necesita 2 cierres semanales seguidos. Inicial = 8 semanas o menos en la fase; final = más de 8 (la fase 2 también es final si el precio supera la media en más de un 25 %). «≥» = la serie de 3 años empieza ya en esa fase.',
        missing='Sin datos suficientes: {names}.', only='Solo vista: ninguna etiqueta, nota ni regla de compra o venta lee esta página.',
        desc={'5e': 'Rango plano sin tendencia previa, reciente', '5l': 'Rango plano largo sin tendencia previa', '2e': 'Avance recién empezado', '2l': 'Avance maduro o extendido', '1e': 'Base recién formada',
              '1l': 'Base larga', '3e': 'Techo empezando', '3l': 'Techo largo', '4e': 'Caída recién empezada',
              '4l': 'Caída larga'},
        vb={'L': 'vol. baja', 'M': 'vol. media', 'H': 'vol. alta'}),
}


def page_path(lang):
    """crash-risk.html for English, crash-risk.de.html / crash-risk.es.html for the others (like index.de.html)."""
    return Path('crash-risk.html' if lang == 'en' else f'crash-risk.{lang}.html')


def sub_name(code, lang='en'):
    t = T[lang]
    return f"{t['side'] if code[0] == '5' else code[0]} {t['early'] if code[1] == 'e' else t['late']}"


def heading(code, lang='en'):
    """'Stage 2 early'; the sideways group has no stage number: 'Sideways early'."""
    name = sub_name(code, lang)
    return name[0].upper() + name[1:] if code[0] == '5' else f"{T[lang]['stage']} {name}"


def matrix(backtest, today=None, lang='en'):
    """Sub-stage x volatility tercile table of crash rates, safest cells ranked; '' without the grid."""
    e, t = html.escape, T[lang]
    combos = backtest.get('combos') or {}
    if not combos:
        return ''
    min_cell = (backtest.get('rule') or {}).get('min_cell', 200)
    ok = sorted((c for c in combos if combos[c]['obs'] >= min_cell and combos[c]['crash'] is not None),
                key=lambda c: combos[c]['crash'])
    rank = {c: i for i, c in enumerate(ok, 1)}
    subs = (backtest.get('test13') or {}).get('subs') or {}
    order = sorted((s for s in NAME if (subs.get(s) or {}).get('crash') is not None), key=lambda s: subs[s]['crash'])
    cut = backtest.get('cutoffs') or {}
    head = ''.join(f'<th>{e(h)}</th>' for h in t['mx_head'])
    body = ''
    for s in order:
        cells = ''
        for b in 'LMH':
            x = combos.get(s + b) or {}
            if s + b in rank:
                cells += (f'<td style="color:{risk_color(x["crash"])}">{100 * x["crash"]:.0f} %'
                          f'<small>#{rank[s + b]}</small></td>')
            else:
                cells += f'<td class="th">{e(t["few"])} ({x.get("obs", 0)})</td>'
        body += f'<tr><th>{e(sub_name(s, lang))}</th>{cells}</tr>'
    test = backtest.get('combo_test') or {}
    verdict = t['stable'] if test.get('passes') else t['unstable']
    lo, hi = cut.get('low_mid'), cut.get('mid_high')
    limits = '' if lo is None or hi is None else t['limits'].format(lo=f'{100 * lo:.0f}', hi=f'{100 * hi:.0f}')
    if today and limits:
        limits += t['today'].format(lo=f'{100 * today[0]:.0f}', hi=f'{100 * today[1]:.0f}')
    safest = t['safest'].format(verdict=verdict, rho=f'{test.get("rho") or 0:.2f}')
    return (f'<div class="mx"><h3>{e(t["mx_title"])}</h3><table><tr>{head}</tr>{body}</table>'
            f'<p class="d">{e(limits)}{e(safest)}</p></div>')


AD_COLOR = {'A': '#3fb950', 'D': '#f85149'}


def zones_box(rows, backtest, lang='en'):
    """Bases and tops split by accumulation / distribution, with the backtest's verdict; '' without A/D data."""
    e, t = html.escape, T[lang]
    if not any(r.get('ad') for r in rows.values()):
        return ''
    groups = (('1', 'A', 'base_acc'), ('1', 'D', 'base_dist'), ('3', 'D', 'top_dist'), ('3', 'A', 'top_acc'))
    items = ''
    for stage, ad, key in groups:
        names = sorted(k for k, r in rows.items() if (r.get('code') or ' ')[0] == stage and r.get('ad') == ad)
        color = AD_COLOR[ad]
        items += (f'<p class="d"><b style="color:{color}">{e(t[key])}</b> ({len(names)}): '
                  f'{e(", ".join(names)) if names else e(t["none"])}</p>')
    a = backtest.get('ad') or {}
    verdict = ''
    if a.get('spread') is not None:
        verdict = (t['ad_pass'] if backtest.get('ad_passes') else t['ad_fail']).format(
            spread=f"{100 * a['spread']:+.1f}", t=f"{a.get('spread_t') or 0:.1f}")
    return (f'<div class="mx"><h3>{e(t["ad_title"])}</h3>{items}'
            f'<p class="d">{e(t["ad_note"])} {e(verdict)}</p></div>')


def _pts(x):
    return '–' if x is None else f'{100 * x:+.1f}'


def base_box(rows, record, pullback, lang='en'):
    """Buy-rated stocks at the base of a monthly uptrend; '' before the monthly fields exist."""
    e, t = html.escape, T[lang]
    if not any('mup' in r for r in rows.values()):
        return ''
    hits = []
    for k, r in rows.items():
        if at_trend_base(dict(r, t=k), record):
            op = (record.get(k) or {}).get('opportunity') or {}
            hits.append((k, r, op))
    hits.sort(key=lambda x: (-(x[2].get('score') or 0), x[0]))
    head = ''.join(f'<th>{e(h)}</th>' for h in t['tb_cols'])
    lines = ''
    for k, r, op in hits:
        color = LABEL_COLOR.get(op.get('label'), '#6e7681')
        score = '' if not isinstance(op.get('score'), (int, float)) else f"{op['score']:.1f}"
        lines += (f'<tr><td>{e(k)}</td><td style="color:{color}">{e(op.get("label") or "")}</td><td>{score}</td>'
                  f'<td>{100 * r["m10"]:+.1f} %</td><td>{e(heading(r["code"], lang)) if r.get("code") else ""}</td></tr>')
    table = f'<table><tr>{head}</tr>{lines}</table>' if hits else f'<p class="d">{e(t["tb_none"])}</p>'
    b = (pullback or {}).get('base') or {}
    u = ((pullback or {}).get('variants') or {}).get('TB') or {}
    note = t['tb_note'].format(since=ALARM_SINCE, n=u.get('n', '–'), hit=_pct(u.get('hit')),
                               base=_pct((b.get('up') or {}).get('hit')), crash=_pct(u.get('crash')),
                               up_crash=_pct((b.get('up') or {}).get('crash')),
                               all_crash=_pct((b.get('all') or {}).get('crash')),
                               ctl=_pts(u.get('ctl26')), t=f"{u.get('t26') or 0:.1f}")
    return (f'<div class="mx" id="trend-base"><h3>{e(t["tb_title"])} <small>({len(hits)})</small></h3>'
            f'{table}<p class="d">{e(note)}</p></div>')


def _pct(x):
    return '–' if x is None else f'{100 * x:.1f} %'




def alarm_box(rows, alarm, lang='en'):
    """Stocks with top score >= ALARM_MIN and the measured crash rate of alarm stocks in their volatility tercile;
    '' without the backtest or top scores."""
    e, t = html.escape, T[lang]
    a13, a26 = (alarm or {}).get('alarm13'), (alarm or {}).get('alarm26')
    if not a13 or not any(r.get('top') is not None for r in rows.values()):
        return ''
    hits = sorted(((k, r) for k, r in rows.items() if (r.get('top') or 0) >= ALARM_MIN),
                  key=lambda kr: (-kr[1]['top'], kr[0]))
    head = ''.join(f'<th>{e(h)}</th>' for h in t['al_cols'])
    lines = ''
    for k, r in hits:
        cell = (a13.get('terciles') or {}).get(r.get('vb')) or {}
        rate = '' if cell.get('sig') is None else (f"{100 * cell['sig']:.0f} %"
                                                    + ('' if cell.get('rest') is None else f" <small>({100 * cell['rest']:.0f} %)</small>"))
        vol = '' if r.get('vol') is None else f"{100 * r['vol'] * 52 ** 0.5:.0f} %"
        lines += (f'<tr><td>{e(k)} <small>{e(" ".join(r.get("top_hits") or []))}</small></td><td>{r["top"]}</td>'
                  f'<td style="color:{VB_COLOR.get(r.get("vb"), "#9aa0a6")}">{vol}</td><td>{rate}</td></tr>')
    table = f'<table><tr>{head}</tr>{lines}</table>' if hits else f'<p class="d">{e(t["al_none"])}</p>'
    note = t['al_note'].format(since=ALARM_SINCE, diff=_pts(a13.get('mean')), t=f"{a13.get('t') or 0:.2f}",
                               h1=_pts((a13.get('halves') or [None, None])[0]),
                               h2=_pts((a13.get('halves') or [None, None])[1]),
                               diff26=_pts((a26 or {}).get('mean')), t26=f"{(a26 or {}).get('t') or 0:.2f}")
    return (f'<div class="mx" id="top-alarm"><h3>{e(t["al_title"].format(n=ALARM_MIN))} <small>({len(hits)})</small></h3>'
            f'{table}<p class="d">{e(note)}</p><p class="d">{e(t["al_conds"])}</p></div>')


def today_cutoffs(rows):
    """(top of the low tercile, top of the mid tercile) this week, annualised; None without all three terciles."""
    top = {}
    for row in rows.values():
        if row.get('vol') is not None and row.get('vb'):
            top[row['vb']] = max(top.get(row['vb'], 0), row['vol'] * 52 ** 0.5)
    return (top['L'], top['M']) if {'L', 'M', 'H'} <= set(top) else None


def risk_color(rate):
    """Green below 6 %, amber below 15 %, red from there: the colour follows the number."""
    return '#3fb950' if rate < 0.06 else '#d29922' if rate < 0.15 else '#f85149'


def _row(r, lang):
    e, t = html.escape, T[lang]
    color = LABEL_COLOR.get(r['label'], '#6e7681')
    score = '' if r['score'] is None else f"{r['score']:.1f}"
    risk = '' if r['risk'] is None else f"{100 * r['risk']:.0f} %"
    tone = '' if r['risk'] is None else f' style="color:{risk_color(r["risk"])}"'
    vol = '' if r.get('vol') is None else f"{100 * r['vol'] * 52 ** 0.5:.0f} %"
    vtone = VB_COLOR.get(r['vb'], '#9aa0a6')
    weeks = ('≥' if r['capped'] else '') + f"{r['weeks']} {t['weeks']}" + (' ↑' if r['bounce'] else '')
    ad = r.get('ad')
    mark = f'<i class="ad" style="color:{AD_COLOR[ad]}">{ad}</i>' if ad in AD_COLOR else ''
    if r.get('far'):
        mark += f'<i class="ad" style="color:#f85149" title="{e(t["far"])}">↓52w</i>'
    return (f'<div class="row"><b>{e(r["t"])}{mark}</b><span style="color:{color}">{e(r["label"] or t["no_label"])}</span>'
            f'<span class="sc">{score}</span><span class="rk"{tone} title="{e(t["vb"].get(r["vb"], ""))}">{risk}</span>'
            f'<span class="vo" style="color:{vtone}">{vol}</span><span class="wk">{e(weeks)}</span></div>')


def render(data, backtest, record, lang='en', alarm=None, pullback=None, breadth_study=None):
    e, t = html.escape, T[lang]
    backtest = backtest or {}
    subs = backtest.get('test13', {}).get('subs', {})
    order = sorted((s for s in NAME if (subs.get(s) or {}).get('crash') is not None), key=lambda s: subs[s]['crash'])
    rows = (data or {}).get('rows', {})
    if not order or not rows:
        return _page(f'<p class="warn">{e(t["empty"])}</p>', '', lang)
    per_stock = bool(backtest.get('vol_passes'))
    groups = {s: [] for s in order}
    for ticker, row in rows.items():
        if row.get('code') not in groups:
            continue
        op = ((record or {}).get(ticker) or {}).get('opportunity') or {}
        score = op.get('score') if isinstance(op.get('score'), (int, float)) else None
        risk, _ = stock_risk(row, backtest)
        groups[row['code']].append(dict(t=ticker, label=op.get('label'), score=score, weeks=row.get('weeks'),
                                        capped=row.get('capped'), bounce=row.get('bounce'), vb=row.get('vb'),
                                        vol=row.get('vol'), ad=row.get('ad'), far=row.get('far'), risk=risk))
    lo, hi = subs[order[0]]['crash'], subs[order[-1]]['crash']
    head = ''.join(f'<span class="{c}">{e(h)}</span>' for c, h in zip(('', '', 'sc', 'rk', 'vo', 'wk'), t['cols']))
    sections = []
    shown = [s for s in order if groups[s]]               # groups with no stock this week are left out
    for i, s in enumerate(shown, 1):
        x, color = subs[s], STAGE_COLOR[s[0]]
        width = 30 + 70 * ((x['crash'] - lo) / (hi - lo) if hi > lo else 0)
        items = sorted(groups[s], key=lambda r: (r['risk'] if r['risk'] is not None else 9, r['score'] is None,
                                                 -(r['score'] or 0), r['t']))
        lines = ''.join(_row(r, lang) for r in items)
        thin = f' · <i>{e(t["few"])}</i>' if (x.get('share') or 0) < THIN else ''
        sections.append(
            f'<section style="border-top:3px solid {color}"><h2><span class="pr">{i}</span>'
            f'{e(heading(s, lang))}<small>{len(items)}</small></h2><p class="d">{e(t["desc"][s])}</p>'
            f'<p class="d">{e(t["group"])}: <b>{100 * x["crash"]:.1f} %</b>{thin}</p>'
            f'<div class="bar"><div style="width:{width:.0f}%;background:{color}"></div></div>'
            f'<div class="row hd">{head}</div>{lines}</section>')
    missing = data.get('missing') or []
    sub = e(t['sub'].format(n=sum(len(g) for g in groups.values()), week=data.get('week')))
    foot = (e(t['foot_risk']) + ' ' + e(t['note_cell'] if per_stock else t['note_stage']) + '<br>'
            + e(t['foot_stage']) + '<br>'
            + (e(t['missing'].format(names=', '.join(missing))) + '<br>' if missing else '') + e(t['only']))
    body = (f'<p class="warn">{t["warn"]}</p>{matrix(backtest, today_cutoffs(rows), lang)}{base_box(rows, record or {}, pullback, lang)}{alarm_box(rows, alarm, lang)}{_breadth(data, breadth_study, lang)}{_sector_corr(data, lang)}{zones_box(rows, backtest, lang)}'
            f'<div class="grid">{"".join(sections)}</div><footer>{foot}</footer>')
    return _page(body, sub, lang)


def _breadth(data, study, lang):
    import breadth_view
    return breadth_view.box((data or {}).get('breadth'), study, lang)


def _sector_corr(data, lang):
    import sector_corr
    return sector_corr.box((data or {}).get('sector_corr'), lang)


def _languages(lang):
    return '<nav class="lg">' + ''.join(
        f'<a href="{page_path(c)}" hreflang="{c}"' + (' aria-current="page"' if c == lang else '') + f'>{LANG_NAME[c]}</a>'
        for c in LANGS) + '</nav>'


def _page(body, sub, lang='en'):
    t = T[lang]
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(t["tab"])} · InvestorAce</title><style>'
            'body{margin:0;background:#1e2228;color:#e8eaed;font-family:Inter,system-ui,Arial,sans-serif}'
            'header{padding:24px 16px 8px;max-width:1600px;margin:auto;display:flex;justify-content:space-between;'
            'gap:16px;align-items:flex-end;flex-wrap:wrap}h1{margin:0;font-size:26px}'
            '.sub{color:#9aa0a6;font-size:14px;margin-top:6px}.brand{font-weight:800;font-size:20px}'
            '.warn{max-width:1568px;margin:8px auto;padding:10px 14px;border-left:3px solid #d29922;'
            'background:#2a2620;font-size:14px}'
            '.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px;padding:12px 16px;'
            'max-width:1600px;margin:auto;box-sizing:border-box}'
            'section{background:#262b32;border-radius:10px;padding:12px 14px}'
            'h2{margin:0;font-size:18px;display:flex;align-items:center;gap:8px}'
            'h2 small{color:#9aa0a6;font-weight:400;margin-left:auto}'
            '.pr{background:#3a414b;border-radius:50%;width:24px;height:24px;display:inline-flex;align-items:center;'
            'justify-content:center;font-size:13px}.d{color:#c9d1d9;font-size:12.5px;margin:5px 0}'
            '.bar{height:5px;background:#30363d;border-radius:3px;margin:6px 0 8px}.bar div{height:5px;border-radius:3px}'
            '.row{display:grid;grid-template-columns:64px 1fr 30px 38px 40px 60px;font-size:12.5px;padding:3px 0;'
            'border-bottom:1px solid #30363d}.hd{color:#9aa0a6;font-size:11px}.rk{text-align:right;color:#f0b37e}.sc{text-align:right;color:#c9d1d9}.wk{text-align:right;color:#9aa0a6}.vo{text-align:right}.ad{font-style:normal;font-size:10px;margin-left:3px;vertical-align:super}'
            '.mx{max-width:1568px;margin:8px auto;padding:10px 14px;background:#262b32;border-radius:10px}'
            '.mx h3{margin:0 0 6px;font-size:15px}.mx table{border-collapse:collapse;font-size:13px}'
            '.mx th,.mx td{padding:4px 12px;text-align:right;border-bottom:1px solid #30363d}.mx th:first-child{text-align:left}'
            '.mx td small{color:#9aa0a6;margin-left:6px;font-size:10.5px}.mx .th{color:#6e7681;font-size:11px}'
            'footer{color:#9aa0a6;font-size:12.5px;padding:10px 16px 28px;line-height:1.5;max-width:1600px;margin:auto}'
            '.lg{display:flex;gap:12px;font-size:13px;margin-top:8px}.lg a{color:#9aa0a6}.lg a[aria-current]{color:#e8eaed;font-weight:700}'
            f'</style></head><body><header><div><h1>{html.escape(t["title"])}</h1>'
            f'<div class="sub">{sub}</div>{_languages(lang)}</div><div class="brand">InvestorAce</div></header>{body}</body></html>')


def site_pages(root, build):
    """[(crash-risk[.de|.es].html, page)] for the site build; notice pages while the data files are missing."""
    root = Path(root)
    record = (build or {}).get('record') if isinstance(build, dict) else None
    data, backtest, alarm, pullback = (_load(root / DATA), _load(root / BACKTEST), _load(root / ALARM),
                                       _load(root / PULLBACK))
    import breadth_view
    study = _load(root / breadth_view.STUDY)
    import breadth_report
    study = dict(study or {}, reports=breadth_report.latest(root))
    pages = [(page_path(lang), render(data, backtest, record, lang, alarm, pullback, study)) for lang in LANGS]
    return pages + [(str(path), body) for path, body in breadth_report.site_files(root)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['fetch', 'render'])
    parser.add_argument('output', nargs='?', type=Path, default=Path('research-output'))
    args = parser.parse_args()
    if args.command == 'fetch':
        fetch()
        return
    from evidence import current_build
    args.output.mkdir(parents=True, exist_ok=True)
    for path, page in site_pages(ROOT, current_build(ROOT / 'history')):
        (args.output / path).write_text(page, encoding='utf-8')
        print(args.output / path)


if __name__ == '__main__':
    main()
