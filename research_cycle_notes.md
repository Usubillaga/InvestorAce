# Zyklusbereinigung: unabhängiger SEC-Pilot (03.12.2026)

**Kein Freigabetest für ein neues Kauflabel.** In den 13 auswertbaren
Sektorjahren mit zehn vor dem letzten Abschluss liegenden Geschäftsjahren blieb die normalisierte
Variante im Durchschnitt um 5,62 Prozentpunkte hinter der unbereinigten.
Viermal wählten die Verfahren verschiedene Aktien. Das Ergebnis kippt, wenn 2025 als Signaljahr weggelassen wird. Bei einem Sechsjahresfenster fällt der Rückstand kleiner aus.
Das spricht für mehr Primärdaten und einen unabhängigen Test, nicht für das
Ersetzen eines Labels.

| Fenster / Paar | Sektorjahre | Abweichende Auswahl | Ø bereinigt − roh |
| --- | ---: | ---: | ---: |
| 10 vorangegangene Jahre, Standardpaare | 13 | 4 | −5,62 pp |
| Halbleiter: MU / AMAT | 6 | 1 | +0,70 pp |
| Industrie: CAT / DE | 7 | 3 | −11,04 pp |
| Auto: F / GM | 0 | – | n. v. |
| 10 Jahre, Auto-Sensitivität GM / TSLA (separat) | 5 | 0 | 0,00 pp |
| 6 vorangegangene Jahre, Standardpaare | 21 | 8 | −1,14 pp |
| 10 Jahre einschließlich des letzten Abschlusses | 15 | 4 | −4,87 pp |
| 10 vorangegangene Jahre, ohne Signaljahr 2025 | 11 | 3 | +5,30 pp |
| 10 Jahre, Signaljahre 2022–2025 | 8 | 1 | −16,42 pp |

Die große Abweichung im Saisonfenster vom Juli 2025 bis Juli 2026 ist CAT
statt DE in der rohen Variante (+156,35 % gegen +25,01 %, auf Basis des
dividendenbereinigten Kursdienstes). Gleichgewichtete Paar-Benchmarks liegen
sowohl über der rohen als auch der bereinigten Variante in der Zehnjahresprobe.
Durchschnittliche Rendite ist kein CAGR. Sie ist hier nur ein Diagnosemaß.
Die Signaljahre 2022–2025 bilden eine deskriptive Teilprobe, kein Out-of-Sample-Test.

## Reproduktion

Python 3.10+; keine Drittbibliotheken oder Konto-/Handelszugriffe.
```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest -v research_cycle_test.py
python research_cycle_backtest.py --cache /tmp/cycle-cache \
  --download --sec-user-agent "Organisation analyst@example.org" \
  --out /tmp/cycle-results.json
# Nochmal offline: --download und --sec-user-agent weglassen.
```
Beim Abruf den Platzhalter durch einen echten SEC-Fair-Access-Kontakt ersetzen.
Der Forschungsbericht protokolliert die SHA-256-Hashes der geladenen Provider-
Antworten, alle verwendeten SEC-Accession-Nummern, Stichtage, Auswahl und Returns.
Die lokal ausgeführte Stichprobe nutzte am 03.12.2026 geladene Antworten; spätere
Abrufe können bei Revisionen des Kursanbieters abweichen. Rohdaten werden nicht
ins Repo kopiert.

## Methode und Grenzen

* Feste kleine US-Paare, je Stichtag 30. Juni 2015–2025. Ausschließlich
  konsolidierte SEC-10-K-/10-K/A-XBRL-Angaben vor dem Stichtag, verbunden über
  Periode und Accession; später bekannt gewordene Daten kommen nicht rückwirkend
  zum Einsatz. Nahe Duplikate desselben Geschäftsjahres zählen nur einmal;
  widersprüchliche Perioden ohne belastbaren Abgleich bleiben offen.
* Roh: operatives Ergebnis / Marktkapitalisierung; bereinigt: durchschnittliche
  operative Marge der 10 lückenlosen Geschäftsjahre **vor** dem letzten
  bekannten Geschäftsjahr (11 bekannte Abschlüsse nötig) × Umsatz des
  letzten verfügbaren Geschäftsjahres / dieselbe Marktkapitalisierung. Die
  Positionsgröße 1 je Sektorpaar ist für beide gleich; keine US-Sektor-Gewichte,
  kein Markettiming und kein Entfernen verlustreicher Jahre. Dies ist ein
  Bewertungsproxy, **kein KGV, kein EV/EBIT** (Fremdkapital, Zinslast, Steuern und
  Finanzierungssegmente können die Vergleichbarkeit wesentlich verändern).
* Marktkapitalisierung aus Nominalkurs bis Stichtag und vorab offengelegten
  Aktienzahlen; Tesla-Splits werden anhand der Unternehmensmeldungen
  rückgerechnet. Einkauf frühestens zum nächsten Sitzungsschluss, Verkauf zum
  entsprechenden Schluss ein Jahr später, per dividendenbereinigter
  Schlusskursreihe. Paare ohne gemeinsame Kurs-/Handelstage oder bestätigte
  Inputs werden gemeinsam ausgelassen; keine Kosten oder Steuern.
* Für Ford sind im standardisierten SEC-Datensatz nicht alle benötigten
  Margen-/Aktienzahlreihen konsistent verfügbar. GM/TSLA ist eine eigene
  Machbarkeitsprobe mit anderer Geschäftsstruktur und kein Ersatz im Basistest.
  International tätige Firmen in der Probe sind alle US-Emittenten; keine
  Aussage zur internationalen SEC-/ESEF-Abdeckung.
* Die Auswahl heutiger Unternehmen hat Survivorship Bias. Die wenigen
  Sektorjahre sind miteinander korreliert, keine kausale/out-of-sample
  Validierung. Rohdatenanbieter können Korrekturen nachliefern. Ein
  produktionsreifer Test braucht ein historisch handelbares Branchenuniversum
  einschließlich Delistings, geprüfte historische Aktienzahlen, harmonisierte
  Geschäftsumfänge, ein geeignetes EV/EBIT- oder konservatives Nettoergebnis-
  Modell inklusive Finanzierungsarmen, ein vorab fixiertes Bewertungskriterium
  und unabhängige Zeitfenster. Dieser Pilot testet nur die
  Bewertungsumstellung, nicht die Klassifizierung, Zusatzabschläge oder
  InvestorAce-Signalregeln.

Quellen: [SEC EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces),
direkte SEC Companyfacts-Endpunkte mit den CIKs im Skript und historische
Yahoo-Finance-Chartdaten. Tesla: [5:1](https://ir.tesla.com/press-release/tesla-announces-five-one-stock-split),
[3:1](https://ir.tesla.com/press-release/tesla-announces-three-one-stock-split).
