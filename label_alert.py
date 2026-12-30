"""InvestorAce™ label alert (owner, 30 Dec 2026: "yes, prepare the daily notice", after Birkenstock's Buy of 10 December had only
been mentioned on the 30th). After every site build: which stocks gained or lost the Buy label, with price, limit and stage.

  gained   the label of the build is Buy or Strong Buy and the last known one was lower; told at once
  lost     the label is lower and the score is more than MARGIN under the limit (7 for Buy, 8.5 for Strong Buy). Within
           the margin the stock still counts as Buy, so one that swings around 7 is told once and not every day
           (Trade Desk changed 18 times by the end of 2026). A Strong Buy that becomes a Buy is not told.
  unknown  a build without a label (missing inputs) changes nothing: the last known label stays

MARGIN and DROP are the owner's notice settings, not tested. Information only: no label, score or order reads this.
Standard library only. Usage: python label_alert.py -> label-alert/state.json, label-alert/log.jsonl, label-message.txt;
python label_alert.py seed -> the state from every stored build, without a message.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = Path('label-alert')
MARGIN = 0.2                  # points under the limit before a lost label is told
DROP = -0.10                  # a price fall since the previous build from which the notice warns
RANK = {'Buy': 1, 'Strong Buy': 2}
FLOOR = {1: 7.0, 2: 8.5}
SIGN = {'USD': '$', 'EUR': '€', 'GBp': 'p', 'CAD': 'C$', 'HKD': 'HK$', 'JPY': '¥'}
SITE = 'https://usubillaga.github.io/InvestorAce/'
WORDS = {
    'es': dict(name='Español', title='Cambios de etiqueta', new='🟢 Ganan el «Buy»', gone='⚪ Pierden el «Buy»', none='Ninguna.',
               head=('Acción', 'Etiqueta', 'Nota', 'Precio', 'Límite de Buy', 'Etapa', 'Aviso'), since='Buy desde el {day} a {price}',
               drop='cae un {x} desde la construcción anterior: mira antes por qué', first='primera etiqueta', down='en caída',
               foot='«Buy» significa que el precio es bajo frente a los números de la empresa; no anuncia un rebote. En etapa 4 la acción sigue cayendo. Una acción que oscila cerca del límite se avisa una sola vez.',
               only='Información, no una orden.', site='Ver la web'),
    'de': dict(name='Deutsch', title='Geänderte Labels', new='🟢 Neu auf „Buy“', gone='⚪ Nicht mehr „Buy“', none='Keine.',
               head=('Aktie', 'Label', 'Note', 'Kurs', 'Buy-Grenze', 'Phase', 'Hinweis'), since='Buy seit {day} zu {price}',
               drop='fällt seit dem vorigen Build um {x}: erst den Grund ansehen', first='erstes Label', down='im Abstieg',
               foot='„Buy“ heißt, dass der Kurs gemessen an den Zahlen der Firma niedrig ist; es kündigt keine Erholung an. In Phase 4 fällt die Aktie noch. Eine Aktie, die um die Grenze schwankt, wird nur einmal gemeldet.',
               only='Information, keine Order.', site='Zur Seite'),
    'en': dict(name='English', title='Label changes', new='🟢 New Buy labels', gone='⚪ Buy label lost', none='None.',
               head=('Stock', 'Label', 'Score', 'Price', 'Buy limit', 'Stage', 'Note'), since='Buy since {day} at {price}',
               drop='down {x} since the previous build: read why first', first='first label', down='falling',
               foot='Buy means that the price is low against the company\'s figures; it does not announce a rebound. In stage 4 the stock is still falling. A stock that swings around the limit is told once.',
               only='Information, not an order.', site='Open the site'),
}


def read(record):
    """{ticker: (rank, label, score, price, Buy limit)} of the stocks with a label in one build."""
    out = {}
    for t, r in record.items():
        o = r.get('opportunity') if isinstance(r, dict) and not t.startswith('_') else None
        if isinstance(o, dict) and o.get('label'):
            out[t] = (RANK.get(o['label'], 0), o['label'], o.get('score'), r.get('price'),
                      (o.get('price_thresholds') or {}).get('buy'))
    return out


def step(state, run_id, record):
    """(new state, events): the state holds the told rank, its day and price, and the last price of every labelled stock."""
    day = f'{run_id[:4]}-{run_id[4:6]}-{run_id[6:8]}'
    stocks, events = dict(state.get('stocks', {})), []
    for t, (rank, label, score, price, limit) in sorted(read(record).items()):
        old = stocks.get(t)
        told = old['rank'] if old else 0
        near = rank < told and score is not None and score >= FLOOR[told] - MARGIN
        now = told if near else rank
        if now == told and old:
            stocks[t] = {**old, 'price': price or old['price']}
            continue
        stocks[t] = {'rank': now, 'day': day, 'at': price, 'price': price}
        if now > told or (told and not now):
            events.append({'ticker': t, 'kind': 'new' if now > told else 'gone', 'label': label, 'score': score, 'price': price,
                           'limit': limit, 'day': day, 'first': old is None, 'since': old['day'] if told else None,
                           'at': old['at'] if told else None,
                           'move': price / old['price'] - 1 if old and price and old['price'] else None})
    return {'run_id': run_id, 'stocks': stocks}, events


def num(x, lang, d=2):
    text = f'{x:,.{d}f}'
    return text if lang == 'en' else text.replace(',', '_').replace('.', ',').replace('_', '.')


def day_text(s, lang):
    return s if lang == 'en' else f'{int(s[8:])}.{int(s[5:7])}.{s[:4]}'


def money(x, cur, fx, lang):
    if x is None:
        return '–'
    text = f'{num(x, lang)} {SIGN.get(cur, cur or "")}'.strip()
    return text if cur == 'EUR' or not fx.get(cur) else f'{text} ({num(x / fx[cur], lang)} €)'


def part(events, facts, day, lang):
    w, rows, fx = WORDS[lang], facts.get('rows') or {}, facts.get('per_eur') or {}
    L = [f'### InvestorAce™ · {w["title"]} · {day_text(day, lang)}', '']
    for kind in ('new', 'gone'):
        some = [e for e in events if e['kind'] == kind]
        L += [f'#### {w[kind]} ({len(some)})', '']
        if not some:
            L += [w['none'], '']
            continue
        L += ['| ' + ' | '.join(w['head']) + ' |', '|---|---|---:|---:|---:|---|---|']
        for e in some:
            r = rows.get(e['ticker']) or {}
            cur, stage, notes = r.get('cur'), r.get('stage'), []
            if e['move'] is not None and e['move'] <= DROP:
                notes.append('⚠️ ' + w['drop'].format(x=num(-100 * e['move'], lang, 0) + ('%' if lang == 'en' else ' %')))
            if e['first']:
                notes.append(w['first'])
            if e['since']:
                notes.append(w['since'].format(day=day_text(e['since'], lang), price=money(e['at'], cur, fx, lang)))
            name = str(r.get('name') or '').replace('|', ' ').replace('@', ' ').replace('<', ' ')
            stage = '?' if not stage else f'4, {w["down"]}' if stage == 4 else str(stage)
            L.append(f'| **{e["ticker"]}** {"" if name == e["ticker"] else name[:28]} | {e["label"]} | '
                     f'{"–" if e["score"] is None else num(e["score"], lang, 1)} | {money(e["price"], cur, fx, lang)} | '
                     f'{money(e["limit"], cur, fx, lang)} | {stage} | {"; ".join(notes)} |')
        L.append('')
    return '\n'.join(L + [w['foot'], '', f'{w["only"]} [{w["site"]}]({SITE})', ''])


def message(events, facts, day):
    """Spanish open, German and English folded; '' without a change."""
    if not events:
        return ''
    return '\n'.join(part(events, facts, day, k) if k == 'es' else
                     f'<details><summary><b>{WORDS[k]["name"]}</b></summary>\n\n{part(events, facts, day, k)}\n</details>\n' for k in WORDS)


def load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return default


def save(root, state):
    (root / OUT).mkdir(exist_ok=True)
    (root / OUT / 'state.json').write_text(json.dumps(state, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def main(root=ROOT, seed=False):
    root, text = Path(root), ''
    path = root / 'label-message.txt'
    path.unlink(missing_ok=True)
    if seed:
        state = {}
        for f in sorted((root / 'history' / 'runs').glob('*.json')):
            state, _ = step(state, f.stem, load(f, {}))
        save(root, state)
        return print(f'{len(state["stocks"])} stocks, {sum(s["rank"] > 0 for s in state["stocks"].values())} with Buy')
    state = load(root / OUT / 'state.json', None)
    if state is None:
        raise SystemExit('label-alert/state.json is missing: run "python label_alert.py seed" once')
    from evidence import current_build
    build = current_build(root / 'history')
    run_id = build['manifest']['run_id']
    if run_id <= state['run_id']:
        return print('No new build.')
    state, events = step(state, run_id, build['record'])
    save(root, state)
    if events:
        with (root / OUT / 'log.jsonl').open('a', encoding='utf-8') as f:
            f.writelines(json.dumps({'run_id': run_id, **e}) + '\n' for e in events)
        text = message(events, load(root / 'backtests' / 'ladder_levels.json', {}), events[0]['day'])
        path.write_text(text, encoding='utf-8')
    print(text or 'No label change.')


if __name__ == '__main__':
    main(seed=sys.argv[1:] == ['seed'])
