"""Buy-zone map: every InvestorAce™ stock on one page, ordered by Weinstein stage and buy-price cushion.

Rebuilds the user's "204 stocks. One buy-zone map." page (Dec 11, 2026 close) from data instead of an image, so it
can be checked and corrected:

  buyzone-map/rows-<date>.txt   rows carried over from the Dec 11 map: stage, close (EUR), base/buy/strong/bull (EUR),
                                bull odds, archived Opportunity label (Dec 10 run), growth/cash scores, valuation source.
                                Closes, labels and growth/cash scores were checked against the Dec 10/11 builds.
  scorecards/<T>.json           wherever a merged cash-flow scorecard exists, its Base and Bull replace the carried
                                value (source S). Every replacement is listed in section 04 of the page.

Buy = 80% of Base, Strong Buy = 70% (floored to the cent, as on the scorecards). PAD = 1 - close / Buy.
Stage cannot be recomputed here (no weekly price history in the repo), so it is carried over as published.
Research only: no trade approval is implied by a price crossing.

    python buyzone_map.py            writes earnings/buyzone-map-<date>.html (+ .png/.pdf via Node Playwright)
"""
import json
import math
import subprocess
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATE = '2026-12-11'
ROWS = ROOT / 'buyzone-map' / f'rows-{DATE}.txt'
OUT = ROOT / 'earnings' / f'buyzone-map-{DATE}.html'
USD_PER_EUR = 1.082           # ECB reference, Dec 11, 2026 (same rate as the map and the Dec 11 scorecards)

# Scorecards that replace a carried value. Reason text goes into section 04.
SCORECARD_OVERRIDES = {
    'ALC': 'Merged scorecard (PR #392): TTM FCF after stock pay, no growth. Map used separate research with 7% growth.',
    'RDDT': 'Merged scorecard (PR #392): TTM FCF $1.198B less $0.386B stock pay. Map base was not reproducible.',
    'SAN': 'Merged scorecard: pre-Insmed issuer FCF less working-capital release and stock pay.',
    'BIRK': 'Merged scorecard (PR #390): USD normalized scenario; the EUR historical bridge is retired there.',
    'NFLX': 'Merged scorecard: 2026 FCF forecast less stock pay. Map used separate research.',
    'PHR': 'Scorecard of Dec 12 (PR #393) replaces the archived DCF.',
    'MRVL': 'Scorecard of Dec 12 (PR #393) replaces the archived DCF.',
    'PL': 'Scorecard of Dec 12 (PR #393, hypothetical: FCF is negative) replaces separate research.',
}
# Closes that disagree with the Dec 11 build at the map's own FX rate.
CLOSE_FIXES = {'NVO': (40.67, 'Dec 11 build $40.67 / 1.082 = 37.59; map showed 38.33.')}

FOCUS = ['ALC', 'GDDY', 'SAN', 'ADT', 'OXY', 'RDDT', 'NOW', 'BIRK']
FOCUS_INFO = {
    'ALC': ('Alcon · NYSE', 'Q3 sales +5% CER. Scorecard Base = TTM cash after stock pay, no growth; the close implies ~16% cash growth a year.'),
    'GDDY': ('GoDaddy', 'Q3 sales +6%; FY26 FCF goal ~$1.8bn before stock pay. Completed buyback; diluted-share sensitivity: Buy €89.70.'),
    'SAN': ('Sanofi · Paris', 'Q3 sales +14.3% CER. Base is pre-Insmed; the close is above even the Bull case. 2027 business EPS expected slightly down.'),
    'ADT': ('ADT · deal watch', 'Q3 sales +4%; public guidance withdrawn. $10 cash bid versus $9.93 close (+0.7% gross); the Bull band assumes ADT stays public.'),
    'OXY': ('Occidental', 'Q3 sales +19%; debt cut $10.4B this year. Mid-cycle Base after the 8% preferred; the close implies ~1.8x mid-cycle cash.'),
    'RDDT': ('Reddit', 'Q3 sales +53%, daily users +12%. TTM cash after stock pay $812m; net cash ~$14.70/share is not in the Base.'),
    'NOW': ('ServiceNow', 'Q3 sales +20.5%; nine-month cash after stock pay −17%. FY adjusted FCF margin guide 36%; Armis adds funding and integration risk.'),
    'BIRK': ('Birkenstock', 'FY26 sales +12.2%; owner cash after TRA fell 4.4%. FY27 sales guide +5–6% CER. USD normalized Base.'),
}
FOCUS_IA = {'ADT': ('No Opportunity rating', 'REVIEW REQUIRED'), 'SAN': ('No Opportunity rating', 'REVIEW REQUIRED'),
            'RDDT': ('Not in Dec 10 build', 'NO MODEL SCORE')}
STAGE_COLOR = {'1': '#2f5f9e', '2': '#11795b', '3': '#8a6100', '4': '#b0415a', '-': '#7b8595'}
IA_NAMES = {'SB': 'STRONG BUY', 'B': 'BUY', 'H+': 'HOLD +', 'H-': 'HOLD −', 'S': 'SELL'}


def floor2(x):
    return math.floor(x * 100 + 1e-9) / 100


def num(s):
    return None if s in ('-', '—') else float(s)


def load_rows():
    rows = []
    for line in ROWS.read_text().splitlines():
        t, st, px, base, buy, strong, bull, odds, ia, gc, v = line.split()
        g, c = gc.split('/')
        rows.append(dict(t=t, stage=st, px=float(px), base=num(base), buy=num(buy), strong=num(strong), bull=num(bull),
                         odds=None if odds == '-' else odds, ia=None if ia == '-' else ia, g=num(g), c=num(c), v=v))
    return rows


def scorecard_values(t):
    card = json.loads((ROOT / 'scorecards' / f'{t}.json').read_text())
    val = card['valuation']
    sc = {s['name']: s for s in val['scenarios']}
    rate = 1.0 if card.get('currency', 'USD') == 'EUR' else USD_PER_EUR
    per = lambda s: s['fcf_bn'] * 1e9 / s['rate'] / (val['shares_m'] * 1e6)
    base_l, bull_l = per(sc['Base']), per(sc['Bull'])
    buy_l, strong_l = floor2(0.8 * base_l), floor2(0.7 * base_l)
    return dict(base=round(base_l / rate, 2), buy=floor2(buy_l / rate), strong=floor2(strong_l / rate),
                bull=round(bull_l / rate, 2))


def apply_corrections(rows):
    changes = []
    for r in rows:
        if r['t'] in CLOSE_FIXES:
            usd, why = CLOSE_FIXES[r['t']]
            new = round(usd / USD_PER_EUR, 2)
            changes.append((r['t'], 'Close €', f"{r['px']:.2f}", f'{new:.2f}', why))
            r['px'] = new
        if r['t'] in SCORECARD_OVERRIDES:
            new = scorecard_values(r['t'])
            old = '—' if r['base'] is None else f"{r['base']:.2f} / {r['bull']:.2f} ({r['v']})"
            changes.append((r['t'], 'Base / Bull €', old, f"{new['base']:.2f} / {new['bull']:.2f} (S)",
                            SCORECARD_OVERRIDES[r['t']]))
            r.update(new, v='S', odds=None, odds_note=True)
    for r in rows:
        r['pad'] = None if r['buy'] is None else (1 - r['px'] / r['buy']) * 100
    return changes


# ------------------------------------------------------------------ formatting
def f2(x):
    if x is None:
        return '<span class="dash">—</span>'
    return f'{x:,.2f}' if x < 1000 else f'<span class="sm">{x:,.2f}</span>'


def fpad(p):
    if p is None:
        return '<span class="dash">—</span>'
    s = f'{p:+.1f}%'.replace('-', '−')
    cls = 'pos' if p >= 0 else 'neg'
    return f'<span class="{cls}{" sm" if abs(p) >= 100 else ""}">{s}</span>'


def fia(ia):
    if not ia:
        return '<span class="dash">—</span>'
    for k in ('SB', 'H+', 'H-', 'B', 'S'):
        if ia.startswith(k):
            rest = ia[len(k):]
            return f"{k.replace('-', '−')} {rest}".strip()
    return ia


def fgc(g, c):
    f = lambda x: '—' if x is None else f'{x:g}'
    return f'{f(g)}/{f(c)}'


def table_rows(rows):
    out, prev = [], None
    for r in rows:
        sep = ' sep' if prev is not None and r['stage'] != prev else ''
        prev = r['stage']
        hl = ' hl' if r['t'] in FOCUS else ''
        odds = r['odds'] or ('<span class="dash" title="not re-estimated">n/e</span>' if r.get('odds_note') else
                             '<span class="dash">—</span>')
        buy_cls = 'buy pos' if r['pad'] is not None and r['pad'] >= 0 else 'buy'
        out.append(
            f'<tr class="st{r["stage"]}{sep}{hl}"><td class="tk">{escape(r["t"])}</td>'
            f'<td class="s s{r["stage"]}">{"—" if r["stage"] == "-" else r["stage"]}</td><td>{f2(r["px"])}</td>'
            f'<td>{f2(r["base"])}</td><td class="{buy_cls}">{f2(r["buy"])}</td><td>{f2(r["strong"])}</td>'
            f'<td>{f2(r["bull"])}</td><td class="odds">{odds}</td><td>{fpad(r["pad"])}</td><td>{fia(r["ia"])}</td>'
            f'<td>{fgc(r["g"], r["c"])}</td><td class="v v{r["v"]}">{"—" if r["v"] == "-" else r["v"]}</td></tr>')
    return '\n'.join(out)


def focus_block(rows):
    by = {r['t']: r for r in rows}
    out = []
    for t in FOCUS:
        r = by[t]
        name, line = FOCUS_INFO[t]
        if t in FOCUS_IA:
            ia_main, ia_sub = FOCUS_IA[t]
        else:
            k = next(k for k in ('SB', 'H+', 'H-', 'B', 'S') if r['ia'].startswith(k))
            ia_main, ia_sub = f"{IA_NAMES[k]} {r['ia'][len(k):]}", 'REVIEW REQUIRED'
        new = ' <span class="new">NEW</span>' if t == 'OXY' else ''
        odds = r['odds'] or 'n/e'
        out.append(f'''<div class="frow">
  <div class="fhead"><div class="ft">{t}{new}<span class="nm">{escape(name)}</span></div>
  <div class="fs s{r["stage"]}">{r["stage"]}</div><div>{f2(r["px"])}</div><div>{f2(r["base"])}</div>
  <div class="fb">{f2(r["buy"])}</div><div class="fsb">{f2(r["strong"])}</div><div>{f2(r["bull"])}</div>
  <div class="fo">{odds}</div><div class="fp">{fpad(r["pad"])}</div>
  <div class="fia"><b>{escape(ia_main)}</b><em>{escape(ia_sub)}</em></div></div>
  <div class="fline">{escape(line)}</div></div>''')
    return '\n'.join(out)


# ------------------------------------------------------------------ chart
def chart(rows):
    W, H, L, R, T, B = 820, 345, 50, 790, 20, 280
    x0, x1 = -100, 20
    X = lambda p: L + (p - x0) / (x1 - x0) * (R - L)
    Y = lambda g: B - g / 10 * (B - T)
    parts = [f'<rect x="{X(0):.1f}" y="{T}" width="{R - X(0):.1f}" height="{B - T}" fill="#e6f3ec"/>']
    for g in range(0, 11, 2):
        parts.append(f'<line x1="{L}" x2="{R}" y1="{Y(g):.1f}" y2="{Y(g):.1f}" stroke="#e3e8ef"/>'
                     f'<text x="{L - 8}" y="{Y(g) + 4:.1f}" text-anchor="end" class="ax">{g}</text>')
    for p in range(-100, 21, 20):
        parts.append(f'<line x1="{X(p):.1f}" x2="{X(p):.1f}" y1="{T}" y2="{B}" stroke="#eef1f5"/>'
                     f'<text x="{X(p):.1f}" y="{B + 16}" text-anchor="middle" class="ax">'
                     f'{"+" if p > 0 else ""}{p}%</text>'.replace('-', '−'))
    parts.append(f'<line x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{T}" y2="{B}" stroke="#11795b" stroke-width="1.6"/>')
    shown = outside = lack = 0
    labels = set(FOCUS) | {'CMCSA', 'SNDK'}
    for r in rows:
        if r['pad'] is None or r['g'] is None:
            lack += 1
            continue
        if not x0 <= r['pad'] <= x1:
            outside += 1
            continue
        shown += 1
        col = STAGE_COLOR[r['stage']]
        rad = 3 + (r['c'] or 0) * 0.45
        hollow = r['v'] in ('T', 'M')
        fill = 'white' if hollow else col
        parts.append(f'<circle cx="{X(r["pad"]):.1f}" cy="{Y(r["g"]):.1f}" r="{rad:.1f}" fill="{fill}" '
                     f'stroke="{col}" stroke-width="1.6" fill-opacity="{1 if hollow else .9}"/>')
        if r['t'] in labels:
            parts.append(f'<text x="{X(r["pad"]):.1f}" y="{Y(r["g"]) - rad - 4:.1f}" text-anchor="middle" '
                         f'class="lbl" fill="{col}">{r["t"]}</text>')
    off = [r for r in rows if r['t'] in FOCUS and r['pad'] is not None and (r['g'] is None or r['pad'] < x0)]
    note = '  |  '.join(f'{r["t"]} {r["pad"]:.1f}%'.replace('-', '−') +
                        (' · growth score n/a' if r['g'] is None else '') for r in off)
    parts.append(f'<text x="{(L + R) / 2}" y="{B + 34}" text-anchor="middle" class="off">{escape(note)}</text>')
    parts.append(f'<text x="{(L + R) / 2}" y="{B + 52}" text-anchor="middle" class="axt">'
                 f'Buy-price cushion = 1 − close / normal Buy</text>')
    svg = f'<svg viewBox="0 0 {W} {H}" width="100%">{"".join(parts)}</svg>'
    return svg, shown, outside, lack


def chart_text(rows):
    above = [r for r in rows if r['pad'] is not None and r['pad'] >= 0]
    indep = [r for r in above if r['v'] in ('S', 'R')]
    other = [r for r in above if r['v'] not in ('S', 'R')]
    s2 = [r for r in rows if r['stage'] == '2' and r['v'] in ('S', 'R') and r['pad'] is not None and r['pad'] >= 0]
    names = ' and '.join(f'{r["t"]} (Stage {r["stage"]})' for r in indep)
    oth = ', '.join(f'{r["t"]} ({ {"T": "sensitivity test", "M": "archived DCF"}[r["v"]] })' for r in other)
    s2txt = ('No independently valued Stage 2 stock is below its base Buy ceiling in this snapshot.' if not s2 else
             'Stage 2 below Buy: ' + ', '.join(r['t'] for r in s2) + '.')
    return names, oth, s2txt


CSS = '''
:root{--navy:#0b2236;--ink:#14243a;--mute:#5b6b80;--line:#e3e8ef;--bg:#e9eef5;--card:#fff;--pos:#11795b;--neg:#b0415a;
--amber:#8a6100}
*{box-sizing:border-box}body{margin:0;background:var(--bg);font-family:"DejaVu Sans",Inter,Arial,sans-serif;color:var(--ink)}
.wrap{width:1420px;padding:12px}
.hero{background:var(--navy);color:#fff;border-radius:14px;padding:18px 22px 20px}
.hero .k{color:#a8e6cf;font-weight:700;letter-spacing:.06em;font-size:14px}
.hero h1{font-size:40px;margin:6px 0 8px}.hero p{margin:0;color:#d5dfeb;font-size:16px}
h2{font-size:17px;letter-spacing:.04em;margin:22px 8px 8px;display:flex;justify-content:space-between;align-items:baseline}
h2 small{font-size:11.5px;color:var(--mute);letter-spacing:0;font-weight:400}
.card{background:var(--card);border-radius:12px;padding:10px 14px}
.fhead{display:grid;grid-template-columns:190px 56px 96px 88px 88px 92px 86px 100px 112px 1fr;align-items:center;
font-size:15px;text-align:right}
.fhead>div:first-child{text-align:left}.fhdr{font-size:11px;font-weight:700;color:var(--mute);letter-spacing:.04em;padding:6px 0}
.frow{border-top:1px solid var(--line);padding:8px 4px 8px;}.frow:nth-child(odd){background:#f5f8fb}
.ft{font-size:19px;font-weight:700}.ft .nm{display:block;font-size:11.5px;font-weight:400;color:var(--mute)}
.new{display:inline-block;font-size:9.5px;background:#11795b;color:#fff;border-radius:4px;padding:1px 5px;margin-left:6px;vertical-align:middle}
.fs{font-weight:700;text-align:center}.fb{font-weight:700;color:var(--pos)}.fsb{color:var(--pos)}.fo{color:var(--amber);font-weight:700;font-size:13.5px}
.fp{font-weight:700}.fia{text-align:right}.fia b{display:block;font-size:13.5px}.fia em{font-style:normal;font-size:10.5px;color:var(--amber);letter-spacing:.03em}
.fline{font-size:12.5px;color:var(--mute);margin:4px 0 0 250px}
.s1{color:#2f5f9e}.s2{color:#11795b}.s3{color:#8a6100}.s4{color:#b0415a}.s-{color:#7b8595}
.pos{color:var(--pos)}.neg{color:var(--neg)}.dash{color:#7b8595}.sm{font-size:.82em}
.mapgrid{display:grid;grid-template-columns:920px 1fr;gap:12px}
.mapgrid .card{padding:14px 18px}.ax{font-size:10.5px;fill:#5b6b80}.axt{font-size:13px;font-weight:700;fill:#14243a}
.lbl{font-size:11px;font-weight:700}.off{font-size:10.5px;fill:#b0415a;font-weight:700}
.ctitle{font-size:13.5px;color:var(--mute);font-weight:700}.cfoot{font-size:11px;color:var(--mute)}
.leg h3{font-size:19px;margin:4px 0 10px}.leg div{font-size:13px;margin:6px 0;display:flex;align-items:center;gap:8px}
.dot{width:14px;height:14px;border-radius:50%;display:inline-block}.leg p{font-size:13px;line-height:1.45}
.leg .g{color:var(--pos);font-size:14px}.leg .m{font-size:11.5px;color:var(--mute)}
.cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.cols .card{padding:8px 8px}
table{width:100%;border-collapse:collapse;font-size:9.6px}th{background:#dce8f1;font-size:8.6px;text-align:right;padding:5px 2px}
th:first-child{text-align:left}td{padding:2.6px 2px;text-align:right;white-space:nowrap}
tr:nth-child(even) td{background:#f3f6f9}td.tk{text-align:left;font-weight:700;font-size:10.2px}td.s{text-align:center;font-weight:700}
td.buy{font-weight:700}td.odds{font-size:8.8px}td.v{font-weight:700;text-align:center}td.vM,td.vT{color:#7b8595}
tr.hl td{background:#dfeaf4!important}tr.sep td{border-top:2px solid #5b6b80}
tr.sep.st2 td{border-top-color:#11795b}tr.sep.st3 td{border-top-color:#8a6100}tr.sep.st4 td{border-top-color:#b0415a}
.chg table{font-size:11.5px}.chg td{white-space:normal;text-align:left;vertical-align:top;padding:4px 6px}.chg th{text-align:left}
.foot{background:var(--navy);color:#d5dfeb;border-radius:12px;padding:14px 20px;margin-top:14px;font-size:12.5px;line-height:1.55}
.foot b{color:#a8e6cf;letter-spacing:.04em}
'''


def build():
    rows = load_rows()
    changes = apply_corrections(rows)
    order = {'1': 0, '2': 1, '3': 2, '4': 3, '-': 4}
    rows.sort(key=lambda r: (order[r['stage']], r['pad'] is None, -(r['pad'] if r['pad'] is not None else 0)))
    n = len(rows)
    third = -(-n // 3)
    cols = [rows[i:i + third] for i in range(0, n, third)]
    svg, shown, outside, lack = chart(rows)
    names, oth, s2txt = chart_text(rows)
    hdr = ''.join(f'<th>{h}</th>' for h in ['TICKER', 'S', 'PX €', 'BASE', 'BUY', 'STRONG', 'BULL', 'ODDS', 'PAD',
                                            'IA', 'G/C', 'V'])
    tables = ''.join(f'<div class="card"><table><tr>{hdr}</tr>{table_rows(c)}</table></div>' for c in cols)
    chg = ''.join(f'<tr><td><b>{t}</b></td><td>{f}</td><td>{o}</td><td><b>{nv}</b></td><td>{escape(w)}</td></tr>'
                  for t, f, o, nv, w in changes)
    focus_hdr = ''.join(f'<div>{h}</div>' for h in ['STOCK', 'STAGE', 'CLOSE', 'BASE', 'BUY ≤', 'STRONG ≤', 'BULL',
                                                     'BULL ODDS*', 'BUY CUSHION', 'INVESTORACE • DEC 10'])
    html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Buy-zone map</title>
<style>{CSS}</style></head><body><div class="wrap">
<div class="hero"><div class="k">INVESTORACE &nbsp;/&nbsp; DECEMBER 11, 2026 CLOSE · CHECKED DEC 12</div>
<h1>{n} stocks. One buy-zone map.</h1>
<p>Eight reviewed names up front, OXY added. Every stock below, ordered by Weinstein stage and buy-price cushion.</p></div>
<h2><span>01 &nbsp;/&nbsp; EIGHT STOCKS IN FOCUS</span><small>All price columns in EUR · InvestorAce archive shown separately</small></h2>
<div class="card"><div class="fhead fhdr">{focus_hdr}</div>{focus_block(rows)}</div>
<h2><span>02 &nbsp;/&nbsp; GROWTH VS. BUY CUSHION</span></h2>
<div class="mapgrid"><div class="card"><div class="ctitle">Growth quality (0–10) · Dot size = cash generation score</div>
{svg}<div class="cfoot">{shown} points shown on a linear scale. {outside} outside range; {lack} lack chart inputs. All appear below.</div></div>
<div class="card leg"><h3>Read the map</h3>
<div><span class="dot" style="background:#2f5f9e"></span>Stage 1 / above a falling 40W SMA</div>
<div><span class="dot" style="background:#11795b"></span>Stage 2 / above a rising 40W SMA</div>
<div><span class="dot" style="background:#8a6100"></span>Stage 3 / below a rising 40W SMA</div>
<div><span class="dot" style="background:#b0415a"></span>Stage 4 / below a falling 40W SMA</div>
<p>Only {escape(names)} are below an independently estimated Buy ceiling.</p>
<p class="m">Also below their displayed Buy ceiling: {escape(oth)}. Hollow markers identify those valuation types.</p>
<p class="g">{escape(s2txt)}</p>
<p class="m">No untested weighted ranking. No trade approval implied by a price crossing.</p></div></div>
<h2><span>03 &nbsp;/&nbsp; ALL {n} STOCKS</span><small>Read down each column, then move right · positive cushion means the close is below Buy</small></h2>
<div class="cols">{tables}</div>
<h2><span>04 &nbsp;/&nbsp; CHANGES VS. THE DEC 11 MAP</span><small>Checked against the Dec 10/11 builds and the merged scorecards</small></h2>
<div class="card chg"><table><tr><th>Ticker</th><th>Field</th><th>Dec 11 map</th><th>Now</th><th>Why</th></tr>{chg}</table></div>
<div class="foot"><b>HOW TO READ THE NUMBERS</b><br>
S = stage. PX = close. PAD = buy-price cushion (%). IA = archived Opportunity label/score (Dec 10 run): SB Strong Buy, B Buy, H+ Hold Positive, H− Hold Negative, S Sell. G/C = growth/cash scores out of 10 (Dec 11 build).<br>
V = valuation source: S cash-flow scorecard, R separate research (not re-verified), T sensitivity only, M archived DCF (retired, not re-verified; very low M bases are archive artefacts). *Bull odds are subjective, not price-hit probabilities; n/e = not re-estimated after a valuation change. ADT odds are conditional on remaining standalone.<br>
Data: InvestorAce Dec 10/11 builds, merged scorecards, issuer filings, Dec 11 regular closes / ECB FX 1.082. Buy = 80% of base; Strong Buy = 70%. Stage carried over from the Dec 11 map (completed adjusted weeks). No fresh entry approval implied.</div>
</div></body></html>'''
    OUT.write_text(html)
    return OUT, rows, changes


def render(path):
    js = r'''const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await b.newPage({viewport:{width:1444,height:900},deviceScaleFactor:2});
const f = process.argv[process.argv.length-1]; await p.goto('file://'+f,{waitUntil:'load'}); await p.waitForTimeout(300);
await p.screenshot({path:f.replace(/\.html$/,'.png'),fullPage:true});
await p.pdf({path:f.replace(/\.html$/,'.pdf'),width:'1444px',height:(await p.evaluate(()=>document.body.scrollHeight)+4)+'px',printBackground:true,margin:{top:'0',bottom:'0',left:'0',right:'0'}});
await b.close(); })();'''
    subprocess.run(['node', '-e', js, str(path)], check=True)


if __name__ == '__main__':
    out, rows, changes = build()
    print(out, len(rows), 'rows', len(changes), 'changes')
    if '--no-render' not in sys.argv:
        render(out)
