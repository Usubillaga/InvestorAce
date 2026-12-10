# Dónde encontrar las cifras primarias

Probado en este entorno (dic. 2026). Las peticiones a SEC necesitan un User-Agent; usa uno genérico, nunca el correo del usuario.

## Empresas de EE. UU. (y ADR que presentan 6-K)

1. **Buscar el comunicado de resultados** con la búsqueda de texto completo de EDGAR. `data.sec.gov` puede estar bloqueado, pero `efts.sec.gov` y `www.sec.gov/Archives` funcionan.
   ```bash
   UA="InvestorAce research bot research@example.com"
   curl -s -A "$UA" "https://efts.sec.gov/LATEST/search-index?q=%22Salesforce%22&forms=8-K,10-Q&dateRange=custom&startdt=2026-08-15&enddt=2026-12-03" \
     | python3 -c "import json,sys; [print(h['_source']['form'], h['_source']['file_date'], h['_source']['ciks'], h['_id'], h['_source'].get('file_description')) for h in json.load(sys.stdin)['hits']['hits'][:12]]"
   ```
   El comunicado es el EX-99.1 del 8-K con la fecha de resultados. El `_id` es `<acceso>:<archivo>`; el CIK sale de `ciks`.
2. **Descargarlo:** `https://www.sec.gov/Archives/edgar/data/<CIK sin ceros>/<acceso sin guiones>/<archivo>`. Para leerlo, quita etiquetas: `re.sub(r'<[^>]+>',' ',t)` + `html.unescape` + espacios simples.
3. **Qué buscar en el texto:**
   - "Total revenues" en la cuenta de resultados, con columnas trimestre actual / año anterior / 9 meses / 9 meses.
   - "Net income", "Diluted net income per share", "Shares used in computing diluted".
   - "Net cash provided by operating activities" y "Capital expenditures" (o "Purchases of property"); también "Free cash flow" si la empresa lo publica.
   - En el balance (columnas: fecha actual, cierre del ejercicio): deuda y patrimonio.
   - La tabla de guía ("Guidance", "Outlook").
4. **Trimestre anterior y guía previa:** el 8-K EX-99.1 del trimestre anterior. Sirve para el gráfico y para ver si la guía sube o baja.

## Cotización y reacción

Herramientas de TradingView (MCP), si están conectadas:

- `mcp-tv-get-symbol-data` con columnas `close`, `postmarket_close`, `postmarket_change`, `price_52_week_high`, `price_52_week_low`. El precio fuera de hora es orientativo; dilo así.
- `mcp-tv-get-ohlcv` para los cierres diarios y la reacción de la sesión siguiente.

## Lectura de InvestorAce (dentro del repositorio)

```bash
R=$(git ls-tree --name-only origin/main history/runs/ | sort | tail -1)
git show origin/main:$R | python3 -c "import json,sys; d=json.load(sys.stdin); o=d['CRM']['opportunity']; print(o['label'], o['score'], o['price_thresholds']['buy'], o['financial_period'])"
```

Di siempre hasta qué fecha llegan los datos del modelo (`financial_period`): suele ir un trimestre por detrás de los resultados recién publicados.

## Empresas europeas

Comunicados en la web de relación con inversores de la empresa (PDF). El valor del trimestre, la comparación y la guía se toman de ahí, nunca de agregadores.

## MarketScreener: solo para contrastar a mano

Decisión del usuario (10 dic 2026): MarketScreener sirve para **comprobar a mano** una cifra concreta (consenso, número de acciones, fecha de resultados) cuando la fuente primaria es confusa. Nunca es la fuente de una cifra de la tarjeta, nunca se cita en `fuentes` como origen de un dato y nunca se lee de forma automática (no tiene API y sus condiciones de uso no permiten extraer datos). Si MarketScreener y el comunicado no coinciden, manda el comunicado; anota la diferencia en `notas`.
