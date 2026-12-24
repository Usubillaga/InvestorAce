"""congress pages: flagged congressional trades (congress_trades.py) in English, German and Spanish. Display only."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

LATEST = Path(__file__).resolve().parent / 'congress-trades' / 'latest.json'
FILES = {'en': 'congress.html', 'de': 'congress.de.html', 'es': 'congress.es.html'}
HOME = {'en': 'index.html', 'de': 'index.de.html', 'es': 'index.es.html'}
TAB = {'en': 'Congress trades', 'de': 'Kongress-Trades', 'es': 'Operaciones del Congreso'}
COLOR = '#ff8f99'

T = {
    'en': dict(
        title='Congress trades', back='← Home',
        intro='STOCK Act reports of the House and the Senate, read from the official sites every weekend. '
              'A ticker is flagged when {m} or more members report the same side (buy or sell) within {w} days. '
              'Rule set by the owner on 24 Dec 2026 (not tested in advance / manual decision). It changes no score '
              'and no label; flagged tickers outside the universe are proposed for it, up to {p} a week.',
        caution='Members may hold information the market does not, but these reports do not show it. They become '
                'public weeks after the trade, and published studies found no lasting edge in copying them after '
                'publication. Treat a flag as a reason to look, not as a signal.',
        buys='Buys flagged', sells='Sells flagged', ticker='Ticker', who='Members', when='Trade dates',
        public='Public since', size='Reported amount', status='Universe', inside='in universe',
        queued='proposed', outside='not yet', none='None in the last {d} days.',
        recent='Latest reports (14 days)', member='Member', side='Side', traded='Traded', filed='Filed',
        lag='Days to report', amount='Amount', buy='buy', sell='sell',
        late='Filed more than 45 days after the trade', late_note='{n} stock trades ({s}%) this year and last.',
        managed='Managed-looking accounts (left out of the flags)',
        managed_note='{n} stock trades in 365 days or more: probably an adviser’s account, not one decision each.',
        coverage='Coverage', cov='House: {ho} reports read, {hs} scanned on paper (not readable). '
             'Senate: {so} read, {ss} on paper. {t} stock trades by {mb} members; latest filing {lf}.',
        problems='Not reached in this run', committees='Committees', sources='Sources', updated='Updated', missing='No reading yet: the weekly job has not run.',
        legal='Reports may not be used for any commercial purpose (5 U.S.C. 13107). InvestorAce is a personal, '
              'non-commercial project.'),
    'de': dict(
        title='Kongress-Trades', back='← Startseite',
        intro='STOCK-Act-Meldungen von Repräsentantenhaus und Senat, jedes Wochenende von den offiziellen Seiten '
              'gelesen. Ein Ticker wird markiert, wenn {m} oder mehr Abgeordnete innerhalb von {w} Tagen dieselbe '
              'Seite (Kauf oder Verkauf) melden. Regel vom Eigentümer am 24. Dez. 2026 festgelegt (nicht vorab '
              'getestet / manuelle Entscheidung). Sie ändert keine Note und kein Label; markierte Ticker außerhalb '
              'des Universums werden dafür vorgeschlagen, höchstens {p} pro Woche.',
        caution='Abgeordnete können Informationen haben, die der Markt nicht hat, aber diese Meldungen belegen das '
                'nicht. Sie werden Wochen nach dem Trade öffentlich, und veröffentlichte Studien fanden keinen '
                'dauerhaften Vorteil, wenn man sie nach der Veröffentlichung kopiert. Eine Markierung ist ein Grund '
                'hinzuschauen, kein Signal.',
        buys='Markierte Käufe', sells='Markierte Verkäufe', ticker='Ticker', who='Abgeordnete', when='Handelstage',
        public='Öffentlich seit', size='Gemeldeter Betrag', status='Universum', inside='im Universum',
        queued='vorgeschlagen', outside='noch nicht', none='Keine in den letzten {d} Tagen.',
        recent='Neueste Meldungen (14 Tage)', member='Abgeordnete/r', side='Seite', traded='Gehandelt',
        filed='Gemeldet', lag='Tage bis zur Meldung', amount='Betrag', buy='Kauf', sell='Verkauf',
        late='Mehr als 45 Tage nach dem Trade gemeldet', late_note='{n} Aktien-Trades ({s} %) in diesem und letztem Jahr.',
        managed='Offenbar verwaltete Konten (nicht in den Markierungen)',
        managed_note='{n} oder mehr Aktien-Trades in 365 Tagen: vermutlich ein Beraterkonto, nicht je eine Entscheidung.',
        coverage='Abdeckung', cov='Repräsentantenhaus: {ho} Meldungen gelesen, {hs} auf Papier gescannt (nicht '
             'lesbar). Senat: {so} gelesen, {ss} auf Papier. {t} Aktien-Trades von {mb} Abgeordneten; letzte '
             'Meldung {lf}.',
        problems='In diesem Lauf nicht erreicht', committees='Ausschüsse', sources='Quellen', updated='Aktualisiert',
        missing='Noch keine Messung: der Wochenlauf ist noch nicht gelaufen.',
        legal='Die Meldungen dürfen nicht kommerziell genutzt werden (5 U.S.C. 13107). InvestorAce ist ein '
              'privates, nicht kommerzielles Projekt.'),
    'es': dict(
        title='Operaciones del Congreso', back='← Inicio',
        intro='Informes STOCK Act de la Cámara y del Senado, leídos de las webs oficiales cada fin de semana. '
              'Un ticker queda marcado cuando {m} o más congresistas declaran el mismo lado (compra o venta) en '
              '{w} días. Regla fijada por el propietario el 24 dic 2026 (no probado / decisión manual). No cambia '
              'ninguna nota ni etiqueta; los tickers marcados fuera del universo se proponen para entrar, '
              'hasta {p} por semana.',
        caution='Los congresistas pueden tener información que el mercado no tiene, pero estos informes no lo '
                'demuestran. Se publican semanas después de la operación, y los estudios publicados no hallaron una '
                'ventaja duradera al copiarlos tras su publicación. Una marca es un motivo para mirar, no una señal.',
        buys='Compras marcadas', sells='Ventas marcadas', ticker='Ticker', who='Congresistas', when='Fechas de operación',
        public='Pública desde', size='Importe declarado', status='Universo', inside='en el universo',
        queued='propuesta', outside='aún no', none='Ninguna en los últimos {d} días.',
        recent='Últimos informes (14 días)', member='Congresista', side='Lado', traded='Operó', filed='Declaró',
        lag='Días hasta declarar', amount='Importe', buy='compra', sell='venta',
        late='Declaradas más de 45 días después de la operación',
        late_note='{n} operaciones con acciones ({s} %) este año y el anterior.',
        managed='Cuentas que parecen gestionadas (fuera de las marcas)',
        managed_note='{n} o más operaciones con acciones en 365 días: probablemente la cuenta de un asesor, no una '
                     'decisión en cada una.',
        coverage='Cobertura', cov='Cámara: {ho} informes leídos, {hs} escaneados en papel (no legibles). '
             'Senado: {so} leídos, {ss} en papel. {t} operaciones con acciones de {mb} congresistas; último informe {lf}.',
        problems='No accesible en esta ejecución', committees='Comités', sources='Fuentes', updated='Actualizado',
        missing='Aún sin lectura: el trabajo semanal no ha corrido.',
        legal='Los informes no pueden usarse con fines comerciales (5 U.S.C. 13107). InvestorAce es un proyecto '
              'personal y no comercial.'),
}

CSS = """body{margin:0;background:#0f1218;color:#e6e9ef;font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:22px 16px 40px}a{color:#7cc4ff}h1{font-size:26px;margin:6px 0 4px}
h2{font-size:18px;margin:26px 0 10px}.mu{color:#9aa3b2;font-size:13px}.lang{display:flex;gap:12px;margin:0 0 10px}
table{width:100%;border-collapse:collapse;margin:6px 0}th,td{padding:7px 9px;border-bottom:1px solid #2a3040;
text-align:left;vertical-align:top}th{color:#9aa3b2;font-size:12px;font-weight:600}td.n{text-align:right;
font-variant-numeric:tabular-nums}.tk{font-weight:800;font-size:16px}.b{color:#7ee2a0}.s{color:#ff8f99}
.pill{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:700}
.in{background:#1d3b2a;color:#7ee2a0}.q{background:#3b3420;color:#f5d36b}.out{background:#2a3040;color:#c7cdd8}
.note{padding:10px 12px;border-left:3px solid #ff8f99;background:#17191f;margin:12px 0}.wrap{overflow-x:auto}
small{color:#9aa3b2}"""


def money(n, lang):
    text = '{:,.0f}'.format(n or 0)
    return text.replace(',', '.') if lang in ('de', 'es') else text


def badge(flag, t):
    if flag['in_universe']:
        return '<span class="pill in">%s</span>' % escape(t['inside'])
    if flag.get('proposed'):
        return '<span class="pill q">%s %s</span>' % (escape(t['queued']), escape(flag['proposed']))
    return '<span class="pill out">%s</span>' % escape(t['outside'])


def flag_table(flags, t, lang, side, days):
    if not flags:
        return '<p class="mu">%s</p>' % escape(t['none'].format(d=days))
    rows = []
    for f in flags:
        people = '<br>'.join('%s <small>(%s%s, %s %s)</small>' % (
            escape(x['member']), escape(x['chamber'][0].upper()), (', ' + escape(x['party'])) if x['party'] else '',
            escape(x['traded']), escape(x['amount'])) for x in f['trades'][:8])
        rows.append('<tr><td><span class="tk %s">%s</span><br><small>%s</small></td><td class="n">%d</td><td>%s</td>'
                    '<td>%s → %s</td><td>%s</td><td class="n">$%s–%s</td><td>%s</td></tr>' % (
                        'b' if side == 'buy' else 's', escape(f['ticker']), escape(f['asset'][:40]), f['count'],
                        people, escape(f['first_trade']), escape(f['last_trade']), escape(f['public']),
                        money(f['low'], lang), money(f['high'], lang), badge(f, t)))
    return ('<div class="wrap"><table><tr><th>%s</th><th>#</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th>'
            '</tr>%s</table></div>' % (escape(t['ticker']), escape(t['who']), escape(t['when']), escape(t['public']),
                                      escape(t['size']), escape(t['status']), ''.join(rows)))


def trade_table(rows, t):
    body = ''.join('<tr><td>%s <small>%s%s</small><br><small>%s</small></td><td class="tk">%s</td><td class="%s">%s</td>'
                   '<td>%s</td><td>%s</td><td class="n">%d</td><td>%s</td></tr>' % (
                       escape(r['member']), escape(r['chamber'][0].upper()), (', ' + escape(r['party'])) if r['party'] else '',
                       escape(', '.join(r['committees'][:3])), escape(r['ticker']),
                       'b' if r['type'] == 'buy' else 's', escape(t.get(r['type'], r['type'])), escape(r['traded']),
                       escape(r['filed']), r['lag'], escape(r['amount'])) for r in rows)
    return ('<div class="wrap"><table><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th>'
            '</tr>%s</table></div>' % (escape(t['member']), escape(t['ticker']), escape(t['side']), escape(t['traded']),
                                      escape(t['filed']), escape(t['lag']), escape(t['amount']), body))


SENATE_WARN = {
    'en': 'Senate data incomplete: the Senate site refused requests in the last run. Last complete reading: {d}. '
          'The job retries on Sunday and Monday; flags may miss Senate trades until then.',
    'de': 'Senatsdaten unvollständig: Die Senats-Seite hat im letzten Lauf Anfragen abgelehnt. Letzte vollständige '
          'Lesung: {d}. Der Lauf wird Sonntag und Montag wiederholt; bis dahin können Senats-Trades in den Signalen fehlen.',
    'es': 'Datos del Senado incompletos: el sitio del Senado rechazó solicitudes en la última ejecución. Última lectura '
          'completa: {d}. Se reintenta el domingo y el lunes; hasta entonces pueden faltar operaciones del Senado.',
}

def render(data, lang):
    t = T[lang]
    nav = ''.join('<a href="%s"%s>%s</a>' % (FILES[k], ' aria-current="page"' if k == lang else '', k.upper())
                  for k in ('en', 'de', 'es'))
    head = '<main><nav class="lang">%s<a href="%s">%s</a></nav><h1>%s</h1>' % (
        nav, HOME[lang], escape(t['back']), escape(t['title']))
    if not data:
        return page(t, lang, head + '<p>%s</p></main>' % escape(t['missing']))
    rule = data['rule']
    cov = data['coverage']
    body = [head, '<p class="mu">%s</p>' % escape(t['intro'].format(m=rule['min_members'], w=rule['window_days'],
                                                                     p=rule.get('max_proposals', 3))),
            '<p class="note">%s</p>' % escape(t['caution'])]
    if any(p.startswith('Senate') for p in data.get('problems', [])):
        body.append('<p class="note"><b>%s</b></p>' % escape(SENATE_WARN[lang].format(
            d=data.get('senate_complete') or '—')))
    for key, side in (('buys', 'buy'), ('sells', 'sell')):
        body.append('<h2 class="%s">%s (%d)</h2>' % ('b' if side == 'buy' else 's', escape(t[key]), len(data[key])))
        body.append(flag_table(data[key], t, lang, side, rule['active_days']))
    body.append('<h2>%s</h2>' % escape(t['recent']))
    body.append(trade_table(data['recent'], t) if data['recent'] else '<p class="mu">—</p>')
    body.append('<h2>%s</h2><p class="mu">%s</p>' % (escape(t['late']), escape(t['late_note'].format(
        n=data['late']['count'], s=data['late']['share']))))
    body.append(trade_table(data['late']['latest'][:12], t))
    body.append('<h2>%s</h2><p class="mu">%s</p><p>%s</p>' % (
        escape(t['managed']), escape(t['managed_note'].format(n=rule['managed_min'])),
        escape(', '.join('%s (%d)' % kv for kv in data['managed'].items()) or '—')))
    body.append('<h2>%s</h2><p class="mu">%s</p>' % (escape(t['coverage']), escape(t['cov'].format(
        ho=cov.get('house_ok', 0), hs=cov.get('house_scanned', 0), so=cov.get('senate_ok', 0),
        ss=cov.get('senate_scanned', 0), t=data['trades'], mb=data['members'], lf=data['latest_filing']))))
    if data.get('problems'):
        body.append('<p class="note">%s: %s</p>' % (escape(t['problems']), escape(' · '.join(data['problems']))))
    body.append('<p class="mu">%s</p><p class="mu">%s: %s · %s %s</p></main>' % (
        escape(t['legal']), escape(t['sources']),
        ' · '.join('<a href="%s">%s</a>' % (escape(u), escape(k)) for k, u in data['sources'].items()),
        escape(t['updated']), escape(data['generated'])))
    return page(t, lang, ''.join(body))


def page(t, lang, body):
    return ('<!doctype html><html lang="%s"><head><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><title>%s · InvestorAce™</title><style>%s</style></head>'
            '<body>%s</body></html>' % (lang, escape(t['title']), CSS, body))


def pages(path=LATEST):
    data = json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else None
    return [(Path(FILES[lang]), render(data, lang)) for lang in ('en', 'de', 'es')]


def tab_link(language):
    """The big homepage tab (dashboard nav), per language; it is inserted first: the owner's top priority."""
    return ('<a href="%s" class="dashboard-tab-congress" style="border-color:%s;color:%s;font-weight:800">%s</a>'
            % (FILES[language], COLOR, COLOR, escape(TAB[language])))


def embed(html, language):
    """Insert the tab as the first of the homepage's big section tabs, once."""
    if 'dashboard-tab-congress' in html:
        return html
    at = html.find('data-dashboard-nav')
    if at < 0:
        return html
    end = html.index('>', at) + 1
    return html[:end] + tab_link(language) + html[end:]
