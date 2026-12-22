"""The InvestorAce trademark sign on every visible mention (owner decision, 22 Dec 2026: the mark is not registered
yet, so the sign is ™, not ®; switch TM to '®' only once a registration is granted).

`mark(text)` adds the sign to visible mentions and leaves code alone: identifiers (InvestorAceAssessment), URLs and
paths (github.com/Usubillaga/InvestorAce, InvestorAce/1.0), file names (InvestorAce.json, investorace-x) and the
SEC User-Agent ("InvestorAce research bot ...") keep their exact spelling. It is idempotent.
"""
import re

TM = '\u2122'
NAME = 'InvestorAce' + TM
_UA = 'InvestorAce research bot'
_RE = re.compile(r'(?<![\w/.@\\-])InvestorAce(?![\w\u2122\u00ae/\\]|\.\w|-[a-z0-9_])')


def mark(text):
    """Add the sign to every visible 'InvestorAce' in text (HTML, JS, SVG or plain text)."""
    if 'InvestorAce' not in text:
        return text
    parts = text.split(_UA)
    return _UA.join(_RE.sub(NAME, p) for p in parts)


def mark_page(path, page):
    """mark() for a site file by extension; other files (images, PDFs, JSON data) pass unchanged."""
    suffix = str(path).rsplit('.', 1)[-1].lower()
    if suffix not in ('html', 'htm', 'js', 'svg', 'md', 'txt'):
        return page
    if isinstance(page, bytes):
        try:
            return mark(page.decode('utf-8')).encode('utf-8')
        except UnicodeDecodeError:
            return page
    return mark(page)
