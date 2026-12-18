# Panic buys of steady growers (Pine exits)

Thermometer panic signals (close ≤ 20) 2012-06-01 → 2026-12-17: 6. TOP = steady-growth score top fifth of liquid stocks, ALL = every scored liquid stock, SPX = S&P 500. Equal weight, next close, 0.1% per fill. Stocks include dividends. SPX is a price-only reference. Unfilled weight stays in cash at 0%. Missing sale or mark leaves a basket unresolved. **Descriptive only: 6 events cannot be tested for significance.** Survivorship: today's SEC ticker map.

Check against panic_history.py: missing none; extra none.

## Per signal (exit at euphoria ≥ 90)

| Signal | Heat | Names TOP/ALL | Exit | Sessions | TOP | ALL | SPX | TOP − ALL |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2015-08-24 | 6.5 | 114/574 | 2017-03-02 | 382 | +19.7% | +27.1% | +27.3% | -7.4% |
| 2016-01-15 | 18.4 | 111/558 | 2017-03-02 | 282 | +27.7% | +36.4% | +26.4% | -8.7% |
| 2018-12-19 | 19.1 | 143/715 | 2019-12-23 | 253 | +38.3% | +33.4% | +30.4% | +5.0% |
| 2020-02-27 | 19.5 | 151/756 | 2021-04-06 | 277 | +56.5% | +48.8% | +37.6% | +7.6% |
| 2022-03-07 | 17.2 | 210/1054 | 2023-07-14 | 339 | +12.8% | +5.3% | +7.8% | +7.5% |
| 2025-04-04 | 5.8 | 245/1227 | 2026-12-17 (open) | 427 | +33.1% | +45.7% | +42.0% | -12.6% |

## Execution audit and S&P 500 membership sensitivity (euphoria)

Stress assumes 30 bp per fill including 20 bp extra slippage. Historical membership is restricted to available symbols and scores. Missing delistings and SEC revisions can still bias the comparison. End-list uses the last available list (2026-08-18) retrospectively as a biased control. Dashes indicate missing coverage.

IRDM holdings converted on 2026-12-17 are marked at $27 cash plus 0.4 RKLB shares per share. The stock leg follows RKLB total return until the basket exit. [Merger terms](https://investors.rocketlabcorp.com/news-releases/news-release-details/rocket-lab-completes-iridium-acquisition-creating-end-end-space).

| Signal | Cash slots ALL | Unresolved ALL | TOP / ALL stress | Members | Absent symbols | Scored | Then TOP / ALL | End-list TOP / ALL |
|---|---:|---:|---|---:|---:|---:|---|---|
| 2015-08-24 | 0 | 0 | +19.2% / +26.6% | 500 | 129 | 278 | +28.9% / +29.1% | +30.3% / +35.4% |
| 2016-01-15 | 0 | 0 | +27.2% / +35.9% | 504 | 130 | 280 | +30.6% / +33.9% | +31.4% / +37.5% |
| 2018-12-19 | 0 | 0 | +37.8% / +32.8% | 505 | 95 | 320 | +38.3% / +31.8% | +44.0% / +37.0% |
| 2020-02-27 | 0 | 0 | +55.8% / +48.2% | 505 | 81 | 342 | +44.8% / +37.8% | +49.2% / +43.1% |
| 2022-03-07 | 0 | 0 | +12.3% / +4.9% | 505 | 59 | 427 | +9.9% / +7.2% | +13.1% / +11.4% |
| 2025-04-04 | 0 | 0 | +32.8% / +45.4% | 503 | 30 | 453 | +29.2% / +44.9% | +33.9% / +53.5% |

## Exit rules (means over signals)

| Exit | Mean sessions | TOP | ALL | SPX | TOP − ALL | TOP wins | Sold within 5 sessions TOP / ALL |
|---|---:|---:|---:|---:|---:|---:|---:|
| euphoria | 327 | +31.3% | +32.8% | +28.6% | -1.5% | 3/6 | 0% / 0% |
| euphoria_decline | 328 | +31.3% | +32.7% | +28.7% | -1.4% | 3/6 | 0% / 0% |
| cross | 327 | +11.8% | +13.6% | +28.6% | -1.8% | 2/6 | 5% / 4% |
| close | 327 | +1.5% | +1.9% | +28.6% | -0.4% | 2/6 | 68% / 70% |
| close_after_63 | 327 | +14.1% | +14.1% | +28.6% | -0.0% | 3/6 | 0% / 0% |

## Fixed holding periods (sessions)

| Hold | n | TOP | ALL | SPX | TOP wins |
|---|---:|---:|---:|---:|---:|
| 63 | 6 | +9.9% | +10.1% | +10.3% | 2/6 |
| 126 | 6 | +12.3% | +12.6% | +13.9% | 3/6 |
| 252 | 6 | +25.1% | +27.2% | +21.2% | 3/6 |

## Decision

Rule fixed before the run: TOP beats ALL in all signals but at most one and on average (euphoria exit). TOP wins 3 of 6 comparable pairs, mean -1.5%.

**Verdict:** the score did not help in these panics.

## Scanner

Thermometer on 2026-12-17: 42.4 — no buy signal (needs ≤ 20).

| # | Stock | Score | Close | vs SMA 200 | Rel. volume | SMA rule now | InvestorAce | Buy ≤ |
|---:|---|---:|---:|---:|---:|---|---|---:|
| 1 | SCHW | 0.80 | 91.96 | -4.5% | 0.85 | — | — | — |
| 2 | ENVA | 0.79 | 168.11 | -9.7% | 1.16 | sell | — | — |
| 3 | WDAY | 0.79 | 162.49 | +2.2% | 1.24 | — | — | — |
| 4 | DT | 0.79 | 50.47 | +9.5% | 1.21 | — | Hold Negative | — |
| 5 | ADSK | 0.77 | 218.53 | -6.7% | 1.04 | sell | Hold Positive | 148.84 |
| 6 | APPF | 0.77 | 203.38 | +8.5% | 0.85 | — | — | — |
| 7 | OKTA | 0.75 | 212.77 | +48.4% | 0.72 | — | — | — |
| 8 | QTWO | 0.75 | 57.88 | +2.7% | 0.88 | — | — | — |
| 9 | VIRT | 0.75 | 53.78 | -2.4% | 1.02 | sell | — | — |
| 10 | CF | 0.74 | 107.07 | -10.8% | 1.07 | sell | — | — |
| 11 | DDOG | 0.74 | 201.23 | -3.3% | 0.9 | — | — | — |
| 12 | PODD | 0.74 | 143.25 | -10.5% | 0.73 | — | — | — |
| 13 | TWLO | 0.74 | 177.18 | -11.8% | 1.06 | sell | — | — |
| 14 | STT | 0.73 | 154.72 | -6.0% | 1.95 | sell | — | — |
| 15 | AGYS | 0.73 | 105.20 | +8.8% | 1.14 | — | — | — |
| 16 | DXCM | 0.73 | 79.50 | +4.6% | 1.12 | — | — | — |
| 17 | STX | 0.72 | 630.78 | -11.7% | 1.37 | sell | — | — |
| 18 | GLW | 0.72 | 111.99 | -27.1% | 1.03 | sell | — | — |
| 19 | CVLT | 0.72 | 172.70 | +32.7% | 1.21 | — | — | — |
| 20 | MA | 0.72 | 645.77 | +16.0% | 1.12 | — | — | — |
