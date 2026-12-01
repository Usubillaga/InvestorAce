"""Valuation map: forward P/E against expected revenue growth for every InvestorAce listing (user's request, 1 Dec 2026,
after investingvisuals' "How cooked is your stock?").

Data, consensus from Yahoo Finance at the time of the weekly run:
  forward P/E      Yahoo's forwardPE (price over the consensus EPS of the next fiscal year)
  revenue growth   Yahoo's revenue estimate for the next fiscal year ('+1y') against the current one; the current
                   year ('0y') when the next is missing
The lines split the map at the MEDIAN of the plotted InvestorAce listings (not a fixed 18x / 15%), so 'cheap' means
cheaper than the typical InvestorAce listing. Each dot is coloured by the InvestorAce model band, so the map shows
where the consensus picture and the model disagree. Listings with losses (no positive forward P/E) or no estimate
cannot be placed and are listed under the map.

Caveat printed on the page: the map puts an EARNINGS multiple against REVENUE growth. A company with thin or rising
margins (Palantir, Tesla) looks more expensive than its cash flow says; one with falling margins looks cheaper. The
InvestorAce score values cash flow and the balance sheet, so it can disagree with the map. Research only.
"""
import json
import math
import statistics
import time
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LATEST = ROOT / 'valuation-map' / 'latest.json'
PAGE = 'valuation-map.html'
X_MIN, X_MAX = 5., 100.          # forward P/E, log scale; outliers sit on the edge with their value
Y_MIN, Y_MAX = -0.20, 0.80       # revenue growth
BANDS = {'STRONG BUY': '#1fbf75', 'BUY': '#1fbf75', 'HOLD POS': '#8fd16a', 'HOLD NEG': '#f0a23b', 'SELL': '#e5484d',
         None: '#8a93a6'}
FUND_PROXY = {'JEQE.DE': 'QQQ'}     # JPMorgan Nasdaq equity premium income: the Nasdaq-100 through QQQ
QUADRANTS = {'cheap_growing': 'Cheap and growing', 'pricey_growing': 'Pricey, but growing',
             'cheap_slow': 'Cheap for a reason?', 'pricey_slow': 'Expensive and slow'}


# ------------------------------------------------------------------ data
def fetch_one(symbol):
    """{'pe', 'growth', 'growth_period', 'price', 'name'} from Yahoo for one symbol (values None when missing)."""
    import yfinance as yf
    t = yf.Ticker(symbol)
    info = t.info or {}
    growth, period = None, None
    try:
        est = t.revenue_estimate
        for row in ('+1y', '0y'):
            if est is not None and row in est.index:
                g = est.loc[row].get('growth')
                if g is not None and g == g:
                    growth, period = float(g), row
                    break
    except Exception:
        pass
    price = info.get('currentPrice') or info.get('regularMarketPrice')
    return dict(pe=_num(info.get('forwardPE')), growth=growth, growth_period=period, price=_num(price),
                name=info.get('shortName') or info.get('longName'), eps_fwd=_num(info.get('forwardEps')),
                trailing_pe=_num(info.get('trailingPE')), growth_trailing=_num(info.get('revenueGrowth')),
                kind=info.get('quoteType'))


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def fund_holdings(symbol):
    """[(symbol, weight)] of a fund's top holdings from Yahoo, or []."""
    import yfinance as yf
    try:
        top = yf.Ticker(symbol).funds_data.top_holdings
    except Exception:
        return []
    if top is None or not len(top):
        return []
    col = 'Holding Percent' if 'Holding Percent' in top.columns else top.columns[-1]
    return [(str(sym), float(w)) for sym, w in top[col].items() if w == w and w > 0]


def complete(rows, funds=(), holdings=fund_holdings, fetch=fetch_one):
    """Fill what the consensus fields leave open, and say where each value came from:
    - a loss (negative forward P/E or forward EPS) is flagged; it is drawn with a skull, not on the P/E scale
    - no forward P/E but a positive trailing P/E: the trailing P/E ('pe_basis')
    - no revenue estimate: the reported year-on-year revenue growth ('growth_period' = 'trailing')
    - a fund: P/E (weighted harmonic mean) and growth (weighted mean) of its top holdings, or of the index fund in
      FUND_PROXY when Yahoo lists none for it; at least half of the listed weight must have both values"""
    for sym, r in rows.items():
        pe, eps = r.get('pe'), r.get('eps_fwd')
        r['loss'] = bool((pe is not None and pe < 0) or (pe is None and eps is not None and eps < 0))
        if r['loss']:
            continue
        if pe is None and (r.get('trailing_pe') or 0) > 0 and sym not in funds:
            r['pe'], r['pe_basis'] = r['trailing_pe'], 'trailing P/E'
        if r.get('growth') is None and r.get('growth_trailing') is not None and sym not in funds:
            r['growth'], r['growth_period'] = r['growth_trailing'], 'trailing'
    cache = dict(rows)
    for sym in funds:
        r = rows.get(sym)
        if r is None or (r.get('pe') and r.get('growth') is not None):
            continue
        source, hold = sym, holdings(sym)
        if not hold and FUND_PROXY.get(sym):
            source, hold = FUND_PROXY[sym], holdings(FUND_PROXY[sym])
        parts = []
        for h, w in hold:
            if h not in cache:
                try:
                    cache[h] = fetch(h)
                except Exception:
                    continue
            x = cache[h]
            if (x.get('pe') or 0) > 0 and x.get('growth') is not None:
                parts.append((w, x['pe'], x['growth']))
        total = sum(w for _, w in hold)
        covered = sum(w for w, _, _ in parts)
        if parts and total and covered >= 0.5 * total:
            r['pe'] = covered / sum(w / pe for w, pe, _ in parts)
            r['growth'] = sum(w * g for w, _, g in parts) / covered
            r['pe_basis'] = r['growth_period'] = f'top holdings of {source}'
            r['loss'] = False
    return rows


def collect(symbols, fetch=fetch_one, pause=0.4, sleep=time.sleep):
    rows = {}
    for sym in symbols:
        for attempt in range(3):
            try:
                rows[sym] = fetch(sym)
                break
            except Exception as exc:                 # throttling or a missing listing: retry, then record the error
                rows[sym] = dict(pe=None, growth=None, error=f'{type(exc).__name__}: {str(exc)[:80]}')
                sleep(pause * 5 * (attempt + 1))
        sleep(pause)
    return rows


def published_scores(root=ROOT):
    """{ticker: score} from the newest daily snapshot (history/YYYY-MM-DD.json): the scores the scoreboard showed,
    including rows whose score is only built during the daily run."""
    files = sorted(Path(root).glob('history/20??-??-??.json'))
    if not files:
        return {}
    try:
        snap = json.loads(files[-1].read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {k: v['score'] for k, v in snap.items() if isinstance(v, dict) and isinstance(v.get('score'), (int, float))}


def model_band(row, price, published=None):
    """(band, score): the published score when there is one, else the row's own arithmetic at today's price."""
    import engine
    s = published
    if s is None:
        try:
            s = engine.score(dict(row, price=price))
        except Exception:
            return None, None
    return (engine.band(s)[0] if s is not None else None), s


def placed(rows):
    return {k: r for k, r in rows.items()
            if not r.get('loss') and r.get('pe') and r['pe'] > 0 and r.get('growth') is not None}


def losses(rows):
    """Loss-making listings with a revenue estimate: drawn in the skull column at their growth."""
    return {k: r for k, r in rows.items()
            if (r.get('loss') or (r.get('pe') is not None and r['pe'] < 0)) and r.get('growth') is not None}


def estimated(r):
    return bool(r.get('pe_basis')) or r.get('growth_period') == 'trailing'


def classify(rows):
    """Medians of the placed listings and each listing's quadrant."""
    pts = placed(rows)
    if not pts:
        return None, None
    mpe = statistics.median(r['pe'] for r in pts.values())
    mg = statistics.median(r['growth'] for r in pts.values())
    for r in pts.values():
        cheap, fast = r['pe'] <= mpe, r['growth'] >= mg
        r['quadrant'] = ('cheap_growing' if cheap and fast else 'pricey_growing' if fast
                         else 'cheap_slow' if cheap else 'pricey_slow')
    return mpe, mg


# ------------------------------------------------------------------ drawing
W, H, PAD_L, PAD_R, PAD_T, PAD_B = 1000, 660, 56, 24, 30, 48
STRIP = 120                      # the loss column right of the P/E scale
PLOT_R = W - PAD_R - STRIP       # right edge of the P/E area
SKULL = '\u2620'


def _x(pe):
    pe = min(max(pe, X_MIN), X_MAX)
    return PAD_L + (math.log(pe) - math.log(X_MIN)) / (math.log(X_MAX) - math.log(X_MIN)) * (PLOT_R - PAD_L)


def _y(g):
    g = min(max(g, Y_MIN), Y_MAX)
    return PAD_T + (Y_MAX - g) / (Y_MAX - Y_MIN) * (H - PAD_T - PAD_B)


def svg(rows, mpe, mg, highlight=()):
    """Inline SVG of the map. highlight: symbols drawn larger with a ring (used by the trading desk)."""
    pts = placed(rows)
    xm, ym = _x(mpe), _y(mg)
    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Forward P/E against expected revenue growth" '
             'style="width:100%;height:auto;background:#10141c;border-radius:10px;font-family:Inter,system-ui,sans-serif">',
             f'<rect x="{PAD_L}" y="{PAD_T}" width="{xm - PAD_L:.1f}" height="{ym - PAD_T:.1f}" fill="#1fbf75" opacity=".08"/>',
             f'<rect x="{xm:.1f}" y="{ym:.1f}" width="{PLOT_R - xm:.1f}" height="{H - PAD_B - ym:.1f}" fill="#e5484d" opacity=".08"/>']
    for pe in (6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 70, 100):
        x = _x(pe)
        parts.append(f'<line x1="{x:.1f}" y1="{PAD_T}" x2="{x:.1f}" y2="{H - PAD_B}" stroke="#232a38"/>'
                     f'<text x="{x:.1f}" y="{H - PAD_B + 16}" fill="#8a93a6" font-size="11" text-anchor="middle">{pe}x</text>')
    for g in (-0.2, -0.1, 0, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8):
        y = _y(g)
        parts.append(f'<line x1="{PAD_L}" y1="{y:.1f}" x2="{PLOT_R}" y2="{y:.1f}" stroke="#232a38"/>'
                     f'<text x="{PAD_L - 6}" y="{y + 4:.1f}" fill="#8a93a6" font-size="11" text-anchor="end">{g * 100:+.0f}%</text>')
    parts += [f'<line x1="{xm:.1f}" y1="{PAD_T}" x2="{xm:.1f}" y2="{H - PAD_B}" stroke="#c9d1e3" stroke-width="1.5"/>',
              f'<line x1="{PAD_L}" y1="{ym:.1f}" x2="{PLOT_R}" y2="{ym:.1f}" stroke="#c9d1e3" stroke-width="1.5"/>',
              f'<text x="{PAD_L + 8}" y="{PAD_T + 18}" fill="#1fbf75" font-size="14" font-weight="700">Cheap and growing</text>',
              f'<text x="{PLOT_R - 8}" y="{PAD_T + 18}" fill="#c9d1e3" font-size="14" font-weight="700" text-anchor="end">Pricey, but growing</text>',
              f'<text x="{PAD_L + 8}" y="{H - PAD_B - 10}" fill="#c9d1e3" font-size="14" font-weight="700">Cheap for a reason?</text>',
              f'<text x="{PLOT_R - 8}" y="{H - PAD_B - 10}" fill="#e5484d" font-size="14" font-weight="700" text-anchor="end">Expensive and slow</text>',
              f'<text x="{xm + 6:.1f}" y="{H - PAD_B - 30}" fill="#c9d1e3" font-size="11">median {mpe:.1f}x</text>',
              f'<text x="{PLOT_R - 8}" y="{ym - 6:.1f}" fill="#c9d1e3" font-size="11" text-anchor="end">median {mg * 100:+.1f}%</text>',
              f'<text x="{(PLOT_R + PAD_L) / 2:.0f}" y="{H - 8}" fill="#c9d1e3" font-size="12" text-anchor="middle">Forward P/E (log scale) →</text>',
              f'<text x="14" y="{(H - PAD_B + PAD_T) / 2:.0f}" fill="#c9d1e3" font-size="12" text-anchor="middle" '
              f'transform="rotate(-90 14 {(H - PAD_B + PAD_T) / 2:.0f})">Expected revenue growth →</text>']
    pinned = sorted((s for s, r in pts.items() if r['growth'] > Y_MAX), key=lambda s: pts[s]['pe'])
    drop = {s: 13 * i for i, s in enumerate(pinned)}   # labels of points pinned to the top edge step down
    for sym, r in sorted(pts.items(), key=lambda kv: kv[0] in highlight):
        x, y = _x(r['pe']), _y(r['growth'])
        ly = y - 5 + drop.get(sym, 0) + (14 if sym in drop else 0)
        col = BANDS.get(r.get('band'), BANDS[None])
        out = r['pe'] > X_MAX or r['pe'] < X_MIN or r['growth'] > Y_MAX or r['growth'] < Y_MIN
        tag = sym.split('.')[0] + (f" ({r['pe']:.0f}x)" if r['pe'] > X_MAX else '') + \
            (f" ({r['growth'] * 100:+.0f}%)" if r['growth'] > Y_MAX or r['growth'] < Y_MIN else '')
        hi = sym in highlight
        dash = ' stroke-dasharray="2 2"' if out else ''
        est = estimated(r)
        fill = 'none' if est else col
        edge = col if est else ("#ffffff" if hi else "#10141c")
        tip = (f"{sym} {escape(r.get('name') or '')}: forward P/E {r['pe']:.1f}x, revenue growth {r['growth'] * 100:+.1f}%"
               f" ({r.get('growth_period') or '?'}){', P/E: ' + r['pe_basis'] if r.get('pe_basis') else ''}, model {r.get('band') or 'no score'}")
        parts.append(f'<g><title>{tip}</title><circle cx="{x:.1f}" cy="{y:.1f}" r="{6.5 if hi else 4.5}" fill="{fill}" '
                     f'stroke="{edge}" stroke-width="{2 if hi or est else 1}"'
                     f'{dash}/>'
                     f'<text x="{x - 6 if x > PLOT_R - 90 else x + 6:.1f}" y="{ly:.1f}" '
                     f'text-anchor="{"end" if x > PLOT_R - 90 else "start"}" fill="{"#ffffff" if hi else "#c9d1e3"}" '
                     f'font-size="{12 if hi else 10}" font-weight="{700 if hi else 400}">{escape(tag)}</text></g>')
    # loss column: a skull at the expected revenue growth, coloured by the model band
    x0 = PLOT_R + 14
    parts.append(f'<rect x="{PLOT_R + 6}" y="{PAD_T}" width="{STRIP - 6}" height="{H - PAD_T - PAD_B}" fill="#e5484d" '
                 f'opacity=".07"/><text x="{PLOT_R + 6 + (STRIP - 6) / 2:.0f}" y="{H - PAD_B + 16}" fill="#e5484d" '
                 f'font-size="11" text-anchor="middle">Loss {SKULL}</text>')
    lost = sorted(losses(rows).items(), key=lambda kv: -kv[1]['growth'])
    ys, last = [], None
    for _, r in lost:                       # one line each, top to bottom, never on top of the one above
        y = _y(r['growth']) if last is None else max(_y(r['growth']), last + 14)
        ys.append(y)
        last = y
    shift = max(0., (ys[-1] if ys else 0) - (H - PAD_B - 4))
    for i, (sym, r) in enumerate(lost):
        y = ys[i] - shift if ys[i] - shift >= PAD_T else ys[i]
        hi = sym in highlight
        col = BANDS.get(r.get('band'), BANDS[None])
        x = x0
        ring = ' stroke="#ffffff" stroke-width=".6"' if hi else ''
        tag = f"{sym.split('.')[0]} {r['growth'] * 100:+.0f}%"
        tip = (f"{sym} {escape(r.get('name') or '')}: loss-making (forward P/E {r['pe']:.1f}x)" if r.get('pe') is not None
               else f"{sym} {escape(r.get('name') or '')}: loss-making") + \
              f", revenue growth {r['growth'] * 100:+.1f}% ({r.get('growth_period') or '?'}), model {r.get('band') or 'no score'}"
        parts.append(f'<g><title>{tip}</title><text x="{x:.1f}" y="{y + 5:.1f}" fill="{col}" font-size="{17 if hi else 14}" '
                     f'text-anchor="middle"{ring}>{SKULL}</text>'
                     f'<text x="{x + 10:.1f}" y="{y + 4:.1f}" fill="{"#ffffff" if hi else "#c9d1e3"}" '
                     f'font-size="{11 if hi else 9}" font-weight="{700 if hi else 400}">{escape(tag)}</text></g>')
    parts.append('</svg>')
    return ''.join(parts)


def legend():
    items = [('BUY', 'Buy'), ('HOLD POS', 'Hold positive'), ('HOLD NEG', 'Hold negative'), ('SELL', 'Sell'), (None, 'No model score')]
    return ('<p style="display:flex;gap:14px;flex-wrap:wrap;font-size:13px">' + ''.join(
        f'<span><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:{BANDS[k]};'
        f'margin-right:5px"></span>{t}</span>' for k, t in items) + '<span>Colour = InvestorAce model band</span></p>')


def table(rows):
    pts = placed(rows)
    body = []
    for q, title in QUADRANTS.items():
        sel = sorted((s for s, r in pts.items() if r['quadrant'] == q), key=lambda s: pts[s]['pe'])
        body.append(f'<tr><th colspan="5" style="text-align:left;padding-top:14px">{title} ({len(sel)})</th></tr>')
        for s in sel:
            r = pts[s]
            mark = ' *' if estimated(r) else ''
            body.append(f"<tr><td>{escape(s)}</td><td>{escape(r.get('name') or '')}</td><td>{r['pe']:.1f}x{mark}</td>"
                        f"<td>{r['growth'] * 100:+.1f}%</td><td>{escape(r.get('band') or '—')}</td></tr>")
    lost = losses(rows)
    body.append(f'<tr><th colspan="5" style="text-align:left;padding-top:14px">Loss-making {SKULL} ({len(lost)})</th></tr>')
    for s in sorted(lost, key=lambda s: -lost[s]['growth']):
        r = lost[s]
        body.append(f"<tr><td>{escape(s)}</td><td>{escape(r.get('name') or '')}</td><td>loss</td>"
                    f"<td>{r['growth'] * 100:+.1f}%</td><td>{escape(r.get('band') or '—')}</td></tr>")
    return ('<table style="width:100%;border-collapse:collapse;font-size:13px"><thead><tr><th>Symbol</th><th>Name</th>'
            '<th>Forward P/E</th><th>Revenue growth</th><th>Model</th></tr></thead><tbody>' + ''.join(body) + '</tbody></table>')


def body(snapshot, highlight=()):
    rows = snapshot['rows']
    mpe, mg = snapshot.get('median_pe'), snapshot.get('median_growth')
    pts, lost = placed(rows), losses(rows)
    missing = sorted(s for s in rows if s not in pts and s not in lost)
    est = sorted(s for s, r in pts.items() if estimated(r))
    disagree = sorted(s for s, r in pts.items() if r['quadrant'] == 'cheap_growing' and r.get('band') in ('HOLD NEG', 'SELL'))
    agree = sorted(s for s, r in pts.items() if r['quadrant'] == 'cheap_growing' and r.get('band') in ('BUY', 'STRONG BUY', 'HOLD POS'))
    return (f'<h1>How stretched is each InvestorAce stock?</h1><p class="muted">Forward P/E against expected revenue '
            f"growth, Yahoo consensus as of {escape(snapshot.get('as_of', '?'))}. {len(pts) + len(lost)} of {len(rows)} "
            f'listings shown ({len(lost)} loss-making ones with a {SKULL} in the right-hand column, at their expected '
            f'revenue growth); hollow dots use a fallback (trailing P/E, reported growth or a fund\'s top holdings). '
            f'The lines are the medians of the profitable listings ({mpe:.1f}x and {mg * 100:+.1f}%), not of the S&amp;P 500.</p>'
            + svg(rows, mpe, mg, highlight) + legend()
            + '<p><strong>Cheap and growing, and the model agrees:</strong> ' + (', '.join(agree) or 'none') + '</p>'
            + '<p><strong>Cheap and growing, but the model scores it Hold negative or Sell:</strong> '
            + (', '.join(disagree) or 'none') + '</p>'
            + '<p class="muted">Read with care: the map puts an earnings multiple against revenue growth. Thin or rising '
            'margins make a company look more expensive than its cash flow says, falling margins cheaper. Consensus '
            'estimates are forecasts and are often revised. Not a buy or sell signal; research only.</p>'
            + f"<p class=\"muted\">{SKULL} Loss-making (no P/E to place): {', '.join(sorted(lost)) or 'none'}. "
            f"Hollow (fallback value): {', '.join(est) or 'none'}. Not shown (no estimate at all): {', '.join(missing) or 'none'}.</p>"
            + table(rows))


def home_box(root=ROOT):
    """The map for the scoreboard's main page: chart, legend and a link to the full page with the table."""
    try:
        snap = json.loads((Path(root) / 'valuation-map' / 'latest.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ''
    rows = snap.get('rows') or {}
    if not placed(rows):
        return ''
    classify(rows)
    shown = len(placed(rows)) + len(losses(rows))
    stamp = str(snap.get('as_of', '?')).replace(' UTC', '')
    return ('<div class="box" id="valuation-map"><p class="opportunity-metrics">'
            'Forward P/E against expected revenue growth from Yahoo consensus.</p>'
            f'<p class="opportunity-metrics"><time>{escape(stamp)}</time> · {shown} / {len(rows)}</p>'
            + svg(rows, snap['median_pe'], snap['median_growth']) + legend()
            + '<p class="opportunity-metrics">Loss-making companies sit in the ☠ column; hollow dots use a fallback '
            'value.</p>'
            + f'<p><a href="{PAGE}">Valuation map with the full table ↗</a></p></div>')


def render(snapshot):
    from war_scenario import shell
    return shell('Valuation map', body(snapshot))


def site_pages(root):
    try:
        snapshot = json.loads((Path(root) / 'valuation-map' / 'latest.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    if not placed(snapshot.get('rows', {})):
        return []
    return [(Path(PAGE), render(snapshot))]


def build(rows):
    mpe, mg = classify(rows)
    return dict(schema='valuation-map-v1', as_of=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
                source='Yahoo Finance consensus (forwardPE; revenue estimate growth, next fiscal year)',
                median_pe=mpe, median_growth=mg, rows=rows)


def main():
    import engine
    symbols = {}
    for key, d in engine.DATA.items():
        symbols[d.get('yf') or key] = key
    rows = collect(sorted(symbols))
    complete(rows, funds={d.get('yf') or k for k, d in engine.DATA.items() if d.get('built') == 'fund'})
    scores = published_scores()
    for sym, r in rows.items():
        if sym not in symbols:
            continue
        d = engine.DATA[symbols[sym]]
        r['key'] = symbols[sym]
        r['name'] = d.get('name') or r.get('name')
        r['band'], r['score'] = model_band(d, r.get('price'), scores.get(symbols[sym]))
    snap = build(rows)
    if snap['median_pe'] is None or len(placed(rows)) < 0.5 * len(rows):
        raise SystemExit(f"Only {len(placed(rows))} of {len(rows)} listings placed (rate limited?); keeping the previous map")
    LATEST.parent.mkdir(parents=True, exist_ok=True)
    LATEST.write_text(json.dumps(snap, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(f"{len(placed(rows))} of {len(rows)} placed; medians {snap['median_pe']:.1f}x / {snap['median_growth'] * 100:+.1f}%")
    for q, title in QUADRANTS.items():
        print(title + ': ' + ', '.join(sorted(s for s, r in placed(rows).items() if r['quadrant'] == q)))


if __name__ == '__main__':
    main()
