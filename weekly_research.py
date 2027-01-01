"""Build separate Friday research, Monday market and daily politics briefings
(ChatGPT and Claude editions side by side).

No market requests, model changes or credentials are needed. The nightly build
requires a verified report; research-only releases also support the legacy
report until the first paired report/evidence generation has been committed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from low_radar_data import snapshot as radar_snapshot
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import i18n
import market_breadth_view
import credit_regime
import macro_pressure_view
import macro_lights_view
import trend_bot_view
import volume_alert_view
import congress_view
from codex_heat.native import Panel as PanicPanel
from integrity import atomic_text, atomic_bytes

TOPICS = {
    'stock_selection': 'Stock selection',
    'valuation_reverse_dcf': 'Valuation / reverse DCF',
    'portfolio_construction': 'Portfolio construction',
    'macro_regimes': 'Macro regimes',
}
REVIEWS = {'code': 'Code review', 'framework': 'Framework review',
           'both': 'Code + framework review', 'neither': 'No review warranted'}
CONFIDENCE = {'Sicher', 'Wahrscheinlich', 'Vermutung'}
LANGUAGES = {'es': 'Español', 'en': 'English', 'de': 'Deutsch'}
TRANSLATED_FIELDS = ('title', 'publication_date', 'what_changed',
                     'investorace_implication', 'review_question', 'limitations')

LOCALES = {
    'en': {
        'title': 'Weekly Research', 'nav': 'Friday research',
        'eyebrow': 'The research notebook', 'heading': 'Evidence worth reviewing.',
        'description': 'A concise shortlist of new research, with the practical consequences for InvestorAce made explicit.',
        'scoreboard': 'Scoreboard', 'market': 'Monday briefing', 'navigation': 'Main navigation',
        'language': 'Language', 'edition': 'Edition', 'coverage': 'Coverage',
        'published': 'Published / revised', 'original': 'Original source title',
        'fields': ('What changed', 'InvestorAce implication', 'Review question', 'Evidence limits'),
        'schedule': 'Publishing schedule', 'past': 'Past editions',
        'sources': ('selected source', 'selected sources'), 'priority': 'Priority review',
        'empty': 'No qualifying new sources this period.', 'first': 'First edition',
        'scheduled': 'Scheduled for', 'unpublished': 'No edition has been published yet.',
        'intro': 'Each edition explains what changed, why it matters for InvestorAce, and whether a code or framework review is warranted.',
        'policy': 'Primary sources first. Up to five useful items. Quiet weeks stay short.',
        'footer': 'Research ideas are review candidates. Published editions do not change stock scores, regime fit or portfolio rules. Not investment advice.',
        'topics': TOPICS, 'reviews': REVIEWS,
        'confidence': {'Sicher': 'Certain', 'Wahrscheinlich': 'Likely', 'Vermutung': 'Speculative'},
    },
    'es': {
        'title': 'Investigación semanal', 'nav': 'Investigación del viernes',
        'eyebrow': 'El cuaderno de investigación', 'heading': 'Evidencia que merece una revisión.',
        'description': 'Una selección concisa de nuevas investigaciones y sus consecuencias prácticas para InvestorAce.',
        'scoreboard': 'Panel de acciones', 'market': 'Informe del lunes', 'navigation': 'Navegación principal',
        'language': 'Idioma', 'edition': 'Edición', 'coverage': 'Periodo analizado',
        'published': 'Publicado / revisado', 'original': 'Título original de la fuente',
        'fields': ('Qué cambió', 'Implicación para InvestorAce', 'Pregunta de revisión', 'Limitaciones de la evidencia'),
        'schedule': 'Calendario de publicación', 'past': 'Ediciones anteriores',
        'sources': ('fuente seleccionada', 'fuentes seleccionadas'), 'priority': 'Revisión prioritaria',
        'empty': 'No se encontraron nuevas fuentes pertinentes en este periodo.', 'first': 'Primera edición',
        'scheduled': 'Programada para', 'unpublished': 'Todavía no se ha publicado ninguna edición.',
        'intro': 'Cada edición explica qué cambió, por qué importa para InvestorAce y si conviene revisar el código o el marco de inversión.',
        'policy': 'Primero las fuentes originales. Hasta cinco aportaciones útiles. Las semanas tranquilas se resumen brevemente.',
        'footer': 'Las ideas de investigación son propuestas de revisión. Las ediciones publicadas no cambian las puntuaciones, la afinidad con el régimen ni las reglas de cartera. No constituye asesoramiento de inversión.',
        'topics': {'stock_selection': 'Selección de acciones', 'valuation_reverse_dcf': 'Valoración / DCF inverso',
                   'portfolio_construction': 'Construcción de carteras', 'macro_regimes': 'Regímenes macroeconómicos'},
        'reviews': {'code': 'Revisar el código', 'framework': 'Revisar el marco',
                    'both': 'Revisar código y marco', 'neither': 'Sin revisión necesaria'},
        'confidence': {'Sicher': 'Seguro', 'Wahrscheinlich': 'Probable', 'Vermutung': 'Suposición'},
    },
    'de': {
        'title': 'Wöchentliche Forschung', 'nav': 'Freitagsrecherche',
        'eyebrow': 'Das Forschungsnotizbuch', 'heading': 'Evidenz, die eine Prüfung verdient.',
        'description': 'Eine kompakte Auswahl neuer Forschung mit konkreten Folgen für InvestorAce.',
        'scoreboard': 'Aktienübersicht', 'market': 'Montagsbriefing', 'navigation': 'Hauptnavigation',
        'language': 'Sprache', 'edition': 'Ausgabe', 'coverage': 'Berichtszeitraum',
        'published': 'Veröffentlicht / überarbeitet', 'original': 'Originaltitel der Quelle',
        'fields': ('Was hat sich geändert?', 'Bedeutung für InvestorAce', 'Konkrete Prüffrage', 'Grenzen der Evidenz'),
        'schedule': 'Veröffentlichungsplan', 'past': 'Frühere Ausgaben',
        'sources': ('ausgewählte Quelle', 'ausgewählte Quellen'), 'priority': 'Priorisierte Prüfung',
        'empty': 'In diesem Zeitraum gab es keine geeigneten neuen Quellen.', 'first': 'Erste Ausgabe',
        'scheduled': 'Geplant für', 'unpublished': 'Es wurde noch keine Ausgabe veröffentlicht.',
        'intro': 'Jede Ausgabe erklärt, was sich geändert hat, warum das für InvestorAce relevant ist und ob Code oder Investmentrahmen geprüft werden sollten.',
        'policy': 'Primärquellen zuerst. Bis zu fünf nützliche Beiträge. Ruhige Wochen bleiben kurz.',
        'footer': 'Forschungsideen sind Vorschläge zur Prüfung. Veröffentlichte Ausgaben ändern weder Aktienbewertungen noch Regime-Fit oder Portfolioregeln. Keine Anlageberatung.',
        'topics': {'stock_selection': 'Aktienauswahl', 'valuation_reverse_dcf': 'Bewertung / Reverse DCF',
                   'portfolio_construction': 'Portfoliokonstruktion', 'macro_regimes': 'Makroregime'},
        'reviews': {'code': 'Code prüfen', 'framework': 'Investmentrahmen prüfen',
                    'both': 'Code und Investmentrahmen prüfen', 'neither': 'Keine Prüfung erforderlich'},
        'confidence': {'Sicher': 'Sicher', 'Wahrscheinlich': 'Wahrscheinlich', 'Vermutung': 'Vermutung'},
    },
}

SERIES = {
    'research': {
        'folder': 'weekly-research', 'page': 'research.html', 'archive': 'research',
        'title': 'Weekly Research', 'nav': 'Friday research', 'lang': 'en',
        'eyebrow': 'The research notebook', 'heading': 'Evidence worth reviewing.',
        'description': 'A concise shortlist of new research, with the practical consequences for InvestorAce made explicit.',
    },
    'market': {
        'folder': 'market-briefings', 'page': 'market.html', 'archive': 'market',
        'title': 'Montagsbriefing', 'nav': 'Montagsbriefing', 'lang': 'de',
        'eyebrow': 'Montag · Marktbriefing', 'heading': 'Die Marktwoche im Blick.',
        'description': 'Makro-Regime, Bewertung, Sektoren und Gewinne: Was hat sich verändert und was sollte InvestorAce überprüfen?',
    },
    'daily': {
        'folder': 'daily-briefings', 'page': 'daily.html', 'archive': 'daily', 'lang': 'de',
    },
    'claude': {
        'folder': 'claude-briefings', 'page': 'claude-daily.html', 'archive': 'claude-daily', 'lang': 'de',
    },
}

MARKET_LOCALES = {
    'en': {'title': 'Monday Market Briefing', 'eyebrow': 'Monday · Market briefing',
           'heading': 'The market week in focus.',
           'description': 'Macro regimes, valuations, sectors and earnings: what changed and what should InvestorAce review?'},
    'es': {'title': 'Informe de mercado del lunes', 'eyebrow': 'Lunes · Informe de mercado',
           'heading': 'La semana bursátil en perspectiva.',
           'description': 'Regímenes macroeconómicos, valoraciones, sectores y beneficios: qué ha cambiado y qué debe revisar InvestorAce.'},
    'de': {'title': 'Montagsbriefing', 'eyebrow': 'Montag · Marktbriefing',
           'heading': 'Die Marktwoche im Blick.',
           'description': 'Makro-Regime, Bewertung, Sektoren und Gewinne: Was hat sich verändert und was sollte InvestorAce überprüfen?'},
}

DAILY_SECTIONS = ('regime', 'usa', 'eu', 'colombia')
# Both daily feeds share the four-section contract; only the ChatGPT feed has a word budget.
DAILY_SERIES = ('daily', 'claude')
DAILY_WORD_LIMIT = {'daily': 900, 'claude': None}
CLAUDE_LOCALES = {
    'en': {'title': 'Claude Daily', 'daily': 'Claude daily',
           'eyebrow': 'Daily · Claude edition', 'heading': 'The same four questions, a second analyst.',
           'description': 'A Claude-written daily edition with the same four sections as the daily briefing, published alongside it for comparison.',
           'policy': 'Same evidence contract as the daily briefing, without a word limit. Dated sources, clear FX units, facts separated from scenarios.'},
    'de': {'title': 'Claude-Tagesbericht', 'daily': 'Claude-Tagesbericht',
           'eyebrow': 'Täglich · Claude-Ausgabe', 'heading': 'Dieselben vier Fragen, ein zweiter Analyst.',
           'description': 'Eine von Claude geschriebene Tagesausgabe mit denselben vier Teilen wie der Tagesbericht, zum Vergleich daneben veröffentlicht.',
           'policy': 'Derselbe Evidenzvertrag wie beim Tagesbericht, ohne Wortgrenze. Datierte Quellen, eindeutige Währungseinheiten, Fakten und Szenarien getrennt.'},
    'es': {'title': 'Informe diario de Claude', 'daily': 'Informe diario de Claude',
           'eyebrow': 'Diario · Edición de Claude', 'heading': 'Las mismas cuatro preguntas, un segundo analista.',
           'description': 'Una edición diaria escrita por Claude con las mismas cuatro partes que el informe diario, publicada a su lado para comparar.',
           'policy': 'El mismo contrato de evidencia que el informe diario, sin límite de palabras. Fuentes fechadas, unidades de divisas explícitas, hechos y escenarios separados.'},
}
DAILY_LOCALES = {
    'en': {
        'title': 'Daily Politics & Economy', 'daily': 'Daily briefing',
        'eyebrow': 'Daily · Politics and markets', 'heading': 'Policy, evidence, market impact.',
        'description': 'Four sections in 3–5 minutes per language: regime impact, the United States, the European Union and Colombia.',
        'sections': ('Regime impact', 'United States', 'European Union', 'Colombia'),
        'fields': ('Data and policy', 'Market transmission', 'Next checkpoint', 'Evidence limits'),
        'sources': ('section', 'sections'), 'source_notes': 'Sources',
        'cutoff': 'Research cut-off', 'reading': 'Estimated reading time', 'words': 'words',
        'intro': 'Inflation and recession signals; US policy, jobs and competing proposals; European growth, war and EUR/USD; Colombian policy, risks and COP exchange rates.',
        'policy': 'About 600–900 words per language; quieter days may be shorter. Dated sources, clear FX units, facts separated from scenarios. Published daily, including weekends.',
        'footer': 'Policy proposals and enacted measures are distinguished. Regime commentary is separate from the fundamental score. No automatic portfolio changes.',
    },
    'de': {
        'title': 'Politik & Wirtschaft täglich', 'daily': 'Tagesbericht',
        'eyebrow': 'Täglich · Politik und Märkte', 'heading': 'Politik, Fakten, Marktwirkung.',
        'description': 'Vier Teile in 3–5 Minuten je Sprache: Regime-Einfluss, USA, Europäische Union und Kolumbien.',
        'sections': ('Regime-Einfluss', 'USA', 'Europäische Union', 'Kolumbien'),
        'fields': ('Daten und Politik', 'Übertragung auf die Märkte', 'Nächster Prüfpunkt', 'Grenzen der Evidenz'),
        'sources': ('Teil', 'Teile'), 'source_notes': 'Quellen',
        'cutoff': 'Recherchestand', 'reading': 'Geschätzte Lesezeit', 'words': 'Wörter',
        'intro': 'Inflation und Rezessionssignale; US-Politik, Arbeitsmarkt und konkurrierende Vorschläge; Europas Wachstum, Krieg und EUR/USD; Kolumbiens Politik, Risiken und COP-Wechselkurse.',
        'policy': 'Etwa 600–900 Wörter je Sprache; ruhige Tage dürfen kürzer bleiben. Datierte Quellen, eindeutige Währungseinheiten, Fakten und Szenarien getrennt. Täglich, auch am Wochenende.',
        'footer': 'Politische Vorschläge und beschlossene Maßnahmen werden unterschieden. Der Regime-Kommentar bleibt vom Fundamental-Score getrennt. Keine automatischen Portfolioänderungen.',
    },
    'es': {
        'title': 'Política y economía diaria', 'daily': 'Informe diario',
        'eyebrow': 'Diario · Política y mercados', 'heading': 'Política, evidencia e impacto de mercado.',
        'description': 'Cuatro partes en 3–5 minutos por idioma: impacto en el régimen, Estados Unidos, Unión Europea y Colombia.',
        'sections': ('Impacto en el régimen', 'Estados Unidos', 'Unión Europea', 'Colombia'),
        'fields': ('Datos y política', 'Transmisión a los mercados', 'Próximo punto de revisión', 'Límites de la evidencia'),
        'sources': ('parte', 'partes'), 'source_notes': 'Fuentes',
        'cutoff': 'Cierre de investigación', 'reading': 'Tiempo de lectura estimado', 'words': 'palabras',
        'intro': 'Inflación y señales de recesión; política estadounidense, empleo y propuestas alternativas; crecimiento europeo, guerra y EUR/USD; política colombiana, riesgos y tipos de cambio del COP.',
        'policy': 'Unas 600–900 palabras por idioma; los días tranquilos pueden ser más breves. Fuentes fechadas, unidades de divisas explícitas, hechos y escenarios separados. Todos los días, incluidos fines de semana.',
        'footer': 'Se distinguen propuestas políticas y medidas aprobadas. El comentario sobre el régimen está separado de la puntuación fundamental. Sin cambios automáticos de cartera.',
    },
}

CSS = """
:root{color-scheme:dark;--bg:#0d0f14;--panel:#141821;--line:#2a3040;
--text:#edf0f7;--muted:#a0aabe;--accent:#c1d98b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:16px/1.6 Inter,system-ui,-apple-system,sans-serif}a{color:var(--accent);
text-underline-offset:4px}a:hover{color:#e2f1be}main{max-width:1060px;margin:auto;
padding:32px 24px 64px}nav{display:flex;gap:22px;flex-wrap:wrap;align-items:center;
padding-bottom:22px;border-bottom:1px solid var(--line)}nav strong{margin-right:auto;
font-size:18px;letter-spacing:-.5px}nav a{font-size:14px}.eyebrow{color:var(--accent);
font-size:12px;font-weight:700;letter-spacing:2px;text-transform:uppercase}
header{padding:48px 0 30px}h1{font-size:clamp(36px,6vw,62px);line-height:1.1;
letter-spacing:-2px;margin:14px 0 20px;max-width:800px}header p{max-width:700px;
color:var(--muted);font-size:18px}.topics{display:flex;gap:8px;flex-wrap:wrap}
.topic,.pill{font-size:12px;border:1px solid var(--line);border-radius:999px;
padding:4px 10px}.topic{color:var(--muted)}.layout{display:grid;
grid-template-columns:minmax(0,1fr) 240px;gap:28px}.issue-heading{margin:0 0 20px;
font-size:24px;letter-spacing:-.6px}.meta{font-size:13px;color:var(--muted)}
.summary{margin:0 0 24px;color:var(--muted)}article,.priority,.empty{background:var(--panel);
border:1px solid var(--line);border-radius:12px;padding:24px;margin-bottom:18px}
.card-top{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.number{color:var(--accent);
font-size:13px;font-weight:700;margin-right:auto}.pill{color:var(--accent)}
h2{font-size:22px;line-height:1.3;letter-spacing:-.5px;margin:16px 0 10px}
.source{overflow-wrap:anywhere}dl{margin:22px 0 0}dt{font-size:12px;
font-weight:700;color:var(--muted);letter-spacing:.5px;text-transform:uppercase}
dd{margin:5px 0 18px;overflow-wrap:anywhere}dd:last-child{margin-bottom:0}.limitations{font-size:14px;
color:var(--muted)}aside{border-left:1px solid var(--line);padding-left:22px}
aside h2{font-size:15px;margin:4px 0 16px}aside ul{list-style:none;padding:0;
margin:0}aside li{padding:12px 0;border-bottom:1px solid var(--line)}
aside p{font-size:13px;color:var(--muted)}.priority h2{font-size:18px;margin:0 0 12px}
.priority{border-color:#465439}.empty h2{margin:0 0 12px}.empty p{color:var(--muted)}
.languages{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:24px;
font-size:14px}.languages a{padding:5px 12px;border:1px solid var(--line);
border-radius:999px;text-decoration:none}.languages a[aria-current="page"]{
background:#293521;border-color:#73854f;color:#e2f1be}
footer{margin-top:40px;border-top:1px solid var(--line);padding-top:20px;
font-size:12px;color:var(--muted)}@media(max-width:760px){main{padding:22px 16px 44px}
.layout{grid-template-columns:1fr}aside{border-left:0;border-top:1px solid var(--line);
padding:22px 0 0}header{padding-top:32px}article{padding:20px}h1{letter-spacing:-1px}}
"""


def text_field(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{key} must be nonempty text')
    return value


def numeric_claims(text):
    claims = []
    for match in re.finditer(r'[+−-]?\d+(?:[.,]\d+)?', text):
        token = match.group().replace('−', '-').replace(',', '.')
        if token.startswith('-') and match.start() and text[match.start() - 1].isalnum():
            token = token[1:]
        claims.append(Decimal(token))
    return Counter(claims)


def check_translated_claims(original, translated, keys):
    tags = r'\[(Sicher|Wahrscheinlich|Vermutung)\]'
    for key in keys:
        if Counter(re.findall(tags, original[key])) != Counter(re.findall(tags, translated[key])):
            raise ValueError(f'Translated confidence labels differ: {key}')
        if numeric_claims(original[key]) != numeric_claims(translated[key]):
            raise ValueError(f'Translated numeric claims differ: {key}')


def validate_issue(issue, filename, required_languages=('en',), verify_translation_claims=False):
    if not isinstance(issue, dict) or issue.get('schema_version') != 1:
        raise ValueError('Expected weekly research schema_version 1')
    stamp = date.fromisoformat(text_field(issue, 'issue_date'))
    if filename != f'{stamp.isoformat()}.json':
        raise ValueError('Issue date must match its filename')
    start = date.fromisoformat(text_field(issue, 'period_start'))
    end = date.fromisoformat(text_field(issue, 'period_end'))
    if not start <= end <= stamp:
        raise ValueError('Invalid research coverage period')
    for key in ('summary', 'priority_review'):
        text_field(issue, key)
    items = issue.get('items')
    if not isinstance(items, list) or len(items) > 5:
        raise ValueError('Each issue must contain zero to five items')
    urls = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError('Research items must be objects')
        for key in ('title', 'authors', 'publication_date', 'what_changed',
                    'investorace_implication', 'review_question', 'limitations'):
            text_field(item, key)
        url = text_field(item, 'source_url')
        parsed = urlsplit(url)
        if (parsed.scheme not in ('https', 'http') or not parsed.hostname
                or parsed.username or parsed.password or re.search(r'\s', url)):
            raise ValueError('Source links must be public HTTP(S) URLs')
        if url in urls:
            raise ValueError('Duplicate source in the same issue')
        urls.add(url)
        if (not isinstance(item.get('review'), str) or item['review'] not in REVIEWS
                or not isinstance(item.get('confidence'), str) or item['confidence'] not in CONFIDENCE):
            raise ValueError('Invalid review verdict or confidence label')
        topics = item.get('topics')
        if (not isinstance(topics, list) or not topics
                or any(not isinstance(t, str) or t not in TOPICS for t in topics)
                or len(set(topics)) != len(topics)):
            raise ValueError('Use distinct supported research topics')
    translations = issue.get('translations', {})
    if not isinstance(translations, dict) or set(translations) - {'es', 'de'}:
        raise ValueError('Translations support Spanish (es) and German (de); English is the base edition')
    for language in required_languages:
        if language != 'en' and language not in translations:
            raise ValueError(f'Missing required {language} translation')
    for language, translated in translations.items():
        if not isinstance(translated, dict) or set(translated) != {'summary', 'priority_review', 'items'}:
            raise ValueError(f'Invalid {language} translation fields')
        text_field(translated, 'summary')
        text_field(translated, 'priority_review')
        if verify_translation_claims:
            check_translated_claims(issue, translated, ('summary', 'priority_review'))
        if not isinstance(translated['items'], list) or len(translated['items']) != len(items):
            raise ValueError(f'{language} translation must cover the same items in the same order')
        for original, translated_item in zip(items, translated['items']):
            required = set(TRANSLATED_FIELDS) | {'source_url'}
            optional = {'authors'} if verify_translation_claims else set()
            if (not isinstance(translated_item, dict)
                    or not required <= set(translated_item)
                    or set(translated_item) - required - optional):
                raise ValueError(f'Invalid {language} item translation fields')
            if translated_item['source_url'] != original['source_url']:
                raise ValueError('Translations must preserve source links and item order')
            for key in TRANSLATED_FIELDS:
                text_field(translated_item, key)
            if 'authors' in translated_item:
                text_field(translated_item, 'authors')
            if verify_translation_claims:
                check_translated_claims(original, translated_item,
                                        tuple(k for k in translated_item if k != 'source_url'))
    return issue


def retired(config, issues):
    """A series whose config has `retired_on` stays off the site until it
    publishes an edition dated after that day; its files stay in the repo."""
    stamp = config.get('retired_on')
    if stamp is None:
        return False
    return not issues or issues[0]['issue_date'] <= stamp


def load_research(folder):
    config = json.loads((folder / 'config.json').read_text(encoding='utf-8'))
    date.fromisoformat(text_field(config, 'first_issue_date'))
    text_field(config, 'schedule_label')
    languages = config.get('languages', ['en'])
    if (not isinstance(languages, list) or not languages
            or any(not isinstance(lang, str) or lang not in LANGUAGES for lang in languages)
            or 'en' not in languages or len(set(languages)) != len(languages)):
        raise ValueError('languages must contain English and distinct supported language codes')
    schedules = config.get('schedule_labels', {})
    if not isinstance(schedules, dict):
        raise ValueError('schedule_labels must be an object')
    for language in languages:
        if language != 'en':
            text_field(schedules, language)
    verify = config.get('verify_translation_claims', False)
    if not isinstance(verify, bool):
        raise ValueError('verify_translation_claims must be a boolean')
    if 'retired_on' in config:
        date.fromisoformat(text_field(config, 'retired_on'))
    if 'default_language' in config and config['default_language'] not in languages:
        raise ValueError('default_language must be one of the configured languages')
    issues = [validate_issue(json.loads(p.read_text(encoding='utf-8')), p.name, languages, verify)
              for p in sorted(folder.glob('????-??-??.json'), reverse=True)]
    return config, issues


def daily_word_count(issue):
    texts = [issue['summary'], issue['priority_review']]
    for item in issue['items']:
        texts.extend(item[key] for key in ('title', 'what_changed', 'investorace_implication',
                                          'review_question', 'limitations'))
    return len(' '.join(texts).split())


def validate_daily(config, issues, max_words=900):
    """Daily editions reuse the checked translations and add four-section evidence."""
    if (set(config.get('languages', [])) != set(LANGUAGES)
            or config.get('verify_translation_claims') is not True):
        raise ValueError('Daily briefings require en/es/de and verified translations')
    for issue in issues:
        if tuple(item.get('section') for item in issue['items']) != DAILY_SECTIONS:
            raise ValueError('Daily sections must be regime, usa, eu, colombia, in that order')
        cutoff = datetime.fromisoformat(text_field(issue, 'data_cutoff'))
        if (cutoff.utcoffset() is None
                or cutoff.astimezone(ZoneInfo('Europe/Berlin')).date().isoformat() != issue['issue_date']
                or issue['period_end'] != issue['issue_date']):
            raise ValueError('Daily cut-off must have a timezone and match the local issue date')
        for item in issue['items']:
            sources = item.get('sources')
            if not isinstance(sources, list) or not 1 <= len(sources) <= 8:
                raise ValueError('Each daily section needs one to eight dated sources')
            urls = set()
            for source in sources:
                if not isinstance(source, dict):
                    raise ValueError('Daily sources must be objects')
                text_field(source, 'title')
                url = text_field(source, 'url')
                parsed = urlsplit(url)
                if (parsed.scheme not in ('https', 'http') or not parsed.hostname
                        or parsed.username or parsed.password or re.search(r'\s', url)
                        or url in urls):
                    raise ValueError('Daily sources need distinct public HTTP(S) URLs')
                urls.add(url)
                if date.fromisoformat(text_field(source, 'publication_date')) > date.fromisoformat(issue['issue_date']):
                    raise ValueError('Daily sources cannot have future publication dates')
            if item['source_url'] not in urls:
                raise ValueError('The leading daily source must be in the source notes')
        for language in LANGUAGES:
            if max_words and daily_word_count(localized_issue(issue, language)) > max_words:
                raise ValueError(f'Daily {language} text exceeds the {max_words}-word reading budget')


def display_text(value, language):
    for label, translated in (LOCALES[language]['confidence'].items() if language else ()):
        value = value.replace(f'[{label}]', f'[{translated}]')
    return escape(value)


def localized_issue(issue, language):
    if issue is None or language == 'en':
        return issue
    translated = issue['translations'][language]
    items = [{**original, **text, 'original_title': original['title']}
             for original, text in zip(issue['items'], translated['items'])]
    return {**issue, 'summary': translated['summary'],
            'priority_review': translated['priority_review'], 'items': items}


def research_path(stamp=None, language='en'):
    suffix = '' if language == 'en' else f'-{language}'
    return f'research/{stamp}{suffix}.html' if stamp else f'research{suffix}.html'


def page_path(series, stamp=None, language='en'):
    if series == 'research':
        return research_path(stamp, language or 'en')
    settings = SERIES[series]
    suffix = f'-{language}' if language else ''
    return (f'{settings["archive"]}/{stamp}{suffix}.html' if stamp
            else f'{Path(settings["page"]).stem}{suffix}.html')


def card(item, index, language='en', translate_confidence=True, daily=False):
    e = escape
    labels = {**LOCALES[language], **(DAILY_LOCALES[language] if daily else {})}
    topics = ''.join(f'<span class="topic">{e(labels["topics"][t])}</span>' for t in item['topics'])
    fields = zip(labels['fields'], ('what_changed', 'investorace_implication',
                                   'review_question', 'limitations'))
    detail = ''
    for label, key in fields:
        style = ' class="limitations"' if key == 'limitations' else ''
        detail += f'<dt>{e(label)}</dt><dd{style}>{display_text(item[key], language if translate_confidence else None)}</dd>'
    original = (f'<p class="meta">{e(labels["original"])}: {e(item["original_title"])}</p>'
                if item.get('original_title') and not daily else '')
    title = f'{labels["sections"][index - 1]} · {item["title"]}' if daily else item['title']
    sources = ''
    if daily:
        links = ''.join(f'<li><a href="{e(source["url"], quote=True)}" target="_blank" '
                        f'rel="noopener noreferrer">{e(source["title"])}</a> · '
                        f'{e(source["publication_date"])}</li>' for source in item['sources'])
        sources = f'<div class="meta"><strong>{e(labels["source_notes"])}</strong><ul>{links}</ul></div>'
    confidence = labels['confidence'][item['confidence']] if translate_confidence else item['confidence']
    return (f'<article><div class="card-top"><span class="number">{index:02d}</span>'
            f'<span class="pill">{e(labels["reviews"][item["review"]])}</span>'
            f'<span class="meta">[{e(confidence)}]</span></div>'
            f'<h2><a class="source" href="{e(item["source_url"], quote=True)}" '
            f'target="_blank" rel="noopener noreferrer">{e(title)}</a></h2>'
            f'{original}<p class="meta">{e(item["authors"])} · {e(labels["published"])} {e(item["publication_date"])}</p>'
            f'<div class="topics">{topics}</div><dl>{detail}</dl>{sources}</article>')


def render_page(issue, issues, config, archived=False, series='research', language=None,
                multilingual_series=(), published=None):
    e = escape
    settings = SERIES[series]
    path_language = language
    language = language or config.get('default_language', settings['lang'])
    labels = {**LOCALES[language], **(MARKET_LOCALES[language] if series == 'market' else {})}
    if series in DAILY_SERIES:
        labels.update(DAILY_LOCALES[language])
    if series == 'claude':
        labels.update(CLAUDE_LOCALES[language])
    if series == 'research' or (issue and issue.get('translations')):
        issue = localized_issue(issue, language)
    prefix = '../' if archived else ''
    header_topics = labels['sections'] if series in DAILY_SERIES else labels['topics'].values()
    topics = ''.join(f'<span class="topic">{e(t)}</span>' for t in header_topics)
    archive = ''.join(f'<li><a href="{prefix}{page_path(series, x["issue_date"], path_language)}">'
                      f'{e(x["issue_date"])}</a><br><span class="meta">'
                      f'{len(x["items"])} {e(labels["sources"][len(x["items"]) != 1])}'
                      '</span></li>' for x in issues)
    if issue is None:
        first = (date.fromisoformat(config['first_issue_date']).strftime('%d %B %Y')
                 if language == 'en' else config['first_issue_date'])
        content = (f'<div class="empty"><div class="eyebrow">{e(labels["first"])}</div>'
                   f'<h2>{e(labels["scheduled"])} {e(first)}</h2><p>{e(labels["intro"])}</p>'
                   f'<p>{e(labels["unpublished"])}</p></div>')
    else:
        daily_meta = ''
        if series in DAILY_SERIES:
            words = daily_word_count(issue)
            minutes = max(1, (words + 199) // 200)
            daily_meta = (f'<p class="meta">{e(labels["cutoff"])}: {e(issue["data_cutoff"])} · '
                          f'{e(labels["reading"])}: {minutes} min ({words} {e(labels["words"])})</p>')
        content = (f'<h2 class="issue-heading">{e(labels["edition"])} · {e(issue["issue_date"])}</h2>'
                   f'<p class="meta">{e(labels["coverage"])}: {e(issue["period_start"])} → {e(issue["period_end"])}</p>'
                   + daily_meta
                   + f'<p class="summary">{display_text(issue["summary"], language)}</p>'
                   + ''.join(card(item, i, language, daily=series in DAILY_SERIES) for i, item in enumerate(issue['items'], 1))
                   + ('' if issue['items'] else f'<div class="empty">{e(labels["empty"])}</div>')
                   + f'<div class="priority"><h2>{e(labels["priority"])}</h2><div>{display_text(issue["priority_review"], language)}</div></div>')
    title = labels['title'] + (f' · {issue["issue_date"]}' if issue else '')
    navigation = ''
    for key in SERIES:
        if key in DAILY_SERIES and key not in multilingual_series:
            continue
        if published is not None and key not in published:
            continue
        label = (labels['nav'] if key == 'research' else labels['market'] if key == 'market'
                 else CLAUDE_LOCALES[language]['daily'] if key == 'claude'
                 else DAILY_LOCALES[language]['daily'])
        current = ' aria-current="page"' if key == series else ''
        nav_language = path_language if key == series else language if key in multilingual_series else None
        navigation += f'<a href="{prefix}{page_path(key, language=nav_language)}"{current}>{e(label)}</a>'
    language_links = ''
    if len(config.get('languages', ['en'])) > 1:
        links = ''.join(f'<a href="{prefix}{page_path(series, issue["issue_date"] if archived and issue else None, lang)}" '
                        f'lang="{lang}" hreflang="{lang}"'
                        + (' aria-current="page"' if lang == language else '')
                        + f'>{e(LANGUAGES[lang])}</a>' for lang in config['languages'])
        language_links = f'<div class="languages" aria-label="{e(labels["language"])}">{e(labels["language"])}: {links}</div>'
    breadth = (market_breadth_view.panel(language) + credit_regime.panel(language)
               + macro_pressure_view.panel(language)
               if series == "market" and not archived else "")
    return (f'<!DOCTYPE html><html lang="{language}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>InvestorAce · {e(title)}</title><meta name="description" '
            f'content="{e(labels["description"], quote=True)}">'
            f'<style>{CSS}</style></head><body><main><nav aria-label="{e(labels["navigation"])}">'
            f'<strong>InvestorAce</strong><a href="{prefix}{i18n.homepage(language)}">{e(labels["scoreboard"])}</a>'
            f'{navigation}</nav><header><div class="eyebrow">{e(labels["eyebrow"])}</div>'
            f'<h1>{e(labels["heading"])}</h1><p>{e(labels["description"])}</p>'
            f'<div class="topics">{topics}</div>{language_links}</header>{breadth}<div class="layout"><section '
            f'aria-label="{e(labels["edition"])}">{content}</section><aside><h2>{e(labels["schedule"])}</h2>'
            f'<p>{e(config.get("schedule_labels", {}).get(language, config["schedule_label"]))}</p>'
            f'<h2>{e(labels["past"])}</h2><ul>{archive}</ul>'
            f'<p>{e(labels["policy"])}</p></aside></div><footer>{e(labels["footer"])}</footer></main></body></html>')


def split_earnings_calendar(html):
    """(main page without the calendar template, calendar page or None)."""
    match = re.search(r'<template id="earnings-calendar-page">(.*?)</template>', html, re.DOTALL)
    if not match:
        return html, None
    from earnings_view import CSS as EARNINGS_CSS
    from war_scenario import shell
    page = shell('Earnings calendar', '<style>' + EARNINGS_CSS + '</style>'
                 + '<p><a href="index.html">← Scoreboard</a></p>' + match.group(1))
    return html[:match.start()] + html[match.end():], page


def add_research_link(html, include_daily=False, include_claude=False, include_scanner=False,
                      include_comparison=False, include_enagas=False, include_paper=False, include_war=False,
                      include_crash=False, include_market=True, include_research=True, include_trade=False,
                      include_backtest=False, include_earnings=False, include_stress=False, include_codex=False,
                      include_swing_experiments=False, include_long_short=False, include_desk=False, include_report=False, include_crash_study=False,
                      include_index_leaders=False, include_heat_leaders=False, include_valuation_map=False,
                      include_global_insider=False):
    match = re.search(r'<body\b[^>]*>', html, re.IGNORECASE)
    if not match or not re.search(r'</html\s*>', html, re.IGNORECASE):
        raise ValueError('Scoreboard must be a complete HTML document')
    daily_link = ('<a href="daily.html" style="color:#c1d98b;font-weight:700">Daily briefing ↗</a>'
                  if include_daily else '')
    daily_link += ('<a href="claude-daily.html" style="color:#c1d98b;font-weight:700">Claude daily ↗</a>'
                   if include_claude else '')
    scanner_link = ('<a href="scanner.html" style="color:#c1d98b;font-weight:700">Stock scanner ↗</a>'
                    '<a href="crash-risk.html" style="color:#c1d98b;font-weight:700">Crash risk ↗</a>'
                    '<a href="ladder.html" style="color:#c1d98b;font-weight:700">Ladder ↗</a>'
                    '<a href="chart-scan.html" style="color:#c1d98b;font-weight:700">Chart scan ↗</a>'
                    if include_scanner else '')
    comparison_link = ('<a href="compare.html" style="color:#c1d98b;font-weight:700">Compare stocks ↗</a>'
                       if include_comparison else '')
    enagas_link = ('<a href="enagas.html" style="color:#c1d98b;font-weight:700">Enagás DCF ↗</a>'
                   if include_enagas else '')
    paper_link = ('<a href="paper-test.html" style="color:#c1d98b;font-weight:700">Paper test ↗</a>'
                  if include_paper else '')
    trade_link = ('<a href="trade.html" style="color:#c1d98b;font-weight:700">Active trading ↗</a>'
                  if include_trade else '')
    if include_codex:
        trade_link += '<a href="codex-trading.html" style="color:#c1d98b;font-weight:700">Codex active trading ↗</a>'
    if include_report:
        trade_link = ('<a href="informe-diario.html" style="color:#c1d98b;font-weight:700">Informe diario ↗</a>'
                      '<a href="estado.html" style="color:#c1d98b;font-weight:700">Estado de los datos ↗</a>') + trade_link
    if include_desk:
        trade_link += '<a href="trading-compare.html" style="color:#c1d98b;font-weight:700">Trading comparison ↗</a>'
        trade_link += '<a href="index-paper.html" style="color:#c1d98b;font-weight:700">Index ETF long/short ↗</a>'
    if include_long_short:
        trade_link += '<a href="codex-long-short.html" style="color:#c1d98b;font-weight:700">Codex long/short test ↗</a>'
    backtest_link = ('<a href="backtest.html" style="color:#c1d98b;font-weight:700">Backtest ↗</a>'
                     if include_backtest else '')
    backtest_link += ('<a href="earnings.html" style="color:#c1d98b;font-weight:700">Earnings reports ↗</a>'
                      if include_earnings else '')
    backtest_link += ('<a href="stress-scenarios.html" style="color:#c1d98b;font-weight:700">Stress scenarios ↗</a>'
                      if include_stress else '')
    if include_crash_study:
        backtest_link += '<a href="crash-study.html" style="color:#c1d98b;font-weight:700">Drawdowns &amp; rebounds ↗</a>'
    if include_swing_experiments:
        backtest_link += '<a href="swing-experiments.html" style="color:#c1d98b;font-weight:700">Swing experiments ↗</a>'
    if include_desk:
        backtest_link += '<a href="markov-experiments.html">Markov experiments ↗</a>'
        backtest_link += '<a href="technical-scan.html" style="color:#c1d98b;font-weight:700">Technical scan ↗</a>'
    war_link = ('<a href="war-scenarios.html" style="color:#c1d98b;font-weight:700">War scenarios ↗</a>'
                if include_war else '')
    crash_link = ('<a href="crash-monitor.html" style="color:#c1d98b;font-weight:700">Crash monitor ↗</a>'
                  if include_crash else '')
    leaders_link = ('<a href="index-leaders.html" style="color:#f5d000;font-weight:700">Panic &amp; index leaders ↗</a>'
                    if include_index_leaders else '')
    if include_valuation_map:
        leaders_link += '<a href="valuation-map.html" style="color:#c1d98b;font-weight:700">Valuation map ↗</a>'
    if include_global_insider:
        leaders_link += '<a href="global-insider.html" style="color:#c1d98b;font-weight:700">Global insider disclosures ↗</a>'
    if include_heat_leaders:
        crash_link += '<a href="heat-leaders.html" style="color:#ff95c8;font-weight:700">Pánico y euforia · Codex ↗</a>'
    if include_crash:
        crash_link += '<a href="correction_study/index.html">Atlas de correcciones ↗</a>'
    market_link = ('<a href="market.html" style="color:#c1d98b;font-weight:700">Montagsbriefing ↗</a>'
                   if include_market else '')
    research_link = ('<a href="research.html" style="color:#c1d98b;font-weight:700">Friday research ↗</a>'
                     if include_research else '')
    nav = ('<nav id="investorace-research-nav" aria-label="Research" '
           'style="margin:0 0 22px;padding:12px 16px;border:1px solid #2a3040;'
           'border-radius:10px;background:#141821;display:flex;gap:16px;flex-wrap:wrap">'
           + leaders_link + paper_link + trade_link + backtest_link + war_link + crash_link + scanner_link + comparison_link + enagas_link + daily_link
           + market_link + research_link + '</nav>')
    # Upgrade the old one-link navigation too; repeated builds stay idempotent.
    pattern = r'<nav\b[^>]*\bid=["\']investorace-research-nav["\'][^>]*>.*?</nav>'
    updated, count = re.subn(pattern, lambda _: nav, html, count=1, flags=re.IGNORECASE | re.DOTALL)
    if count:
        return updated
    return html[:match.end()] + nav + html[match.end():]


def earnings_index(folder):
    """earnings.html: every report and card in earnings/, grouped by stock, each with its downloads."""
    from html import escape
    from war_scenario import shell
    import stock_files
    folder = Path(folder)
    found = stock_files.items(folder)
    if not found:
        return []
    # Owner request (24 Dec 2026): scorecards first, closest to their Buy line first; the newest card
    # per stock is ranked, everything else keeps the alphabetical order below.
    ranked, seen = [], set()
    quotes = stock_files.latest_quotes(folder.parent / 'history' / 'runs')
    for item in found:                                   # newest first
        ticker = item['tickers'][0] if len(item['tickers']) == 1 else None
        if item['kind'] != 'Scorecard' or not ticker or ticker in seen or '-es-' in item['stem']:
            continue
        gap = stock_files.buy_gap(ticker, folder.parent / 'scorecards', quotes.get(ticker))
        if gap:
            seen.add(ticker)
            ranked.append((gap['ratio'], ticker, item, gap))
    ranked.sort(key=lambda r: (r[0], r[1]))
    first = {id(r[2]) for r in ranked}
    rest = sorted((i for i in found if id(i) not in first),
                  key=lambda i: (i['tickers'][0] if i['tickers'] else '', i['stem']))
    order = [(r[2], r[3]) for r in ranked] + [(i, None) for i in rest]
    rows = []
    for item, gap in order:
        name, detail = item['stem'], ''
        if 'html' in item['formats']:
            text = (folder / item['formats']['html']).read_text(encoding='utf-8')
            title = re.search(r'<title>(.*?)</title>', text, re.IGNORECASE | re.DOTALL)
            note = re.search(r'<div class="sub">(.*?)</div>', text, re.DOTALL)
            name = re.sub(r'\s+', ' ', title.group(1)).strip() if title else name
            detail = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', note.group(1))).strip() if note else ''
        else:
            name = ' / '.join(item['tickers']) + ' · ' + item['kind'] + (' · ' + item['date'] if item['date'] else '')
        # Cards show as images on the page; lazy loading keeps the ~46 MB of PNGs off the first load (10 Dec 2026).
        png = item['formats'].get('png')
        thumb = ('<a href="earnings/' + escape(png, quote=True) + '" style="display:block;margin-top:10px">'
                 '<img src="earnings/' + escape(png, quote=True) + '" loading="lazy" decoding="async" alt="'
                 + escape(re.sub(r'<[^>]+>', '', name), quote=True) + '" style="max-width:min(100%,360px);'
                 'height:auto;border:1px solid #2a3040;border-radius:6px"></a>') if png else ''
        gap_line = ''
        if gap:
            diff = (gap['ratio'] - 1) * 100
            where = ('%.1f%% below Buy' % -diff) if diff < 0 else ('at Buy' if diff == 0 else '%.1f%% above Buy' % diff)
            gap_line = ('<div style="color:%s;font-weight:700;margin:4px 0" data-buy-gap="%.4f">'
                        'Price %s%s vs Buy ≤ %s%s · %s (%s)</div>'
                        % ('#7fd6a4' if diff <= 0 else '#e6c27a', gap['ratio'], gap['currency'] + ' ' if gap['currency'] else '',
                           f"{gap['price']:,.2f}", gap['currency'] + ' ' if gap['currency'] else '', f"{gap['buy']:,.2f}", where,
                           escape('quote ' + gap['asof']) if gap['live'] else 'card date'))
        rows.append('<div style="padding:14px 0;border-bottom:1px solid #2a3040" data-stock="'
                    + escape(' '.join(item['tickers']), quote=True) + f'"><strong>{name}</strong>' + gap_line +
                    f'<div style="color:#9aa3b5;margin:4px 0 6px">{detail}</div>'
                    + stock_files.link_list(item) + thumb + '</div>')
    body = ('<h1>Earnings reports and cards</h1><div class="note">Scorecards come first, ordered by how close '
            'the price is to the card\'s Buy line (below Buy first). Stocks in the universe use the latest model-build '
            'quote; the others use the price on the card, as of its date. All other reports follow, grouped by stock. PDF and PNG links download the file. Figures come from the sources named on each page; '
            'the InvestorAce label shown there is the automatic model label of that day, not an approved '
            'purchase recommendation.</div>' + ''.join(rows))
    return [(Path('earnings.html'), shell('Earnings reports', body))]


def market_redirects(config, market_issues, research_issues):
    """Preserve links to migrated editions without listing them in Friday's feed."""
    stamps = config.get('legacy_research_dates', [])
    if not isinstance(stamps, list) or any(not isinstance(s, str) for s in stamps):
        raise ValueError('legacy_research_dates must be a list of ISO dates')
    if len(set(stamps)) != len(stamps):
        raise ValueError('Duplicate legacy research date')
    market_dates = {x['issue_date'] for x in market_issues}
    research_dates = {x['issue_date'] for x in research_issues}
    pages = []
    for stamp in stamps:
        date.fromisoformat(stamp)
        if stamp not in market_dates or stamp in research_dates:
            raise ValueError('Legacy redirect must refer only to a market edition')
        target = f'../market/{stamp}.html'
        page = ('<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">'
                f'<meta http-equiv="refresh" content="0;url={target}">'
                f'<link rel="canonical" href="{target}">'
                '<title>InvestorAce · Montagsbriefing</title></head><body>'
                f'<p>Diese Ausgabe gehört zum <a href="{target}">Montagsbriefing</a>.</p>'
                '</body></html>')
        pages.append((Path('research') / f'{stamp}.html', page))
    return pages


def build_site(root, output, require_committed=False, *, refresh_paper=False):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output == root or output in (root / 'history', root / 'weekly-research',
                                   root / 'market-briefings', root / 'daily-briefings',
                                   root / 'claude-briefings'):
        raise ValueError('Use a separate site output directory')
    config, issues = load_research(root / 'weekly-research')
    collections = [('research', config, issues)]
    market_folder = root / 'market-briefings'
    if market_folder.exists():
        market_config, market_issues = load_research(market_folder)
        collections.append(('market', market_config, market_issues))
    for series in DAILY_SERIES:
        folder = root / SERIES[series]['folder']
        if folder.exists():
            series_config, series_issues = load_research(folder)
            validate_daily(series_config, series_issues, DAILY_WORD_LIMIT[series])
            collections.append((series, series_config, series_issues))
    published = {series for series, cfg, found in collections if not retired(cfg, found)}
    pointer = root / 'history' / '_current.json'
    committed_build = None
    if pointer.exists() or require_committed:
        from evidence import current_build
        committed_build = current_build(root / 'history')
        report = committed_build['report_path']
    else:
        report = root / 'index.html'
        print('Using the legacy scoreboard; no paired generation exists yet.')
    from enagas_valuation import site_pages as enagas_pages
    enagas_review_pages = enagas_pages(root, build=committed_build)
    paper_pages, war_pages, crash_pages, trade_pages, backtest_pages, stress_pages = [], [], [], [], [], []
    codex, experiment_pages, long_short_pages, desk_pages, report_pages = [], [], [], [], []
    crash_pages_ = leaders_pages = valuation_pages = insider_pages = []
    if committed_build is not None:
        from paper_portfolio import site_pages as paper_site_pages
        from war_scenario import site_pages as war_site_pages
        from crash_monitor import site_pages as crash_site_pages
        paper_pages = paper_site_pages(root, committed_build)
        war_pages = war_site_pages(root, committed_build)
        crash_pages = crash_site_pages(root, committed_build)
        from active_trading import site_pages as trade_site_pages
        from codex_trading import site_pages as codex_pages
        trade_pages = trade_site_pages(root, committed_build)
        codex = codex_pages(root, committed_build)
        from backtest import site_pages as backtest_site_pages
        backtest_pages = backtest_site_pages(root)
        from stress_scenarios import site_pages as stress_site_pages
        stress_pages = stress_site_pages(root, committed_build)
        from swing_experiments import site_pages as swing_experiment_pages
        experiment_pages = swing_experiment_pages(root)
        from long_short_lab import site_pages as long_short_site_pages
        long_short_pages = long_short_site_pages(root, committed_build)
        from trading_desk import site_pages as desk_site_pages
        desk_pages = desk_site_pages(root, committed_build)
        from markov_experiments import site_pages as markov_pages
        desk_pages += markov_pages(root, committed_build)
        from crash_study import site_pages as crash_study_pages
        crash_pages_ = list(crash_study_pages(root))
        report_pages = list(crash_pages_)
        from daily_report import site_pages as report_site_pages
        report_pages += report_site_pages(root, committed_build)
        from index_leaders import site_pages as leaders_site_pages
        leaders_pages = list(leaders_site_pages(root))
        report_pages += leaders_pages
        from valuation_map import site_pages as valuation_site_pages
        valuation_pages = list(valuation_site_pages(root))
        report_pages += valuation_pages
        from global_insider_scan import site_pages as insider_site_pages
        insider_pages = list(insider_site_pages(root))
        report_pages += insider_pages
    panic = PanicPanel.build(root, refresh=refresh_paper)
    report_pages = [(name, panic.embed(page, 'en', leader_page=True) if str(name) == 'index-leaders.html' else page)
                    for name, page in report_pages]
    heat_pages = list(panic.assets())
    scoreboard = add_research_link(report.read_text(encoding='utf-8'), include_daily='daily' in published,
                                   include_claude='claude' in published, include_scanner=committed_build is not None,
                                   include_comparison=committed_build is not None,
                                   include_enagas=bool(enagas_review_pages),
                                   include_paper=bool(paper_pages), include_war=bool(war_pages),
                                   include_crash=bool(crash_pages), include_market='market' in published,
                                   include_research='research' in published, include_trade=bool(trade_pages),
                                   include_backtest=bool(backtest_pages), include_codex=bool(codex),
                                   include_earnings=bool(earnings_index(root / 'earnings')),
                                   include_stress=bool(stress_pages), include_swing_experiments=bool(experiment_pages),
                                   include_long_short=bool(long_short_pages), include_desk=bool(desk_pages), include_report=bool(report_pages), include_crash_study=bool(crash_pages_),
                                   include_index_leaders=bool(leaders_pages),
                                   include_valuation_map=bool(valuation_pages),
                                   include_global_insider=bool(insider_pages))
    # The earnings calendar travels in the report as a <template> and is published as its own page (1 Dec 2026).
    scoreboard, calendar = split_earnings_calendar(scoreboard)
    if calendar:
        report_pages.append((Path('earnings-calendar.html'), calendar))
    # Translate the verified canonical report; never re-fetch or recalculate it.
    # Prepare every variant before replacing any previously published page.
    round2_panels = {}
    round2_data = dict(paper_pages).get(Path('paper-round2.json'))
    if round2_data is not None:
        assets = Path(__file__).parent / 'codex_heat'
        process = subprocess.run(['node', str(assets / 'round2-panel.js')], input=round2_data,
                                 text=True, capture_output=True, check=True)
        round2_panels = json.loads(process.stdout)
        paper_pages.append((Path('round2.css'), (assets / 'round2.css').read_text()))
    round3_panels = {}
    round3_data = dict(paper_pages).get(Path('paper-round3.json'))
    if round3_data is not None:
        round3_panels = json.loads(round3_data)
        paper_pages.append((Path('round3.css'), (Path(__file__).parent / 'codex_heat' / 'round3.css').read_text()))
    alert_data = Path(__file__).parent / 'volume-alert' / 'latest.json'
    alert_panels = volume_alert_view.panels(json.loads(alert_data.read_text(encoding='utf-8'))) if alert_data.is_file() else {}
    if alert_panels:
        paper_pages.append((Path('volume-alert.css'), (Path(__file__).parent / 'codex_heat' / 'volume-alert.css').read_text()))
    radar_dir = Path(__file__).parent / 'low_radar'
    record = (committed_build or {}).get('record', {})
    inputs = record.get('_evidence', {}).get('inputs', {})
    if any('low_radar_quote' in row for row in inputs.values()):
        radar_json = json.dumps(radar_snapshot(record), allow_nan=False)
    else:
        # Legacy builds predate the range fields. Keep the seed's own timestamp.
        radar_json = (radar_dir / 'seed.json').read_text()
    radar_panels = json.loads(subprocess.run(
        ['node', str(radar_dir / 'radar.js')], input=radar_json, text=True,
        capture_output=True, check=True).stdout)
    scoreboards = []
    for language in ('en', 'de', 'es'):
        localized = (i18n.localize(scoreboard, language)
                     .replace('href="correction_study/index.html">Atlas de correcciones',
                              'href="correction_study/en.html">US corrections atlas' if language == 'en'
                              else 'href="correction_study/index.html">Atlas de correcciones')
                     .replace('href="swing-experiments.html"', f'href="swing-experiments.{language}.html"'
                              if language != 'en' else 'href="swing-experiments.html"'))
        # Mount a native observational card after the scoreboard research navigation.
        localized = market_breadth_view.embed_scoreboard(localized, language)
        # Weekly macro lights (owner's request, 23 Dec 2026): inserted after the nav, so it sits above the breadth card.
        localized = macro_lights_view.embed(localized, language)
        # V6/V7 paper bot as a big homepage tab (owner's request, 24 Dec 2026).
        localized = trend_bot_view.embed(localized, language)
        # Congress trade tracker as the first big tab: the owner's top priority (24 Dec 2026).
        localized = congress_view.embed(localized, language)
        scoreboards.append((Path(i18n.homepage(language)), panic.embed(localized, language, round2_html=round2_panels.get(language), radar_html=radar_panels[language],
                                                                       round3_html=round3_panels.get(language),
                                                                       alert_html=alert_panels.get(language))))
    # Validate all content before creating an uploadable site.
    pages = list(enagas_review_pages) + paper_pages + war_pages + crash_pages + trade_pages + backtest_pages
    pages += [(Path('low-radar.json'), radar_json), (Path('low-radar.css'), (radar_dir / 'radar.css').read_text())]
    pages += heat_pages
    pages.extend(credit_regime.pages(refresh=os.getenv('GITHUB_ACTIONS') == 'true'))
    pages.extend(macro_pressure_view.pages())
    pages.extend(trend_bot_view.pages())
    pages.extend(congress_view.pages())
    pages.append((Path('market-breadth.js'), (Path(__file__).parent / 'market-breadth.js').read_text(encoding='utf-8')))
    pages += stress_pages + codex + experiment_pages + long_short_pages + desk_pages + report_pages
    atlas = Path(__file__).parent / 'correction_study'
    pages.extend((Path('correction_study') / name, (atlas / name).read_bytes())
                 for name in ('index.html', 'en.html', 'results.json', 'rebounds.json', 'index-paths.json', 'index-paths.png'))
    pages += earnings_index(root / 'earnings')
    # Prepare dated earnings artifacts before replacing any published page.
    earnings = root / 'earnings'
    if earnings.is_dir():
        pages.extend((Path('earnings') / path.name, path.read_bytes())
                     for path in sorted(earnings.iterdir())
                     if path.is_file() and path.suffix in ('.html', '.pdf', '.json', '.png'))
    # EPS (TTM) vs. price charts from eps-history/ (weekly eps-history.yml); display only.
    import eps_history
    pages.extend(eps_history.site_pages(root, committed_build))
    if committed_build is not None:
        from market_scanner import site_pages
        pages.extend(site_pages(root, committed_build))
        # Universe by Weinstein sub-stage and crash risk from risk-view/ (weekly risk-view.yml); display only.
        import risk_view
        pages.extend((Path(path), page) for path, page in risk_view.site_pages(root, committed_build))
        import ladder_view                            # buy levels by volatility (weekly risk-view.yml); display only
        pages.extend((Path(path), page) for path, page in ladder_view.site_pages(root, committed_build))
        import chart_scan_view                        # chart patterns; chart_scan_data.py adds the candles; display only
        pages.extend((Path(path), page) for path, page in chart_scan_view.site_pages())
        from stock_compare import site_pages as comparison_pages
        pages.extend(comparison_pages(root, committed_build))
    multilingual_series = {series for series, cfg, _ in collections
                           if len(cfg.get('languages', ['en'])) > 1}
    for series, series_config, series_issues in collections:
        if series not in published:
            continue
        languages = (series_config.get('languages', ['en']) if series == 'research'
                     else [None] + series_config.get('languages', []))
        for language in languages:
            latest = render_page(series_issues[0] if series_issues else None,
                                 series_issues, series_config, series=series, language=language,
                                 multilingual_series=multilingual_series, published=published)
            path = page_path(series, language=language)
            pages.append((Path(path), latest))
            pages.extend((Path(page_path(series, x['issue_date'], language)),
                          render_page(x, series_issues, series_config, archived=True,
                                      series=series, language=language,
                                      multilingual_series=multilingual_series, published=published))
                          for x in series_issues)
    if market_folder.exists() and 'market' in published:
        pages.extend(market_redirects(market_config, market_issues, issues))
    output.mkdir(parents=True, exist_ok=True)
    from brand import mark_page                       # InvestorAce™ on every visible mention (owner, 22 Dec 2026)
    for path, page in scoreboards + pages:
        page = mark_page(path, page)
        (atomic_bytes if isinstance(page, bytes) else atomic_text)(output / path, page)
    if (root / 'tickers.js').exists():
        shutil.copyfile(root / 'tickers.js', output / 'tickers.js')
    count = sum(len(x[2]) for x in collections)
    print(f'Built briefing pages: {count} edition(s) in {len(collections)} series, output {output}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, default=Path('public'))
    parser.add_argument('--require-committed-report', action='store_true')
    args = parser.parse_args()
    build_site(args.root, args.output, args.require_committed_report, refresh_paper=os.getenv('GITHUB_ACTIONS') == 'true')


if __name__ == '__main__':
    main()
