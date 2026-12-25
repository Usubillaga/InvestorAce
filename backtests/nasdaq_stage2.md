# Stage-2 filter on the Nasdaq-100 leaders (out of sample, point-in-time weights)

Period 2019-10-01 to 2026-12-24. Universe: QQQ's top 20 at each quarter end (SEC N-PORT).

| Variant | CAGR | Max drawdown | CAGR / maxDD | Avg invested | Turnover / yr |
|---|---|---|---|---|---|
| A QQQ buy and hold | 20.25% | -35.1% | 0.58 | 100% | 0.1x |
| B Top 20 by index weight | 22.68% | -41.1% | 0.55 | 100% | 1.3x |
| C Top 20, stage 2 only (rest cash) | 19.10% | -23.6% | 0.81 | 70% | 2.3x |
| D Top 20, stage 2 only, renormalised | 25.01% | -35.1% | 0.71 | 100% | 5.5x |
| E D with newcomers at double weight | 24.47% | -36.5% | 0.67 | 100% | 5.6x |
| F 5 strongest of the 20 in stage 2 | 31.56% | -42.9% | 0.74 | 96% | 8.0x |

Calendar years:

| Year | A | B | C | D | E | F |
|---|---|---|---|---|---|---|
| 2019 | +13.7% | +14.3% | +12.0% | +16.3% | +16.3% | +9.6% |
| 2020 | +48.4% | +54.9% | +38.6% | +56.1% | +58.0% | +108.1% |
| 2021 | +27.4% | +32.7% | +30.9% | +34.9% | +34.2% | +20.5% |
| 2022 | -32.6% | -38.2% | -15.2% | -25.6% | -26.8% | -28.5% |
| 2023 | +54.9% | +70.0% | +29.6% | +43.5% | +41.5% | +48.3% |
| 2024 | +25.6% | +39.4% | +35.9% | +44.0% | +41.9% | +37.9% |
| 2025 | +20.8% | +22.0% | +13.4% | +21.4% | +23.6% | +30.5% |
| 2026 | +11.4% | +4.3% | +2.8% | +9.8% | +8.6% | +38.5% |

First Half (2019-10-01 to 2022-12-31): A 12.1% / -35%; B 12.2% / -41%; C 18.3% / -24%; D 20.3% / -35%; E 19.9% / -36%; F 23.2% / -38%

Second Half (2023-01-01 to end): A 27.6% / -23%; B 32.4% / -25%; C 19.9% / -15%; D 29.3% / -25%; E 28.5% / -25%; F 39.2% / -42%

Verdict (rule fixed before the run): PASSES (D)

Today (2026-12-24, list of 2026-09-30): stage 2 = AAPL, AMD, AMZN, AVGO, COST, CSCO, META, MSFT, PANW, PLTR, WMT; not stage 2 = AMAT, GOOG, GOOGL, INTC, LRCX, MU, NVDA, SPCX, TSLA.

Coverage: {'wanted': 42, 'priced': 42, 'missing': []}

Paper research only; no InvestorAce rule reads this.
