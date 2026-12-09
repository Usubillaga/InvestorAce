# Panic buys of steady growers (Pine exits)

Thermometer panic signals (close ≤ 20) 2012-06-01 → 2026-12-08: 6. TOP = steady-growth score top fifth of liquid stocks, ALL = every scored liquid stock, SPX = S&P 500. Equal weight, buy at the close after the signal, 0.1% per side, dividend-adjusted. **Descriptive only: 6 events cannot be tested for significance.** Survivorship: today's SEC ticker map.

Check against panic_history.py: missing none; extra none.

## Per signal (exit at euphoria ≥ 90)

| Signal | Heat | Names TOP/ALL | Exit | Sessions | TOP | ALL | SPX | TOP − ALL |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2015-08-24 | 6.5 | 114/574 | 2017-03-02 | 382 | +19.7% | +27.1% | +27.3% | -7.4% |
| 2016-01-15 | 18.4 | 111/558 | 2017-03-02 | 282 | +27.7% | +36.4% | +26.4% | -8.7% |
| 2018-12-19 | 19.1 | 143/715 | 2019-12-23 | 253 | +38.3% | +33.4% | +30.4% | +5.0% |
| 2020-02-27 | 19.5 | 151/756 | 2021-04-06 | 277 | +56.5% | +48.8% | +37.6% | +7.6% |
| 2022-03-07 | 17.3 | 210/1054 | 2023-07-14 | 339 | +12.8% | +5.3% | +7.8% | +7.5% |
| 2025-04-04 | 5.8 | 245/1228 | 2026-12-08 (open) | 420 | +35.9% | +46.9% | +43.1% | -11.0% |

## Exit rules (means over signals)

| Exit | Mean sessions | TOP | ALL | SPX | TOP − ALL | TOP wins | Sold within 5 sessions TOP / ALL |
|---|---:|---:|---:|---:|---:|---:|---:|
| euphoria | 326 | +31.8% | +33.0% | +28.8% | -1.2% | 3/6 | 0% / 0% |
| euphoria_decline | 326 | +31.8% | +32.9% | +28.9% | -1.1% | 3/6 | 0% / 0% |
| cross | 326 | +11.8% | +13.6% | +28.8% | -1.8% | 2/6 | 5% / 4% |
| close | 326 | +1.5% | +1.9% | +28.8% | -0.4% | 2/6 | 68% / 70% |
| close_after_63 | 326 | +14.1% | +14.1% | +28.8% | -0.1% | 3/6 | 0% / 0% |

## Fixed holding periods (sessions)

| Hold | n | TOP | ALL | SPX | TOP wins |
|---|---:|---:|---:|---:|---:|
| 63 | 6 | +9.9% | +10.1% | +10.3% | 2/6 |
| 126 | 6 | +12.3% | +12.6% | +13.9% | 3/6 |
| 252 | 6 | +25.1% | +27.2% | +21.2% | 3/6 |

## Decision

Rule fixed before the run: TOP beats ALL in all signals but at most one and on average (euphoria exit). TOP wins 3 of 6, mean -1.2%.

**Verdict:** the score did not help in these panics.

## Scanner

Thermometer on 2026-12-08: 43.7 — no buy signal (needs ≤ 20).

| # | Stock | Score | Close | vs SMA 200 | Rel. volume | SMA rule now | InvestorAce | Buy ≤ |
|---:|---|---:|---:|---:|---:|---|---|---:|
| 1 | SCHW | 0.80 | 94.17 | -2.4% | 1.45 | sell | — | — |
| 2 | ENVA | 0.79 | 167.13 | -9.9% | 0.95 | — | — | — |
| 3 | WDAY | 0.79 | 176.40 | +11.6% | 0.79 | — | — | — |
| 4 | DT | 0.79 | 49.71 | +8.9% | 0.81 | — | Hold Negative | 15.07 |
| 5 | ADSK | 0.77 | 240.10 | +2.3% | 0.71 | — | Hold Positive | 150.56 |
| 6 | APPF | 0.77 | 219.26 | +17.5% | 0.53 | — | — | — |
| 7 | OKTA | 0.75 | 223.47 | +61.0% | 1.19 | — | — | — |
| 8 | VIRT | 0.75 | 59.95 | +9.8% | 0.63 | — | — | — |
| 9 | QTWO | 0.75 | 63.19 | +12.8% | 2.41 | — | — | — |
| 10 | CF | 0.74 | 116.58 | -2.6% | 0.99 | — | — | — |
| 11 | DDOG | 0.74 | 188.88 | -8.2% | 1.43 | sell | — | — |
| 12 | PODD | 0.74 | 137.60 | -16.0% | 0.84 | — | — | — |
| 13 | TWLO | 0.74 | 184.47 | -7.2% | 0.73 | — | — | — |
| 14 | STT | 0.73 | 162.95 | -0.5% | 1.47 | sell | — | — |
| 15 | AGYS | 0.73 | 117.98 | +23.6% | 0.82 | — | — | — |
| 16 | DXCM | 0.73 | 78.05 | +2.9% | 1.18 | — | — | — |
| 17 | STX | 0.72 | 513.79 | -27.6% | 0.52 | — | — | — |
| 18 | GLW | 0.72 | 106.85 | -31.1% | 0.65 | — | — | — |
| 19 | CVLT | 0.72 | 179.65 | +41.2% | 1.37 | — | — | — |
| 20 | MA | 0.72 | 677.43 | +22.8% | 0.69 | — | — | — |
