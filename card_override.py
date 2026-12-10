"""Scorecard label shown in place of the model label (owner decision, Dec 10, 2026; not tested).

A stock gets an override only when both hold:
  * scorecards/<TICKER>.json exists (the independent post-earnings scorecard), and
  * scanner_notes.json records an open major/critical objection for it.
The model score, band and opportunity signal are not recalculated; the view shows the
scorecard label first and keeps the model label visible as overruled.
"""
import json
from html import escape
from pathlib import Path

import assessment as ASSESSMENT

ROOT = Path(__file__).resolve().parent
CSS_CLASS = {'Strong Buy': 'p-sbuy', 'Buy': 'p-buy', 'Hold Positive': 'p-hpos',
             'Hold Negative': 'p-hneg', 'Sell': 'p-sell'}
NOTE = 'Scorecard label · owner decision, not tested'


def label(score):
    for floor, name in ((8.5, 'Strong Buy'), (7.0, 'Buy'), (5.5, 'Hold Positive'), (3.5, 'Hold Negative')):
        if score >= floor:
            return name
    return 'Sell'


def load(root=ROOT, notes=None):
    """{ticker: {label, score, objection}} for scorecards overruling an objected model label."""
    root = Path(root)
    if notes is None:
        path = root / 'scanner_notes.json'
        notes = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    entries = notes.get('entries', {}) if isinstance(notes, dict) else {}
    out = {}
    for path in sorted((root / 'scorecards').glob('*.json')):
        if path.name.count('.') != 1:  # skip translated facts files such as LYB.es.json
            continue
        try:
            card = json.loads(path.read_text(encoding='utf-8'))
            ticker, score = card['ticker'], float(card['score'])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        blocking = ASSESSMENT.material_objections((entries.get(ticker) or {}).get('objections'))
        if blocking and 0 <= score <= 10:
            out[ticker] = dict(label=label(score), score=score, objection=str(blocking[0].get('id') or ''))
    return out


def pill(override):
    return ('<span class="pill opportunity-label card-override ' + CSS_CLASS[override['label']] + '">'
            + escape(override['label']) + ' ' + format(override['score'], '.1f') + '</span>'
            + '<small class="opportunity-metrics">' + NOTE + '</small>')


def wrap_model(html):
    """Keep the model signal visible but marked as overruled by the scorecard."""
    return '<div class="card-overruled"><small>Model (overruled):</small> ' + html + '</div>'


CSS = """
.card-override{font-weight:700}
.card-overruled{margin-top:6px;opacity:.55}.card-overruled .opportunity-label{text-decoration:line-through}
"""
