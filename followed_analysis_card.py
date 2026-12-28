"""InvestorAce™ cards (Spanish): every stock bought by Druckenmiller, Tepper and Hohn, ordered by its weight in their list
(owner, 28 Dec 2026: "a card with the 9 in stage 2 and let us analyse all companies bought; the weight matters most").

Data: earnings/followed-analysis-<date>.json (13F lists, SEC filings, investor-paper/log.json, latest build; the texts are
written by hand). Reading, by a fixed screen that is a convention, not a tested rule:
  Esperar   stage 3 or 4, or no stage
  Estudiar  stage 1 or 2 and free cash flow of 4%+ of the market value
  Vigilar   stage 1 or 2 with less, or a cash offer that caps the price
Usage: python followed_analysis_card.py [YYYY-MM-DD]  -> followed-stage2-<date>.* and followed-analysis-<date>.*
"""
import html as H
import json
import sys
from pathlib import Path

import investor_buys_card as c
import stage12_list as sl

ROOT = Path(__file__).resolve().parent
COLOR = {'Estudiar': '#11795b', 'Vigilar': '#8a6100', 'Esperar': '#b0415a'}


def top(r):
    return max(w['weight'] for w in r['who'])


def reading(r):
    if r.get('stage') not in (1, 2):
        return 'Esperar'
    return 'Estudiar' if (r.get('fy') or 0) >= 4 and not r.get('offer') else 'Vigilar'


def num(x, sign=False):
    return '—' if x is None else (c.pct(x / 100, 1) if sign else ('−' if x < 0 else '') + c.es(abs(x), 1) + '%')


def score(r):
    if r.get('model'):
        return f'<b>{H.escape(r["model"])}</b><br><span class="nt">modelo InvestorAce</span>'
    d = r.get('draft')
    if not d:
        return '<span class="nt">sin nota</span>'
    v = c.es(d[0], 1) if d[1] - d[0] < 0.05 else f'{c.es(d[0], 1)}–{c.es(d[1], 1)}'
    return f'<b>{v}</b><br><span class="nt">borrador automático</span>'


def who(r):
    return '<br>'.join(f'{w["who"]} <span class="nt">({w["bought"]}; antes {c.es(w["before"], 1)}%)</span>' for w in r['who'])


def pill(r):
    k = reading(r)
    return f'<span class="pill" style="background:{COLOR[k]}">{k}</span>'


def fy(r):
    return num(r.get('fy')) + ('*' if r.get('fy_raw') else '')


def page(d, title, intro, warn, body):
    return f'''<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>InvestorAce™ {H.escape(title)}</title><style>{sl.CSS}
.warn{{background:#fff4e5;border-left:5px solid #c77700;border-radius:8px;padding:12px 16px;margin:14px 0;font-size:14px;line-height:1.45}}
.pill{{display:inline-block;margin-bottom:4px;color:#fff;border-radius:20px;padding:3px 10px;font-size:11px;font-weight:700}}.t td{{vertical-align:top;white-space:normal;padding:7px 8px}}
.t td.n{{white-space:nowrap}}.w{{font-size:17px;font-weight:700}}.box{{background:#fff;border-radius:12px;padding:14px 18px;margin:10px 0;break-inside:avoid}}
.box .h{{display:flex;align-items:center;gap:14px}}.box .big{{font-size:30px;font-weight:700;width:104px}}.box .nm{{flex:1;font-size:18px}}
.bar{{height:8px;background:#e6ebf1;border-radius:4px;margin:8px 0}}.bar i{{display:block;height:8px;border-radius:4px;background:#2f5f9e}}
.f{{display:flex;gap:8px;margin:8px 0}}.f div{{flex:1;background:#f3f6f9;border-radius:8px;padding:6px 10px;font-size:11px;color:#40506a}}.f b{{display:block;font-size:15px;color:#14243a}}
.box p{{margin:5px 0;font-size:13px;line-height:1.45}}</style></head><body><div class="wrap"><div class="hero"><div class="k">INVESTORACE™ · 13F DEL 30 SEP 2026 · PRECIOS DEL {d["quoted"]}</div>
<h1>{H.escape(title)}</h1><p>{H.escape(intro)}</p></div><div class="warn">{warn}</div>{body}<div class="foot">{H.escape(d["foot"])}<br>
InvestorAce™ · investigación personal, no es consejo de inversión.</div></div></body></html>'''


def stage2(d):
    rows = sorted((r for r in d['rows'] if r.get('stage') == 2), key=lambda r: -top(r))
    k = top(rows[0])
    body = ''.join(f'''<div class="box"><div class="h"><div class="big">{c.es(top(r), 1)}%</div><div class="nm"><b>{r["ticker"]}</b> {H.escape(r["name"])}
<div style="font-size:12px">{who(r)}</div></div>{pill(r)}</div><div class="bar"><i style="width:{100 * top(r) / k:.0f}%"></i></div>
<div class="f"><div><b class="{"pos" if c.change(r) > 0 else "neg"}">{c.pct(c.change(r))}</b>desde su precio medio jul–sep</div><div><b>{num(r["growth"], True)}</b>ventas, anual</div>
<div><b>{num(r["margin"])}</b>margen operativo</div><div><b>{fy(r)}</b>flujo libre / valor</div><div>{score(r)}</div></div>
<p><b class="pos">A favor:</b> {H.escape(r["pro"])}</p><p><b class="neg">En contra:</b> {H.escape(r["con"])}</p></div>''' for r in rows)
    s = sum(w['weight'] for r in rows for w in r['who'] if w['who'] == 'Druckenmiller')
    return page(d, f'Las {len(rows)} compras en etapa 2, por peso', 'Compradas por Druckenmiller, Tepper o Hohn y hoy sobre una media de 40 semanas que sube.',
                f'<b>El número grande es el peso en la lista del inversor el 30 de septiembre.</b> Las 7 de Druckenmiller suman el {c.es(s, 1)}% de la suya. '
                'Las listas tienen casi tres meses. No es una lista de compra.', body)


def everything(d):
    rows = sorted(d['rows'], key=lambda r: -top(r))
    n = {k: sum(reading(r) == k for r in rows) for k in COLOR}
    tr = ''.join(f'''<tr><td class="n"><span class="w">{c.es(top(r), 1)}%</span></td><td><span class="tk">{r["ticker"]}</span> {H.escape(r["name"])}<br><span style="font-size:11px">{who(r)}</span></td>
<td class="n">{r["stage"] or "—"}</td><td class="n {"pos" if c.change(r) > 0 else "neg"}">{c.pct(c.change(r))}</td><td class="n">{num(r["growth"], True)}</td><td class="n">{fy(r)}</td><td class="n">{score(r)}</td>
<td style="text-align:left">{pill(r)}<br><span style="font-size:11.5px">{H.escape(r["short"])}</span></td></tr>''' for r in rows)
    body = (f'<div class="sum">{"".join(f"<div><b style=color:{COLOR[k]}>{v}</b>{k}</div>" for k, v in n.items())}</div>'
            '<table class="t"><tr><th>Peso</th><th style="text-align:left">Acción y quién la compró</th><th>Etapa</th><th>Desde la media jul–sep</th><th>Ventas, anual</th>'
            f'<th>Flujo libre / valor</th><th>Nota</th><th style="width:300px">Lectura</th></tr>{tr}</table>').replace('<td class="n"><span class="w">', '<td class="n" style="text-align:left"><span class="w">')
    return page(d, f'Las {len(rows)} empresas compradas, por peso', 'Todo lo que compraron Druckenmiller, Tepper y Hohn entre julio y septiembre, según la regla de InvestorAce.',
                d['warn'], body.replace('<td style="text-align:left"><span class="tk">', '<td><span class="tk">').replace('<td><span class="tk">', '<td style="text-align:left"><span class="tk">'))


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else '2026-12-28'
    d = json.loads((ROOT / 'earnings' / f'followed-analysis-{day}.json').read_text(encoding='utf-8'))
    for name, build in (('followed-stage2', stage2), ('followed-analysis', everything)):
        out = ROOT / 'earnings' / f'{name}-{day}.html'
        out.write_text(build(d), encoding='utf-8')
        sl.render(out.resolve())
        print(out)


if __name__ == '__main__':
    main()
