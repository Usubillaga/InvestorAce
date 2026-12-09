"""Round 3 paper accounts as their own dashboard tab (es / de / en), in orange.

The accounts have no end date: a holding is sold only after two consecutive builds label it
Hold Negative or Sell (paper_portfolio.rule_exit). This module only renders what
paper_portfolio.evaluate computed; it never changes a holding, a label or a price.
"""
import json
from html import escape

from paper_portfolio import LABEL_KEY

TAB = 'round3'

WORDS = {
    'es': dict(
        title='Ronda de papel 3', lead='Tres cuentas ficticias congeladas con el build del {built}. Entrada al cierre '
        'del {entry}. Sin fecha de salida: una posición solo se vende cuando dos builds seguidos la etiquetan '
        'Hold Negative o Sell (fundamentales o valoración deteriorados). Hold Positive se mantiene.',
        pending='Empieza con el cierre del {entry}; todavía no hay posiciones.', capital='Capital',
        value='Valor', pnl='Ganancia / pérdida', ret='Rentabilidad', spx='S&P 500', burry='Top 20 de Burry',
        vs_spx='Exceso vs S&P 500', vs_burry='Exceso vs Burry', valued='valorado al {day}', ticker='Valor',
        weight='Peso', shares='Acciones', entry_px='Entrada', last='Último / venta', label_now='Etiqueta actual',
        state='Estado', held='En cartera', sold='Vendida el {day} ({label})', no_price='Sin precio',
        positions='Posiciones', rule='Regla de venta', cash='Efectivo',
        top_up='Aporte del {date}: {amount}', top_up_pending='Se compra al cierre del día del primer build anterior '
        'al cierre de EE. UU. a partir del {date}, con las etiquetas Buy/Strong Buy de ese build y la misma regla de '
        'venta.', top_up_from='Comprado al cierre del {entry} con el build de las {captured} UTC.',
        contributed='Aportado en total', total_value='Valor total', total_pnl='Ganancia / pérdida total',
        note='Solo dinero ficticio. '
        'Investigación, no una recomendación de compra aprobada.', none='—'),
    'de': dict(
        title='Paper-Runde 3', lead='Drei fiktive Konten, eingefroren mit dem Lauf vom {built}. Einstieg zum '
        'Schlusskurs vom {entry}. Kein Enddatum: Eine Position wird nur verkauft, wenn zwei Läufe hintereinander '
        'sie als Hold Negative oder Sell einstufen (Fundamentaldaten oder Bewertung verschlechtert). Hold Positive '
        'bleibt im Depot.',
        pending='Beginnt mit dem Schlusskurs vom {entry}; noch keine Positionen.', capital='Kapital',
        value='Wert', pnl='Gewinn / Verlust', ret='Rendite', spx='S&P 500', burry='Burry Top 20',
        vs_spx='Mehrrendite vs S&P 500', vs_burry='Mehrrendite vs Burry', valued='bewertet zum {day}',
        ticker='Aktie', weight='Gewicht', shares='Stück', entry_px='Einstieg', last='Letzter / Verkauf',
        label_now='Aktuelles Label', state='Status', held='Im Depot', sold='Verkauft am {day} ({label})',
        no_price='Ohne Kurs', positions='Positionen', rule='Verkaufsregel', cash='Bar',
        top_up='Einzahlung vom {date}: {amount}', top_up_pending='Gekauft wird zum Schlusskurs des Tages des ersten '
        'Laufs vor US-Börsenschluss ab dem {date}, mit den Buy/Strong-Buy-Labels dieses Laufs und derselben '
        'Verkaufsregel.', top_up_from='Gekauft zum Schlusskurs vom {entry} mit dem Lauf von {captured} UTC.',
        contributed='Eingezahlt gesamt', total_value='Gesamtwert', total_pnl='Gewinn / Verlust gesamt',
        note='Nur Papiergeld. '
        'Recherche, keine freigegebene Kaufempfehlung.', none='—'),
    'en': dict(
        title='Paper round 3', lead='Three fictitious accounts frozen from the {built} build. Entry at the {entry} '
        'close. No end date: a holding is sold only when two consecutive builds label it Hold Negative or Sell '
        '(fundamentals or valuation deteriorated). Hold Positive is kept.',
        pending='Starts with the {entry} close; nothing held yet.', capital='Capital', value='Value',
        pnl='Gain / loss', ret='Return', spx='S&P 500', burry='Burry top 20', vs_spx='Excess vs S&P 500',
        vs_burry='Excess vs Burry', valued='valued to {day}', ticker='Stock', weight='Weight', shares='Shares',
        entry_px='Entry', last='Latest / sale', label_now='Current label', state='Status', held='Held',
        sold='Sold {day} ({label})', no_price='Not priced', positions='Positions', rule='Sale rule', cash='Cash',
        top_up='Contribution of {date}: {amount}', top_up_pending='Bought at the close of the day of the first build '
        'before the US close from {date} on, with that build\'s Buy/Strong Buy labels and the same sale rule.',
        top_up_from='Bought at the {entry} close with the {captured} UTC build.', contributed='Contributed in total',
        total_value='Total value', total_pnl='Total gain / loss',
        note='Paper money only. Research, not an approved purchase recommendation.', none='—'),
}


NAMES = {'es': {'Round 3 · model': 'Ronda 3 · modelo', 'Round 3 · overlap': 'Ronda 3 · coincidencia con Burry',
                'Round 3 · model + technical': 'Ronda 3 · modelo + técnico'},
         'de': {'Round 3 · model': 'Runde 3 · Modell', 'Round 3 · overlap': 'Runde 3 · Überschneidung mit Burry',
                'Round 3 · model + technical': 'Runde 3 · Modell + Technik'},
         'en': {'Round 3 · overlap': 'Round 3 · overlap with Burry'}}


def _pct(value):
    if value is None:
        return '—'
    css = 'up' if value > 0 else 'down' if value < 0 else ''
    return f'<span class="{css}">{value:+.2f}%</span>'


def _money(value, cur='€'):
    return '—' if value is None else f'{cur}{value:,.0f}'


def _num(value):
    return '—' if value is None else f'{value:,.2f}'


def current_label(series, ticker):
    rows = [label for _, label in series.get(LABEL_KEY + ticker) or [] if label]
    return rows[-1] if rows else None


def _account(r, d, w, series):
    parts = []
    if r['status'] == 'PENDING':
        parts.append(f'<p class="r3-state">{escape(w["pending"].format(entry=r["entry_date"]))}</p>')
    else:
        parts.append(f'<p class="r3-state">{escape(w["valued"].format(day=r["valued_to"]))}</p>')
    tiles = [(w['capital'], _money(r.get('capital'))), (w['value'], _money(r.get('value_now'))),
             (w['pnl'], _money(r.get('pnl'))), (w['ret'], _pct(r.get('portfolio_return_pct'))),
             (w['spx'], _pct(r.get('benchmark_return_pct'))), (w['burry'], _pct(r.get('control_return_pct'))),
             (w['vs_spx'], _pct(r.get('excess_vs_benchmark_pct'))),
             (w['vs_burry'], _pct(r.get('excess_vs_control_pct')))]
    parts.append('<div class="r3-tiles">' + ''.join(
        f'<div><span>{escape(name)}</span><b>{value}</b></div>' for name, value in tiles) + '</div>')
    rows = []
    for h in sorted(r['holdings'], key=lambda h: -h['weight_pct']):
        if h['status'] == 'SOLD':
            state = w['sold'].format(day=h['exit_close_date'], label=h.get('sold_on_label') or '')
        elif h['status'] == 'PRICED':
            state = w['held']
        else:
            state = w['held'] if r['status'] == 'PENDING' else w['no_price']
        rows.append(f'<tr><th>{escape(h["ticker"])}</th><td>{h["weight_pct"]:.1f}%</td>'
                    f'<td>{h.get("shares", "—")}</td><td>{_num(h.get("entry_close"))}</td>'
                    f'<td>{_num(h.get("exit_close"))}</td><td>{_pct(h.get("return_pct"))}</td>'
                    f'<td class="l">{escape(current_label(series, h["ticker"]) or w["none"])}</td>'
                    f'<td class="l{" r3-sold" if h["status"] == "SOLD" else ""}">{escape(state)}</td></tr>')
    parts.append(f'<details open><summary>{escape(w["positions"])}</summary><div class="r3-scroll"><table>'
                 f'<thead><tr><th>{escape(w["ticker"])}</th><th>{escape(w["weight"])}</th>'
                 f'<th>{escape(w["shares"])}</th><th>{escape(w["entry_px"])}</th><th>{escape(w["last"])}</th>'
                 f'<th>{escape(w["ret"])}</th><th class="l">{escape(w["label_now"])}</th>'
                 f'<th class="l">{escape(w["state"])}</th></tr></thead><tbody>' + ''.join(rows)
                 + '</tbody></table></div></details>')
    return ''.join(parts)


def panels(results, docs, series):
    """{language: html} for every account marked tab='round3'; {} when there is none."""
    pairs = [(r, d) for r, d in zip(results, docs) if d.get('tab') == TAB]
    if not pairs:
        return {}
    out = {}
    for lang, w in WORDS.items():
        first = pairs[0][1]
        parts = [f'<div class="r3"><h2>{escape(w["title"])}</h2><p>'
                 + escape(w['lead'].format(built=str(first.get('signal_snapshot_captured', ''))[:10],
                                           entry=first['entry_date'])) + '</p>']
        for r, d in pairs:
            name = d.get('short_name') or d['name']
            parts.append(f'<section class="r3-account"><h3>{escape(NAMES[lang].get(name, name))}</h3>')
            parts.append(_account(r, d, w, series))
            if r.get('top_ups'):
                parts.append('<div class="r3-tiles">' + ''.join(
                    f'<div><span>{escape(name)}</span><b>{value}</b></div>' for name, value in (
                        (w['contributed'], _money(r['contributed'])), (w['total_value'], _money(r['value_total'])),
                        (w['total_pnl'], _money(r['pnl_total'])))) + '</div>')
            for t in r.get('top_ups') or []:
                parts.append(f'<h4 class="r3-topup">{escape(w["top_up"].format(date=t["date"], amount=_money(t["amount"])))}</h4>')
                if t.get('signal_snapshot_captured'):
                    parts.append(f'<p class="r3-state">{escape(w["top_up_from"].format(entry=t["entry_date"], captured=t["signal_snapshot_captured"][:16].replace("T", " ")))}</p>')
                    parts.append(_account(t, d, w, series))
                else:
                    parts.append(f'<p class="r3-state">{escape(w["top_up_pending"].format(date=t["date"]))}</p>')
            parts.append('</section>')
        parts.append(f'<details><summary>{escape(w["rule"])}</summary><p>{escape(first.get("exit_rule") or "")}</p>'
                     '</details>' f'<p class="r3-note">{escape(w["note"])}</p></div>')
        out[lang] = ''.join(parts)
    return out


def page(results, docs, series):
    """The panels as one JSON page the site build embeds as a tab."""
    data = panels(results, docs, series)
    return json.dumps(data, ensure_ascii=False) if data else None
