"""Homepage card for the weekly macro lights (macro_lights.py). Observation only, rendered at build time."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path

LATEST = Path(__file__).resolve().parent / 'macro-lights' / 'latest.json'
STALE_DAYS = 10

L = {
    'en': dict(
        title='Macro lights · weekly', intro='Three observation rules from the InvestorAce™ rates backtest. '
        'They never change a score or place an order.',
        names={'inflation': 'Inflation', 'five_year': '5-year yield', 'breadth': 'Global growth (OECD breadth)', 'business': 'Industry (ISM equivalent)', 'curve': 'Yield curve 10y − 3m'},
        untested='Also watched · not tested, owner’s decision (23 Dec 2026); not counted above. Backtest, S&P 500 next 6 months on vs off: ISM > 50 1985–2000 +6.6% vs +6.9%, 2001–2026 +3.9% vs +5.0%; inverted curve 1976–2000 +0.5% vs +6.6%, 2001–2026 +8.3% vs +3.4% (reversed).',
        rules={'business': 'OECD US business confidence (from the ISM survey) < 99.3 ≈ ISM < 50: red', 'curve': 'red when inverted (10y below 3m)', 'inflation': 'red when US CPI ≥ 3% year on year',
               'five_year': 'red when the 5-year Treasury rose ≥ 0.75 pp in 3 months',
               'breadth': 'share of 5 OECD leading indicators rising: ≥ 60% green, ≤ 40% red'},
        states={'red': 'RED', 'green': 'GREEN', 'amber': 'AMBER', 'unknown': 'NO DATA'},
        overall={'calm': 'No alarm', 'mixed': 'One alarm', 'risk': 'Two or more alarms'},
        asof='as of', fallback='stored snapshot, live source failed', stale='Reading older than 10 days.',
        missing='No reading yet.', updated='Updated',
        evidence='Backtest 1976–2026 (S&P 500, next 6 months, alarm on vs off): inflation ≥ 3% +1.2% vs +5.6% '
        '(2001–2026, held in both halves); 5-year rise −1.1% vs +4.5% (2001–2026, 17 months); breadth ≥ 60% '
        '+6.1% vs +2.3% (2001–2026) but the opposite in 1985–2000. Revised data, so real time was weaker.',
        more='Full study', countries='rising'),
    'es': dict(
        title='Semáforos macro · semanal', intro='Tres reglas de observación del backtest de tipos de InvestorAce™. '
        'Nunca cambian una nota ni lanzan una orden.',
        names={'inflation': 'Inflación', 'five_year': 'Bono a 5 años', 'breadth': 'Crecimiento global (amplitud OCDE)', 'business': 'Industria (equivalente ISM)', 'curve': 'Curva de tipos 10 años − 3 meses'},
        untested='También vigilado · no probado, decisión del propietario (23 dic 2026); no cuenta arriba. Backtest, S&P 500 6 meses con / sin señal: ISM > 50 1985–2000 +6,6 % / +6,9 %, 2001–2026 +3,9 % / +5,0 %; curva invertida 1976–2000 +0,5 % / +6,6 %, 2001–2026 +8,3 % / +3,4 % (al revés).',
        rules={'business': 'confianza empresarial OCDE de EE. UU. (de la encuesta ISM) < 99,3 ≈ ISM < 50: rojo', 'curve': 'rojo si está invertida (10 años por debajo de 3 meses)', 'inflation': 'rojo si el IPC de EE. UU. ≥ 3 % interanual',
               'five_year': 'rojo si el bono a 5 años subió ≥ 0,75 pt en 3 meses',
               'breadth': 'parte de 5 indicadores adelantados OCDE al alza: ≥ 60 % verde, ≤ 40 % rojo'},
        states={'red': 'ROJO', 'green': 'VERDE', 'amber': 'ÁMBAR', 'unknown': 'SIN DATO'},
        overall={'calm': 'Sin alarma', 'mixed': 'Una alarma', 'risk': 'Dos o más alarmas'},
        asof='dato de', fallback='copia guardada, la fuente en vivo falló', stale='Lectura de hace más de 10 días.',
        missing='Todavía sin lectura.', updated='Actualizado',
        evidence='Backtest 1976–2026 (S&P 500, 6 meses siguientes, alarma sí / no): inflación ≥ 3 % +1,2 % / +5,6 % '
        '(2001–2026, aguantó en las dos mitades); subida del 5 años −1,1 % / +4,5 % (2001–2026, 17 meses); '
        'amplitud ≥ 60 % +6,1 % / +2,3 % (2001–2026), pero al revés en 1985–2000. Datos revisados: en tiempo real '
        'fue peor.', more='Estudio completo', countries='al alza'),
    'de': dict(
        title='Makro-Ampeln · wöchentlich', intro='Drei Beobachtungsregeln aus dem Zins-Backtest von InvestorAce™. '
        'Sie ändern nie eine Bewertung und lösen keine Order aus.',
        names={'inflation': 'Inflation', 'five_year': '5-jährige Rendite', 'breadth': 'Weltwachstum (OECD-Breite)', 'business': 'Industrie (ISM-Äquivalent)', 'curve': 'Zinskurve 10 J − 3 M'},
        untested='Zusätzlich beobachtet · nicht getestet / manuelle Entscheidung (23.12.2026); zählt oben nicht mit. Backtest, S&P 500 folgende 6 Monate an / aus: ISM > 50 1985–2000 +6,6 % / +6,9 %, 2001–2026 +3,9 % / +5,0 %; inverse Kurve 1976–2000 +0,5 % / +6,6 %, 2001–2026 +8,3 % / +3,4 % (umgekehrt).',
        rules={'business': 'OECD-Geschäftsklima USA (aus der ISM-Umfrage) < 99,3 ≈ ISM < 50: rot', 'curve': 'rot bei inverser Kurve (10 J unter 3 M)', 'inflation': 'rot bei US-Inflation ≥ 3 % zum Vorjahr',
               'five_year': 'rot bei Anstieg der 5-jährigen Rendite um ≥ 0,75 Pp. in 3 Monaten',
               'breadth': 'Anteil steigender OECD-Frühindikatoren (5 Länder): ≥ 60 % grün, ≤ 40 % rot'},
        states={'red': 'ROT', 'green': 'GRÜN', 'amber': 'GELB', 'unknown': 'KEINE DATEN'},
        overall={'calm': 'Kein Alarm', 'mixed': 'Ein Alarm', 'risk': 'Zwei oder mehr Alarme'},
        asof='Stand', fallback='gespeicherter Stand, Live-Quelle ausgefallen', stale='Messung älter als 10 Tage.',
        missing='Noch keine Messung.', updated='Aktualisiert',
        evidence='Backtest 1976–2026 (S&P 500, folgende 6 Monate, Alarm an / aus): Inflation ≥ 3 % +1,2 % / +5,6 % '
        '(2001–2026, in beiden Hälften stabil); 5-Jahres-Anstieg −1,1 % / +4,5 % (2001–2026, 17 Monate); '
        'Breite ≥ 60 % +6,1 % / +2,3 % (2001–2026), 1985–2000 aber umgekehrt. Revidierte Daten, in Echtzeit '
        'schwächer.', more='Ganze Studie', countries='steigend'),
}

CSS = ('.ia-lights{margin:18px 0;padding:16px;border:1px solid #394c61;border-radius:12px;background:#151e2a;color:#ecf2f8}'
       '.ia-lights .meta{color:#acbdcf;font-size:.86rem}.ia-lights a{color:#8adbc9}'
       '.ia-lights ul{list-style:none;padding:0;margin:12px 0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}'
       '@media(max-width:720px){.ia-lights ul{grid-template-columns:1fr}}'
       '.ia-lights li{border:1px solid #3b5065;border-radius:8px;padding:8px;min-width:0}'
       '.ia-lights .dot{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px;vertical-align:-1px}'
       '.ia-lights .red{background:#e5484d}.ia-lights .green{background:#30a46c}.ia-lights .amber{background:#f5a524}'
       '.ia-lights .unknown{background:#6b7a8c}.ia-lights ul.untested{grid-template-columns:repeat(2,minmax(0,1fr))}'
       '.ia-lights ul.untested li{border-style:dashed}.ia-lights strong{font-variant-numeric:tabular-nums}')

NAV_END = re.compile(r'<nav\b[^>]*\bid=["\']investorace-research-nav["\'][^>]*>.*?</nav>', re.IGNORECASE | re.DOTALL)
STUDY = 'https://github.com/Usubillaga/InvestorAce/blob/main/research/rates-watch-backtest-2026-12-23.md'


def _num(x, lang, digits=1):
    s = f'{x:.{digits}f}'
    return s.replace('.', ',') if lang in ('es', 'de') else s


def _value(key, v, lang, t):
    if v.get('state') == 'unknown' or v.get('value') is None:
        return ''
    if key == 'inflation':
        extra = '' if v.get('change_6m') is None else f" ({_num(v['change_6m'], lang)} pt / 6m)"
        return f"{_num(v['value'], lang)} %{extra}"
    if key == 'five_year':
        return f"{_num(v['value'], lang, 2)} % ({'+' if v['change_3m'] >= 0 else ''}{_num(v['change_3m'], lang, 2)} pt / 3m)"
    if key == 'business':
        return f"{_num(v['value'], lang, 2)} ({'+' if v['change_3m'] >= 0 else ''}{_num(v['change_3m'], lang, 2)} / 3m)"
    if key == 'curve':
        return (f"{'+' if v['value'] >= 0 else ''}{_num(v['value'], lang, 2)} pt "
                f"({_num(v['y10'], lang, 2)} % − {_num(v['y3m'], lang, 2)} %)")
    up = sum(1 for c in v.get('countries', {}).values() if c['change_3m'] > 0)
    return f"{up}/{len(v.get('countries', {}))} {t['countries']} ({round(v['value'] * 100)} %)"


def panel(language, data=None, now=None):
    lang = language if language in L else 'en'
    t = L[lang]
    if data is None:
        try:
            data = json.loads(LATEST.read_text())
        except (OSError, ValueError):
            data = None
    head = (f'<section id="macro-lights" class="ia-lights" data-ia-lights="{lang}" aria-labelledby="macro-lights-title">'
            f'<style>{CSS}</style><h2 id="macro-lights-title">{escape(t["title"])}</h2><p>{escape(t["intro"])}</p>')
    tail = (f'<details><summary>Backtest</summary><p class="meta">{escape(t["evidence"])}</p></details>'
            f'<p class="meta"><a href="{STUDY}">{escape(t["more"])}</a> · Fed H.15 · FRED CPIAUCSL · OECD CLI / BCI</p></section>')
    if not data or data.get('schema') != 'macro-lights-v1':
        return head + f'<p class="meta">{escape(t["missing"])}</p>' + tail
    now = now or datetime.now(timezone.utc)
    run = datetime.strptime(data['run'], '%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc)
    items = extra = ''
    for key in ('inflation', 'five_year', 'breadth', 'business', 'curve'):
        if key not in data['lights'] and key in ('business', 'curve'):
            continue                                   # readings from before these lights existed
        v = data['lights'].get(key, {'state': 'unknown'})
        state = v.get('state') if v.get('state') in t['states'] else 'unknown'
        note = f' · {escape(t["fallback"])}' if v.get('fallback') else ''
        asof = f' · {escape(t["asof"])} {escape(str(v["as_of"]))}' if v.get('as_of') else ''
        li = (f'<li><span class="dot {state}" aria-hidden="true"></span><b>{escape(t["names"][key])}</b>: '
              f'<strong>{escape(t["states"][state])}</strong><br><span>{escape(_value(key, v, lang, t))}</span>'
              f'<br><span class="meta">{escape(t["rules"][key])}{asof}{note}</span></li>')
        if key in ('business', 'curve'):
            extra += li
        else:
            items += li
    stale = f' <strong>{escape(t["stale"])}</strong>' if (now - run).days > STALE_DAYS else ''
    overall = escape(t['overall'].get(data.get('overall'), ''))
    return (head + f'<p><strong>{overall}</strong> · <span class="meta">{escape(t["updated"])} {escape(data["run"])}</span>'
            f'{stale}</p><ul>{items}</ul>'
            + (f'<p class="meta">{escape(t["untested"])}</p><ul class="untested">{extra}</ul>' if extra else '')
            + tail)


def embed(html, language, data=None, now=None):
    """Insert the card right after the research navigation of a homepage; idempotent."""
    if ' data-ia-lights=' in html:
        return html
    return NAV_END.sub(lambda m: m.group(0) + panel(language, data, now), html, count=1)
