"""InvestorAce™ card (Spanish): the latest 13F purchases of Berkshire, Appaloosa and Pershing Square (owner, 28 Dec 2026:
"make a card with the latest purchases of Buffett, Tepper and Ackman"), or of the three followed investors
(earnings/followed-buys-<date>.json, prices and stages from investor-paper/log.json).

Data: earnings/investor-buys-<date>.json (13F data sets of the SEC; TradingView weekly closes and quotes).
Computed here: change since the quarter average, median per investor, gap to the S&P 500.
Usage: python investor_buys_card.py [investor-buys-YYYY-MM-DD | followed-buys-YYYY-MM-DD]
"""
import html as H
import json
import statistics as st
import sys
from pathlib import Path

import stage12_list as sl

ROOT = Path(__file__).resolve().parent
STAGE = {1: 'sobre media que baja', 2: 'sobre media que sube', 3: 'bajo media que sube', 4: 'bajo media que baja'}


def es(x, d=2):
    return f'{x:,.{d}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def pct(x, d=1):
    return ('+' if x > 0 else '−' if x < 0 else '') + es(abs(x) * 100, d) + '%'


def change(r):
    return r['now'] / r['avg'] - 1


def judged(rows):
    """Purchases that say something about stock picking: without the manager's own company."""
    return [r for r in rows if not r.get('own')]


def table(rows):
    out = []
    for r in sorted(rows, key=lambda r: -r['value_m']):
        g = change(r)
        size = 'Nueva' if not r['before'] else (f'×{r["after"] / r["before"]:.0f}' if r['after'] / r['before'] >= 5 else pct(r['after'] / r['before'] - 1, 0))
        stage = f'<b>Etapa {r["stage"]}</b><br><span class="nt">{STAGE[r["stage"]]}</span>' if r.get('stage') else '<span class="nt">no determinada<br>(cotiza hace poco)</span>'
        note = f'<br><span class="nt">{H.escape(r["note"])}</span>' if r.get('note') else ''
        out.append(f'<tr><td><span class="tk">{r["ticker"]}</span> {H.escape(r["name"])}{note}</td><td class="v">{size}</td><td>{es(r["value_m"], 0)}</td>'
                   f'<td>{es(r["weight"], 1)}%</td><td>{es(r["avg"])}</td><td>{es(r["now"])}</td>'
                   f'<td class="{"pos" if g > 0 else "neg"} v">{pct(g)}</td><td>{stage}</td></tr>')
    return ('<table class="t"><tr><th>Acción</th><th>Compra</th><th>Valor 30 sep, M$</th><th>Peso</th><th>Precio medio jul–sep</th>'
            f'<th>Ahora</th><th>Desde la media</th><th>Etapa Weinstein</th></tr>{"".join(out)}</table>')


def more(i):
    return f'<p class="sold"><b>También compró, fuera de la regla:</b> {H.escape(i["more"])}</p>' if i.get('more') else ''


def build(d):
    spx = d['spx']['now'] / d['spx']['avg'] - 1
    al = [r for i in d['investors'] for r in judged(i['buys'])]
    up = sum(change(r) > 0 for r in al)
    tiles = ''.join(f'<div><b class="{"pos" if m > 0 else "neg"}">{pct(m)}</b>{i["short"]}: mediana de {len(judged(i["buys"]))} compras</div>'
                    for i in d['investors'] for m in [st.median(change(r) for r in judged(i['buys']))])
    parts = ''.join(f'<div class="s2"><h2>{H.escape(i["title"])}<small>{H.escape(i["sub"])}</small></h2>{table(i["buys"])}'
                    f'{more(i)}'
                    f'<p class="sold"><b>Vendió o redujo:</b> {H.escape(i["sold"])}</p></div>' for i in d['investors'])
    return f'''<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>InvestorAce™ grandes inversores</title>
<style>{sl.CSS}.warn{{background:#fff4e5;border-left:5px solid #c77700;border-radius:8px;padding:12px 16px;margin:14px 0;font-size:14px;line-height:1.45}}
.t th:last-child,.t td:last-child{{text-align:right}}.t td{{vertical-align:top}}.sold{{font-size:12px;color:#40506a;margin:8px 4px}}</style></head>
<body><div class="wrap"><div class="hero"><div class="k">INVESTORACE™ · 13F DEL 30 SEP 2026 · PRECIOS DEL {d["quoted"]}</div>
<h1>{H.escape(d.get("title", "Últimas compras de Buffett, Tepper y Ackman"))}</h1><p>{H.escape(d.get("intro", "Lo que sus gestoras compraron entre julio y septiembre, según las listas que publicó la SEC el 16 de noviembre."))}</p></div>
<div class="warn"><b>No es una lista de compra.</b> {len(al) - up} de las {len(al)} compras valen hoy menos que su precio medio del trimestre (S&amp;P 500: {pct(spx)}).
Las listas tienen casi tres meses: pueden haber vendido desde entonces. El 13F no dice a qué precio compraron.{" " + H.escape(d["rule"]) if d.get("rule") else ""}</div>
<div class="sum">{tiles}<div><b class="{"pos" if spx > 0 else "neg"}">{pct(spx)}</b>S&amp;P 500, misma medida</div></div>
{parts}
<div class="foot">{H.escape(d["foot"])}<br>InvestorAce™ · investigación personal, no es consejo de inversión.</div></div></body></html>'''


def main():
    src = ROOT / 'earnings' / f'{sys.argv[1] if len(sys.argv) > 1 else "investor-buys-2026-12-28"}.json'
    out = src.with_suffix('.html')
    out.write_text(build(json.loads(src.read_text())), encoding='utf-8')
    sl.render(out.resolve())
    print(out)


if __name__ == '__main__':
    main()
