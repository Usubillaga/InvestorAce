"""The ladder page (owner, 30 Dec 2026: "ladder by volatility for the whole universe", on the site, updated every week):
ladder.html, ladder.de.html and ladder.es.html from backtests/ladder_levels.json (ladder_levels.py, Saturdays).

Prices in euros at the exchange rate of the file. A stock with a known takeover offer, or whose price has hardly moved for a
month, gets no ladder. Standard library only. Display only: no label, score or rule reads it, and no holdings are shown.

Tied to the score model (owner, 31 Dec 2026, not tested in advance): a level at or under the model's Buy limit of the same
build is marked, and "Buy from" names the first such purchase. The limit is the price at which the score reaches 7 with
today's figures. The model steers the ladder, never the other way round; a stock without a label gets no mark."""
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path('backtests') / 'ladder_levels.json'
CALM = 0.025                  # daily volatility under which fixed 5% steps did better (backtests/ladder-vol.md)
LANGS = {'en': 'English', 'de': 'Deutsch', 'es': 'Español'}
# Offers read on 30 Dec 2026: value in the listing currency, terms. The ladder returns once the price is 15% below the value.
OFFERS = {'ADT': (10.0, '$10.00 · Thrive'), 'ASH': (74.0, '$74.00 · Clariant'), 'BILL': (63.25, '$63.25 · TPG'),
          'CZR': (31.0, '$31.00 · Fertitta'), 'NATL': (50.4, "$30.00 + 0.1574 Brink's"), 'PAYO': (7.4, '$7.40 · Nuvei'),
          'PTC': (205.0, '$205.00 · Schneider Electric')}
T = {
    'en': dict(title='Ladder by volatility', sub='{n} stocks · closes of {day} · prices in euros · updated every Saturday',
               how='How to read it.', howt='10 shares per purchase, up to 60. Purchase 1 is at the closing price; each further one is a step below the one before. Limits are valid for six months. A step is half a normal month of movement of that stock, measured over its last 63 sessions.',
               warn='Not a list of buys.', warnt='In the backtest these steps did not reliably earn more than buying the same number of shares at once. For calm stocks (°) fixed steps of 5% did slightly better. Look at the stage and the model label first.',
               head=('Stock', 'Stage', 'Model', 'Buy limit', 'Buy from', 'Step', 'Buy 1', 'Buy 2', 'Buy 3', 'Buy 4', 'Buy 5', 'Buy 6', 'Average of the 60', 'Reached buy 6 in 6 months', 'Sessions in its range'),
               buyfrom='Buy from', now='purchase 1', below='below the ladder', under='below', find='Search', stage='Stage', label='Model', all='all', tie='Green purchases: at that price the model would say Buy with today\'s figures. Buy from names the first one; “below” means that not even purchase 6 is cheap enough. A fall often comes with worse figures, and then the limit falls too. “–” means that the model gives no label or no limit. This link was not backtested.', offers='No ladder: takeover offer', offert='The price follows the offer, so its volatility says nothing. If the offer fails, the price can fall through every step.',
               offer='Offer per share', price='Price', still='hardly moves; possible offer', missing='Without enough prices: {x}.',
               foot='Stage: Weinstein, weekly closes and 40-week average (1 base, 2 rising, 3 top, 4 falling). Model, Buy limit: automatic label of this build and the price at which its score reaches 7. Reached buy 6 = share of days of the last six years from which the stock fell that far within six months. Sessions in its range = median until the close first left one normal month of movement around the starting price. Exchange rates per euro: {fx}. Prices from Yahoo Finance, adjusted for dividends and splits.',
               only='Information, not an order and not personal advice.', empty='The levels have not been calculated yet.'),
    'de': dict(title='Leiter nach Schwankung', sub='{n} Aktien · Schlusskurse vom {day} · Preise in Euro · jeden Samstag neu',
               how='So liest man sie.', howt='10 Aktien je Kauf, bis 60. Kauf 1 ist zum Schlusskurs, jeder weitere eine Stufe unter dem vorigen. Die Limits gelten sechs Monate. Eine Stufe ist ein halber normaler Monat Bewegung dieser Aktie, gemessen an ihren letzten 63 Sitzungen.',
               warn='Keine Kaufliste.', warnt='Im Backtest brachten diese Stufen nicht verlässlich mehr als gleich viele Aktien auf einmal. Bei ruhigen Aktien (°) waren feste Stufen von 5 % etwas besser. Sieh zuerst auf Phase und Modell-Label.',
               head=('Aktie', 'Phase', 'Modell', 'Buy-Grenze', 'Buy ab', 'Stufe', 'Kauf 1', 'Kauf 2', 'Kauf 3', 'Kauf 4', 'Kauf 5', 'Kauf 6', 'Schnitt der 60', 'Kauf 6 in 6 Monaten erreicht', 'Sitzungen in ihrer Spanne'),
               buyfrom='Buy ab', now='Kauf 1', below='unter der Leiter', under='tiefer', find='Suche', stage='Phase', label='Modell', all='alle', tie='Grüne Käufe: Zu diesem Preis würde das Modell mit den heutigen Zahlen „Buy“ sagen. „Buy ab“ nennt den ersten davon; „tiefer“ heißt, dass nicht einmal Kauf 6 billig genug ist. Oft fällt ein Kurs, weil die Zahlen schlechter werden, dann sinkt auch die Grenze. Diese Kopplung ist nicht im Backtest geprüft. „–“ heißt, dass das Modell kein Label oder keine Grenze angibt.', offers='Keine Leiter: Übernahmeangebot', offert='Der Kurs folgt dem Angebot, seine Schwankung sagt deshalb nichts. Scheitert das Angebot, kann der Kurs durch alle Stufen fallen.',
               offer='Angebot je Aktie', price='Kurs', still='bewegt sich kaum; mögliches Angebot', missing='Ohne genug Kurse: {x}.',
               foot='Phase: Weinstein, Wochenschlüsse und 40-Wochen-Linie (1 Boden, 2 Anstieg, 3 Hoch, 4 Abstieg). Modell, Buy-Grenze: automatisches Label dieses Builds und der Preis, zu dem seine Note 7 erreicht. Kauf 6 erreicht = Anteil der Tage der letzten sechs Jahre, nach denen die Aktie binnen sechs Monaten so weit fiel. Sitzungen in ihrer Spanne = Median, bis der Schlusskurs erstmals mehr als einen normalen Monat vom Startkurs entfernt war. Wechselkurse je Euro: {fx}. Kurse von Yahoo Finance, um Dividenden und Splits bereinigt.',
               only='Information, keine Order und keine persönliche Beratung.', empty='Die Stufen sind noch nicht berechnet.'),
    'es': dict(title='Escalera según volatilidad', sub='{n} acciones · cierres del {day} · precios en euros · se actualiza cada sábado',
               how='Cómo leerla.', howt='10 acciones por compra, hasta 60. La compra 1 es al precio de cierre; cada una de las siguientes está un escalón por debajo de la anterior. Los límites valen seis meses. Un escalón es medio mes normal de movimiento de esa acción, medido en sus últimas 63 sesiones.',
               warn='No es una lista de compra.', warnt='En el backtest estos escalones no ganaron de forma fiable a comprar de una vez las mismas acciones. En las acciones tranquilas (°), los escalones fijos del 5 % fueron algo mejores. Mira antes la etapa y la etiqueta del modelo.',
               head=('Acción', 'Etapa', 'Modelo', 'Límite de Buy', 'Buy desde', 'Escalón', 'Compra 1', 'Compra 2', 'Compra 3', 'Compra 4', 'Compra 5', 'Compra 6', 'Media de las 60', 'Llegó a la compra 6 en 6 meses', 'Sesiones en su rango'),
               buyfrom='Buy desde', now='compra 1', below='por debajo de la escalera', under='más abajo', find='Buscar', stage='Etapa', label='Modelo', all='todas', tie='Compras en verde: a ese precio el modelo diría «Buy» con las cifras de hoy. «Buy desde» indica la primera; «más abajo» significa que ni la compra 6 es bastante barata. Muchas caídas llegan con peores cifras, y entonces el límite también baja. Este enlace no se ha probado en un backtest. «–» significa que el modelo no da etiqueta o no da límite.', offers='Sin escalera: oferta de compra', offert='El precio sigue a la oferta, así que su volatilidad no dice nada. Si la oferta fracasa, la caída puede saltarse todos los escalones.',
               offer='Oferta por acción', price='Precio', still='apenas se mueve; posible oferta', missing='Sin precios suficientes: {x}.',
               foot='Etapa: Weinstein, cierres semanales y media de 40 semanas (1 suelo, 2 subida, 3 techo, 4 caída). Modelo, límite de Buy: etiqueta automática de esta construcción y el precio al que su nota llega a 7. Llegó a la compra 6 = porcentaje de días de los últimos seis años desde los que la acción cayó tanto en seis meses. Sesiones en su rango = mediana hasta que el cierre se alejó por primera vez más de un mes normal del precio inicial. Cambio por euro: {fx}. Precios de Yahoo Finance, ajustados por dividendos y splits.',
               only='Información, no una orden ni asesoramiento personal.', empty='Los niveles aún no se han calculado.'),
}
CSS = ('body{margin:0;background:#1e2228;color:#e8eaed;font-family:Inter,system-ui,Arial,sans-serif}main{max-width:1500px;margin:auto;'
       'padding:20px 16px 32px}h1{margin:4px 0;font-size:26px}h2{font-size:18px;margin:26px 0 6px}.s,footer{color:#a8afb8;font-size:13.5px;'
       'line-height:1.55}.lg a{color:#a8afb8;margin-right:12px;font-size:13.5px}.lg a[aria-current]{color:#e8eaed;font-weight:700}'
       '.box{border-left:3px solid #d29922;background:#2a2620;padding:8px 14px;margin:14px 0;font-size:14px;line-height:1.5}.box p{margin:4px 0}'
       '.f{display:flex;gap:14px;flex-wrap:wrap;margin:12px 0;font-size:14px}.f input,.f select{background:#262b32;color:#e8eaed;'
       'border:1px solid #4a525d;border-radius:6px;padding:7px 9px;font-size:15px;margin-left:6px}.w{overflow-x:auto}table{border-collapse:'
       'collapse;font-size:13px;font-variant-numeric:tabular-nums}#l{width:100%}th,td{padding:6px 9px;text-align:right;white-space:nowrap;'
       'border-bottom:1px solid #353c45}thead th{color:#c9d1d9;background:#262b32;white-space:normal;vertical-align:bottom;font-size:12px}'
       'tbody th,thead th:first-child{text-align:left;position:sticky;left:0;background:#1e2228}thead th:first-child{background:#262b32}'
       'tbody th small{display:block;color:#a8afb8;font-weight:400;font-size:11px;max-width:150px;overflow:hidden;text-overflow:ellipsis}'
       '.t{text-align:left}.b{font-weight:700}td.g{background:#17402a;color:#7ee2a8}')
JS = ("const q=document.getElementById('q'),s=document.getElementById('s'),m=document.getElementById('m'),b=document.getElementById('b');function go(){const v=q.value."
      "toLowerCase();document.querySelectorAll('#l tbody tr').forEach(r=>r.hidden=!(r.dataset.n.includes(v)&&(!s.value||r.dataset.s===s.value)"
      "&&(!m.value||r.dataset.m===m.value)&&(!b.value||r.dataset.b===b.value)))}[q,s,m,b].forEach(e=>e.addEventListener('input',go))")


def number(x, lang, d=2):
    text = f'{x:,.{d}f}'
    return text if lang == 'en' else text.replace(',', '_').replace('.', ',').replace('_', '.')


def percent(x, lang, d=0):
    return '–' if x is None else number(100 * x, lang, d) + ('%' if lang == 'en' else '\u00a0%')


def page_path(lang):
    return 'ladder.html' if lang == 'en' else f'ladder.{lang}.html'


def tied(ticker, row):
    """The offer's terms, '' for a price that hardly moves without a known offer, None for a normal stock."""
    value, terms = OFFERS.get(ticker, (None, None))
    if value is not None and row['price'] > 0.85 * value:
        return terms
    return '' if row.get('still') else None


def buy_from(label, limit, levels):
    """(limit, first purchase at or under it, 0 when none is); (None, None) without a label or a limit."""
    if label == '–' or not isinstance(limit, (int, float)) or not limit > 0:
        return None, None
    return limit, next((i for i, v in enumerate(levels, 1) if v <= limit), 0)


def render(data, record, lang='en'):
    t = T[lang]
    nav = ''.join(f'<a href="{page_path(k)}" hreflang="{k}"{" aria-current=page" if k == lang else ""}>{v}</a>' for k, v in LANGS.items())
    top = (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
           f'initial-scale=1"><title>{t["title"]} · InvestorAce</title><style>{CSS}</style></head><body><main><div class="s">InvestorAce</div>'
           f'<h1>{t["title"]}</h1>')
    fx = {'EUR': 1.0, **((data or {}).get('per_eur') or {})}
    rows = {k: r for k, r in ((data or {}).get('rows') or {}).items() if fx.get(r['cur'])}
    if not rows:
        return f'{top}<nav class="lg">{nav}</nav><p>{t["empty"]}</p></main></body></html>'
    body, offers, labels = [], [], set()
    for k, r in rows.items():
        name = '' if r['name'] == k else r['name']
        terms, euro = tied(k, r), [v / fx[r['cur']] for v in r['levels']]
        if terms is not None:
            offers.append(f'<tr><th scope="row">{escape(k)}<small>{escape(name)}</small></th><td>{number(euro[0], lang)} €</td>'
                          f'<td class="t">{escape(terms) or t["still"]}</td></tr>')
            continue
        model = ((record or {}).get(k) or {}).get('opportunity') or {}
        label = model.get('label') or '–'
        limit, first = buy_from(label, (model.get('price_thresholds') or {}).get('buy'), r['levels'])
        labels.add(label)
        calm = '°' if r['vol'] < CALM else ''
        cells = (f'<td class="b">{r["stage"] or "?"}</td><td class="t">{escape(label)}</td>'
                 f'<td>{"–" if limit is None else number(limit / fx[r["cur"]], lang)}</td>'
                 f'<td class="b">{"–" if first is None else first or t["under"]}</td><td>−{percent(r["drops"][1], lang, 1)}{calm}</td>'
                 + ''.join(f'<td{" class=g" if first and i >= first else ""}>{number(v, lang)}</td>' for i, v in enumerate(euro, 1))
                 + f'<td>{number(sum(euro) / 6, lang)}</td><td>{percent(r["touched"] and r["touched"][5], lang)}</td>'
                 f'<td>{"–" if r["days_in_range"] is None else number(r["days_in_range"], lang, 0)}</td>')
        body.append(f'<tr data-n="{escape((k + " " + name).lower())}" data-s="{r["stage"] or ""}" data-m="{escape(label)}" data-b="{"" if first is None else first}">'
                    f'<th scope="row">{escape(k)}<small>{escape(name)}</small></th>{cells}</tr>')
    head = ''.join(f'<th scope="col"{" class=t" if i == 2 else ""}>{h}</th>' for i, h in enumerate(t['head']))
    pick = ''.join(f'<option>{escape(x)}</option>' for x in sorted(labels))
    sub = t['sub'].format(n=len(body), day=max(r['date'] for r in rows.values()))
    rates = ' · '.join(f'{number(v, lang, 4)} {c}' for c, v in sorted(fx.items()) if c != 'EUR')
    missing = f'<br>{t["missing"].format(x=escape(", ".join(data["missing"])))}' if data.get('missing') else ''
    offer = (f'<h2>{t["offers"]}</h2><p class="s">{t["offert"]}</p><div class="w"><table><thead><tr><th>{t["head"][0]}</th>'
             f'<th>{t["price"]}</th><th class="t">{t["offer"]}</th></tr></thead><tbody>{"".join(offers)}</tbody></table></div>') if offers else ''
    return (f'{top}<div class="s">{sub}</div><nav class="lg">{nav}</nav><div class="box"><p><b>{t["how"]}</b> {t["howt"]}</p>'
            f'<p>{t["tie"]}</p><p><b>{t["warn"]}</b> {t["warnt"]}</p></div><div class="f"><label>{t["find"]}<input id="q" type="search"></label>'
            f'<label>{t["stage"]}<select id="s"><option value="">{t["all"]}</option><option>1</option><option>2</option><option>3</option>'
            f'<option>4</option></select></label><label>{t["label"]}<select id="m"><option value="">{t["all"]}</option>{pick}</select></label>'
            f'<label>{t["buyfrom"]}<select id="b"><option value="">{t["all"]}</option><option value="1">{t["now"]}</option>'
            + ''.join(f'<option>{i}</option>' for i in range(2, 7)) + f'<option value="0">{t["below"]}</option></select></label></div>'
            f'<div class="w"><table id="l"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>{offer}'
            f'<footer><p>{t["foot"].format(fx=rates)}{missing}<br>{t["only"]}</p></footer></main><script>{JS}</script></body></html>')


def site_pages(root, build):
    """[(ladder[.de|.es].html, page)] for the site build; a notice while the data file is missing."""
    try:
        data = json.loads((Path(root) / DATA).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = None
    record = build.get('record') if isinstance(build, dict) else None
    return [(page_path(lang), render(data, record, lang)) for lang in LANGS]


if __name__ == '__main__':
    import sys
    from evidence import current_build
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for path, page in site_pages(ROOT, current_build(ROOT / 'history')):
        (folder / path).write_text(page, encoding='utf-8')
