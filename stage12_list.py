"""All Stage 1 and Stage 2 stocks of the Dec 11 buy-zone map, plus the new Nasdaq-100 members.

Stage 1 = close above a falling 40-week average (base building), Stage 2 = above a rising one (advance).
Rows and corrections come from buyzone_map.py (same EUR values, same scorecard overrides); GM, HLT, KMB and
MDLN are added from their Dec 12 scorecards with the stage computed from completed weeks to Dec 11.
A stage is a chart state, not a buy signal: the buy cushion still decides whether the price is below Buy.

Usage: python stage12_list.py [--no-render]  ->  earnings/stage12-list-2026-12-11.{html,pdf,png}
"""
import json
import subprocess
import sys
from html import escape

import buyzone_map as bz
from stock_scorecard import index_events

NEW = ['GM', 'HLT', 'KMB', 'MDLN']
HYPOTHETICAL = {'KMB': 'pre-Kenvue standalone value'}
OUT = bz.ROOT / 'earnings' / f'stage12-list-{bz.DATE}.html'


def new_rows():
    rows = []
    for t in NEW:
        card = json.loads((bz.ROOT / 'scorecards' / f'{t}.json').read_text())
        vals = bz.scorecard_values(t)
        rows.append(dict(t=t, stage=str(card['stage']['value']), px=round(card['price'] / bz.USD_PER_EUR, 2),
                         odds=None, ia=None, g=None, c=None, v='T' if t in HYPOTHETICAL else 'S', new=True, **vals))
    return rows


def collect():
    rows = bz.load_rows()
    bz.apply_corrections(rows)
    rows = [r for r in rows if r['stage'] in ('1', '2')] + new_rows()
    for r in rows:
        r['pad'] = None if r['buy'] is None else (1 - r['px'] / r['buy']) * 100
        ev = index_events(r['t'])
        r['idx'] = ('+NDX' if ev[0]['action'] == 'add' else '−NDX') if ev else ''
    key = lambda r: (r['pad'] is None, -(r['pad'] if r['pad'] is not None else 0))
    return {s: sorted([r for r in rows if r['stage'] == s], key=key) for s in ('1', '2')}


def table(rows):
    hdr = ''.join(f'<th>{h}</th>' for h in ['TICKER', 'PX €', 'BASE', 'BUY ≤', 'STRONG ≤', 'BULL', 'CUSHION',
                                            'IA (DEC 10)', 'G/C', 'V', 'NOTE'])
    out = []
    for r in rows:
        note = ' · '.join(x for x in [r['idx'], 'new' if r.get('new') else '', HYPOTHETICAL.get(r['t'], '')] if x)
        buy_cls = 'buy pos' if r['pad'] is not None and r['pad'] >= 0 else 'buy'
        out.append(f'<tr class="{"hl" if r["pad"] is not None and r["pad"] >= 0 else ""}"><td class="tk">{escape(r["t"])}</td>'
                   f'<td>{bz.f2(r["px"])}</td><td>{bz.f2(r["base"])}</td><td class="{buy_cls}">{bz.f2(r["buy"])}</td>'
                   f'<td>{bz.f2(r["strong"])}</td><td>{bz.f2(r["bull"])}</td><td>{bz.fpad(r["pad"])}</td>'
                   f'<td>{bz.fia(r["ia"])}</td><td>{bz.fgc(r["g"], r["c"])}</td>'
                   f'<td class="v v{r["v"]}">{"—" if r["v"] == "-" else r["v"]}</td><td class="nt">{escape(note)}</td></tr>')
    return f'<table class="t"><tr>{hdr}</tr>{"".join(out)}</table>'


CSS = '''*{box-sizing:border-box}body{margin:0;background:#eef2f6;font-family:"DejaVu Sans",Arial,sans-serif;color:#14243a}
.wrap{width:1100px;margin:0 auto;padding:26px 20px}.hero{background:#14243a;color:#fff;border-radius:14px;padding:26px 30px}
.hero .k{color:#8fd3f4;font-weight:700;letter-spacing:.08em;font-size:13px}.hero h1{margin:8px 0 6px;font-size:34px}
.hero p{margin:0;color:#cfd8e3;font-size:15px}.sum{display:flex;gap:12px;margin:16px 0}.sum div{flex:1;background:#fff;border-radius:10px;padding:12px 16px;font-size:14px}
.sum b{display:block;font-size:26px}h2{font-size:18px;margin:22px 0 8px;letter-spacing:.04em}h2 small{font-weight:400;color:#5b6b80;font-size:12px;margin-left:10px}
.s1 h2{color:#2f5f9e}.s2 h2{color:#11795b}table.t{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;font-size:13px}
.t th{background:#dfe6ee;text-align:right;padding:6px 8px;font-size:11px;letter-spacing:.05em}.t th:first-child,.t td:first-child,.t th:last-child,.t td:last-child{text-align:left}
.t td{text-align:right;padding:5px 8px;border-top:1px solid #e6ebf1;white-space:nowrap}.t tr{break-inside:avoid}.tk{font-weight:700}
.t tr.hl td{background:#e8f6ef}.pos{color:#11795b;font-weight:700}.neg{color:#b0415a}.dash{color:#9aa6b4}.sm{font-size:11px}.nt{color:#5b6b80;font-size:11px}
.v{font-weight:700}.vS{color:#11795b}.vR{color:#2f5f9e}.vT{color:#8a6100}.vM{color:#7b8595}
.foot{font-size:11px;color:#5b6b80;margin-top:18px;line-height:1.5}'''


def build():
    groups = collect()
    below = {s: [r['t'] for r in rows if r['pad'] is not None and r['pad'] >= 0] for s, rows in groups.items()}
    n1, n2 = len(groups['1']), len(groups['2'])
    html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Stage 1 and 2 stocks</title><style>{CSS}</style></head>
<body><div class="wrap"><div class="hero"><div class="k">INVESTORACE &nbsp;/&nbsp; WEINSTEIN STAGE 1 &amp; 2 &nbsp;/&nbsp; DEC 11, 2026 CLOSE</div>
<h1>{n1 + n2} stocks above their 40-week average</h1>
<p>Stage 1 = above a falling average (base building). Stage 2 = above a rising average (advance). Ordered by buy cushion; green rows are below Buy.</p></div>
<div class="sum"><div><b>{n1}</b>Stage 1 · below Buy: {escape(", ".join(below["1"]) or "none")}</div>
<div><b>{n2}</b>Stage 2 · below Buy: {escape(", ".join(below["2"]) or "none")}</div>
<div><b>{len(NEW)}</b>new Nasdaq-100 members added (Dec 21): {", ".join(f"{r['t']} S{r['stage']}" for g in groups.values() for r in g if r.get("new"))}</div></div>
<div class="s2"><h2>STAGE 2 — ABOVE A RISING 40-WEEK AVERAGE<small>{n2} stocks</small></h2>{table(groups["2"])}</div>
<div class="s1"><h2>STAGE 1 — ABOVE A FALLING 40-WEEK AVERAGE<small>{n1} stocks</small></h2>{table(groups["1"])}</div>
<div class="foot"><b>HOW TO READ</b><br>All prices in EUR (ECB 1.082 USD per EUR, Dec 11). Base / Buy (80% of base) / Strong Buy (70%) / Bull as in the corrected buy-zone map.
Cushion = how far the close is below Buy (positive) or above it (negative). IA = archived InvestorAce Opportunity label and score (Dec 10 run); G/C = growth/cash scores (Dec 11 build); — = not in the build.
V = valuation source: S cash-flow scorecard, R separate research (not re-verified), T sensitivity/hypothetical only, M archived DCF (retired, not re-verified).
+NDX / −NDX = joins / leaves the Nasdaq-100 on Dec 21, 2026 (owner-supplied notice, not re-checked with Nasdaq).
Stages: completed weeks to Dec 11; GM, HLT, KMB, MDLN computed from TradingView weekly closes. KMB and MDLN sit only 1.0% and 4.7% above their averages.
A stage is a chart state, not an entry approval; Stage 1 names can still roll into Stage 4.</div></div></body></html>'''
    OUT.write_text(html)
    return OUT, groups


def render(path):
    js = r'''const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await b.newPage({viewport:{width:1140,height:900},deviceScaleFactor:2});
const f = process.argv[process.argv.length-1]; await p.goto('file://'+f,{waitUntil:'load'}); await p.waitForTimeout(200);
await p.screenshot({path:f.replace(/\.html$/,'.png'),fullPage:true});
await p.pdf({path:f.replace(/\.html$/,'.pdf'),format:'A4',printBackground:true,scale:0.68,margin:{top:'8mm',bottom:'8mm',left:'6mm',right:'6mm'}});
await b.close(); })();'''
    subprocess.run(['node', '-e', js, str(path)], check=True)


if __name__ == '__main__':
    out, groups = build()
    print(out, {s: len(g) for s, g in groups.items()})
    if '--no-render' not in sys.argv:
        render(out)
