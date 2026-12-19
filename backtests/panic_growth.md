# Panic buys of steady growers (Pine exits)

Thermometer panic signals (close ≤ 20) 2012-06-01 → 2026-12-18: 6. TOP = steady-growth score top fifth of liquid stocks, ALL = every scored liquid stock, SPX = S&P 500. Equal weight, next close, 0.1% per fill. Stocks include dividends. SPX is a price-only reference. Unfilled weight stays in cash at 0%. Missing sale or mark leaves a basket unresolved. **Descriptive only: 6 events cannot be tested for significance.** Survivorship: today's SEC ticker map.

Check against panic_history.py: missing none; extra none.

## Per signal (exit at euphoria ≥ 90)

| Signal | Heat | Names TOP/ALL | Exit | Sessions | TOP | ALL | SPX | TOP − ALL |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2015-08-24 | 6.5 | 114/574 | 2017-03-02 | 382 | +19.7% | +27.1% | +27.3% | -7.4% |
| 2016-01-15 | 18.3 | 111/558 | 2017-03-02 | 282 | +27.7% | +36.4% | +26.4% | -8.7% |
| 2018-12-19 | 19.2 | 143/715 | 2019-12-23 | 253 | +38.3% | +33.4% | +30.4% | +5.0% |
| 2020-02-27 | 19.5 | 151/755 | 2021-04-06 | 277 | +56.5% | +48.8% | +37.6% | +7.6% |
| 2022-03-07 | 17.2 | 210/1052 | 2023-07-14 | 339 | +12.8% | +5.3% | +7.8% | +7.5% |
| 2025-04-04 | 5.8 | 245/1225 | 2026-12-18 (open) | 428 | +34.3% | — | +44.1% | — |

## Execution audit and S&P 500 membership sensitivity (euphoria)

Stress assumes 30 bp per fill including 20 bp extra slippage. Historical membership is restricted to available symbols and scores. Missing delistings and SEC revisions can still bias the comparison. End-list uses the last available list (2026-08-18) retrospectively as a biased control. Dashes indicate missing coverage.

IRDM holdings converted on 2026-12-17 are marked at $27 cash plus 0.4 RKLB shares per share. The stock leg follows RKLB total return until the basket exit. [Merger terms](https://investors.rocketlabcorp.com/news-releases/news-release-details/rocket-lab-completes-iridium-acquisition-creating-end-end-space).

| Signal | Cash slots ALL | Unresolved ALL | TOP / ALL stress | Members | Absent symbols | Scored | Then TOP / ALL | End-list TOP / ALL |
|---|---:|---:|---|---:|---:|---:|---|---|
| 2015-08-24 | 0 | 0 | +19.2% / +26.6% | 500 | 130 | 278 | +28.9% / +29.1% | +30.3% / +35.4% |
| 2016-01-15 | 0 | 0 | +27.2% / +35.9% | 504 | 131 | 280 | +30.6% / +33.9% | +31.4% / +37.5% |
| 2018-12-19 | 0 | 0 | +37.8% / +32.8% | 505 | 96 | 320 | +38.3% / +31.8% | +44.0% / +37.0% |
| 2020-02-27 | 0 | 0 | +55.8% / +48.2% | 505 | 82 | 342 | +44.8% / +37.8% | +49.2% / +43.1% |
| 2022-03-07 | 0 | 0 | +12.3% / +4.8% | 505 | 60 | 426 | +9.9% / +7.2% | +13.1% / +11.4% |
| 2025-04-04 | 0 | 1 | +34.1% / — | 503 | 31 | 452 | +31.2% / — | +36.9% / +54.9% |

## Exit rules (means over signals)

| Exit | Mean sessions | TOP | ALL | SPX | TOP − ALL | TOP wins | Sold within 5 sessions TOP / ALL |
|---|---:|---:|---:|---:|---:|---:|---:|
| euphoria | 327 | +31.5% | — | +28.9% | — | 3/5 | 0% / 0% |
| euphoria_decline | 328 | +31.5% | — | +29.0% | — | 3/5 | 0% / 0% |
| cross | 327 | +11.8% | — | +28.9% | — | 2/5 | 5% / 4% |
| close | 327 | +1.5% | +1.9% | +28.9% | -0.4% | 2/6 | 68% / 70% |
| close_after_63 | 327 | +14.0% | +14.1% | +28.9% | -0.1% | 3/6 | 0% / 0% |

## Fixed holding periods (sessions)

| Hold | n | TOP | ALL | SPX | TOP wins |
|---|---:|---:|---:|---:|---:|
| 63 | 6 | +9.9% | +10.1% | +10.3% | 2/6 |
| 126 | 6 | +12.3% | +12.6% | +13.9% | 3/6 |
| 252 | 6 | +25.0% | +27.2% | +21.2% | 3/6 |

## Decision

Rule fixed before the run: TOP beats ALL in all signals but at most one and on average (euphoria exit). TOP wins 3 of 5 comparable pairs, mean —.

**Verdict:** unresolved prices prevent a verdict.

## Scanner

Thermometer on 2026-12-18: 51.2 — no buy signal (needs ≤ 20).

| # | Stock | Score | Close | vs SMA 200 | Rel. volume | SMA rule now | InvestorAce | Buy ≤ |
|---:|---|---:|---:|---:|---:|---|---|---:|
| 1 | SCHW | 0.80 | 92.78 | -3.7% | 1.84 | sell | — | — |
| 2 | ENVA | 0.79 | 168.96 | -9.3% | 1.83 | sell | — | — |
| 3 | WDAY | 0.79 | 164.01 | +3.1% | 2.4 | — | — | — |
| 4 | DT | 0.79 | 51.70 | +12.0% | 1.33 | — | Hold Negative | — |
| 5 | ADSK | 0.77 | 222.76 | -4.8% | 2.48 | sell | Hold Positive | 148.5 |
| 6 | APPF | 0.77 | 212.46 | +13.2% | 2.44 | — | — | — |
| 7 | OKTA | 0.75 | 223.88 | +55.4% | 1.39 | — | — | — |
| 8 | QTWO | 0.75 | 59.42 | +5.4% | 2.2 | — | — | — |
| 9 | VIRT | 0.75 | 54.57 | -1.1% | 1.37 | sell | — | — |
| 10 | CF | 0.74 | 108.95 | -9.2% | 2.64 | sell | — | — |
| 11 | DDOG | 0.74 | 203.12 | -2.6% | 1.25 | sell | — | — |
| 12 | TWLO | 0.74 | 168.91 | -16.0% | 2.57 | sell | — | — |
| 13 | PODD | 0.74 | 137.76 | -13.7% | 1.32 | sell | — | — |
| 14 | STT | 0.73 | 154.68 | -6.1% | 2.7 | sell | — | — |
| 15 | AGYS | 0.73 | 107.42 | +10.9% | 1.44 | — | — | — |
| 16 | DXCM | 0.73 | 79.15 | +4.0% | 5.65 | — | — | — |
| 17 | STX | 0.72 | 613.57 | -14.3% | 1.81 | sell | — | — |
| 18 | GLW | 0.72 | 111.62 | -27.2% | 1.03 | sell | — | — |
| 19 | CVLT | 0.72 | 179.37 | +37.3% | 2.1 | — | — | — |
| 20 | MA | 0.72 | 654.80 | +17.5% | 2.52 | — | — | — |
