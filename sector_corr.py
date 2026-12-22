"""US sector correlation on the crash-risk page (the owner's request, 22 Dec 2026, after checking a carousel on crises
and correlations against the Ken French daily industry data).

Display and log only: no label, score or trading rule reads this. Each weekly risk-view run takes the nine original
SPDR sector funds (daily, since Dec 1998), computes the mean pairwise correlation of daily returns over the last 63
sessions, ranks today's value against every day since 1999, keeps one year for the chart and logs the week to
risk-view/sector-corr-log.jsonl. A low reading means diversification across US sectors works well now; history says
it does not stay low, and in a sell-off it jumps (2008, 2020), when the protection is needed.

The long-history reference (1926-2026) is fixed text from the Ken French 10 industry portfolios (value weighted,
daily, file built on CRSP 202610), computed in this session; it is not refreshed by the bot.
"""
import html
import json
from pathlib import Path

import numpy as np
import pandas as pd

SECTORS = ('XLB', 'XLE', 'XLF', 'XLI', 'XLK', 'XLP', 'XLU', 'XLV', 'XLY')
WINDOW = 63
KEEP = 260
LOG = Path('risk-view') / 'sector-corr-log.jsonl'
SINCE = '2026-12-22'
COLOR = '#58a6ff'
# Ken French 10 industries, daily, 63-session window, July 1926 - 30 Oct 2026 (measured / Forbes-Rigobon adjusted).
FRENCH = dict(mean=0.66, y2006=0.61, y2008=0.91, last=0.11, last_date='2026-10-30', low_date='2026-08-31', low=0.07,
              peaks='1929 0.91 (0.59), 1987 0.96 (0.84), 2008 0.91 (0.50), 2020 0.92 (0.68)')

T = {
    'en': dict(
        title='US sector correlation: do the sectors still move apart?',
        what='Mean pairwise correlation of daily returns of the nine original US sector funds over the last {w} sessions, as of {date}. '
             'Low = diversification across sectors works; high = everything falls together.',
        now='Today', rank='higher than on {pct} of days since 1999', mean='mean since 1999',
        note='Watched and logged from {since}, not a buy or sell rule. Long history (Ken French, 10 industries, 1926-2026): mean {m}; '
             '2006 {a}, Sep-Nov 2008 {b}; {ld} {l}, the lowest since 1960 (low {lo} on {lod}). Crisis peaks measured (Forbes-Rigobon adjusted): {pk}. '
             'Part of the jump in a crisis is the volatility itself; for a portfolio the measured value is what counts.'),
    'de': dict(
        title='Korrelation der US-Sektoren: laufen die Sektoren noch auseinander?',
        what='Mittlere paarweise Korrelation der täglichen Renditen der neun ursprünglichen US-Sektorfonds über die letzten {w} Handelstage, Stand {date}. '
             'Niedrig = Streuung über Sektoren wirkt; hoch = alles fällt zusammen.',
        now='Heute', rank='höher als an {pct} der Tage seit 1999', mean='Mittel seit 1999',
        note='Beobachtet und protokolliert ab {since}, keine Kauf- oder Verkaufsregel. Lange Historie (Ken French, 10 Branchen, 1926-2026): Mittel {m}; '
             '2006 {a}, Sep.-Nov. 2008 {b}; {ld} {l}, der tiefste Wert seit 1960 (Tief {lo} am {lod}). Krisenspitzen gemessen (Forbes-Rigobon-bereinigt): {pk}. '
             'Ein Teil des Sprungs in der Krise ist die Volatilität selbst; für ein Depot zählt der gemessene Wert.'),
    'es': dict(
        title='Correlación de los sectores de EE. UU.: ¿siguen moviéndose por separado?',
        what='Correlación media por pares de los rendimientos diarios de los nueve fondos sectoriales originales de EE. UU. en las últimas {w} sesiones, a {date}. '
             'Baja = la diversificación entre sectores funciona; alta = todo cae a la vez.',
        now='Hoy', rank='más alta que el {pct} de los días desde 1999', mean='media desde 1999',
        note='Vigilada y registrada desde {since}, no es una regla de compra ni de venta. Historia larga (Ken French, 10 industrias, 1926-2026): media {m}; '
             '2006 {a}, sep-nov 2008 {b}; {ld} {l}, la más baja desde 1960 (mínimo {lo} el {lod}). Picos de crisis medidos (ajustados por Forbes-Rigobon): {pk}. '
             'Parte del salto en una crisis es la propia volatilidad; para una cartera cuenta el valor medido.'),
}


def rolling_mean_corr(closes, window=WINDOW):
    """Daily series of the mean off-diagonal correlation of daily returns over `window` sessions."""
    r = closes.sort_index().pct_change().iloc[1:]
    x = r.to_numpy()
    out = {}
    for t in range(window, len(r) + 1):
        w = x[t - window:t]
        w = w[:, ~np.isnan(w).any(0)]
        if w.shape[1] < 3:
            continue
        c = np.corrcoef(w.T)
        out[r.index[t - 1]] = float(np.nanmean(c[np.triu_indices(w.shape[1], 1)]))
    return pd.Series(out, dtype=float)


def compute(closes):
    """{date, value, pct_rank, mean, n, series} or None."""
    closes = closes.where(closes > 0).dropna(axis=1, how='all')
    s = rolling_mean_corr(closes)
    if not len(s):
        return None
    last = float(s.iloc[-1])
    r = lambda v: round(float(v), 3)
    return dict(date=s.index[-1].date().isoformat(), value=r(last), pct_rank=r((s < last).mean()), mean=r(s.mean()),
                n=int(closes.iloc[-WINDOW:].notna().all().sum()), since=s.index[0].date().isoformat(),
                series=[[d.date().isoformat(), r(v)] for d, v in s.iloc[-KEEP:].items()])


def fetch():
    """Today's reading from Yahoo (all daily closes since 1998), or None."""
    import yfinance as yf
    c = yf.download(list(SECTORS), period='max', auto_adjust=True, progress=False, threads=True)['Close']
    return compute(c.dropna(axis=1, how='all'))


def log(path, s):
    """Append the week's reading once per date; returns 1 or 0."""
    if not s:
        return 0
    path = Path(path)
    old = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    if any(json.loads(line).get('date') == s['date'] for line in old if line.strip()):
        return 0
    line = json.dumps({k: s[k] for k in ('date', 'value', 'pct_rank', 'mean', 'n')}, sort_keys=True)
    path.parent.mkdir(exist_ok=True)
    path.write_text('\n'.join(old + [line]) + '\n', encoding='utf-8')
    return 1


def chart(series, mean=None, width=720, height=150):
    """Inline SVG of the last year, 0 to 1, with the long-run mean dashed."""
    pts = [(i, v) for i, (_, v) in enumerate(series) if v is not None]
    if len(pts) < 2:
        return ''
    x = lambda i: 30 + (width - 40) * i / (len(series) - 1)
    y = lambda v: 10 + (height - 30) * (1 - max(-0.2, min(1, v))) / 1.2
    grid = ''.join(f'<line x1="30" x2="{width - 10}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#30363d" stroke-width="1"/>'
                   f'<text x="2" y="{y(v) + 4:.1f}" fill="#9aa0a6" font-size="10">{v:.1f}</text>' for v in (1, 0.5, 0))
    avg = (f'<line x1="30" x2="{width - 10}" y1="{y(mean):.1f}" y2="{y(mean):.1f}" stroke="#d29922" '
           f'stroke-dasharray="4 3" stroke-width="1"/>' if mean is not None else '')
    line = ' '.join(f'{x(i):.1f},{y(v):.1f}' for i, v in pts)
    dates = (f'<text x="30" y="{height - 4}" fill="#9aa0a6" font-size="10">{series[0][0]}</text>'
             f'<text x="{width - 10}" y="{height - 4}" fill="#9aa0a6" font-size="10" text-anchor="end">{series[-1][0]}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" style="width:100%;max-width:{width}px" role="img">{grid}{avg}'
            f'<polyline fill="none" stroke="{COLOR}" stroke-width="1.8" points="{line}"/>{dates}</svg>')


def _n(v, lang, d=2):
    s = f'{v:.{d}f}'
    return s.replace('.', ',') if lang in ('de', 'es') else s


def box(s, lang='en'):
    """The panel; '' before the first weekly run that stores the reading."""
    if not s:
        return ''
    e, t, f = html.escape, T[lang], FRENCH
    pct = f'{100 * s["pct_rank"]:.0f} %'
    peaks = f['peaks'] if lang == 'en' else f['peaks'].replace('.', ',')
    note = t['note'].format(since=SINCE, m=_n(f['mean'], lang), a=_n(f['y2006'], lang), b=_n(f['y2008'], lang),
                            ld=f['last_date'], l=_n(f['last'], lang), lo=_n(f['low'], lang), lod=f['low_date'], pk=peaks)
    head = (f'<p style="font-size:15px;margin:4px 0">{e(t["now"])}: <b>{_n(s["value"], lang)}</b> '
            f'({e(t["rank"].format(pct=pct))}; {e(t["mean"])} {_n(s["mean"], lang)})</p>')
    return (f'<div class="mx" id="sector-corr"><h3>{e(t["title"])}</h3>{head}'
            f'<p class="d">{e(t["what"].format(w=WINDOW, date=s["date"]))}</p>'
            f'{chart(s.get("series") or [], s.get("mean"))}<p class="d">{e(note)}</p></div>')
