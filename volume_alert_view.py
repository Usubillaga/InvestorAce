"""The daily alert in three languages (owner, 28 Dec 2026), from the data of volume_day_alert.py: the orange tab of the
dashboard (panels) and the GitHub comment and file of the day (markdown: Spanish open, German and English folded).
Standard library only: some workflows that build the site have no numpy. Display only: the lists, limits and figures are those of the alert."""
from html import escape

CROWDED = 1.5                 # median volume ratio from which a session says little about one stock
LOW, HIGH = 2.0, 3.0          # volume_day_study.py
OVERSOLD, OVERBOUGHT = 30.0, 70.0      # volume_day_direction_study.py
GROUPS = ('spx', 'nyse')      # S&P 500 members on any exchange; other NYSE companies

ROWS = 25
VERSION = 2                   # 2: oversold stocks are recorded at any volume
NAMES = {'es': 'Español', 'de': 'Deutsch', 'en': 'English'}
WORDS = {
    'en': dict(title='Daily alert', sub='Overbought and oversold stocks, heavy buying and selling at the close of {day}. {n} stocks read.',
               over='Overbought', overs='RSI 70 or more and up 2σ or more',
               under='Oversold', unders='RSI 30 or less and down 2σ or more', wv='volume 2× or more', nv='volume below 2×',
               ev='What each case did in the backtest', evh=('Case', 'Range', 'All years', 'Since 2013', 'Passes'),
               evs='2000–2026, entry at the next open, 10 sessions, against the other stocks, before costs.',
               anyv='any volume', other='outside the S&P 500', yes='yes', no='no', warn='warning', old='Not recorded for this session.',
               buy='Heavy buying', sell='Heavy selling',
               vol='volume 2× or more, closed {way}', up='up', down='down', nyse='NYSE, outside the S&P 500', none='None.',
               head=('Stock', 'Day', 'Volume', 'Size', 'RSI', 'Stage', 'Note'), more='{k} of {n} shown.',
               full='Full list', notes={'over': 'overbought', 'under': 'oversold', 'big': 'above 3×'}, unknown='unknown',
               crowd='The median stock traded {x}× its normal volume (expiry or index day): 2× says little about one stock today.',
               read='How to read it.',
               body='Passes = the same sign before and since 2013 and t of at least 1.5. A warning = it did worse than the other stocks afterwards. '
                    'Outside the S&P 500 = NYSE and Nasdaq together. Size = the day in standard deviations of the 60 days before. Sorted by money traded.',
               only='Information, not an order. The model score does not change.'),
    'de': dict(title='Tagesalarm', sub='Überkaufte und überverkaufte Aktien, starke Käufe und Verkäufe zum Schluss am {day}. {n} Aktien gelesen.',
               over='Überkauft', overs='RSI ab 70 und Anstieg ab 2σ',
               under='Überverkauft', unders='RSI bis 30 und Rückgang ab 2σ', wv='Volumen ab 2×', nv='Volumen unter 2×',
               ev='Was jeder Fall im Backtest brachte', evh=('Fall', 'Bereich', 'Alle Jahre', 'Seit 2013', 'Bestanden'),
               evs='2000–2026, Einstieg zur nächsten Eröffnung, 10 Sitzungen, gegen die übrigen Aktien, vor Kosten.',
               anyv='jedes Volumen', other='außerhalb des S&P 500', yes='ja', no='nein', warn='Warnung', old='Für diese Sitzung nicht erfasst.',
               buy='Starke Käufe', sell='Starke Verkäufe',
               vol='Volumen ab 2×, Schluss {way}', up='im Plus', down='im Minus', nyse='NYSE, außerhalb des S&P 500', none='Keine.',
               head=('Aktie', 'Tag', 'Volumen', 'Größe', 'RSI', 'Phase', 'Hinweis'), more='{k} von {n} gezeigt.',
               full='Ganze Liste', notes={'over': 'überkauft', 'under': 'überverkauft', 'big': 'über 3×'}, unknown='unbekannt',
               crowd='Die mittlere Aktie handelte das {x}-Fache ihres normalen Volumens (Verfall oder Index): 2× sagt heute wenig.',
               read='So liest man es.',
               body='Bestanden = gleiches Vorzeichen vor und seit 2013 und t von mindestens 1,5. Warnung = danach schlechter als die übrigen Aktien. '
                    'Außerhalb des S&P 500 = NYSE und Nasdaq zusammen. Größe = Tagesbewegung in Standardabweichungen der 60 Tage davor. Sortiert nach gehandeltem Geld.',
               only='Information, keine Order. Die Modellnote ändert sich nicht.'),
    'es': dict(title='Alerta diaria', sub='Sobrecompra, sobreventa, compra fuerte y venta fuerte al cierre del {day}. {n} acciones leídas.',
               over='Sobrecompra', overs='RSI de 70 o más y subida de 2σ o más',
               under='Sobreventa', unders='RSI de 30 o menos y caída de 2σ o más', wv='volumen de 2× o más', nv='volumen menor de 2×',
               ev='Qué rindió cada caso en el backtest', evh=('Caso', 'Rango', 'Todos los años', 'Desde 2013', 'Aprueba'),
               evs='2000–2026, entrada en la apertura siguiente, 10 sesiones, frente a las demás acciones, antes de costes.',
               anyv='cualquier volumen', other='fuera del S&P 500', yes='sí', no='no', warn='aviso', old='No se registró en esta sesión.',
               buy='Compra fuerte', sell='Venta fuerte',
               vol='volumen de 2× o más, cierre {way}', up='al alza', down='a la baja', nyse='NYSE, fuera del S&P 500', none='Ninguna.',
               head=('Acción', 'Día', 'Volumen', 'Tamaño', 'RSI', 'Etapa', 'Nota'), more='Se muestran {k} de {n}.',
               full='Lista completa', notes={'over': 'sobrecompra', 'under': 'sobreventa', 'big': 'más de 3×'},
               unknown='no determinable',
               crowd='La acción mediana negoció {x}× su volumen normal (vencimientos o índices): hoy el 2× dice poco de cada acción.',
               read='Cómo leerlo.',
               body='Aprueba = mismo signo antes y después de 2013 y t de al menos 1,5. Aviso = después fue peor que las demás acciones. '
                    'Fuera del S&P 500 = NYSE y Nasdaq juntos. Tamaño = movimiento del día en desviaciones típicas de los 60 días anteriores. Por dinero negociado.',
               only='Información, no una orden. La nota del modelo no cambia.'),
}
MONTHS = {'en': 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec', 'de': 'Jan. Feb. März Apr. Mai Juni Juli Aug. Sep. Okt. Nov. Dez.',
          'es': 'ene feb mar abr may jun jul ago sep oct nov dic'}
ICONS = {'over': '⚠️', 'under': '🔵', 'buy': '🟢', 'sell': '🔴'}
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
    out = {(name, vol): [r for r in rows if test(r) and (r['ratio'] >= LOW) == (vol == 'vol')]
           for name, test in (('over', overbought), ('under', oversold)) for vol in ('vol', 'rest')}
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
    """(title, condition, rows, kind) of the eight lists; rows is None where an older file did not record them."""
    q = lists(d['rows'])
    out = [(f'{w[name]} · {w[word]}', w[name + 's'], q[name, vol], name)
           for name in ('over', 'under') for vol, word in (('vol', 'wv'), ('rest', 'nv'))]
    if d.get('version') != VERSION:
        out[3] = (*out[3][:2], None, 'under')
    for side, way in (('buy', 'up'), ('sell', 'down')):
        out += [(f'{w[side]} · {place}', w['vol'].format(way=w[way]), q[side, g], side)
                for g, place in (('spx', 'S&P 500'), ('nyse', w['nyse']))]
    return out


def evidence(study, sigma):
    """The backtest cells behind the lists: [case, range, edge, edge since 2013, passes]."""
    out = []
    for case, side in (('over', 'up'), ('under', 'down')):
        for cell, vol in (('rsi', 'anyv'), ('rsi_vol', 'wv')):
            for band, text in (('2-3s', '2–3σ'), ('>3s', '> 3σ')):
                c = sigma['cells'][f'{side}|{band}|{cell}']['now']
                out.append([[case, vol], text, c['edge'], c['late'], c['passes']])
    for case, side in (('buy', 'up'), ('sell', 'down')):
        for group, place in (('member', 'spx'), ('other', 'other')):
            for band, text in (('2-3x', '2–3×'), ('>3x', '> 3×')):
                c = study['cells'][f'{side}|{band}|{group}']
                out.append([[case, place], text, c['edge'], c['late'], c['passes']])
    return out


def evidence_rows(d, w, lang):
    for (case, part), band, edge, late, passes in d['evidence']:
        place = 'S&P 500' if part == 'spx' else w[part]
        yield (f'{w[case]} · {place}', band, percent(edge, lang, 2), percent(late, lang, 2),
               w['no'] if not passes else w['yes'] if edge > 0 else w['warn'])


def crowded(d, w, lang):
    return w['crowd'].format(x=number(d['median_ratio'], lang)) if d['median_ratio'] >= CROWDED else ''


def markdown_part(d, lang, limit=None):
    w = WORDS[lang]
    parts = sections(d, w)
    L = [f'### InvestorAce™ · {w["title"]} · {date_text(d["asof"], lang)}', '',
         ' · '.join(f'{t} **{"—" if r is None else len(r)}**' for t, _, r, _ in parts), '']
    if crowded(d, w, lang):
        L += ['⚠️ ' + crowded(d, w, lang), '']
    for title, when, rows, kind in parts:
        L += [f'#### {ICONS[kind]} {title}', '']
        if not rows:
            L += [w['old'] if rows is None else w['none'], '']
            continue
        L += [f'{when[0].upper()}{when[1:]}.', '', '| ' + ' | '.join(w['head']) + ' |', '|---|---:|---:|---:|---:|---:|---|']
        for r in rows[:limit]:
            name = r['name'].replace('|', ' ').replace('@', ' ').replace('<', ' ')[:28]
            L.append(f'| **{r["ticker"]}** {name} | ' + ' | '.join(cells(r, w, lang)) + ' |')
        if limit and len(rows) > limit:
            L += ['', w['more'].format(k=limit, n=len(rows))]
        L.append('')
    L += [f'#### {w["ev"]}', '', w['evs'], '', '| ' + ' | '.join(w['evh']) + ' |', '|---|---|---:|---:|---|']
    L += ['| ' + ' | '.join(row) + ' |' for row in evidence_rows(d, w, lang)]
    return '\n'.join(L + ['', f'**{w["read"]}** {w["body"]}', '', w['only'], ''])


def markdown(d, limit=None, link=None):
    """All three languages: Spanish open, German and English folded."""
    out = []
    for lang, name in NAMES.items():
        text = markdown_part(d, lang, limit) + (f'\n[{WORDS[lang]["full"]}]({link})\n' if link else '')
        out.append(text if lang == 'es' else f'<details><summary><b>{name}</b></summary>\n\n{text}\n</details>\n')
    return '\n'.join(out)


def table(rows, w, lang):
    if not rows:
        return f'<p>{w["old"] if rows is None else w["none"]}</p>'
    body = []
    for r in rows[:ROWS]:
        move, ratio, sigma, rsi, stage, note = cells(r, w, lang)
        body.append(f'<tr><th scope="row">{escape(r["ticker"])}<small>{escape(r["name"][:32])}</small></th>'
                    f'<td class="{"up" if r["move"] > 0 else "down"}">{move}</td><td>{ratio}</td><td>{sigma}</td>'
                    f'<td>{rsi}</td><td>{stage}</td><td class="l">{note}</td></tr>')
    head = ''.join(f'<th scope="col"{" class=l" if i in (0, 6) else ""}>{h}</th>' for i, h in enumerate(w['head']))
    more = f'<p class="va-note">{w["more"].format(k=ROWS, n=len(rows))}</p>' if len(rows) > ROWS else ''
    return f'<div class="va-scroll"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>{more}'


def evidence_table(d, w, lang):
    head = ''.join(f'<th scope="col"{" class=l" if i in (1, 4) else ""}>{h}</th>' for i, h in enumerate(w['evh']))
    body = ''.join(f'<tr><th scope="row">{escape(a)}</th><td class="l">{escape(b)}</td>'
                   f'<td class="{tone(e)}">{e}</td><td class="{tone(x)}">{x}</td><td class="l">{v}</td></tr>'
                   for a, b, e, x, v in evidence_rows(d, w, lang))
    return (f'<h3>{w["ev"]}</h3><p class="va-note">{escape(w["evs"])}</p><div class="va-scroll"><table><thead><tr>{head}</tr>'
            f'</thead><tbody>{body}</tbody></table></div>')


def count(rows):
    return '—' if rows is None else len(rows)


def tone(text):
    return 'up' if text.startswith('+') else 'down' if text.startswith('−') else ''


def panel(d, lang):
    w = WORDS[lang]
    parts = [(escape(t), when, r, 'va-' + kind) for t, when, r, kind in sections(d, w)]
    tiles = ''.join(f'<div class="{c}"><span>{t}</span><b>{count(r)}</b></div>' for t, _, r, c in parts)
    crowd = f'<p class="va-crowd">{crowded(d, w, lang)}</p>' if crowded(d, w, lang) else ''
    lists = ''.join(f'<details class="{c}"{" open" if r else ""}><summary>{t} ({count(r)})</summary>'
                    f'<p class="va-note">{s}</p>{table(r, w, lang)}</details>' for t, s, r, c in parts)
    return (f'<div class="va" lang="{lang}"><p class="va-note">InvestorAce™</p><h2>{w["title"]}</h2>'
            f'<p>{w["sub"].format(day=date_text(d["asof"], lang), n=number(d["stocks"], lang, 0))}</p>{crowd}'
            f'<div class="va-tiles">{tiles}</div>{lists}{evidence_table(d, w, lang)}'
            f'<p class="va-note"><b>{w["read"]}</b> {escape(w["body"])}</p><p class="va-note">{w["only"]} '
            f'<a href="{FILES}{d["asof"]}.md">{w["full"]} ↗</a></p></div>')


def panels(d):
    return {lang: panel(d, lang) for lang in WORDS}
