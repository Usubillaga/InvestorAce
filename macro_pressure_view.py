"""Market Monitor markup and assets for the observational macro watch."""
from pathlib import Path

TITLES = {
    'en': ('Macro pressure alert','No confirmed reading available.'),
    'es': ('Alerta de presión macro','Sin lectura confirmada disponible.'),
    'de': ('Makro-Druckalarm','Keine bestätigte Messung verfügbar.'),
}


def panel(lang):
    title, unavailable = TITLES[lang]
    return (f'<section class="credit-panel" id="macro-pressure" data-macro-pressure="{lang}">'
            f'<h2>{title}</h2><p data-macro-reading role="status">{unavailable}</p>'
            '<p><a href="https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.USD.EUR.SP00.A">ECB</a>'
            ' · <a href="https://fred.stlouisfed.org/series/DFII10">FRED · 10Y real</a>'
            ' · <a href="https://fred.stlouisfed.org/series/BAMLH0A0HYM2">FRED · High Yield</a></p>'
            '</section><script src="/InvestorAce/macro-pressure-panel.js" defer></script>')


def pages():
    name='macro-pressure-panel.js'
    return [(Path(name),Path(__file__).with_name(name).read_text(encoding='utf-8'))]
