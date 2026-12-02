# Global Insider Scanner: first version
Read-only. No portfolio orders, automatic recommendations, changes to scores, position sizing or existing InvestorAce insider summaries.

| Region | Source and mode | Signal meaning and limitations |
|---|---|---|
| USA | [SEC EDGAR daily Form 4 indexes and filings](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data); automatic where available | Positive, non-derivative acquisition with transaction code P and reported price. P includes private purchases: no inference that it took place on an exchange. No assumption of USD when code/filing cannot establish price currency unambiguously. Amendments are marked review, not independent buying signals. No verified market-buy aggregate or cluster from these rows. |
| Mainland China | [Shanghai SSE disclosure](https://www.sse.com.cn/regulation/supervision/change/) and [Shenzhen SZSE public disclosure](https://www.szse.cn/disclosure/), automatic | Positive A-share secondary-market/auction trades. No awards or unclassified holding changes; SZSE restricts to insider themself. Shenzhen shares and notional are approximate because the source displays units of 10,000 shares. Shanghai shows trade and form dates; Shenzhen only trade date in this report. SZSE turnover is not an issuer-reported total. Beijing and Hong Kong are not connected. |
| Germany | [BaFin Directors Dealings](https://portal.mvp.bafin.de/database/DealingsInfo/start.do), automatic via public results and official detail XML, within bounds | Reports equity buys on supported explicit venue MICs. Uses the BaFin activation/publication date. Keeps reported notional and ISIN. Quantity is left blank rather than inferred from the rounded displayed price. Blank, off-venue and unsupported MICs are not counted. |
| Rest of Europe | [EU MAR Article 19](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32014R0596), [BaFin](https://www.bafin.de/DE/UnternehmenMaerkte/Emittenten/Transparenzpflichten/DirectorsDealings/directorsdealings_node.html), [AMF BDIF](https://bdif.amf-france.org/), FCA or SIX for relevant venues; manual | Reports are not equivalent to a trade census; regimes and thresholds differ. Enter only explicit exchange share purchases from a supported primary-source host after manual review. No automatic venue coverage yet. |
| Japan | [JPX TDnet](https://www.jpx.co.jp/english/equities/listing/disclosure/tdnet/index.html), [FSA/EDINET large shareholding reports](https://www.fsa.go.jp/common/shinsei/tairyohoyu/index.html); manual | Ownership changes, threshold crossings and filings about buybacks are not automatically insider purchases. Enter only explicitly documented insider share purchases. No automatic venue coverage yet. |

Run, using an analyst-configured SEC Fair Access User-Agent with an appropriate project contact:

    export SEC_USER_AGENT='Project team contact@example.org'
    python global_insider_scan.py --as-of 2026-12-02 --days 3 --sec-limit 100 --cn-pages 10 --out reports/global-insider

The cap is explicit and bounded; incomplete indexes, missing filings, capped pages, and unconfigured regions are visible. A closed or unavailable SEC daily index is not evidence that there were no purchases. The SEC window is for completed New York filing weekdays, not transaction dates. Official 2026 EDGAR holidays are skipped (other years use weekdays only). A daytime run never expects a same-day SEC index; the Chinese feeds filter by transaction dates with a publication cutoff where available. Rows are deduplicated conservatively; the scanner is not an amendment reconciler. Missing prices, gifts, option exercises, equity awards, transfers, related people excluded by the source filter, or ambiguous disposition categories do not qualify. Only confirmed market categories in the source are displayed as exchange purchases.

The optional, analyst-reviewed CSV uses UTF-8 and these exact header names, with one confirmed exchange share purchase per row:

    market,ticker,issuer,owner,role,transaction_date,publication_date,shares,price,currency,classification,source_url,reference

Use market EU or JP, ISO dates, a three-letter currency, classification market_purchase, an official supported HTTPS URL, and the original source's identifier, page, or exact row locator. The import checks formatting and approved domains, not the contents of linked filings. No automatic cluster is computed across incompatible regimes, currencies or coverage. Keep the primary evidence for all imports.

Outputs: filterable HTML, JSON with machine-readable coverage, and CSV. The draft GitHub workflow can produce these as downloadable artifacts, not a public Pages deployment. Continuous market-wide monitoring is not live until a workflow is merged and observed. JPX's [paid programmatic TDnet feed](https://www.jpx.co.jp/english/markets/paid-info-listing/tdnet/02.html) is an option if coverage/scope is separately approved; it is not a US Form 4 equivalent.
