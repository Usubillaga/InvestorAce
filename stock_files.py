"""Downloadable files per stock: every card, infographic and report in earnings/.

A file belongs to a stock through the start of its name (`lulu-scorecard-2026-12-08.png` -> LULU,
`CRM_FY27-Q3_earnings-infographic.pdf` -> CRM). Files that share a name and differ only in extension
are one item with several formats, so a card published as PNG + PDF + HTML is listed once.
"""
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

FOLDER = Path(__file__).with_name('earnings')
SCORECARDS = Path(__file__).with_name('scorecards')
FORMATS = ('html', 'pdf', 'png')
LABELS = {'html': 'Open', 'pdf': 'PDF', 'png': 'PNG'}
# Names that do not start with the ticker.
ALIASES = {'antero': ('AR',), 'viscofan': ('VIS',), 'jd-bidu': ('JD', 'BIDU')}
KINDS = (('scorecard', 'Scorecard'), ('snapshot', 'Snapshot'), ('resumen', 'Resumen (ES)'), ('zusammenfassung', 'Zusammenfassung (DE)'),
         ('scoreboard', 'Scoreboard'), ('deep-dive', 'Deep dive'), ('-call', 'Earnings call'),
         ('review', 'Review'), ('infographic', 'Earnings infographic'))


def _tickers(stem):
    low = stem.lower()
    for prefix, tickers in ALIASES.items():
        if low.startswith(prefix + '-') or low.startswith(prefix + '_'):
            return tickers
    head = re.split(r'[-_]', stem, maxsplit=1)[0]
    return (head.upper(),) if head else ()


def _kind(stem):
    low = stem.lower()
    for key, name in KINDS:
        if key in low:
            return name
    return 'Earnings report' if re.search(r'-q\d', low) else 'Report'


def _date(stem):
    found = re.search(r'(20\d\d-\d\d-\d\d)', stem)
    return found.group(1) if found else ''


def items(folder=FOLDER):
    """Every downloadable item: {stem, tickers, kind, date, formats: {ext: file name}}, newest first."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    grouped = {}
    for path in folder.iterdir():
        ext = path.suffix.lower().lstrip('.')
        if path.is_file() and ext in FORMATS:
            grouped.setdefault(path.stem, {})[ext] = path.name
    out = [dict(stem=stem, tickers=_tickers(stem), kind=_kind(stem), date=_date(stem), formats=formats)
           for stem, formats in grouped.items()]
    return sorted(out, key=lambda item: (item['date'], item['stem']), reverse=True)


def buy_gap(ticker, folder=SCORECARDS):
    """Card price against the card's Buy line: {price, buy, ratio, currency}, or None without a usable Buy.

    Uses the scorecard's own arithmetic (Base value less 20%, rounded down) and the price written on the
    card, so the ratio is as of the card's date, not a live quote."""
    import json
    import stock_scorecard
    path = Path(folder) / f'{ticker}.json'
    if not path.is_file():
        return None
    facts = json.loads(path.read_text(encoding='utf-8'))
    try:
        buy = stock_scorecard.valuation(facts['valuation'], facts['price'])['buy']
    except (KeyError, TypeError, ValueError, StopIteration):
        return None
    if buy <= 0 or not facts.get('price'):
        return None
    return dict(price=facts['price'], buy=buy, ratio=facts['price'] / buy, currency=facts.get('currency', ''))


def for_ticker(ticker, folder=FOLDER, catalogue=None):
    key = str(ticker).upper().replace(' ', '')
    return [item for item in (items(folder) if catalogue is None else catalogue)
            if key in {t.replace(' ', '') for t in item['tickers']}]


def link_list(item, prefix='earnings/'):
    """Open / PDF / PNG links; PDF and PNG carry `download` so they save instead of opening."""
    parts = []
    for ext in FORMATS:
        name = item['formats'].get(ext)
        if name:
            href = escape(prefix + quote(name), quote=True)
            extra = '' if ext == 'html' else f' download="{escape(name, quote=True)}"'
            parts.append(f'<a href="{href}"{extra}>{LABELS[ext]}</a>')
    return ' · '.join(parts)


def panel(ticker, folder=FOLDER, catalogue=None, prefix='earnings/'):
    """Download block for one stock's evaluation; empty when nothing was built for it."""
    found = for_ticker(ticker, folder, catalogue)
    eps = (Path(folder).parent / 'eps-history' / f'{str(ticker).upper()}.json').exists()
    if not found and not eps:
        return ''
    # kind and date in separate nodes so the kind is translated and the date stays as is
    rows = ''.join('<li><span>' + escape(item['kind']) + '</span>'
                   + (' <small>' + escape(item['date']) + '</small>' if item['date'] else '')
                   + ' · ' + link_list(item, prefix) + '</li>' for item in found)
    if eps:
        rows += ('<li><span>EPS (TTM) vs. price</span> · <a href="eps-charts/'
                 + escape(quote(str(ticker).upper()), quote=True) + '.svg">Open</a></li>')
    return ('<div class="opportunity-downloads" data-opportunity-field="downloads"><b>Cards and reports</b>'
            '<ul>' + rows + '</ul></div>')
