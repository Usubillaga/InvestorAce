"""Read-only US breadth panel for the native InvestorAce market views."""
import re

LABELS = {
    'de': ('US-Marktbreite · RSP / SPY',
           'RSP gewichtet gleich, SPY nach Börsenwert. Ein steigendes Verhältnis bedeutet nicht, dass Aktien insgesamt steigen.',
           'Nur Beobachtung. Die Unter-17-Kaufregel bleibt unverändert.',
           'Ergebnis des Backtests',
           'Der 20-Tage-Filter ließ 3 von 10 Paniksignalen zu. Nach 252 Handelstagen: +6,2 % mit Filter und +4,8 % ohne Filter bei gleichem Kapitaleinsatz. Ohne die zwei Signale von 2008 lag der Filter 2,3 Prozentpunkte zurück. Kein stabiler Vorteil.',
           'Dividenden- und splitbereinigte USD-Schlusskurse über den gemeinsamen InvestorAce-Datenfeed.',
           'Schlusskurse werden geladen …'),
    'en': ('US market breadth · RSP / SPY',
           'RSP weights the S&P 500 equally; SPY weights by market cap. A rising ratio does not mean stocks are rising overall.',
           'Observation only. The Under-17 buy rule is unchanged.',
           'Backtest result',
           'The 20-session filter took 3 of 10 panic signals. After 252 sessions: +6.2% with the filter vs. +4.8% with equal capital exposure and no filter. Excluding the two 2008 signals, the filter trailed by 2.3 percentage points. No robust edge.',
           'Dividend- and split-adjusted USD closes through the shared InvestorAce data feed.',
           'Loading closing prices …'),
    'es': ('Amplitud del mercado de EE. UU. · RSP / SPY',
           'RSP equipondera el S&P 500 y SPY lo pondera por capitalización. Un ratio al alza no implica que la bolsa en conjunto suba.',
           'Solo observación. La regla de compra por debajo de 17 no cambia.',
           'Resultado del backtest',
           'El filtro de 20 sesiones aceptó 3 de 10 señales de pánico. A 252 sesiones: +6,2 % con el filtro y +4,8 % sin filtro con la misma exposición. Sin las dos señales de 2008, el filtro quedó 2,3 puntos porcentuales por detrás. No hay una ventaja robusta.',
           'Cierres en dólares ajustados por dividendos y desdoblamientos, a través del feed compartido de InvestorAce.',
           'Cargando precios de cierre …'),
}

CSS = (
    '.ia-rsp{margin:18px 0;padding:16px;border:1px solid #394c61;border-radius:12px;background:#151e2a;color:#ecf2f8}'
    '.ia-rsp .ia-rsp-meta,.ia-rsp figcaption{color:#acbdcf;font-size:.86rem}'
    '.ia-rsp .ia-rsp-terms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:12px 0}'
    '.ia-rsp-terms div{border:1px solid #3b5065;border-radius:8px;padding:8px;min-width:0}'
    '.ia-rsp-terms strong,.ia-rsp-terms small{display:block;font-variant-numeric:tabular-nums}'
    '.ia-rsp figure{margin:8px 0}.ia-rsp svg{display:block;width:100%;height:130px}'
    '.ia-rsp summary{cursor:pointer}.ia-rsp a{color:#8adbc9}'
)

NAV_END = re.compile(r'<nav\b[^>]*\bid=["\']investorace-research-nav["\'][^>]*>.*?</nav>',
                     re.IGNORECASE | re.DOTALL)


def panel(language):
    lang = language if language in LABELS else 'en'
    title, intro, qualifier, label, evidence, data, loading = LABELS[lang]
    # The locale strings and URL below are fixed source code, not feed input.
    return (f'<section id="market-breadth" data-ia-rsp="{lang}" class="ia-rsp" aria-labelledby="market-breadth-title">'
            f'<style>{CSS}</style><h2 id="market-breadth-title">{title}</h2><p>{intro}</p>'
            f'<div data-ia-rsp-reading aria-live="polite"><p class="ia-rsp-meta">{loading}</p></div>'
            f'<p><strong>{qualifier}</strong></p><details><summary>{label}</summary><p>{evidence}</p></details>'
            f'<p class="ia-rsp-meta">{data} <a href="https://finance.yahoo.com/quote/RSP/history/">RSP</a>'
            ' · <a href="https://finance.yahoo.com/quote/SPY/history/">SPY</a></p>'
            '<script src="market-breadth.js" defer></script></section>')


def embed_scoreboard(html, language):
    if ' data-ia-rsp=' in html:
        return html
    return NAV_END.sub(lambda match: match.group(0) + panel(language), html, count=1)
