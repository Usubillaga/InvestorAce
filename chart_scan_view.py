"""chart-scan.html, chart-scan.de.html and chart-scan.es.html (owner, 1 Jan 2027): candles of every universe member with the
patterns of chart-scan.js, their losers and their record beside random entries.

The page is static; the browser loads scan/index.json and scan/<ticker>.json, which chart_scan_data.py writes after the
site build. A CSV chosen by the visitor stays in the browser. Standard library only. Display only: no label, score or
trading rule reads it, and the page says that a pattern is not the model's label."""
import json
from html import escape
from pathlib import Path

import i18n

ROOT = Path(__file__).resolve().parent
LANGS = {'en': 'English', 'de': 'Deutsch', 'es': 'Español'}
T = {
    'en': dict(
        locale='en-US', pct='%', title='Chart scan',
        ui=dict(csvt='Load CSV', ema='Lines', replay='Replay', save='Save picture', scan='Scan', back='Whole picture', rp='Play'),
        aria=dict(sym='Stock', c='Candlestick chart', rb='One candle back', rf='One candle forward', rs='Last visible candle', file='Load CSV'),
        play='Play', pause='Pause', loading='Loading candles …', noload='No candles for {k} right now.', empty='The candles are not online yet.',
        help='Drag to move, wheel or two fingers to zoom.', source='Daily candles: {s}, to {d}, adjusted for splits and dividends, not live.',
        own='Your own file; it stays in this browser.', only='Analysis, not advice.', brand='InvestorAce · Analysis, not advice',
        ohlc='O {o} H {h} L {l} C {c}', open='open', side=['Long signal', 'Short signal'],
        setups=dict(fib='Fibonacci pullback', sweep='Liquidity sweep', squeeze='Squeeze breakout', all='All'),
        how=dict(fib=['{x} of the rise before was given back, then the price turned up again.', '{x} of the drop before was given back, then the price turned down again.'],
                 sweep=['The price dipped under the last low ({x}) and closed above it again. Volume: {n}× the average.', 'The price rose over the last high ({x}) and closed below it again. Volume: {n}× the average.'],
                 squeeze=['{n} of the 12 candles before were unusually quiet, then the price closed above the high of the last ten candles ({x}).', '{n} of the 12 candles before were unusually quiet, then the price closed below the low of the last ten candles ({x}).']),
        why=dict(stop='Stopped out at {p}.', ema='Out at {p}: first 2 R ahead, then a close back beyond the EMA 9.', day='Closed at the end of the day at {p}.', open='Still open: neither stop nor exit reached.'),
        vol='{x}× volume', volc=['on a green candle', 'on a red candle'], brk='Broke above {p}', tries='after {n} tries',
        volt='This candle traded {x} times the average of the 20 before.', later='Ten candles later the price was {p}.',
        brkt='The price failed here {n} times before it closed above.', lean=['Leaning up', 'Leaning down', 'No clear direction'], ends=['Sellers', 'Buyers'],
        view='{n} candles in the picture; indicators of the last candle ({d}).', shown6='{n} signals in the picture; the 6 latest are shown, losers included.',
        shown='All signals in the picture are shown, losers included.', none='No signal in this picture.', tap='A signal is a chart pattern, not the model label. Tap one for a close-up and its proof.',
        trade=['Entry', 'Stop', 'Exit', 'Result'], agree='{n} of {m} indicators agreed', ind=dict(stoch='Stochastic', flow='Money flow'),
        state=dict(above='above', below='below', rising='rising', falling='falling', plus='positive', minus='negative'),
        worked='Did it work?', cols=['Signal', 'Count', 'Winners', 'Average R', 'Random R'], this='This stock', file='This file',
        better='Across all stocks the signals did clearly better than random entries.', worse='Across all stocks the signals did clearly worse than random entries.',
        same='Across all stocks the signals were not clearly better than random entries.',
        meth='{n} stocks, {y} years, after {c}% cost per trade. Replay does not change this table.', methown='All candles of your file, after {c}% cost per trade.',
        r='1 R = distance from entry to stop. Random = same stock, side, stop distance and exit.', guess='If it had to guess', few='Too few candles for an estimate.',
        range='In 30 candles the price is probably between {a} and {b}. In 8 of 10 measured stretches the move was smaller ({n} overlapping stretches).',
        dir=['Direction: rather up. That was right in {h} of cases so far; without the indicators it would be {b}.', 'Direction: rather down. That was right in {h} of cases so far; without the indicators it would be {b}.'],
        nodir='The indicators say nothing about the direction.', steps=['Reading the candles', 'Finding highs and lows', 'Comparing the averages', 'Checking the losers too'],
        min='A scan needs at least {m} candles; there are {n} so far.',
        young='Short history: {n} candles. Chart patterns start with candle {p}, the 30-candle estimate with candle {g}.', cols5='Missing columns: time, open, high, low, close', colv='Missing column: volume',
        sum='All {n} signals: {w} winners, average {a} R (random {r} R).'),
    'de': dict(
        locale='de-DE', pct='\u00a0%', title='Chart-Scan',
        ui=dict(csvt='CSV laden', ema='Linien', replay='Replay', save='Bild speichern', scan='Scan', back='Ganzes Bild', rp='Abspielen'),
        aria=dict(sym='Aktie', c='Kerzenchart', rb='Eine Kerze zurück', rf='Eine Kerze vor', rs='Letzte sichtbare Kerze', file='CSV laden'),
        play='Abspielen', pause='Pause', loading='Lade Kerzen …', noload='Für {k} gibt es gerade keine Kerzen.', empty='Die Kerzen sind noch nicht online.',
        help='Ziehen verschiebt, Mausrad oder zwei Finger zoomen.', source='Tageskerzen: {s}, bis {d}, um Splits und Dividenden bereinigt, nicht live.',
        own='Deine eigene Datei; sie bleibt in diesem Browser.', only='Analyse, keine Anlageberatung.', brand='InvestorAce · Analyse, keine Anlageberatung',
        ohlc='O {o} H {h} T {l} S {c}', open='offen', side=['Long-Signal', 'Short-Signal'],
        setups=dict(fib='Fibonacci-Rücklauf', sweep='Liquiditätsgriff', squeeze='Ausbruch aus der Ruhe', all='Alle'),
        how=dict(fib=['Der Anstieg davor wurde zu {x} zurückgenommen, dann drehte der Kurs wieder nach oben.', 'Der Rückgang davor wurde zu {x} zurückgenommen, dann drehte der Kurs wieder nach unten.'],
                 sweep=['Der Kurs lief kurz unter das letzte Tief ({x}) und schloss wieder darüber. Volumen: {n}× des Schnitts.', 'Der Kurs lief kurz über das letzte Hoch ({x}) und schloss wieder darunter. Volumen: {n}× des Schnitts.'],
                 squeeze=['{n} der 12 Kerzen davor waren ungewöhnlich ruhig, dann schloss der Kurs über dem Hoch der letzten zehn Kerzen ({x}).', '{n} der 12 Kerzen davor waren ungewöhnlich ruhig, dann schloss der Kurs unter dem Tief der letzten zehn Kerzen ({x}).']),
        why=dict(stop='Stop erreicht bei {p}.', ema='Ausstieg bei {p}: erst 2 R im Plus, dann Schluss wieder auf der falschen Seite der EMA 9.', day='Zum Handelsschluss beendet bei {p}.', open='Noch offen: weder Stop noch Ausstieg erreicht.'),
        vol='{x}× Volumen', volc=['auf einer grünen Kerze', 'auf einer roten Kerze'], brk='Ausbruch über {p}', tries='nach {n} Anläufen',
        volt='Diese Kerze hatte {x}-mal so viel Volumen wie der Schnitt der 20 davor.', later='Zehn Kerzen später stand der Kurs {p}.',
        brkt='Der Kurs scheiterte hier {n}-mal, bevor er darüber schloss.', lean=['Neigung nach oben', 'Neigung nach unten', 'Keine klare Richtung'], ends=['Verkäufer', 'Käufer'],
        view='{n} Kerzen im Bild; Indikatoren der letzten Kerze ({d}).', shown6='{n} Signale im Bild; gezeigt sind die 6 neuesten, auch die Verlierer.',
        shown='Gezeigt werden alle Signale im Bild, auch die Verlierer.', none='Kein Signal in diesem Bild.', tap='Ein Signal ist ein Chartmuster, nicht das Label des Modells. Antippen zeigt Nahaufnahme und Beleg.',
        trade=['Einstieg', 'Stop', 'Ausstieg', 'Ergebnis'], agree='{n} von {m} Indikatoren stimmten zu', ind=dict(stoch='Stochastik', flow='Geldfluss'),
        state=dict(above='darüber', below='darunter', rising='steigt', falling='fällt', plus='positiv', minus='negativ'),
        worked='Hat es funktioniert?', cols=['Signal', 'Anzahl', 'Gewinner', 'Schnitt in R', 'Zufall in R'], this='Diese Aktie', file='Diese Datei',
        better='Über alle Aktien waren die Signale klar besser als zufällige Einstiege.', worse='Über alle Aktien waren die Signale klar schlechter als zufällige Einstiege.',
        same='Über alle Aktien waren die Signale nicht klar besser als zufällige Einstiege.',
        meth='{n} Aktien, {y} Jahre, nach {c} % Kosten je Trade. Das Replay ändert diese Tabelle nicht.', methown='Alle Kerzen deiner Datei, nach {c} % Kosten je Trade.',
        r='1 R = Abstand vom Einstieg zum Stop. Zufall = gleiche Aktie, Richtung, Stop-Entfernung und Ausstiegsregel.', guess='Wenn ich raten müsste', few='Zu wenige Kerzen für eine Schätzung.',
        range='In 30 Kerzen liegt der Kurs wahrscheinlich zwischen {a} und {b}. In 8 von 10 gemessenen Fällen war die Bewegung kleiner ({n} überlappende Fälle).',
        dir=['Richtung: eher nach oben. Das traf bisher in {h} der Fälle zu, ohne Indikatoren wären es {b}.', 'Richtung: eher nach unten. Das traf bisher in {h} der Fälle zu, ohne Indikatoren wären es {b}.'],
        nodir='Zur Richtung geben die Indikatoren nichts her.', steps=['Lese die Kerzen', 'Suche Hochs und Tiefs', 'Vergleiche die Durchschnitte', 'Prüfe auch die Verlierer'],
        min='Der Scan braucht mindestens {m} Kerzen; bisher sind es {n}.',
        young='Kurze Historie: {n} Kerzen. Chartmuster gibt es ab der {p}. Kerze, die Schätzung für 30 Kerzen ab der {g}.', cols5='Spalten fehlen: Zeit, Open, High, Low, Close', colv='Spalte fehlt: Volume',
        sum='Alle {n} Signale: {w} Gewinner, Schnitt {a} R (Zufall {r} R).'),
    'es': dict(
        locale='es-ES', pct='\u00a0%', title='Escáner de gráficos',
        ui=dict(csvt='Cargar CSV', ema='Líneas', replay='Repetición', save='Guardar imagen', scan='Escanear', back='Imagen completa', rp='Reproducir'),
        aria=dict(sym='Acción', c='Gráfico de velas', rb='Una vela atrás', rf='Una vela adelante', rs='Última vela visible', file='Cargar CSV'),
        play='Reproducir', pause='Pausa', loading='Cargando velas …', noload='Ahora no hay velas de {k}.', empty='Las velas aún no están en línea.',
        help='Arrastra para mover; rueda o dos dedos para ampliar.', source='Velas diarias: {s}, hasta el {d}, ajustadas por splits y dividendos, no en directo.',
        own='Tu propio archivo; no sale de este navegador.', only='Análisis, no asesoramiento.', brand='InvestorAce · Análisis, no asesoramiento',
        ohlc='A {o} Máx {h} Mín {l} C {c}', open='abierta', side=['Señal alcista', 'Señal bajista'],
        setups=dict(fib='Retroceso de Fibonacci', sweep='Barrido de liquidez', squeeze='Ruptura tras la calma', all='Todas'),
        how=dict(fib=['La subida anterior se devolvió en un {x} y el precio volvió a girar al alza.', 'La caída anterior se devolvió en un {x} y el precio volvió a girar a la baja.'],
                 sweep=['El precio bajó del último mínimo ({x}) y cerró otra vez por encima. Volumen: {n}× la media.', 'El precio superó el último máximo ({x}) y cerró otra vez por debajo. Volumen: {n}× la media.'],
                 squeeze=['{n} de las 12 velas anteriores fueron muy tranquilas y el precio cerró por encima del máximo de las diez últimas ({x}).', '{n} de las 12 velas anteriores fueron muy tranquilas y el precio cerró por debajo del mínimo de las diez últimas ({x}).']),
        why=dict(stop='Saltó el stop en {p}.', ema='Salida en {p}: primero 2 R a favor y luego un cierre al otro lado de la EMA 9.', day='Cerrada al final de la sesión en {p}.', open='Sigue abierta: ni stop ni salida.'),
        vol='{x}× volumen', volc=['en una vela verde', 'en una vela roja'], brk='Ruptura de {p}', tries='tras {n} intentos',
        volt='Esta vela tuvo {x} veces el volumen medio de las 20 anteriores.', later='Diez velas después el precio estaba {p}.',
        brkt='El precio falló aquí {n} veces antes de cerrar por encima.', lean=['Inclinación al alza', 'Inclinación a la baja', 'Sin dirección clara'], ends=['Vendedores', 'Compradores'],
        view='{n} velas en la imagen; indicadores de la última vela ({d}).', shown6='{n} señales en la imagen; se muestran las 6 últimas, también las perdedoras.',
        shown='Se muestran todas las señales de la imagen, también las perdedoras.', none='No hay señales en esta imagen.', tap='Una señal es un patrón del gráfico, no la etiqueta del modelo. Tócala para verla de cerca con su prueba.',
        trade=['Entrada', 'Stop', 'Salida', 'Resultado'], agree='{n} de {m} indicadores coincidían', ind=dict(stoch='Estocástico', flow='Flujo de dinero'),
        state=dict(above='por encima', below='por debajo', rising='sube', falling='baja', plus='positivo', minus='negativo'),
        worked='¿Funcionó?', cols=['Señal', 'Número', 'Ganadoras', 'Media en R', 'Azar en R'], this='Esta acción', file='Este archivo',
        better='En el conjunto de acciones, las señales fueron claramente mejores que entrar al azar.', worse='En el conjunto de acciones, las señales fueron claramente peores que entrar al azar.',
        same='En el conjunto de acciones, las señales no fueron claramente mejores que entrar al azar.',
        meth='{n} acciones, {y} años, tras un {c} % de costes por operación. La repetición no cambia esta tabla.', methown='Todas las velas de tu archivo, tras un {c} % de costes por operación.',
        r='1 R = distancia de la entrada al stop. Azar = misma acción, dirección, distancia al stop y salida.', guess='Si tuviera que adivinar', few='Muy pocas velas para estimar.',
        range='Dentro de 30 velas el precio estará probablemente entre {a} y {b}. En 8 de cada 10 tramos medidos el movimiento fue menor ({n} tramos solapados).',
        dir=['Dirección: más bien al alza. Hasta ahora acertó en el {h} de los casos; sin indicadores sería el {b}.', 'Dirección: más bien a la baja. Hasta ahora acertó en el {h} de los casos; sin indicadores sería el {b}.'],
        nodir='Los indicadores no dicen nada sobre la dirección.', steps=['Leyendo las velas', 'Buscando máximos y mínimos', 'Comparando las medias', 'Revisando también las perdedoras'],
        min='El escaneo necesita al menos {m} velas; por ahora hay {n}.',
        young='Historia corta: {n} velas. Los patrones empiezan en la vela {p} y la estimación a 30 velas, en la vela {g}.', cols5='Faltan columnas: time, open, high, low, close', colv='Falta la columna volume',
        sum='Las {n} señales: {w} ganadoras, media {a} R (azar {r} R).'),
}


def page_path(lang):
    return 'chart-scan.html' if lang == 'en' else f'chart-scan.{lang}.html'


def render(lang):
    nav = ''.join(f'<a href="{page_path(k)}" hreflang="{k}"{" aria-current=page" if k == lang else ""}>{k.upper()}</a>' for k in LANGS)
    page = (ROOT / 'chart-scan-page.html').read_text(encoding='utf-8')
    for mark, text in (('__LANG__', lang), ('__TITLE__', escape(T[lang]['title'])), ('__HOME__', i18n.homepage(lang)), ('__NAV__', nav),
                       ('/*ENGINE*/', (ROOT / 'chart-scan.js').read_text(encoding='utf-8')),
                       ('/*TEXT*/', json.dumps(T[lang], ensure_ascii=False).replace('<', '\\u003c'))):
        page = page.replace(mark, text)
    return page


def site_pages():
    return [(page_path(lang), render(lang)) for lang in LANGS]
