"""InvestorAce™ card (Spanish): the current heavy-volume days (owner, 28 Dec 2026: "haz una tarjeta con las señales
actuales de volumen 2x"). Data: volume_day_signals.json, volume_day.json and sigma_move.json in backtests/, nothing
typed by hand.
Sessions on which the whole market traded heavily (median ratio >= 1.5, options expiry) are counted, not listed.

Usage: python volume_day_card.py -> earnings/volumen-2x-senales-<asof>.{html,png,pdf}
"""
import json
from html import escape
from pathlib import Path

import stage12_list as sl

ROOT = Path(__file__).resolve().parent
SIGNALS = ROOT / 'backtests' / 'volume_day_signals.json'
STUDY = ROOT / 'backtests' / 'volume_day.json'
SIGMA = ROOT / 'backtests' / 'sigma_move.json'
CROWDED, ROWS, EXTREME_ROWS = 1.5, 12, 10
MONTHS = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()


def num(x, d=1):
    return f'{x:,.{d}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def pct(x, d=1):
    return '—' if x is None else ('+' if x > 0 else '−' if x < 0 else '') + num(abs(x) * 100, d) + ' %'


def day(s):
    return f'{int(s[8:])} {MONTHS[int(s[5:7]) - 1]}'


def tone(x):
    return '' if not x else 'pos' if x > 0 else 'neg'


def crowded(d):
    return {k for k, x in d['days'].items() if x['median_ratio'] >= CROWDED}


def pick(d):
    """The four lists: S&P 500 members down and up (newest first), and the most traded RSI extremes of all stocks."""
    skip = crowded(d)
    rows = [r for r in d['rows'] if r['date'] not in skip]
    out = {side: [r for r in rows if r['member'] and r['side'] == side] for side in ('down', 'up')}
    known = [r for r in rows if r.get('rsi') is not None]
    out['oversold'] = sorted((r for r in known if r['side'] == 'down' and r['rsi'] <= 30), key=lambda r: -r['dollar'])
    out['overbought'] = sorted((r for r in known if r['side'] == 'up' and r['rsi'] >= 70), key=lambda r: -r['dollar'])
    return out


def table(rows, limit):
    body = []
    for r in rows[:limit]:
        ex = None if r['since'] is None or r['spx'] is None else r['since'] - r['spx']
        stage = f'Etapa {r["stage"]}' if r['stage'] else 'no determinable'
        rsi = '—' if r.get('rsi') is None else num(r['rsi'], 0)
        sigma = '—' if r.get('sigma') is None else ('−' if r['sigma'] < 0 else '+') + num(abs(r['sigma'])) + 'σ'
        name = escape(r['name'][:30])
        body.append(
            f'<tr><td class="tk">{escape(r["ticker"])}<br><span class="nt">{name}</span></td><td>{day(r["date"])}</td>'
            f'<td class="v">{num(r["ratio"])}×</td><td class="{tone(r["move"])}">{pct(r["move"])}</td><td>{sigma}</td>'
            f'<td>{rsi}</td><td>{stage}</td><td class="{tone(r["since"])}">{pct(r["since"])}</td>'
            f'<td class="{tone(ex)}">{pct(ex)}</td></tr>')
    if not body:
        body = ['<tr><td colspan="9">Ninguna señal.</td></tr>']
    return ('<table class="t"><tr><th>Acción</th><th>Día</th><th>Volumen</th><th>Ese día</th><th>Tamaño</th><th>RSI</th>'
            '<th>Weinstein</th><th>Desde entonces</th><th>Frente al S&amp;P 500</th></tr>' + ''.join(body) + '</table>')


def build(d, study, sigma):
    p, c = pick(d), study['cells']
    skip = sorted(crowded(d))
    total = sum(r['date'] not in skip for r in d['rows'])
    down, up, big = c['down|2-3x|all'], c['up|2-3x|all'], c['up|>3x|all']
    spx = c['down|2-3x|member']
    fall, rise = (sigma['cells'][f'{x}|2-3s|rsi']['now'] for x in ('down', 'up'))
    note = ''
    if skip:
        n = sum(r['date'] in skip for r in d['rows'])
        note = (f'<div class="warn"><b>Fuera de las tablas: {", ".join(day(x) for x in skip)}.</b> Ese día la acción mediana '
                f'negoció {num(d["days"][skip[0]]["median_ratio"])}× su volumen normal, así que {num(n, 0)} acciones '
                'llegaron a 2× sin que eso diga nada de cada una. El 18 de diciembre vencieron opciones y futuros.</div>'
                if '2026-12-18' in skip else
                f'<div class="warn"><b>Fuera de las tablas: {", ".join(day(x) for x in skip)}.</b> Casi todo el mercado '
                f'negoció mucho; {num(n, 0)} señales no dicen nada de cada acción.</div>')

    def part(title, text, rows, limit):
        more = f' Se muestran {min(limit, len(rows))} de {len(rows)}.' if rows else ''
        return f'<h2>{title}</h2><p class="nt">{text}{more}</p>{table(rows, limit)}'
    return f'''<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>InvestorAce™ volumen 2×</title>
<style>{sl.CSS}.warn{{background:#fff4e5;border-left:5px solid #c77700;border-radius:8px;padding:12px 16px;margin:14px 0;font-size:14px;line-height:1.45}}
.t td,.t th{{white-space:nowrap}}</style></head>
<body><div class="wrap"><div class="hero"><div class="k">INVESTORACE™ · VOLUMEN 2× · CIERRE DEL {day(d["asof"]).upper()} {d["asof"][:4]}</div>
<h1>Días de volumen 2× o más</h1><p>Últimas {len(d["days"])} sesiones, {num(d["stocks"], 0)} acciones. Volumen frente a la media de las
20 sesiones anteriores. «Venta» = cerró a la baja; «compra» = cerró al alza.</p></div>
<div class="warn"><b>No es una lista de compra.</b> A 10 sesiones, tras 2–3× sube el {num(down["pos"] * 100, 0)} % (venta) y el
{num(up["pos"] * 100, 0)} % (compra); tras un día cualquiera, el {num(study["any"]["pos"] * 100, 0)} %. Lo más claro del backtest es un aviso:
tras una compra de más de 3× la acción rindió {pct(big["edge"], 2)} frente a las demás. Venta 2–3× en el S&amp;P 500:
{pct(spx["edge"], 2)}, antes de costes.<br><b>RSI extremo y movimiento de 2–3σ:</b> tras la sobreventa {pct(fall["edge"], 2)}, {pct(fall["late"], 2)} desde
2013 (no aprueba); tras la sobrecompra {pct(rise["edge"], 2)}, {pct(rise["late"], 2)} desde 2013 (aprueba como aviso).</div>{note}
<div class="sum"><div><b>{num(total, 0)}</b>señales sin contar los días excluidos</div><div><b>{len(p["down"])}</b>ventas en el S&amp;P 500</div>
<div><b>{len(p["up"])}</b>compras en el S&amp;P 500</div><div><b>{len(p["oversold"])} / {len(p["overbought"])}</b>sobreventa / sobrecompra</div></div>
{part("Venta fuerte · S&amp;P 500", "Las más recientes primero.", p["down"], ROWS)}
{part("Compra fuerte · S&amp;P 500", "Las más recientes primero.", p["up"], ROWS)}
{part("Sobreventa · todas", "Venta fuerte con RSI de 30 o menos, las más negociadas.", p["oversold"], EXTREME_ROWS)}
{part("Sobrecompra · todas", "Compra fuerte con RSI de 70 o más, las más negociadas.", p["overbought"], EXTREME_ROWS)}
<div class="foot">Tamaño = movimiento del día en desviaciones típicas de los 60 días anteriores. Desde entonces = de la apertura
siguiente al último cierre. «—» = la señal es de la última sesión. Precios: Yahoo, ajustados; señales recogidas
{d["made"][:16].replace("T", " ")} UTC. Backtest: {num(study["meta"]["stocks"], 0)} acciones, 2000–2026; faltan la mayoría de las que
dejaron de cotizar.<br>InvestorAce™ · investigación personal, no es asesoramiento de inversión · solo en papel.</div></div></body></html>'''


def main():
    d, study, sigma = (json.loads(f.read_text(encoding='utf-8')) for f in (SIGNALS, STUDY, SIGMA))
    out = ROOT / 'earnings' / f'volumen-2x-senales-{d["asof"]}.html'
    out.write_text(build(d, study, sigma), encoding='utf-8')
    sl.render(out.resolve())
    print(out)


if __name__ == '__main__':
    main()
