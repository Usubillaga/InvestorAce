"""GAAP diluted EPS (trailing twelve months) against the share price, one chart per universe stock.

Asked for on 20 Dec 2026 ("Como puedes replicar esto en las acciones del universo"), after a third-party chart of
NIKE's EPS and price. Display only: no label, score, ranking or trading rule reads this.

Two steps:
  fetch   (weekly workflow eps-history.yml) reads each US filer's SEC companyfacts and Yahoo month-end closes and
          writes eps-history/<TICKER>.json. Quarters come from the 10-Q three-month facts; a fourth quarter is the
          fiscal year minus the nine-month year to date (or minus the three quarters). Per-share values filed before
          a stock split are divided by its ratio: the split is read from a period the SEC data reports twice, once
          before and once after the split, or from engine.py's share_split for a split no filing restates yet.
  render  (every site build, weekly_research.py) turns each JSON file into eps-charts/<TICKER>.svg with the stock's
          label from the build. Hand-written SVG, no plotting library.

No forecasts: analyst consensus cannot be checked against a primary source. Non-US filers (no SEC CIK, or IFRS
reports without quarterly EPS) are listed as skipped in eps-history/index.json.
"""
import json
import math
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT / 'eps-history'
TAGS = ('EarningsPerShareDiluted', 'EarningsPerShareBasicAndDiluted')
UNIT = 'USD/shares'
YEARS = 10
SPLIT_RATIOS = (1.5, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100)


def _day(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _facts(companyfacts, today):
    """Raw EPS duration facts of the first tag that has any, each with start, end, value and filing date."""
    for tag in TAGS:
        try:
            units = companyfacts['facts']['us-gaap'][tag]['units'][UNIT]
        except (KeyError, TypeError):
            continue
        out = []
        for fact in units:
            start, end, filed = _day(fact.get('start')), _day(fact.get('end')), _day(fact.get('filed'))
            value = fact.get('val')
            if None in (start, end, filed) or not isinstance(value, (int, float)) or not math.isfinite(value):
                continue
            if end <= today and filed <= today:
                out.append(dict(start=start, end=end, val=float(value), filed=filed, form=fact.get('form'),
                                tag=tag))
        if out:
            return out
    return []


def nice_ratio(ratio):
    """The split ratio a value ratio stands for (reverse splits below 1), else None."""
    if not ratio or ratio <= 0:
        return None
    big = ratio if ratio >= 1 else 1 / ratio
    for candidate in SPLIT_RATIOS:
        if abs(big / candidate - 1) <= 0.03:
            return candidate if ratio >= 1 else 1 / candidate
    return None


def detect_splits(facts):
    """Splits seen as one period reported before and after: [{ratio, last_pre, first_post}].

    last_pre is the latest filing seen on the old basis for such a period, first_post the earliest on the new one;
    values filed before first_post are on the old basis."""
    by_period = {}
    for fact in facts:
        by_period.setdefault((fact['start'], fact['end']), []).append(fact)
    found = []
    for reports in by_period.values():
        reports.sort(key=lambda f: f['filed'])
        for old, new in zip(reports, reports[1:]):
            if old['filed'] == new['filed'] or abs(new['val']) < 0.01 or old['val'] * new['val'] <= 0:
                continue
            ratio = nice_ratio(old['val'] / new['val'])
            if ratio and ratio != 1:
                found.append(dict(ratio=ratio, last_pre=old['filed'], first_post=new['filed']))
    merged = []
    for split in sorted(found, key=lambda s: s['first_post']):
        same = next((m for m in merged if m['ratio'] == split['ratio']
                     and split['last_pre'] < m['first_post'] and m['last_pre'] < split['first_post']), None)
        if same:
            same['last_pre'] = max(same['last_pre'], split['last_pre'])
            same['first_post'] = min(same['first_post'], split['first_post'])
        else:
            merged.append(dict(split))
    return merged


def splits_for(facts, known=None):
    """Detected splits plus a known one (engine.py share_split) that no filing restates yet."""
    splits = detect_splits(facts)
    if known and known.get('ratio') and known.get('effective'):
        effective = _day(known['effective'])
        if effective and not any(abs(s['ratio'] - known['ratio']) < 1e-9
                                 and abs((s['first_post'] - effective).days) <= 150 for s in splits):
            splits.append(dict(ratio=float(known['ratio']), last_pre=effective - timedelta(days=1),
                               first_post=effective, source='engine.py share_split'))
    return splits


def _adjust(fact, splits):
    factor = 1.0
    for split in splits:
        # The first filing on the new basis restates every comparative period, so anything filed earlier is old.
        if fact['filed'] < split['first_post']:
            factor *= split['ratio']
    return fact['val'] / factor


def quarters(companyfacts, today, known_split=None):
    """Quarterly diluted EPS on today's share basis: [{start, end, eps, basis}] sorted by end."""
    facts = _facts(companyfacts, today)
    splits = splits_for(facts, known_split)
    latest = {}
    for fact in facts:
        key = (fact['start'], fact['end'])
        if key not in latest or fact['filed'] >= latest[key]['filed']:
            latest[key] = fact
    periods = [dict(f, eps=_adjust(f, splits)) for f in latest.values()]
    three = {p['end']: p for p in periods if 80 <= (p['end'] - p['start']).days <= 100}
    out = {end: dict(start=p['start'], end=end, eps=p['eps'], basis='10-Q three months' if p.get('form') != '10-K'
                     else 'three months') for end, p in three.items()}
    for year in (p for p in periods if 330 <= (p['end'] - p['start']).days <= 400):
        if any(abs((end - year['end']).days) <= 7 for end in out):
            continue
        nine = next((p for p in periods if abs((p['start'] - year['start']).days) <= 7
                     and 250 <= (p['end'] - p['start']).days <= 290), None)
        inside = sorted((q for q in out.values() if q['start'] >= year['start'] - timedelta(days=7)
                         and q['end'] < year['end'] - timedelta(days=60)), key=lambda q: q['end'])
        if nine:
            start = nine['end'] + timedelta(days=1)
            out[year['end']] = dict(start=start, end=year['end'], eps=year['eps'] - nine['eps'],
                                    basis='fiscal year minus nine months (derived)')
        elif len(inside) == 3:
            out[year['end']] = dict(start=inside[-1]['end'] + timedelta(days=1), end=year['end'],
                                    eps=year['eps'] - sum(q['eps'] for q in inside),
                                    basis='fiscal year minus three quarters (derived)')
    return sorted(out.values(), key=lambda q: q['end']), splits


def ttm(rows):
    """Trailing-twelve-month EPS at each quarter end that closes four consecutive quarters."""
    points = []
    for i in range(3, len(rows)):
        window = rows[i - 3:i + 1]
        if all(70 <= (b['end'] - a['end']).days <= 110 for a, b in zip(window, window[1:])):
            points.append(dict(end=rows[i]['end'], ttm=round(sum(q['eps'] for q in window), 4)))
    return points


def stage(weekly_closes):
    """Weinstein stage from weekly closes: close against the 40-week average and its 4-week slope."""
    import signal_checks
    if len(weekly_closes) < 44:
        return None
    sma = lambda end: sum(weekly_closes[end - 40:end]) / 40
    now, before, last = sma(len(weekly_closes)), sma(len(weekly_closes) - 4), weekly_closes[-1]
    return dict(stage=signal_checks.stage(last, now, before), close=round(last, 2), sma40=round(now, 2),
                sma40_4w_ago=round(before, 2))


# ---------------------------------------------------------------- fetch (weekly workflow)

def _prices(symbol):
    import yfinance as yf
    ticker = yf.Ticker(symbol)
    monthly = ticker.history(period=f'{YEARS}y', interval='1mo', auto_adjust=False)['Close'].dropna()
    weekly = ticker.history(period='2y', interval='1wk', auto_adjust=False)['Close'].dropna()
    months = [[stamp.strftime('%Y-%m'), round(float(value), 4)] for stamp, value in monthly.items()]
    return months, [float(v) for v in weekly.values]


def fetch(today=None, log=print):
    import engine
    import ttm_study
    today = today or date.today()
    bundle_path, bundle = ttm_study.latest_bundle()
    inputs = bundle['_evidence']['inputs']
    sec = ttm_study.Sec(os.environ['SEC_USER_AGENT'])
    FOLDER.mkdir(exist_ok=True)
    written, skipped = [], {}
    for ticker in sorted(inputs):
        row = inputs[ticker]
        symbol = ttm_study.symbol(row)
        cik = symbol and (sec.ciks.get(symbol.upper()) or sec.ciks.get(symbol.upper().replace('-', '.')))
        if not cik:
            skipped[ticker] = 'no SEC CIK (not a US filer)'
            continue
        payload = sec.client.get_json(sec.mu.companyfacts_url(cik)) or {}
        known = (engine.DATA.get(ticker) or {}).get('share_split')
        rows, splits = quarters(payload, today, known)
        points = ttm(rows)
        if len(points) < 2:
            skipped[ticker] = 'fewer than two trailing-twelve-month points in the SEC data (e.g. IFRS reports)'
            continue
        try:
            months, weekly = _prices(symbol)
        except Exception as exc:
            skipped[ticker] = f'Yahoo prices failed: {type(exc).__name__}'
            continue
        start = (today - timedelta(days=365 * YEARS)).isoformat()
        doc = dict(ticker=ticker, symbol=symbol, cik=int(cik), generated_at=datetime.now(timezone.utc).isoformat(),
                   build=bundle_path.name,
                   source=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json',
                   eps_tag=next((t for t in TAGS if t in ((payload.get('facts') or {}).get('us-gaap') or {})), None),
                   splits=[dict(s, last_pre=s['last_pre'].isoformat(), first_post=s['first_post'].isoformat())
                           for s in splits],
                   quarters=[dict(q, start=q['start'].isoformat(), end=q['end'].isoformat(), eps=round(q['eps'], 4))
                             for q in rows if q['end'].isoformat() >= start],
                   ttm=[dict(end=p['end'].isoformat(), ttm=p['ttm']) for p in points if p['end'].isoformat() >= start],
                   prices=months, stage=stage(weekly))
        (FOLDER / f'{ticker}.json').write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
        written.append(ticker)
        time.sleep(0.2)
    for stale in FOLDER.glob('*.json'):
        if stale.stem not in written and stale.name != 'index.json':
            stale.unlink()
    (FOLDER / 'index.json').write_text(json.dumps(dict(generated_at=datetime.now(timezone.utc).isoformat(),
                                                        build=bundle_path.name, charts=written, skipped=skipped),
                                                   indent=1) + '\n', encoding='utf-8')
    log(f'eps-history: {len(written)} charts, {len(skipped)} skipped')
    return written, skipped


# ---------------------------------------------------------------- render (site build)

W, H, LEFT, RIGHT, TOP, BOTTOM = 1000, 560, 64, 70, 96, 70
BG, GRID, TEXT, MUTED, PRICE, EPS = '#1e2228', '#343a41', '#e8eaed', '#9aa0a6', '#f28c38', '#4aa3ff'
STAGE_TEXT = {1: 'Stage 1 (base)', 2: 'Stage 2 (advance)', 3: 'Stage 3 (top)', 4: 'Stage 4 (decline)'}


def _month_value(text):
    year, month = int(text[:4]), int(text[5:7])
    return year + (month - 0.5) / 12


def _date_value(text):
    d = date.fromisoformat(text)
    return d.year + (d.timetuple().tm_yday - 0.5) / 366


def _log_ticks(low, high):
    ticks = []
    for exponent in range(math.floor(math.log10(low)), math.ceil(math.log10(high)) + 1):
        for mantissa in (1, 2, 5):
            value = mantissa * 10 ** exponent
            if low <= value <= high:
                ticks.append(value)
    return ticks


def _linear_ticks(low, high, count=5):
    step = (high - low) / count
    magnitude = 10 ** math.floor(math.log10(step)) if step > 0 else 1
    step = min((m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= step), default=step)
    start = math.ceil(low / step) * step
    return [round(start + i * step, 10) for i in range(int((high - start) / step) + 1)]


def _fmt(value):
    return f'{value:,.0f}' if abs(value) >= 100 else f'{value:,.2f}'.rstrip('0').rstrip('.') if abs(value) >= 1 \
        else f'{value:.2f}'


def svg(doc, label=None):
    """The chart for one eps-history document; label is the build's label line (or None)."""
    prices = [(_month_value(m), v) for m, v in doc['prices'] if v and v > 0]
    points = [(_date_value(p['end']), p['ttm']) for p in doc['ttm']]
    if len(prices) < 2 or len(points) < 2:
        return None
    x0, x1 = min(prices[0][0], points[0][0]), max(prices[-1][0], points[-1][0] + 0.25)
    plot_w, plot_h = W - LEFT - RIGHT, H - TOP - BOTTOM
    sx = lambda x: LEFT + (x - x0) / (x1 - x0) * plot_w
    p_low, p_high = min(v for _, v in prices) * 0.9, max(v for _, v in prices) * 1.1
    py = lambda v: TOP + plot_h - (math.log(v) - math.log(p_low)) / (math.log(p_high) - math.log(p_low)) * plot_h
    values = [v for _, v in points]
    positive = min(values) > 0
    if positive:
        e_low, e_high = min(values) * 0.8, max(values) * 1.25
        ey = lambda v: TOP + plot_h - (math.log(v) - math.log(e_low)) / (math.log(e_high) - math.log(e_low)) * plot_h
        e_ticks = _log_ticks(e_low, e_high)
    else:
        span = (max(values + [0]) - min(values + [0])) or 1
        e_low, e_high = min(values + [0]) - 0.1 * span, max(values + [0]) + 0.15 * span
        ey = lambda v: TOP + plot_h - (v - e_low) / (e_high - e_low) * plot_h
        e_ticks = _linear_ticks(e_low, e_high)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'font-family="Inter, Segoe UI, Arial, sans-serif" role="img" '
           f'aria-label="{escape(doc["ticker"])} GAAP diluted EPS (TTM) and share price">',
           f'<rect width="{W}" height="{H}" fill="{BG}"/>']
    for year in range(math.ceil(x0), math.floor(x1) + 1):
        x = sx(year)
        out.append(f'<line x1="{x:.1f}" y1="{TOP}" x2="{x:.1f}" y2="{TOP + plot_h}" stroke="{GRID}"/>'
                   f'<text x="{x:.1f}" y="{TOP + plot_h + 18}" fill="{MUTED}" font-size="12" '
                   f'text-anchor="middle">{year}</text>')
    for tick in _log_ticks(p_low, p_high):
        y = py(tick)
        out.append(f'<line x1="{LEFT}" y1="{y:.1f}" x2="{LEFT + plot_w}" y2="{y:.1f}" stroke="{GRID}"/>'
                   f'<text x="{LEFT - 6}" y="{y + 4:.1f}" fill="{PRICE}" font-size="11" text-anchor="end">'
                   f'{_fmt(tick)}</text>')
    for tick in e_ticks:
        out.append(f'<text x="{LEFT + plot_w + 6}" y="{ey(tick) + 4:.1f}" fill="{EPS}" font-size="11">'
                   f'{_fmt(tick)}</text>')
    if not positive:
        out.append(f'<line x1="{LEFT}" y1="{ey(0):.1f}" x2="{LEFT + plot_w}" y2="{ey(0):.1f}" stroke="{MUTED}" '
                   f'stroke-dasharray="4 4"/>')
    path = ' '.join(f'{"M" if i == 0 else "L"}{sx(x):.1f},{py(v):.1f}' for i, (x, v) in enumerate(prices))
    out.append(f'<path d="{path}" fill="none" stroke="{PRICE}" stroke-width="2"/>')
    steps = []
    for i, (x, v) in enumerate(points):
        nxt = points[i + 1][0] if i + 1 < len(points) else x1
        steps.append(f'{"M" if i == 0 else "L"}{sx(x):.1f},{ey(v):.1f} L{sx(nxt):.1f},{ey(v):.1f}')
    out.append(f'<path d="{" ".join(steps)}" fill="none" stroke="{EPS}" stroke-width="2.2"/>')
    every = max(1, math.ceil(len(points) / 12))
    for i, (x, v) in enumerate(points):
        if i % every == 0 or i == len(points) - 1:
            out.append(f'<text x="{sx(x) + 2:.1f}" y="{ey(v) - 6:.1f}" fill="{TEXT}" font-size="11">{v:.2f}</text>')
    last_price, last_eps = doc['prices'][-1][1], points[-1][1]
    pe = f'P/E {last_price / last_eps:.1f}x' if last_eps > 0 else 'P/E n/a (loss)'
    st = doc.get('stage') or {}
    stage_line = (f'{STAGE_TEXT.get(st.get("stage"), "Stage ?")} · weekly close {st["close"]:,.2f} vs 40-week SMA '
                  f'{st["sma40"]:,.2f} ({"rising" if st["sma40"] > st["sma40_4w_ago"] else "falling"})'
                  if st.get('stage') else 'Stage: not enough weekly history')
    out += [f'<text x="{LEFT}" y="34" fill="{TEXT}" font-size="22" font-weight="700">{escape(doc["ticker"])} — '
            f'GAAP diluted EPS (trailing 12 months) vs. share price</text>',
            f'<text x="{W - 24}" y="34" fill="{TEXT}" font-size="16" font-weight="700" text-anchor="end">InvestorAce</text>',
            f'<text x="{LEFT}" y="58" fill="{TEXT}" font-size="13">Last: price {last_price:,.2f} · EPS TTM '
            f'{last_eps:,.2f} (quarter to {escape(doc["ttm"][-1]["end"])}) · {pe} · {escape(stage_line)}</text>',
            f'<text x="{LEFT}" y="78" fill="{MUTED}" font-size="12">{escape(label or "InvestorAce: no label in the latest build")}</text>',
            f'<text x="{LEFT + 8}" y="{TOP + 16}" fill="{EPS}" font-size="12">— EPS GAAP diluted, TTM '
            f'({"log" if positive else "linear"} scale, right)</text>',
            f'<text x="{LEFT + 8}" y="{TOP + 32}" fill="{PRICE}" font-size="12">— Share price, month-end (log scale, left)</text>']
    splits = ', '.join(f'{_fmt(s["ratio"])}:1 split around {s["first_post"]}' for s in doc.get('splits') or [])
    notes = [f'EPS: SEC companyfacts ({escape(doc.get("eps_tag") or "")}), 10-Q three-month values; fourth quarters derived '
             f'from the fiscal year. Per-share values restated to today\'s share basis{" (" + escape(splits) + ")" if splits else ""}.',
             f'Price: Yahoo month-end closes (split-adjusted). No forecasts: consensus cannot be checked against a '
             f'primary source. Data {escape(doc["generated_at"][:10])}. Not investment advice.']
    out += [f'<text x="{LEFT}" y="{H - 30 + 16 * i}" fill="{MUTED}" font-size="10.5">{n}</text>'
            for i, n in enumerate(notes)]
    out.append('</svg>')
    return '\n'.join(out) + '\n'


def label_line(record, ticker):
    row = (record or {}).get(ticker) or {}
    opp = row.get('opportunity') or {}
    if opp.get('label'):
        return f'InvestorAce: {opp["label"]} {opp.get("score", 0):.2f}'
    if opp.get('status'):
        return f'InvestorAce: no label ({opp["status"]} inputs)'
    return None


def site_pages(root, build=None):
    """(path, svg) for every eps-history document; nothing when the folder does not exist."""
    folder = Path(root) / 'eps-history'
    record = (build or {}).get('record') or {}
    pages = []
    for path in sorted(folder.glob('*.json')) if folder.is_dir() else []:
        if path.name == 'index.json':
            continue
        try:
            doc = json.loads(path.read_text(encoding='utf-8'))
            chart = svg(doc, label_line(record, doc['ticker']))
        except (ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
            print(f'eps chart {path.stem} skipped: {type(exc).__name__}: {exc}', flush=True)
            continue
        if chart:
            pages.append((Path('eps-charts') / f'{doc["ticker"]}.svg', chart))
    return pages


def has_chart(ticker, root=ROOT):
    return (Path(root) / 'eps-history' / f'{ticker}.json').exists()


if __name__ == '__main__':
    if sys.argv[1:] == ['fetch']:
        if not os.environ.get('SEC_USER_AGENT'):
            raise SystemExit('SEC_USER_AGENT is required')
        fetch()
    elif sys.argv[1:2] == ['render']:
        out = Path(sys.argv[2] if len(sys.argv) > 2 else 'public')
        for name, text in site_pages(ROOT):
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_text(text, encoding='utf-8')
            print(out / name)
    else:
        raise SystemExit('usage: eps_history.py fetch | render [OUTPUT]')
