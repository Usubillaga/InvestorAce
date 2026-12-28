"""InvestorAce™ card (Spanish): the three largest positions of every famous investor, ordered by weight (owner, 28 Dec 2026:
"cojamos solo las 3 de más peso de los 30 ... analizamos todas").

Data: earnings/top3-positions-<date>.json (built from backtests/investor_top3.json, SEC filings read by hand where the
automatic figures are missing, and hand-written texts). The reading is the fixed screen of followed_analysis_card.py with
one more line: a commodity producer is never "Estudiar", because its cash of a good year is not a basis for a value.
Usage: python top3_positions_card.py [YYYY-MM-DD]
"""
import html as H
import json
import sys
from pathlib import Path

import followed_analysis_card as fa
import investor_buys_card as c
import stage12_list as sl

ROOT = Path(__file__).resolve().parent
TITLE = {'Estudiar': 'etapa 1 o 2 y flujo libre del 4% o más de su valor', 'Vigilar': 'etapa 1 o 2, pero cara por caja, cíclica o sin dato',
         'Esperar': 'etapa 3 o 4, o cotiza desde hace demasiado poco'}


def reading(r):
    k = fa.reading(r)
    return 'Vigilar' if k == 'Estudiar' and r.get('commodity') else k


def top(r):
    return max(w['weight'] or 0 for w in r['who'])


def holder(w):
    if w.get('press'):
        return f'{w["who"]} <span class="nt">(prensa, nov.)</span>'
    ch = w.get('change')
    s = ('nueva' if w.get('new') else '' if ch is None else f'×{ch + 1:.0f}' if ch >= 4 else 'igual' if abs(ch) < 0.03
         else c.pct(ch, 0))
    return f'{w["who"]} <b>{c.es(w["weight"] * 100, 1)}%</b>' + (f' <span class="nt">{s}</span>' if s else '')


def row(r):
    k = '†' if r.get('fiscal') else ''
    w = f'{c.es(top(r) * 100, 1)}%' if top(r) else '—'
    since = '—' if r.get('since') is None else c.pct(r['since'])
    return (f'<tr><td class="n l"><span class="w">{w}</span></td><td class="l"><span class="tk">{r["ticker"]}</span> {H.escape(r["name"])}<br>'
            f'<span style="font-size:11px">{" · ".join(holder(x) for x in sorted(r["who"], key=lambda x: -(x["weight"] or 0)))}</span></td>'
            f'<td class="n">{r.get("stage") or "—"}</td><td class="n {"pos" if (r.get("since") or 0) > 0 else "neg"}">{since}</td>'
            f'<td class="n">{fa.num(r.get("growth"), True)}{k}</td><td class="n">{fa.fy(r)}</td><td class="n">{fa.score(r)}</td>'
            f'<td class="l" style="font-size:11.5px">{H.escape(r["text"])}</td></tr>')


def build(d):
    groups = {k: sorted((r for r in d['rows'] if reading(r) == k), key=lambda r: (-top(r), r['ticker'])) for k in TITLE}
    head = ('<tr><th>Peso</th><th class="l">Acción y quién la tiene</th><th>Etapa</th><th>Desde el 30 sep</th><th>Ventas, anual</th>'
            '<th>Flujo libre / valor</th><th>Nota</th><th class="l" style="width:290px">Lectura</th></tr>')
    body = '<div class="sum">' + ''.join(f'<div><b style="color:{fa.COLOR[k]}">{len(v)}</b>{k}: {TITLE[k]}</div>' for k, v in groups.items()) + '</div>'
    for k, v in groups.items():
        body += (f'<h2 style="color:{fa.COLOR[k]}">{k.upper()}<small>{TITLE[k]}</small></h2><table class="t">{head}'
                 f'{"".join(row(r) for r in v)}</table>')
    page = fa.page(d, f'Las 3 mayores posiciones de {d["investors"]} inversores: {len(d["rows"])} empresas', d['intro'], d['warn'], body)
    return page.replace('</style>', '.t th.l,.t td.l{text-align:left!important}</style>', 1)


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else '2026-12-28'
    d = json.loads((ROOT / 'earnings' / f'top3-positions-{day}.json').read_text(encoding='utf-8'))
    out = ROOT / 'earnings' / f'top3-positions-{day}.html'
    out.write_text(build(d), encoding='utf-8')
    sl.render(out.resolve())
    print(out, {k: sum(reading(r) == k for r in d['rows']) for k in TITLE})


if __name__ == '__main__':
    main()
