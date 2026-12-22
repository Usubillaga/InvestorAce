"""Weekly global-breadth report in English, German and Spanish, as HTML and PDF (the owner's request, 22 Dec 2026:
"save it, and if the bot makes new ones, also in three exportable languages").

Written by the weekly risk-view run (risk_view.fetch, Saturdays) to risk-view/reports/global-breadth-<date>-<lang>
.{html,pdf}, one set per data date, and published on the site under global-breadth/. The current reading comes from
the week's breadth (breadth_view.compute); the tested numbers come from backtests/country_breadth.json and
country_breadth_v2.json. Display only: not a buy rule, and no label or score reads it.
"""
import html
import io
from pathlib import Path

import breadth_view as bv

FOLDER = Path('risk-view') / 'reports'
V1 = Path('backtests') / 'country_breadth.json'
LANGS = ('en', 'de', 'es')
GAP_PTS = 0.30                  # a gap of 30 points between USD and local breadth is called a dollar effect

T = {
    'en': dict(
        title='Global breadth signal: weekly check', dated='Data as of {date}',
        lead='The "Global Breadth Rule" (Bank of America, 15 Dec 2026): when 88 % or more of country indices trade below both their 50- and 200-day moving averages, global stocks have tended to rise. Claimed: 24 signals since 2001, flat or higher after one month in 18 of 24.',
        verdict='Verdict of our tests: not confirmed. The signal beats random dates and beats buying after any 10 % fall over 2001-2026 as a whole, but since 2013 it does worse than simply buying after a 10 % fall, it does not reduce the risk of a further drop, and the 88 % threshold weakens out of sample.',
        now_h='This week', now='Net breadth {usd} with {n_usd} country funds in US dollars and {local} with {n_local} national indices in local currency.',
        crossed='The 88 % line was crossed on {dates} ({kind}): a signal under the rule, logged for the prospective check.',
        nocross='No 88 % crossing in the last 7 days.',
        gap_usd='The gap of {pts} points between the two readings is mostly the dollar: country funds fall in USD while the markets hold better in their own currency.',
        gap_loc='Local currency is weaker than USD by {pts} points: a falling dollar is cushioning the USD reading.',
        gap_none='The two readings differ by {pts} points, so the dollar explains little of the move.',
        usd='USD', loc='local currency',
        t1_h='Test 1: signal vs all days', t1_cols=('Horizon', 'After signal', 'All days', 'Excess', 't', 'Flat or higher', 'All days'),
        hz=('1 month', '2 months', '3 months', '4 months'),
        t1_note='{n} signals since 2001 (net breadth crosses 88 %, at most one per two months). Judged at 3 months: excess positive in both halves, t {t}, but flat or higher {up} vs the required {need}.',
        t2_h='Test 2: signal vs days after a 10 % fall',
        t2_cols=('Breadth measured in', 'Signals', '3 months after signal', 'After any 10 % fall', 'p (permutation)', 'Fell 10 %+ first (signal / control)'),
        usd_row='US-dollar country funds', loc_row='Local-currency indices',
        t2_note='By period (USD): 2001-2012 {a} vs {b}; 2013-now {c} vs {d}. Threshold chosen on 2001-2012 ({x}) and scored on 2013-now: {e} over all days; chosen on 2013-now ({y}) and scored on 2001-2012: {f}.',
        how_h='Method', how='Country proxy: 42 US-listed iShares MSCI country funds plus SPY (dividend-adjusted, USD) and 30 national price indices in local currency (Yahoo). Net breadth = share of countries below both averages minus the share above both. Global return: 60 % SPY + 40 % equal-weight other countries, a stand-in for MSCI ACWI. Permutation test: 10,000 random sets of dates, at least two months apart. All rules were fixed before each run.',
        lim_h='Limits', lim='Funds and price indices, not MSCI country indices; fewer countries before 2008; 17-19 signals are few and cluster in crises (2001-03, 2008-09, 2011, 2015-16, 2020, 2022).',
        use_h='How InvestorAce™ uses it', use='Shown on the crash-risk page in both currencies and logged every week from 22 Dec 2026 for a prospective check. This report is regenerated every Saturday with the crash-risk data. Not a buy rule and not used by any label or score.',
        foot='InvestorAce™ research · country_breadth_study.py, country_breadth_v2.py · not investment advice'),
    'de': dict(
        title='Globales Breite-Signal: wöchentliche Prüfung', dated='Datenstand {date}',
        lead='Die "Global Breadth Rule" (Bank of America, 15.12.2026): Liegen 88 % oder mehr der Länderindizes unter ihrem 50- und 200-Tage-Durchschnitt, stiegen globale Aktien danach meist. Behauptet: 24 Signale seit 2001, nach einem Monat in 18 von 24 Fällen gleich oder höher.',
        verdict='Ergebnis unserer Tests: nicht bestätigt. Über 2001-2026 insgesamt schlägt das Signal zufällige Tage und den Kauf nach einem beliebigen Fall um 10 %, aber seit 2013 schneidet es schlechter ab als der bloße Kauf nach einem Fall um 10 %, es verringert das Risiko eines weiteren Rückgangs nicht, und die 88-%-Schwelle wird außerhalb der Stichprobe schwächer.',
        now_h='Diese Woche', now='Netto-Breite {usd} mit {n_usd} Länderfonds in US-Dollar und {local} mit {n_local} nationalen Indizes in Landeswährung.',
        crossed='Die 88-%-Linie wurde am {dates} überschritten ({kind}): ein Signal nach der Regel, für die prospektive Prüfung protokolliert.',
        nocross='Kein Anstieg über 88 % in den letzten 7 Tagen.',
        gap_usd='Der Abstand von {pts} Punkten zwischen beiden Werten ist größtenteils der Dollar: Länderfonds fallen in USD, während die Börsen in eigener Währung besser halten.',
        gap_loc='Die Landeswährung ist um {pts} Punkte schwächer als USD: ein fallender Dollar federt den USD-Wert ab.',
        gap_none='Die beiden Werte liegen {pts} Punkte auseinander, der Dollar erklärt also wenig.',
        usd='USD', loc='Landeswährung',
        t1_h='Test 1: Signal gegenüber allen Tagen', t1_cols=('Horizont', 'Nach Signal', 'Alle Tage', 'Mehrertrag', 't', 'Gleich oder höher', 'Alle Tage'),
        hz=('1 Monat', '2 Monate', '3 Monate', '4 Monate'),
        t1_note='{n} Signale seit 2001 (Netto-Breite steigt über 88 %, höchstens eines je zwei Monate). Bewertet nach 3 Monaten: Mehrertrag in beiden Hälften positiv, t {t}, aber gleich oder höher in {up} statt der verlangten {need}.',
        t2_h='Test 2: Signal gegenüber Tagen nach einem Fall um 10 %',
        t2_cols=('Breite gemessen in', 'Signale', '3 Monate nach Signal', 'Nach beliebigem Fall um 10 %', 'p (Permutation)', 'Zuerst um 10 %+ gefallen (Signal / Kontrolle)'),
        usd_row='Länderfonds in US-Dollar', loc_row='Indizes in Landeswährung',
        t2_note='Nach Zeitraum (USD): 2001-2012 {a} gegenüber {b}; 2013-heute {c} gegenüber {d}. Schwelle auf 2001-2012 gewählt ({x}) und auf 2013-heute geprüft: {e} über allen Tagen; auf 2013-heute gewählt ({y}) und auf 2001-2012 geprüft: {f}.',
        how_h='Methode', how='Länder-Stellvertreter: 42 in den USA gelistete iShares-MSCI-Länderfonds plus SPY (dividendenbereinigt, USD) und 30 nationale Kursindizes in Landeswährung (Yahoo). Netto-Breite = Anteil der Länder unter beiden Durchschnitten minus Anteil über beiden. Globale Rendite: 60 % SPY + 40 % gleichgewichtete übrige Länder, als Ersatz für MSCI ACWI. Permutationstest: 10.000 zufällige Datumsreihen, mindestens zwei Monate Abstand. Alle Regeln standen vor jedem Lauf fest.',
        lim_h='Grenzen', lim='Fonds und Kursindizes, keine MSCI-Länderindizes; vor 2008 weniger Länder; 17-19 Signale sind wenige und ballen sich in Krisen (2001-03, 2008-09, 2011, 2015-16, 2020, 2022).',
        use_h='Wie InvestorAce™ es nutzt', use='Auf der Crash-Risiko-Seite in beiden Währungen angezeigt und ab 22.12.2026 wöchentlich für eine prospektive Prüfung protokolliert. Dieser Bericht wird jeden Samstag mit den Crash-Risiko-Daten neu erstellt. Keine Kaufregel und von keinem Label oder Score verwendet.',
        foot='InvestorAce™ Research · country_breadth_study.py, country_breadth_v2.py · keine Anlageberatung'),
    'es': dict(
        title='Señal de amplitud global: revisión semanal', dated='Datos a {date}',
        lead='La "Global Breadth Rule" (Bank of America, 15-12-2026): cuando el 88 % o más de los índices de países cotiza por debajo de su media de 50 y de 200 días, la bolsa global suele subir después. Se afirma: 24 señales desde 2001, igual o más alta al mes en 18 de 24.',
        verdict='Veredicto de nuestros tests: no confirmada. En el conjunto 2001-2026 la señal supera a fechas al azar y a comprar tras cualquier caída del 10 %, pero desde 2013 rinde menos que simplemente comprar tras una caída del 10 %, no reduce el riesgo de otra caída y el umbral del 88 % se debilita fuera de muestra.',
        now_h='Esta semana', now='Amplitud neta {usd} con {n_usd} fondos de países en dólares y {local} con {n_local} índices nacionales en moneda local.',
        crossed='La línea del 88 % se cruzó el {dates} ({kind}): una señal según la regla, registrada para el estudio prospectivo.',
        nocross='Ningún cruce del 88 % en los últimos 7 días.',
        gap_usd='La distancia de {pts} puntos entre las dos lecturas es sobre todo el dólar: los fondos de países caen en USD mientras las bolsas aguantan mejor en su moneda.',
        gap_loc='La moneda local está {pts} puntos más débil que el USD: un dólar a la baja amortigua la lectura en USD.',
        gap_none='Las dos lecturas difieren {pts} puntos, así que el dólar explica poco del movimiento.',
        usd='USD', loc='moneda local',
        t1_h='Test 1: señal frente a todos los días', t1_cols=('Horizonte', 'Tras la señal', 'Todos los días', 'Ventaja', 't', 'Igual o más alta', 'Todos los días'),
        hz=('1 mes', '2 meses', '3 meses', '4 meses'),
        t1_note='{n} señales desde 2001 (la amplitud neta cruza el 88 %, como mucho una cada dos meses). Juzgada a 3 meses: ventaja positiva en las dos mitades, t {t}, pero igual o más alta en el {up} frente al {need} exigido.',
        t2_h='Test 2: señal frente a días tras una caída del 10 %',
        t2_cols=('Amplitud medida en', 'Señales', '3 meses tras la señal', 'Tras cualquier caída del 10 %', 'p (permutación)', 'Cayó antes otro 10 %+ (señal / control)'),
        usd_row='Fondos de países en dólares', loc_row='Índices en moneda local',
        t2_note='Por periodo (USD): 2001-2012 {a} frente a {b}; 2013-hoy {c} frente a {d}. Umbral elegido con 2001-2012 ({x}) y medido en 2013-hoy: {e} sobre todos los días; elegido con 2013-hoy ({y}) y medido en 2001-2012: {f}.',
        how_h='Método', how='Aproximación por países: 42 fondos iShares MSCI de países cotizados en EE. UU. más SPY (con dividendos, en USD) y 30 índices nacionales de precios en moneda local (Yahoo). Amplitud neta = porcentaje de países bajo ambas medias menos el porcentaje sobre ambas. Rentabilidad global: 60 % SPY + 40 % resto de países a partes iguales, en lugar del MSCI ACWI. Test de permutación: 10.000 conjuntos de fechas al azar, separadas al menos dos meses. Todas las reglas se fijaron antes de cada corrida.',
        lim_h='Límites', lim='Fondos e índices de precios, no índices MSCI de países; menos países antes de 2008; 17-19 señales son pocas y se agrupan en crisis (2001-03, 2008-09, 2011, 2015-16, 2020, 2022).',
        use_h='Cómo lo usa InvestorAce™', use='Se muestra en la página de riesgo de desplome en ambas monedas y se registra cada semana desde el 22-12-2026 para un estudio prospectivo. Este informe se regenera cada sábado con los datos de riesgo de desplome. No es una regla de compra y ninguna etiqueta ni score lo usa.',
        foot='InvestorAce™ research · country_breadth_study.py, country_breadth_v2.py · no es asesoramiento de inversión'),
}


def num(x, lang, digits=1, sign=True, pct=True):
    """Number in the language's style: 2.7 % / 2,7 %; '–' for None."""
    if x is None:
        return '–'
    v = 100 * x if pct else x
    s = f'{v:+.{digits}f}' if sign else f'{v:.{digits}f}'
    if lang in ('de', 'es'):
        s = s.replace('.', ',')
    return s + (' %' if pct else '')


def content(lang, b, v1, v2):
    """Ordered blocks: ('title'|'meta'|'p'|'verdict'|'h'|'note', text) and ('table', headers, rows)."""
    t = T[lang]
    p = lambda x, d=1: num(x, lang, d)
    q = lambda x: num(x, lang, 0, sign=False)
    f = lambda x, d: num(x, lang, d, sign=False, pct=False)
    j = (v1 or {}).get('judged') or {}
    H = j.get('horizons') or {}
    u, lc, oos = (v2 or {}).get('usd') or {}, (v2 or {}).get('local') or {}, (v2 or {}).get('oos') or {}
    rc = bv.recent(b)
    kinds = [(t['usd'], rc['usd']), (t['loc'], rc['local'])]
    cross = ' '.join(t['crossed'].format(dates=', '.join(ds), kind=k) for k, ds in kinds if ds) or t['nocross']
    gap = (b.get('usd') or 0) - (b.get('local') or 0) if b.get('usd') is not None and b.get('local') is not None else None
    gap_text = '' if gap is None else (t['gap_usd'] if gap >= GAP_PTS else t['gap_loc'] if gap <= -GAP_PTS
                                       else t['gap_none']).format(pts=f(abs(gap) * 100, 0))
    out = [('title', t['title']), ('meta', t['dated'].format(date=b.get('date'))), ('p', t['lead']),
           ('verdict', t['verdict']), ('h', t['now_h']),
           ('p', t['now'].format(usd=num(b.get('usd'), lang, 0), local=num(b.get('local'), lang, 0),
                                 n_usd=b.get('n_usd'), n_local=b.get('n_local'))),
           ('p', f'{cross} {gap_text}'.strip())]
    if H:
        rows = [[hz, p(H[h]['mean']), p(H[h]['base']), p(H[h]['excess']), f(H[h]['t'], 2), q(H[h]['up']), q(H[h]['base_up'])]
                for hz, h in zip(t['hz'], ('21', '42', '63', '84')) if h in H]
        m = H.get('63') or {}
        out += [('h', t['t1_h']), ('table', t['t1_cols'], rows),
                ('note', t['t1_note'].format(n=j.get('n'), t=f(m.get('t'), 1), up=q(m.get('up')),
                                             need=q((m.get('base_up') or 0) + 0.10)))]
    if u.get('n'):
        rows = [[name, str(v.get('n')), p(v.get('mean')), p(v.get('d10_mean')), f(v.get('p_d10'), 3),
                 f'{q(v.get("worst_10"))} / {q(v.get("d10_worst_10"))}'] for name, v in ((t['usd_row'], u), (t['loc_row'], lc))]
        h1, h2 = (u.get('halves') or {}).get('2001-2012') or {}, (u.get('halves') or {}).get('2013-now') or {}
        a1, a2 = oos.get('fit 2001-2012') or {}, oos.get('fit 2013-now') or {}
        out += [('h', t['t2_h']), ('table', t['t2_cols'], rows),
                ('note', t['t2_note'].format(a=p(h1.get('mean')), b=p(h1.get('d10_mean')), c=p(h2.get('mean')),
                                             d=p(h2.get('d10_mean')), x=q(a1.get('threshold')), e=p(a1.get('test_excess')),
                                             y=q(a2.get('threshold')), f=p(a2.get('test_excess'))))]
    out += [('h', t['how_h']), ('p', t['how']), ('h', t['lim_h']), ('p', t['lim']), ('h', t['use_h']), ('p', t['use']),
            ('foot', t['foot'])]
    return out


CSS = ('body{font-family:Inter,Arial,sans-serif;color:#1b1f24;margin:0;background:#fff}main{max-width:780px;margin:auto;padding:28px 32px}'
       'header{display:flex;justify-content:space-between;align-items:baseline;border-bottom:3px solid #1f6feb;padding-bottom:8px}'
       'h1{font-size:23px;margin:0}.brand{font-weight:800;color:#1f6feb}.meta{color:#57606a;font-size:13px}'
       'h2{font-size:15px;margin:18px 0 6px}p{font-size:13px;line-height:1.5;margin:6px 0}'
       '.v{background:#fff4e5;border-left:4px solid #d29922;padding:8px 12px;font-weight:600}'
       'table{border-collapse:collapse;width:100%;font-size:12.5px;margin:6px 0}th,td{padding:5px 8px;border-bottom:1px solid #d0d7de;text-align:right}'
       'th:first-child,td:first-child{text-align:left}th{background:#f6f8fa}.n{color:#57606a;font-size:12px}'
       'footer{margin-top:18px;color:#57606a;font-size:11px;border-top:1px solid #d0d7de;padding-top:6px}')


def to_html(lang, blocks):
    e = html.escape
    parts, title = [], ''
    for blk in blocks:
        kind = blk[0]
        if kind == 'title':
            title = blk[1]
            parts.append(f'<header><h1>{e(blk[1])}</h1><span class="brand">InvestorAce™</span></header>')
        elif kind == 'meta':
            parts.append(f'<p class="meta">{e(blk[1])}</p>')
        elif kind == 'verdict':
            parts.append(f'<p class="v">{e(blk[1])}</p>')
        elif kind == 'h':
            parts.append(f'<h2>{e(blk[1])}</h2>')
        elif kind == 'note':
            parts.append(f'<p class="n">{e(blk[1])}</p>')
        elif kind == 'foot':
            parts.append(f'<footer>{e(blk[1])}</footer>')
        elif kind == 'table':
            head = ''.join(f'<th>{e(h)}</th>' for h in blk[1])
            rows = ''.join('<tr>' + ''.join(f'<td>{e(str(c))}</td>' for c in r) + '</tr>' for r in blk[2])
            parts.append(f'<table><tr>{head}</tr>{rows}</table>')
        else:
            parts.append(f'<p>{e(blk[1])}</p>')
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} · InvestorAce™</title>'
            f'<style>{CSS}</style></head><body><main>{"".join(parts)}</main></body></html>')


def to_pdf(blocks):
    """A4 PDF with reportlab (no browser needed on the runner)."""
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    import company_pdf
    company_pdf._fonts()
    navy, blue, grey = colors.HexColor('#1B1F24'), colors.HexColor('#1F6FEB'), colors.HexColor('#57606A')
    st = dict(
        title=ParagraphStyle('t', fontName='InvestorVeraBold', fontSize=18, leading=23, textColor=navy),
        brand=ParagraphStyle('b', fontName='InvestorVeraBold', fontSize=11, leading=14, textColor=blue),
        meta=ParagraphStyle('m', fontName='InvestorVera', fontSize=8.5, leading=11, textColor=grey, spaceAfter=6),
        p=ParagraphStyle('p', fontName='InvestorVera', fontSize=9, leading=13, textColor=navy, spaceAfter=5),
        verdict=ParagraphStyle('v', fontName='InvestorVeraBold', fontSize=9, leading=13, textColor=navy, spaceAfter=6,
                               backColor=colors.HexColor('#FFF4E5'), borderPadding=6, leftIndent=4, rightIndent=4),
        h=ParagraphStyle('h', fontName='InvestorVeraBold', fontSize=11.5, leading=15, textColor=navy, spaceBefore=10,
                         spaceAfter=4, keepWithNext=True),
        note=ParagraphStyle('n', fontName='InvestorVera', fontSize=8, leading=11, textColor=grey, spaceAfter=5),
        cell=ParagraphStyle('c', fontName='InvestorVera', fontSize=7.8, leading=10, textColor=navy),
        foot=ParagraphStyle('f', fontName='InvestorVera', fontSize=7.5, leading=10, textColor=grey, spaceBefore=10))
    safe = lambda s: escape(company_pdf._safe(str(s)))
    width = A4[0] - 80
    story = []
    for blk in blocks:
        kind = blk[0]
        if kind == 'title':
            story.append(Table([[Paragraph(safe(blk[1]), st['title']), Paragraph('InvestorAce™', st['brand'])]],
                               colWidths=[width * 0.78, width * 0.22],
                               style=TableStyle([('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
                                                 ('LINEBELOW', (0, 0), (-1, 0), 2, blue),
                                                 ('LEFTPADDING', (0, 0), (-1, -1), 0)])))
            story.append(Spacer(1, 4))
        elif kind == 'table':
            data = [[Paragraph(safe(h), st['cell']) for h in blk[1]]] + [[Paragraph(safe(c), st['cell']) for c in r] for r in blk[2]]
            story.append(Table(data, colWidths=[width * 0.22] + [width * 0.78 / (len(blk[1]) - 1)] * (len(blk[1]) - 1),
                               style=TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F6F8FA')),
                                                 ('LINEBELOW', (0, 0), (-1, -1), .25, colors.HexColor('#D0D7DE')),
                                                 ('VALIGN', (0, 0), (-1, -1), 'TOP')])))
            story.append(Spacer(1, 4))
        else:
            story.append(Paragraph(safe(blk[1]), st.get(kind, st['p'])))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36,
                      title='Global breadth · InvestorAce™').build(story)
    return buf.getvalue()


def write(root, b, v1, v2):
    """Write this data date's report in every language (skips a date already written); returns the paths written."""
    if not b or not b.get('date'):
        return []
    folder = Path(root) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for lang in LANGS:
        stem = folder / f'global-breadth-{b["date"]}-{lang}'
        if stem.with_suffix('.html').exists():
            continue
        blocks = content(lang, b, v1, v2)
        stem.with_suffix('.html').write_text(to_html(lang, blocks), encoding='utf-8')
        stem.with_suffix('.pdf').write_bytes(to_pdf(blocks))
        written += [stem.with_suffix('.html'), stem.with_suffix('.pdf')]
    return written


def latest(root):
    """{lang: (date, html name, pdf name)} of the newest report per language."""
    out = {}
    for path in sorted((Path(root) / FOLDER).glob('global-breadth-*-*.html')):
        lang = path.stem.rsplit('-', 1)[1]
        if lang in LANGS:
            date = path.stem[len('global-breadth-'):-len(lang) - 1]
            out[lang] = (date, path.name, path.with_suffix('.pdf').name)
    return out


def site_files(root):
    """[(global-breadth/<name>, bytes)] for every report, for the site build."""
    folder = Path(root) / FOLDER
    if not folder.is_dir():
        return []
    return [(Path('global-breadth') / p.name, p.read_bytes()) for p in sorted(folder.iterdir())
            if p.suffix in ('.html', '.pdf') and p.name.startswith('global-breadth-')]
