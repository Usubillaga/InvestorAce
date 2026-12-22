"""Global breadth watch on the crash-risk page (the owner's request, 22 Dec 2026: "add the breadth in dollars and in
local currency to the risk page; I still find it interesting to watch with a bot").

Display and log only: no label, score or trading rule reads this. Each weekly risk-view run computes the net share
of countries below both their 50- and 200-day averages (country_breadth_study.breadth) twice, from US-listed country
funds in USD and from local-currency price indices (country_breadth_v2.LOCAL), keeps one year of daily values for the
chart, and logs the week to risk-view/breadth-log.jsonl with every 88% crossing of the past 7 days, so the signal is
checked prospectively. The tested numbers on the page come from backtests/country_breadth_v2.json (not confirmed).
"""
import html
import json
from datetime import timedelta
from pathlib import Path

import pandas as pd

import country_breadth_study as cb

LOG = Path('risk-view') / 'breadth-log.jsonl'
STUDY = Path('backtests') / 'country_breadth_v2.json'
SINCE = '2026-12-22'            # prospective record starts with the owner's request
KEEP = 260                      # sessions kept for the chart (about one year)
USD_COLOR, LOCAL_COLOR = '#58a6ff', '#d29922'

T = {
    'en': dict(
        title='Global breadth: countries below both their 50- and 200-day averages',
        what='Net breadth = share of countries below both averages minus the share above both (-100 % to +100 %). '
             'In USD from {n_usd} country funds, in local currency from {n_loc} national indices, as of {date}.',
        usd='USD', local='Local currency', signal='88 % signal', none='No 88 % crossing in the last 7 days.',
        crossed='Crossed 88 % on {dates} ({kind}).',
        gap='The gap between the two lines is the dollar: when the dollar rises, country funds fall in USD even if the markets hold in their own currency.',
        dl='Weekly report ({date}):', 
        note='Watched and logged from {since}, not a buy rule. Tested 2001-now (country_breadth_v2.py): after an 88 % crossing in USD ({n} signals) the global proxy rose {mean} in three months vs {d10} on days after any 10 % fall (p {p}); 2013-now {h2} vs {h2d}, so not confirmed. In {fell} of signals it fell another 10 %+ within three months first. Local-currency breadth: {lmean} vs {ld10} (p {lp}).'),
    'de': dict(
        title='Globale Marktbreite: Länder unter ihrem 50- und 200-Tage-Durchschnitt',
        what='Netto-Breite = Anteil der Länder unter beiden Durchschnitten minus Anteil über beiden (-100 % bis +100 %). '
             'In USD aus {n_usd} Länderfonds, in Landeswährung aus {n_loc} nationalen Indizes, Stand {date}.',
        usd='USD', local='Landeswährung', signal='88-%-Signal', none='Kein Anstieg über 88 % in den letzten 7 Tagen.',
        crossed='Über 88 % gestiegen am {dates} ({kind}).',
        gap='Der Abstand zwischen den Linien ist der Dollar: steigt der Dollar, fallen die Länderfonds in USD, auch wenn die Börsen in eigener Währung halten.',
        dl='Wochenbericht ({date}):', 
        note='Beobachtet und protokolliert ab {since}, keine Kaufregel. Getestet 2001-heute (country_breadth_v2.py): nach einem Anstieg über 88 % in USD ({n} Signale) stieg der globale Index in drei Monaten {mean}, gegenüber {d10} an Tagen nach einem beliebigen Fall um 10 % (p {p}); 2013-heute {h2} gegenüber {h2d}, also nicht bestätigt. Bei {fell} der Signale fiel er zuerst noch um 10 %+ binnen drei Monaten. Breite in Landeswährung: {lmean} gegenüber {ld10} (p {lp}).'),
    'es': dict(
        title='Amplitud global: países por debajo de su media de 50 y de 200 días',
        what='Amplitud neta = porcentaje de países por debajo de ambas medias menos el porcentaje por encima de ambas (-100 % a +100 %). '
             'En USD con {n_usd} fondos de países, en moneda local con {n_loc} índices nacionales, a {date}.',
        usd='USD', local='Moneda local', signal='señal 88 %', none='Ningún cruce del 88 % en los últimos 7 días.',
        crossed='Cruzó el 88 % el {dates} ({kind}).',
        gap='La distancia entre las dos líneas es el dólar: cuando sube el dólar, los fondos de países caen en USD aunque las bolsas aguanten en su moneda.',
        dl='Informe semanal ({date}):', 
        note='Vigilado y registrado desde {since}, no es una regla de compra. Probado 2001-hoy (country_breadth_v2.py): tras un cruce del 88 % en USD ({n} señales) el índice global subió {mean} en tres meses frente a {d10} en días tras cualquier caída del 10 % (p {p}); 2013-hoy {h2} frente a {h2d}, así que no confirmado. En el {fell} de las señales cayó antes otro 10 %+ en tres meses. Amplitud en moneda local: {lmean} frente a {ld10} (p {lp}).'),
}


def crossings(net, threshold=cb.THRESHOLD):
    """Dates of the threshold crossings (one per 42 sessions) of a daily net-breadth series, from its start."""
    net = net.dropna()
    if not len(net):
        return []
    return [net.index[i].date().isoformat() for i in cb.signals(net, threshold, first=net.index[0])]


def compute(funds, local):
    """{date, usd, local, n_usd, n_local, series, crossed_usd, crossed_local} from daily closes."""
    funds = funds.sort_index()
    net_usd, n_usd = cb.breadth(funds)
    loc = local.sort_index().reindex(funds.index).ffill(limit=5)
    net_loc, n_loc = cb.breadth(loc)
    both = pd.DataFrame({'usd': net_usd, 'local': net_loc}).dropna(how='all')
    if not len(both):
        return None
    tail = both.iloc[-KEEP:]
    r = lambda x: None if pd.isna(x) else round(float(x), 3)
    return dict(date=both.index[-1].date().isoformat(), usd=r(both['usd'].iloc[-1]), local=r(both['local'].iloc[-1]),
                n_usd=int(n_usd.iloc[-1]), n_local=int(n_loc.iloc[-1]),
                series=[[d.date().isoformat(), r(u), r(lo)] for d, u, lo in tail.itertuples()],
                crossed_usd=crossings(net_usd.iloc[-KEEP:]), crossed_local=crossings(net_loc.iloc[-KEEP:]))


def fetch():
    """Today's breadth from Yahoo (two years of daily closes), or None."""
    import yfinance as yf
    import country_breadth_v2 as v2
    get = lambda names: yf.download(list(names), period='2y', auto_adjust=True, progress=False,
                                    threads=True)['Close'].dropna(axis=1, how='all')
    funds, local = get([cb.US, *cb.COUNTRIES]), get(v2.LOCAL)
    return compute(funds.where(funds > 0), local.where(local > 0))


def recent(b, days=7):
    """Crossings within `days` of the latest date, as {'usd': [...], 'local': [...]}."""
    if not b:
        return {'usd': [], 'local': []}
    end = pd.Timestamp(b['date'])
    keep = lambda ds: [d for d in ds if pd.Timestamp(d) > end - timedelta(days=days)]
    return {'usd': keep(b.get('crossed_usd') or []), 'local': keep(b.get('crossed_local') or [])}


def log(path, b):
    """Append the week's reading (and the crossings of the last 7 days) once per date; returns 1 or 0."""
    if not b:
        return 0
    path = Path(path)
    old = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    if any(json.loads(line).get('date') == b['date'] for line in old if line.strip()):
        return 0
    rc = recent(b)
    line = json.dumps(dict(date=b['date'], usd=b['usd'], local=b['local'], n_usd=b['n_usd'], n_local=b['n_local'],
                           crossed_usd=rc['usd'], crossed_local=rc['local']), sort_keys=True)
    path.parent.mkdir(exist_ok=True)
    path.write_text('\n'.join(old + [line]) + '\n', encoding='utf-8')
    return 1


def chart(series, width=720, height=170):
    """Inline SVG: both lines, the 0 and 88 % levels."""
    pts = [(i, u, lo) for i, (_, u, lo) in enumerate(series)]
    if len(pts) < 2:
        return ''
    x = lambda i: 30 + (width - 40) * i / (len(pts) - 1)
    y = lambda v: 10 + (height - 30) * (1 - v) / 2
    def line(k, color):
        seg = [f'{x(i):.1f},{y(v):.1f}' for i, *vals in pts for v in [vals[k]] if v is not None]
        return f'<polyline fill="none" stroke="{color}" stroke-width="1.8" points="{" ".join(seg)}"/>' if len(seg) > 1 else ''
    grid = ''.join(f'<line x1="30" x2="{width - 10}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{c}" stroke-width="1"{d}/>'
                   f'<text x="2" y="{y(v) + 4:.1f}" fill="#9aa0a6" font-size="10">{lab}</text>'
                   for v, c, d, lab in ((1, '#30363d', '', '100'), (0.88, '#e5534b', ' stroke-dasharray="4 3"', '88'),
                                        (0, '#6e7681', '', '0'), (-1, '#30363d', '', '-100')))
    first, last = series[0][0], series[-1][0]
    dates = (f'<text x="30" y="{height - 4}" fill="#9aa0a6" font-size="10">{first}</text>'
             f'<text x="{width - 10}" y="{height - 4}" fill="#9aa0a6" font-size="10" text-anchor="end">{last}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" style="width:100%;max-width:{width}px" role="img">{grid}'
            f'{line(1, LOCAL_COLOR)}{line(0, USD_COLOR)}{dates}</svg>')


def _p(x):
    return '–' if x is None else f'{100 * x:+.1f} %'


def box(b, study, lang='en'):
    """The breadth panel; '' before the first weekly run that stores breadth."""
    if not b:
        return ''
    e, t = html.escape, T[lang]
    rc = recent(b)
    val = lambda v: '–' if v is None else f'{100 * v:+.0f} %'
    flag = lambda v: (f' <b style="color:#e5534b">{e(t["signal"])}</b>' if v is not None and v >= cb.THRESHOLD else '')
    head = (f'<p style="font-size:15px;margin:4px 0"><span style="color:{USD_COLOR}">■</span> {e(t["usd"])}: '
            f'<b>{val(b.get("usd"))}</b>{flag(b.get("usd"))} &nbsp; <span style="color:{LOCAL_COLOR}">■</span> '
            f'{e(t["local"])}: <b>{val(b.get("local"))}</b>{flag(b.get("local"))}</p>')
    kinds = [(k, ds) for k, ds in (('USD', rc['usd']), (t['local'], rc['local'])) if ds]
    cross = (' '.join(e(t['crossed'].format(dates=', '.join(ds), kind=k)) for k, ds in kinds) if kinds
             else e(t['none']))
    u, lc = (study or {}).get('usd') or {}, (study or {}).get('local') or {}
    h2 = (u.get('halves') or {}).get('2013-now') or {}
    fmt = lambda x: '–' if x is None else f'{x:.3f}'
    note = t['note'].format(since=SINCE, n=u.get('n', '–'), mean=_p(u.get('mean')), d10=_p(u.get('d10_mean')),
                            p=fmt(u.get('p_d10')), h2=_p(h2.get('mean')), h2d=_p(h2.get('d10_mean')),
                            fell='–' if u.get('worst_10') is None else f"{100 * u['worst_10']:.0f} %",
                            lmean=_p(lc.get('mean')), ld10=_p(lc.get('d10_mean')), lp=fmt(lc.get('p_d10')))
    return (f'<div class="mx" id="global-breadth"><h3>{e(t["title"])}</h3>{head}'
            f'<p class="d">{e(t["what"].format(n_usd=b.get("n_usd"), n_loc=b.get("n_local"), date=b.get("date")))}</p>'
            f'{chart(b.get("series") or [])}<p class="d">{cross}</p><p class="d">{e(t["gap"])}</p>'
            f'<p class="d">{e(note)}</p>{_downloads(study, lang)}</div>')


def _downloads(study, lang):
    """Links to the newest weekly report in every language (HTML and PDF), from breadth_report.latest."""
    reports = (study or {}).get('reports') or {}
    if not reports:
        return ''
    e = html.escape
    date = (reports.get(lang) or next(iter(reports.values())))[0]
    links = ' · '.join(f'{code.upper()} <a href="global-breadth/{e(h, quote=True)}">HTML</a> '
                       f'<a href="global-breadth/{e(p, quote=True)}" download>PDF</a>'
                       for code in ('en', 'de', 'es') if code in reports for _, h, p in [reports[code]])
    return f'<p class="d">{e(T[lang]["dl"].format(date=date))} {links}</p>'
