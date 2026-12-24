"""trend-bot pages: the V6 / V7 paper bot (trend_bot.py) in English, German and Spanish. Display only."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

LATEST = Path(__file__).resolve().parent / 'trend-bot' / 'latest.json'
FILES = {'en': 'trend-bot.html', 'de': 'trend-bot.de.html', 'es': 'trend-bot.es.html'}
HOME = {'en': 'index.html', 'de': 'index.de.html', 'es': 'index.es.html'}
PART = {'v2': 'V2', 'above200': '200d', 'golden': '50/200', 'V6': 'V6', 'V7': 'V7'}
TAB = {'en': 'Trend bot V6/V7', 'de': 'Trendbot V6/V7', 'es': 'Bot de tendencia V6/V7'}

T = {
    'en': dict(
        title='Trend bot V6 / V7 · paper', back='← Home',
        intro='Paper only: no broker, no orders. Rules frozen on 24 Dec 2026 by the owner’s decision '
              '(not tested in advance / manual decision). They change no score and no trading rule.',
        rules=[('V2 half (both)', 'decided at the month-end close: invested if the 12-month return beats 12 months of '
                'T-bill OR the close is above its 10-month average; out only when both fail.'),
               ('V6 other half', 'weekly close above the 200-day average = invested.'),
               ('V7 other half', '50-day average above the 200-day average = invested (death cross = out).')],
        state='State at the weekly close', index='Index', week='Week', close='Close', d200='vs 200-day',
        gap='50-day vs 200-day', v2='V2 half', inv='invested', out='out', changes='Changed this week', none='—',
        books='Paper books (100,000 each, from the close of the week of 24 Dec 2026)', hold='Buy and hold',
        equity='Value', ret='Return', exposure='Exposure', pending='The books start with the first weekly close on '
        'or after 24 Dec 2026; the next run fills them.', month='V2 month', mom='12-month return vs T-bill',
        sma10='month-end close vs 10-month average',
        evidence='Backtest (trend_variants_backtest.py, price only): Nasdaq 1972–2026 V6 +11.5%/−49%, '
                 'V7 +11.0%/−43%, buy and hold +10.2%/−77% (a year / worst fall). S&P 500 2017–2026 V6 +7.6%/−22%, '
                 'V7 +7.1%/−32%, buy and hold +12.0%/−32%. No variant beat buy and hold in every decade; they were '
                 'found in a search over nine variants, so part of the edge may be luck.',
        caution='Within ±2% of an average a signal flips often: read it as an alarm, not a sell signal.',
        sources='Sources', updated='Updated', missing='No reading yet: the weekly job has not run.'),
    'de': dict(
        title='Trendbot V6 / V7 · Papier', back='← Startseite',
        intro='Nur Papier: kein Broker, keine Orders. Regeln am 24. Dez. 2026 per Entscheidung des Eigentümers '
              'eingefroren (nicht vorab getestet / manuelle Entscheidung). Sie ändern keine Note und keine Handelsregel.',
        rules=[('V2-Hälfte (beide)', 'am Monatsschluss: investiert, wenn die 12-Monats-Rendite 12 Monate T-Bill '
                'schlägt ODER der Kurs über dem 10-Monats-Durchschnitt liegt; raus nur, wenn beides fehlt.'),
               ('V6, andere Hälfte', 'Wochenschluss über dem 200-Tage-Durchschnitt = investiert.'),
               ('V7, andere Hälfte', '50-Tage- über dem 200-Tage-Durchschnitt = investiert (Todeskreuz = raus).')],
        state='Stand am Wochenschluss', index='Index', week='Woche', close='Schluss', d200='zum 200-Tage-Ø',
        gap='50- zu 200-Tage-Ø', v2='V2-Hälfte', inv='investiert', out='raus', changes='Diese Woche geändert',
        none='—', books='Papierdepots (je 100.000, ab dem Schluss der Woche vom 24. Dez. 2026)',
        hold='Kaufen und halten', equity='Wert', ret='Rendite', exposure='Anteil investiert',
        pending='Die Depots starten mit dem ersten Wochenschluss ab dem 24. Dez. 2026; der nächste Lauf füllt sie.',
        month='V2-Monat', mom='12-Monats-Rendite zum T-Bill', sma10='Monatsschluss zum 10-Monats-Ø',
        evidence='Backtest (trend_variants_backtest.py, nur Kurs): Nasdaq 1972–2026 V6 +11,5 %/−49 %, '
                 'V7 +11,0 %/−43 %, Kaufen und halten +10,2 %/−77 % (pro Jahr / größter Verlust). S&P 500 2017–2026 '
                 'V6 +7,6 %/−22 %, V7 +7,1 %/−32 %, Kaufen und halten +12,0 %/−32 %. Keine Variante schlug Kaufen '
                 'und halten in jedem Jahrzehnt; sie stammen aus einer Suche über neun Varianten, ein Teil des '
                 'Vorsprungs kann Zufall sein.',
        caution='Innerhalb von ±2 % um einen Durchschnitt kippt ein Signal oft: als Alarm lesen, nicht als Verkaufssignal.',
        sources='Quellen', updated='Aktualisiert', missing='Noch keine Messung: der Wochenlauf ist noch nicht gelaufen.'),
    'es': dict(
        title='Bot de tendencia V6 / V7 · en papel', back='← Inicio',
        intro='Solo en papel: sin bróker ni órdenes. Reglas congeladas el 24 dic 2026 por decisión del propietario '
              '(no probado / decisión manual). No cambian ninguna nota ni ninguna regla de trading.',
        rules=[('Mitad V2 (las dos)', 'se decide al cierre de mes: invertida si la rentabilidad de 12 meses supera '
                '12 meses de T-Bill O el cierre está sobre su media de 10 meses; fuera solo si fallan las dos.'),
               ('V6, otra mitad', 'cierre semanal sobre la media de 200 sesiones = invertida.'),
               ('V7, otra mitad', 'media de 50 sesiones sobre la de 200 = invertida (cruce de la muerte = fuera).')],
        state='Estado al cierre semanal', index='Índice', week='Semana', close='Cierre', d200='frente a la media 200',
        gap='media 50 frente a 200', v2='Mitad V2', inv='invertida', out='fuera', changes='Cambios esta semana',
        none='—', books='Carteras en papel (100.000 cada una, desde el cierre de la semana del 24 dic 2026)',
        hold='Comprar y mantener', equity='Valor', ret='Rentabilidad', exposure='Invertido',
        pending='Las carteras empiezan con el primer cierre semanal desde el 24 dic 2026; la próxima ejecución las llena.',
        month='Mes de V2', mom='rentabilidad 12 meses frente a T-Bill', sma10='cierre de mes frente a media de 10 meses',
        evidence='Backtest (trend_variants_backtest.py, solo precio): Nasdaq 1972–2026 V6 +11,5 %/−49 %, '
                 'V7 +11,0 %/−43 %, comprar y mantener +10,2 %/−77 % (anual / peor caída). S&P 500 2017–2026 '
                 'V6 +7,6 %/−22 %, V7 +7,1 %/−32 %, comprar y mantener +12,0 %/−32 %. Ninguna variante ganó a '
                 'comprar y mantener en todas las décadas; salen de una búsqueda entre nueve variantes, así que '
                 'parte de la ventaja puede ser suerte.',
        caution='A menos de ±2 % de una media la señal cambia a menudo: léela como alarma, no como señal de venta.',
        sources='Fuentes', updated='Actualizado', missing='Aún sin lectura: el trabajo semanal no ha corrido.'),
}

CSS = """body{margin:0;background:#0f1218;color:#e6e9ef;font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1000px;margin:0 auto;padding:22px 16px 40px}a{color:#7cc4ff}h1{font-size:26px;margin:6px 0 4px}
h2{font-size:18px;margin:26px 0 10px}.mu{color:#9aa3b2;font-size:13px}.lang{display:flex;gap:12px;margin:0 0 10px}
table{width:100%;border-collapse:collapse;margin:6px 0}th,td{padding:8px 10px;border-bottom:1px solid #2a3040;text-align:left}
th{color:#9aa3b2;font-size:12px;font-weight:600}td.n{font-variant-numeric:tabular-nums;text-align:right}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-weight:700;font-size:13px}
.p100{background:#1d3b2a;color:#7ee2a0}.p50{background:#3b3420;color:#f5d36b}.p0{background:#3d1f24;color:#ff8f99}
.rules{display:grid;gap:8px;margin:10px 0}.rules div{padding:10px 12px;border:1px solid #2a3040;border-radius:9px;background:#141821}
.note{padding:10px 12px;border-left:3px solid #f5d36b;background:#17191f;margin:12px 0}
.wrap{overflow-x:auto}"""


def pill(x, lang):
    cls = 'p100' if x >= 1 else 'p50' if x > 0 else 'p0'
    return '<span class="pill %s">%d%s%%</span>' % (cls, round(x * 100), '' if lang == 'en' else '\u202f')


def num(x, lang, digits=1):
    s = '{:,.{d}f}'.format(x, d=digits)
    return s.replace(',', 'X').replace('.', ',').replace('X', '.') if lang != 'en' else s


def pct(x, lang):
    s = '%+.1f' % x
    return (s.replace('.', ',') + ' %') if lang != 'en' else s + '%'


def ordered(data):
    return [data['indices'][k] for k in ('sp500', 'nasdaqcom') if k in data['indices']]


def render(data, lang):
    t = T[lang]
    nav = ''.join('<a href="%s"%s>%s</a>' % (FILES[k], ' aria-current="page"' if k == lang else '', k.upper())
                  for k in ('en', 'de', 'es'))
    body = ['<main><nav class="lang">%s<a href="%s">%s</a></nav><h1>%s</h1><p class="mu">%s</p>'
            % (nav, HOME[lang], escape(t['back']), escape(t['title']), escape(t['intro']))]
    body.append('<div class="rules">' + ''.join('<div><strong>%s</strong> · %s</div>' % (escape(a), escape(b))
                                                  for a, b in t['rules']) + '</div>')
    if not data:
        body.append('<p class="note">%s</p></main>' % escape(t['missing']))
        return page(t, lang, ''.join(body))
    rows = []
    for item in ordered(data):
        s = item['state']
        changed = ', '.join(escape(PART.get(c['part'], str(c['part']))) for c in item['changes']) or t['none']
        v2 = t['inv'] if s['v2'] else t['out']
        detail = ''
        if 'tsmom12' in s:
            detail = '<br><span class="mu">%s %s: %s / %s · %s: %s / %s</span>' % (
                escape(t['month']), escape(s['month'][:7]), pct(s['tsmom12'], lang), pct(s['bill12'], lang),
                escape(t['sma10']), num(s['month_close'], lang), num(s['sma10_month'], lang))
        rows.append('<tr><td>%s<br><span class="mu">%s %s</span></td><td class="n">%s</td><td class="n">%s</td>'
                    '<td class="n">%s</td><td>%s%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                        escape(item['name']), escape(t['week']), escape(s['week']), num(s['close'], lang),
                        pct((s['close'] / s['sma200'] - 1) * 100, lang), pct((s['sma50'] / s['sma200'] - 1) * 100, lang),
                        escape(v2), detail, pill(s['V6'], lang), pill(s['V7'], lang), changed))
    body.append('<h2>%s</h2><div class="wrap"><table><thead><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th>'
                '<th>%s</th><th>V6</th><th>V7</th><th>%s</th></tr></thead><tbody>%s</tbody></table></div>' % (
                    escape(t['state']), escape(t['index']), escape(t['close']), escape(t['d200']), escape(t['gap']),
                    escape(t['v2']), escape(t['changes']), ''.join(rows)))
    body.append('<p class="note">%s</p>' % escape(t['caution']))
    body.append('<h2>%s</h2>' % escape(t['books']))
    started = False
    book_rows = []
    for item in ordered(data):
        for key, label in (('V6', 'V6'), ('V7', 'V7'), ('hold', t['hold'])):
            book = item['books'][key]
            if not book['weeks']:
                continue
            started = True
            last = book['weeks'][-1]
            book_rows.append('<tr><td>%s</td><td>%s</td><td class="n">%s</td><td class="n">%s</td><td>%s</td></tr>' % (
                escape(item['name']), escape(label), num(last['equity'], lang, 0),
                pct((last['equity'] / data['start_equity'] - 1) * 100, lang), pill(last['exposure'], lang)))
    if started:
        body.append('<div class="wrap"><table><thead><tr><th>%s</th><th></th><th>%s</th><th>%s</th><th>%s</th></tr>'
                    '</thead><tbody>%s</tbody></table></div>' % (escape(t['index']), escape(t['equity']),
                                                                 escape(t['ret']), escape(t['exposure']),
                                                                 ''.join(book_rows)))
    else:
        body.append('<p class="mu">%s</p>' % escape(t['pending']))
    body.append('<p class="mu">%s</p>' % escape(t['evidence']))
    body.append('<p class="mu">%s: %s · %s %s</p></main>' % (
        escape(t['sources']), escape('; '.join('%s: %s' % kv for kv in sorted(data['sources'].items()))),
        escape(t['updated']), escape(data['generated'])))
    return page(t, lang, ''.join(body))


def page(t, lang, body):
    return ('<!doctype html><html lang="%s"><head><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><title>%s · InvestorAce</title><style>%s</style></head>'
            '<body>%s</body></html>' % (lang, escape(t['title']), CSS, body))


def pages(path=LATEST):
    data = json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else None
    return [(Path(FILES[lang]), render(data, lang)) for lang in ('en', 'de', 'es')]


def tab_link(language):
    """The big homepage tab (dashboard nav), per language."""
    return ('<a href="%s" class="dashboard-tab-bot" style="border-color:#f5d36b;color:#f5d36b;font-weight:700">%s</a>'
            % (FILES[language], escape(TAB[language])))


def embed(html, language):
    """Insert the tab into the homepage's big section tabs, once."""
    if 'dashboard-tab-bot' in html:
        return html
    marker = 'data-dashboard-nav'
    at = html.find(marker)
    if at < 0:
        return html
    end = html.index('>', at) + 1
    return html[:end] + tab_link(language) + html[end:]
