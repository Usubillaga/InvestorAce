# Panic buys of steady growers (Pine exits)

Thermometer panic signals (close ≤ 20) 2012-06-01 → 2026-12-07: 6. TOP = steady-growth score top fifth of liquid stocks, ALL = every scored liquid stock, SPX = S&P 500. Equal weight, buy at the close after the signal, 0.1% per side, dividend-adjusted. **Descriptive only: 6 events cannot be tested for significance.** Survivorship: today's SEC ticker map.

Check against panic_history.py: missing none; extra none.

## Per signal (exit at euphoria ≥ 90)

| Signal | Heat | Names TOP/ALL | Exit | Sessions | TOP | ALL | SPX | TOP − ALL |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2015-08-24 | 6.5 | 114/574 | 2017-03-02 | 382 | +19.7% | +27.1% | +27.3% | -7.4% |
| 2016-01-15 | 18.4 | 111/558 | 2017-03-02 | 282 | +27.7% | +36.4% | +26.4% | -8.7% |
| 2018-12-19 | 19.1 | 143/715 | 2019-12-23 | 253 | +38.3% | +33.4% | +30.4% | +5.0% |
| 2020-02-27 | 19.5 | 151/756 | 2021-04-06 | 277 | +56.5% | +48.8% | +37.6% | +7.6% |
| 2022-03-07 | 17.3 | 211/1055 | 2023-07-14 | 339 | +12.8% | +5.3% | +7.8% | +7.5% |
| 2025-04-04 | 5.8 | 245/1228 | 2026-12-07 (open) | 419 | +35.3% | +46.7% | +42.4% | -11.5% |

## Exit rules (means over signals)

| Exit | Mean sessions | TOP | ALL | SPX | TOP − ALL | TOP wins | Sold within 5 sessions TOP / ALL |
|---|---:|---:|---:|---:|---:|---:|---:|
| euphoria | 325 | +31.7% | +33.0% | +28.6% | -1.3% | 3/6 | 0% / 0% |
| euphoria_decline | 326 | +31.7% | +32.9% | +28.8% | -1.2% | 3/6 | 0% / 0% |
| cross | 325 | +11.8% | +13.6% | +28.6% | -1.8% | 2/6 | 5% / 4% |
| close | 325 | +1.5% | +1.9% | +28.6% | -0.4% | 2/6 | 68% / 70% |
| close_after_63 | 325 | +14.1% | +14.1% | +28.6% | -0.1% | 3/6 | 0% / 0% |

## Fixed holding periods (sessions)

| Hold | n | TOP | ALL | SPX | TOP wins |
|---|---:|---:|---:|---:|---:|
| 63 | 6 | +9.9% | +10.1% | +10.3% | 2/6 |
| 126 | 6 | +12.3% | +12.6% | +13.9% | 3/6 |
| 252 | 6 | +25.1% | +27.2% | +21.2% | 3/6 |

## Decision

Rule fixed before the run: TOP beats ALL in all signals but at most one and on average (euphoria exit). TOP wins 3 of 6, mean -1.3%.

**Verdict:** the score did not help in these panics.

## Scanner

Thermometer on 2026-12-07: 40.7 — no buy signal (needs ≤ 20).

| # | Stock | Score | Close | vs SMA 200 | Rel. volume | SMA rule now | InvestorAce | Buy ≤ |
|---:|---|---:|---:|---:|---:|---|---|---:|
| 1 | SCHW | 0.80 | 91.20 | -5.5% | 0.93 | — | — | — |
| 2 | ENVA | 0.79 | 164.37 | -11.3% | 0.78 | — | — | — |
| 3 | WDAY | 0.79 | 171.19 | +8.5% | 1.13 | — | — | — |
| 4 | DT | 0.79 | 48.31 | +6.0% | 0.66 | — | Hold Negative | 15.08 |
| 5 | ADSK | 0.77 | 237.82 | +1.4% | 0.78 | — | Hold Positive | 150.78 |
| 6 | APPF | 0.77 | 216.59 | +16.3% | 0.84 | — | — | — |
| 7 | OKTA | 0.75 | 208.74 | +51.2% | 1.22 | — | — | — |
| 8 | VIRT | 0.75 | 59.31 | +8.8% | 1.09 | — | — | — |
| 9 | QTWO | 0.75 | 65.49 | +17.1% | 1.41 | — | — | — |
| 10 | CF | 0.74 | 117.76 | -1.5% | 0.89 | — | — | — |
| 11 | DDOG | 0.74 | 174.64 | -14.9% | 1.11 | sell | — | — |
| 12 | TWLO | 0.74 | 182.08 | -8.3% | 1.27 | sell | — | — |
| 13 | PODD | 0.74 | 134.38 | -18.3% | 0.96 | — | — | — |
| 14 | STT | 0.73 | 160.74 | -1.7% | 1.11 | sell | — | — |
| 15 | AGYS | 0.73 | 115.24 | +21.0% | 1.03 | — | — | — |
| 16 | DXCM | 0.73 | 76.23 | +0.5% | 1.72 | — | — | — |
| 17 | STX | 0.72 | 509.63 | -28.1% | 0.61 | — | — | — |
| 18 | GLW | 0.72 | 107.10 | -31.1% | 0.64 | — | — | — |
| 19 | CVLT | 0.72 | 174.05 | +37.3% | 1.29 | — | — | — |
| 20 | MA | 0.72 | 674.55 | +22.4% | 0.94 | — | — | — |
