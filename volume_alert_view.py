"""The daily alert in three languages (owner, 28 Dec 2026), from the data of volume_day_alert.py: the orange tab of the
dashboard (panels) and the GitHub comment and file of the day (markdown: Spanish open, German and English folded).
Standard library only: some workflows that build the site have no numpy. Display only: the lists, limits and figures are those of the alert."""
from html import escape

CROWDED = 1.5                 # median volume ratio from which a session says little about one stock
LOW, HIGH = 2.0, 3.0          # volume_day_study.py
OVERSOLD, OVERBOUGHT = 30.0, 70.0      # volume_day_direction_study.py
GROUPS = ('spx', 'nyse')      # S&P 500 members on any exchange; other NYSE companies

ROWS = 25
NAMES = {'es': 'Español', 'de': 'Deutsch', 'en': 'English'}
WORDS = {
    'en': dict(title='Daily alert', sub='Overbought stocks and heavy buying and selling at the close of {day}. {n} stocks read.',
               over='Overbought', overs='RSI 70 or more and up 2σ or more', buy='Heavy buying', sell='Heavy selling',
               vol='volume 2× or more, closed {way}', up='up', down='down', nyse='NYSE, outside the S&P 500', none='None.',
               head=('Stock', 'Day', 'Volume', 'Size', 'RSI', 'Stage', 'Note'), more='{k} of {n} shown.',
               full='Full list', notes={'over': 'overbought', 'under': 'oversold', 'big': 'above 3×'}, unknown='unknown',
               crowd='The median stock traded {x}× its normal volume (expiry or index day): 2× says little about one stock today.',
               read='How to read it.', body='Backtests 2000–2026, 10 sessions, against the other stocks: overbought {over}; buying '
               '2–3× {buy}; buying above 3× {buy3}; selling 2–3× in the S&P 500 {sell}, before costs. The NYSE was not measured '
               'on its own. Size = the day in standard deviations of the 60 days before. Sorted by money traded.',
               only='Information, not an order. The model score does not change.'),
    'de': dict(title='Tagesalarm', sub='Überkaufte Aktien, starke Käufe und Verkäufe zum Schluss am {day}. {n} Aktien gelesen.',
               over='Überkauft', overs='RSI ab 70 und Anstieg ab 2σ', buy='Starke Käufe', sell='Starke Verkäufe',
               vol='Volumen ab 2×, Schluss {way}', up='im Plus', down='im Minus', nyse='NYSE, außerhalb des S&P 500', none='Keine.',
               head=('Aktie', 'Tag', 'Volumen', 'Größe', 'RSI', 'Phase', 'Hinweis'), more='{k} von {n} gezeigt.',
               full='Ganze Liste', notes={'over': 'überkauft', 'under': 'überverkauft', 'big': 'über 3×'}, unknown='unbekannt',
               crowd='Die mittlere Aktie handelte das {x}-Fache ihres normalen Volumens (Verfall oder Index): 2× sagt heute wenig.',
               read='So liest man es.', body='Backtests 2000–2026, 10 Sitzungen, gegen die übrigen Aktien: überkauft {over}; Käufe 2–3× '
               '{buy}; Käufe über 3× {buy3}; Verkäufe 2–3× im S&P 500 {sell}, vor Kosten. Die NYSE wurde nicht einzeln gemessen. '
               'Größe = Tagesbewegung in Standardabweichungen der 60 Tage davor. Sortiert nach gehandeltem Geld.',
               only='Information, keine Order. Die Modellnote ändert sich nicht.'),
    'es': dict(title='Alerta diaria', sub='Sobrecompra, compra fuerte y venta fuerte al cierre del {day}. {n} acciones leídas.',
               over='Sobrecompra', overs='RSI de 70 o más y subida de 2σ o más', buy='Compra fuerte', sell='Venta fuerte',
               vol='volumen de 2× o más, cierre {way}', up='al alza', down='a la baja', nyse='NYSE, fuera del S&P 500', none='Ninguna.',
               head=('Acción', 'Día', 'Volumen', 'Tamaño', 'RSI', 'Etapa', 'Nota'), more='Se muestran {k} de {n}.',
               full='Lista completa', notes={'over': 'sobrecompra', 'under': 'sobreventa', 'big': 'más de 3×'},
               unknown='no determinable',
               crowd='La acción mediana negoció {x}× su volumen normal (vencimientos o índices): hoy el 2× dice poco de cada acción.',
               read='Cómo leerlo.', body='Backtests 2000–2026, 10 sesiones, frente a las demás acciones: sobrecompra {over}; compra 2–3× '
               '{buy}; compra de más de 3× {buy3}; venta 2–3× en el S&P 500 {sell}, antes de costes. El NYSE no se midió por '
               'separado. Tamaño = movimiento del día en desviaciones típicas de los 60 días anteriores. Por dinero negociado.',
               only='Información, no una orden. La nota del modelo no cambia.'),
}
MONTHS = {'en': 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec', 'de': 'Jan. Feb. März Apr. Mai Juni Juli Aug. Sep. Okt. Nov. Dez.',
          'es': 'ene feb mar abr may jun jul ago sep oct nov dic'}
ICONS = {'over': '⚠️', 'buy': '🟢', 'sell': '🔴'}
FILES = 'https://github.com/Usubillaga/InvestorAce/blob/main/volume-alert/'


def number(x, lang, d=1):
    t = f'{abs(x):,.{d}f}'
    return t if lang == 'en' else t.replace(',', '_').replace('.', ',').replace('_', '.')


def signed(x, lang, unit='', d=1):
    return '—' if x is None else ('+' if x > 0 else '−' if x < 0 else '') + number(x, lang, d) + unit


def percent(x, lang, d=1):
    return signed(None if x is None else x * 100, lang, '%' if lang == 'en' else '\u00a0%', d)


def date_text(s, lang):
    month, day = MONTHS[lang].split()[int(s[5:7]) - 1], int(s[8:])
    return f'{month} {day}, {s[:4]}' if lang == 'en' else f'{day}. {month} {s[:4]}' if lang == 'de' else f'{day} {month} {s[:4]}'


def overbought(r):
    return r['sigma'] is not None and r['rsi'] is not None and r['sigma'] >= 2 and r['rsi'] >= OVERBOUGHT


def oversold(r):
    return r['sigma'] is not None and r['rsi'] is not None and r['sigma'] <= -2 and r['rsi'] <= OVERSOLD


def lists(rows):
    rows = sorted(rows, key=lambda r: -r['dollar'])
    out = {('over', None): [r for r in rows if overbought(r)]}
    for side, sign in (('buy', 1), ('sell', -1)):
        for g in GROUPS:
            out[side, g] = [r for r in rows if r['group'] == g and r['ratio'] >= LOW and sign * r['move'] > 0]
    return out


def cells(r, w, lang):
    notes = [w['notes'][k] for k, yes in (('over', overbought(r)), ('under', oversold(r)),
                                          ('big', r['ratio'] > HIGH and r['move'] > 0)) if yes]
    return (percent(r['move'], lang), number(r['ratio'], lang) + '×', signed(r['sigma'], lang, 'σ'),
            '—' if r['rsi'] is None else number(r['rsi'], lang, 0), str(r['stage'] or w['unknown']), ', '.join(notes))


def sections(d, w):
    """(title, condition, rows, kind) of the five lists."""
    q = lists(d['rows'])
    out = [(w['over'], w['overs'], q['over', None], 'over')]
    for side, way in (('buy', 'up'), ('sell', 'down')):
        out += [(f'{w[side]} · {place}', w['vol'].format(way=w[way]), q[side, g], side)
                for g, place in (('spx', 'S&P 500'), ('nyse', w['nyse']))]
    return out


def reading(d, w, lang):
    return w['body'].format(**{k: percent(x, lang, 2) for k, x in d['edges'].items()})


def crowded(d, w, lang):
    return w['crowd'].format(x=number(d['median_ratio'], lang)) if d['median_ratio'] >= CROWDED else ''


def markdown_part(d, lang, limit=None):
    w = WORDS[lang]
    parts = sections(d, w)
    L = [f'### InvestorAce™ · {w["title"]} · {date_text(d["asof"], lang)}', '',
         ' · '.join(f'{t} **{len(r)}**' for t, _, r, _ in parts), '']
    if crowded(d, w, lang):
        L += ['⚠️ ' + crowded(d, w, lang), '']
    for title, when, rows, kind in parts:
        L += [f'#### {ICONS[kind]} {title}', '']
        if not rows:
            L += [w['none'], '']
            continue
        L += [f'{when[0].upper()}{when[1:]}.', '', '| ' + ' | '.join(w['head']) + ' |', '|---|---:|---:|---:|---:|---:|---|']
        for r in rows[:limit]:
            name = r['name'].replace('|', ' ').replace('@', ' ').replace('<', ' ')[:28]
            L.append(f'| **{r["ticker"]}** {name} | ' + ' | '.join(cells(r, w, lang)) + ' |')
        if limit and len(rows) > limit:
            L += ['', w['more'].format(k=limit, n=len(rows))]
        L.append('')
    return '\n'.join(L + [f'**{w["read"]}** {reading(d, w, lang)}', '', w['only'], ''])


def markdown(d, limit=None, link=None):
    """All three languages: Spanish open, German and English folded."""
    out = []
    for lang, name in NAMES.items():
        text = markdown_part(d, lang, limit) + (f'\n[{WORDS[lang]["full"]}]({link})\n' if link else '')
        out.append(text if lang == 'es' else f'<details><summary><b>{name}</b></summary>\n\n{text}\n</details>\n')
    return '\n'.join(out)


def table(rows, w, lang):
    if not rows:
        return f'<p>{w["none"]}</p>'
    body = []
    for r in rows[:ROWS]:
        move, ratio, sigma, rsi, stage, note = cells(r, w, lang)
        body.append(f'<tr><th scope="row">{escape(r["ticker"])}<small>{escape(r["name"][:32])}</small></th>'
                    f'<td class="{"up" if r["move"] > 0 else "down"}">{move}</td><td>{ratio}</td><td>{sigma}</td>'
                    f'<td>{rsi}</td><td>{stage}</td><td class="l">{note}</td></tr>')
    head = ''.join(f'<th scope="col"{" class=l" if i in (0, 6) else ""}>{h}</th>' for i, h in enumerate(w['head']))
    more = f'<p class="va-note">{w["more"].format(k=ROWS, n=len(rows))}</p>' if len(rows) > ROWS else ''
    return f'<div class="va-scroll"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>{more}'


def panel(d, lang):
    w = WORDS[lang]
    parts = [(escape(t), when, r, 'va-' + kind) for t, when, r, kind in sections(d, w)]
    tiles = ''.join(f'<div class="{c}"><span>{t}</span><b>{len(r)}</b></div>' for t, _, r, c in parts)
    crowd = f'<p class="va-crowd">{crowded(d, w, lang)}</p>' if crowded(d, w, lang) else ''
    lists = ''.join(f'<details class="{c}"{" open" if r else ""}><summary>{t} ({len(r)})</summary>'
                    f'<p class="va-note">{s}</p>{table(r, w, lang)}</details>' for t, s, r, c in parts)
    return (f'<div class="va" lang="{lang}"><p class="va-note">InvestorAce™</p><h2>{w["title"]}</h2>'
            f'<p>{w["sub"].format(day=date_text(d["asof"], lang), n=number(d["stocks"], lang, 0))}</p>{crowd}'
            f'<div class="va-tiles">{tiles}</div>{lists}<p class="va-note"><b>{w["read"]}</b> '
            f'{escape(reading(d, w, lang))}</p><p class="va-note">{w["only"]} '
            f'<a href="{FILES}{d["asof"]}.md">{w["full"]} ↗</a></p></div>')


def panels(d):
    return {lang: panel(d, lang) for lang in WORDS}
