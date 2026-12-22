#!/usr/bin/env python3
"""Build the one-page Spanish summary card (HTML) from a JSON file.

Usage:  python3 build_card.py datos.json salida.html

The layout is fixed on purpose: every card looks the same, so the reader learns where to look. All text comes from
the JSON; this script only escapes it and places it. See ../SKILL.md for the meaning of each field and
../examples/crm-t3-fy27.json for a complete example.
"""
import html
import json
import sys

ICONS = {  # simple line icons, 24x24, stroke = currentColor
    'ingresos': '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    'suscripciones': '<path d="M12 3 2 8l10 5 10-5-10-5Z"/><path d="m2 13 10 5 10-5"/><path d="m2 17 10 5 10-5"/>',
    'beneficio': '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    'margen': '<path d="M19 5 5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
    'cartera': '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>',
    'caja': '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
    'flujo': '<path d="M12 3v18"/><path d="M17 7c0-1.7-2.2-3-5-3s-5 1.3-5 3 2.2 3 5 3 5 1.3 5 3-2.2 3-5 3-5-1.3-5-3"/>',
    'deuda': '<path d="M3 21h18M5 21V10l7-6 7 6v11"/><path d="M9 21v-6h6v6"/>',
    'acciones': '<circle cx="9" cy="8" r="3"/><circle cx="17" cy="10" r="2.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M14 20c0-2.5 1.3-4.5 3-4.5s4 2 4 4.5"/>',
    'clientes': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8"/>',
    'dividendo': '<path d="M12 2v20M5 9h14M5 15h14"/>',
}


def esc(x):
    return html.escape(str(x if x is not None else ''), quote=True)


def icon(name):
    path = ICONS.get(name, ICONS['ingresos'])
    return (f'<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
            f'stroke-linecap="round" stroke-linejoin="round">{path}</svg>')


def pill(text, tone):
    tone = tone if tone in ('pos', 'neg', 'neu') else 'neu'
    return f'<span class="pill {tone}">{esc(text) or "—"}</span>'


def bars(chart):
    items = chart.get('barras') or []
    if not items:
        return ''
    top = max(float(b['valor']) for b in items) or 1
    cols = []
    for i, b in enumerate(items):
        h = max(8, round(float(b['valor']) / top * 105))
        last = ' last' if i == len(items) - 1 else ''
        cols.append(f'<div class="bar-col"><div class="bar-val">{esc(b.get("texto") or b["valor"])}</div>'
                    f'<div class="bar{last}" style="height:{h}px"></div><div class="bar-lbl">{esc(b["etiqueta"])}</div></div>')
    change = chart.get('cambio')
    tone = chart.get('tono', 'pos')
    # the arrow follows the change: up for a rise, down for a fall
    line, head = (('M4 4 C40 8 80 16 112 24', 'M103 19 L114 24 L105 29') if tone == 'neg' else
                  ('M4 26 C40 22 80 14 112 6', 'M104 2 L114 6 L106 13'))
    arrow = (f'<div class="chg {tone}"><span>{esc(change)}</span>'
             f'<svg viewBox="0 0 120 30" class="arw"><path d="{line}" fill="none" stroke="currentColor" stroke-width="2.2"/>'
             f'<path d="{head}" fill="none" stroke="currentColor" stroke-width="2.2"/></svg></div>') if change else ''
    return (f'<div class="box chart"><div class="chart-head"><div><b>{esc(chart.get("titulo", "Ingresos"))}</b>'
            f'<small>{esc(chart.get("unidad", ""))}</small></div>{arrow}</div><div class="bars">{"".join(cols)}</div></div>')


def build(d):
    rows = ''.join(
        f'<div class="row">{icon(r.get("icono"))}<div class="name">{esc(r["nombre"])}'
        f'{"<small>" + esc(r["detalle"]) + "</small>" if r.get("detalle") else ""}</div>'
        f'<div class="val">{esc(r["valor"])}</div>{pill(r.get("var"), r.get("tono", "neu"))}</div>'
        for r in d['resultados'])
    guia = d.get('guia') or {}
    grows = ''.join(
        f'<div class="grow">{icon(r.get("icono"))}<div class="name">{esc(r["nombre"])}</div>'
        f'<div class="gval">{esc(r["valor"])}</div></div>' for r in guia.get('filas', []))
    marks = {'pos': '<path d="M6 12.5 10 16.5 18 8"/>', 'neg': '<path d="M7 7l10 10M17 7 7 17"/>',
             'neu': '<path d="M12 7v6M12 16.5v.5"/>'}
    keys = ''.join(
        f'<div class="key {k.get("tono", "neu")}"><svg class="mark" viewBox="0 0 24 24" fill="none" stroke="#fff" '
        f'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{marks.get(k.get("tono", "neu"), marks["neu"])}</svg>'
        f'<div>{esc(k["texto"])}</div></div>' for k in d['claves'][:3])
    ia = d.get('investorace')
    # one model reading, or a list of them shown one above the other (e.g. official vs issuer-checked window)
    ia_html = ''.join(
        f'<div class="side ia"><small>{esc(x.get("titulo", "InvestorAce™"))}</small>'
        f'<b>{esc(x.get("etiqueta"))} · {esc(x.get("nota"))}</b>'
        f'{"<span>Umbral de compra " + esc(x["umbral"]) + "</span>" if x.get("umbral") else ""}'
        f'{"<span>" + esc(x["nota_extra"]) + "</span>" if x.get("nota_extra") else ""}</div>'
        for x in (ia if isinstance(ia, list) else [ia] if ia else []))
    r = d.get('reaccion') or {}
    react_html = (f'<div class="side"><small>{esc(r.get("titulo", "Reacción de la acción"))}</small>'
                  f'<b class="{esc(r.get("tono", "neu"))}">{esc(r.get("cambio", ""))}</b><span>{esc(r.get("detalle", ""))}</span></div>'
                  if r else '')
    badge = esc(d.get('sigla') or d['ticker'][:3])
    return f'''<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>{esc(d["ticker"])} · {esc(d["periodo"])}</title>
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@700;800;900&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{--ink:#0F1E4A;--red:#E0242B;--soft:#FDF1F0;--pane:#EEF5FD;--line:#D7E3F2;--green:#1F9D55;--gpill:#E3F6EA;--rpill:#FDE4E2;--muted:#55627F;--accent:{esc(d.get("color", "#1F8DD6"))};}}
*{{box-sizing:border-box}}html,body{{margin:0;width:1260px;height:700px;overflow:hidden}}
body{{background:#FBFAF7;color:var(--ink);font-family:'Inter','Poppins','Liberation Sans',sans-serif}}
.top{{display:flex;align-items:center;gap:10px;padding:14px 28px 6px;font-weight:700;font-size:18px}}
.logo{{display:flex;gap:3px;align-items:flex-end}}.logo i{{display:block;width:6px;background:var(--red);border-radius:1px}}
.top .sep{{width:1px;height:20px;background:var(--ink);opacity:.35}}.top .brand b{{color:var(--red)}}
.rule{{height:2px;margin:6px 28px 8px;background:linear-gradient(90deg,var(--ink),#7aa7ff 60%,transparent)}}
h1{{font-family:'Montserrat','Poppins','Liberation Sans',sans-serif;font-weight:900;font-size:33px;line-height:1.06;margin:0 28px 10px;letter-spacing:-.5px}}
h1 .twist{{color:var(--red);display:block}}
.main{{display:grid;grid-template-columns:250px 1fr 400px;gap:16px;padding:0 24px}}
.left{{display:flex;flex-direction:column;gap:10px}}.badge{{height:150px;border-radius:18px;background:linear-gradient(160deg,var(--accent),#0F1E4A);color:#fff;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:6px}}
.badge .tk{{font-family:'Montserrat','Poppins',sans-serif;font-weight:900;font-size:56px;letter-spacing:1px}}
.badge .co{{font-size:15px;opacity:.9;text-align:center;padding:0 12px}}.side{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:8px 12px}}.side small{{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}}.side b{{display:block;font-family:'Montserrat','Poppins',sans-serif;font-size:22px;font-weight:800}}.side b.neg{{color:var(--red)}}.side b.pos{{color:var(--green)}}.side span{{display:block;font-size:12px;color:var(--muted);line-height:1.3}}.side.ia{{background:#FFF7E0;border-color:#F1D48A}}.side.ia b{{font-size:19px}}
.box{{background:#fff;border:1px solid var(--line);border-radius:14px;padding:10px 14px}}
.box-h{{display:inline-block;background:var(--pane);border-radius:10px;padding:4px 14px;font-family:'Montserrat','Poppins',sans-serif;font-weight:800;font-size:21px;margin:-2px 0 6px -4px}}
.cols{{display:grid;grid-template-columns:22px 1fr 150px 84px;gap:0 10px;font-size:11.5px;color:var(--muted);text-align:center;margin-bottom:2px}}
.row{{display:grid;grid-template-columns:22px 1fr 150px 84px;gap:10px;align-items:center;padding:3px 0;border-top:1px solid #EDF2F9}}
.row:first-of-type{{border-top:none}}
.ic{{width:22px;height:22px;color:var(--ink)}}
.name{{font-weight:700;font-size:15.5px;line-height:1.1}}.name small{{display:block;font-weight:500;font-size:11px;color:var(--muted)}}
.val{{background:var(--soft);border-radius:8px;padding:6px 8px;text-align:center;font-weight:700;font-size:16px}}
.pill{{border-radius:8px;padding:6px 4px;text-align:center;font-weight:800;font-size:15.5px}}
.pill.pos{{background:var(--gpill);color:var(--green)}}.pill.neg{{background:var(--rpill);color:var(--red)}}.pill.neu{{background:#EEF1F6;color:var(--muted)}}
.right{{display:flex;flex-direction:column;gap:12px}}
.grow{{display:grid;grid-template-columns:22px 1fr 196px;gap:10px;align-items:center;padding:5px 0}}
.gval{{background:var(--soft);border-radius:8px;padding:6px 6px;text-align:center;font-weight:700;font-size:13.5px;white-space:nowrap}}
.chart-head{{display:flex;justify-content:space-between;align-items:flex-start}}.chart-head b{{font-size:15.5px}}.chart-head small{{display:block;font-size:11px;color:var(--muted)}}
.chg{{display:flex;flex-direction:column;align-items:center;font-weight:800;font-size:15px}}.chg span{{background:var(--gpill);border-radius:999px;padding:2px 12px}}
.chg.pos{{color:var(--green)}}.chg.neg{{color:var(--red)}}.chg.neg span{{background:var(--rpill)}}.arw{{width:110px;height:22px;color:var(--ink)}}
.bars{{display:flex;align-items:flex-end;justify-content:space-around;height:150px;padding-top:4px}}
.bar-col{{display:flex;flex-direction:column;align-items:center;width:28%}}
.bar{{width:100%;background:#A9D3F5;border-radius:3px 3px 0 0}}.bar.last{{background:var(--accent)}}
.bar-val{{font-family:'Montserrat','Poppins',sans-serif;font-weight:800;font-size:21px;margin-bottom:4px}}.bar-lbl{{font-size:12.5px;font-weight:600;margin-top:5px}}
.keys{{display:grid;grid-template-columns:repeat(3,1fr);margin:10px 24px 0;background:var(--soft);border-radius:12px;padding:10px 6px}}
.key{{display:flex;gap:12px;align-items:center;padding:2px 16px;font-weight:700;font-size:14.5px;line-height:1.25}}
.key+.key{{border-left:1.5px solid #F2B8B3}}
.mark{{flex:0 0 30px;width:30px;height:30px;border-radius:50%;padding:5px}}.key.pos .mark{{background:var(--green)}}.key.neg .mark{{background:var(--red)}}.key.neu .mark{{background:#8A95AD}}
.foot{{display:flex;justify-content:space-between;gap:16px;align-items:center;margin:8px 28px 0;padding-top:6px;border-top:2px solid;border-image:linear-gradient(90deg,var(--red),#7aa7ff) 1;font-size:11.5px;color:var(--muted)}}
.foot b{{color:var(--ink)}}.ia{{font-size:12.5px;color:var(--ink);background:#FFF7E0;border:1px solid #F1D48A;border-radius:8px;padding:3px 10px}}
</style></head><body>
<div class="top"><div class="logo"><i style="height:10px"></i><i style="height:16px"></i><i style="height:22px"></i></div><div class="sep"></div>
<div class="brand">Investor<b>Ace</b><sup style="font-size:.5em">™</sup> · Resumen de resultados</div></div>
<div class="rule"></div>
<h1>{esc(d["titular"])} <span class="twist">{esc(d["giro"])}</span></h1>
<div class="main">
  <div class="left"><div class="badge"><div class="tk">{badge}</div><div class="co">{esc(d["empresa"])}</div></div>
    {react_html}{ia_html}</div>
  <div class="box"><div class="box-h">{esc(d.get("titulo_resultados", "Resultados " + d["periodo"]))}</div>
    <div class="cols"><span></span><span></span><span></span><span>Var. anual</span></div>{rows}</div>
  <div class="right">
    <div class="box"><div class="box-h">{esc(guia.get("titulo", "Guía"))}</div>{grows}</div>
    {bars(d.get("grafico") or {})}
  </div>
</div>
<div class="keys">{keys}</div>
<div class="foot"><span><b>Fuente:</b> {esc(d["fuentes"])}{" · " + esc(d["notas"]) if d.get("notas") else ""}</span><span>No es asesoramiento financiero · InvestorAce™</span></div>
</body></html>'''


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Uso: python3 build_card.py datos.json salida.html')
    data = json.load(open(sys.argv[1], encoding='utf-8'))
    open(sys.argv[2], 'w', encoding='utf-8').write(build(data))
    print('HTML:', sys.argv[2])
