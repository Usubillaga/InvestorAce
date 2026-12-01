# Regime nowcast from market data

Official data: BLS API v2 (FRED unavailable). Test 2016-now, 131 months. Signals fitted on 2004-2015 from: copper, oil, gold, spx, rates, breakeven, cu_au, staffing, transports, consumer.

| Signal | Correlation with official | Mean error | Mean error, carry-forward 2 months |
|---|---:|---:|---:|
| cpi_level | 0.23 | 0.60 | 0.20 |
| cpi_trend | -0.13 | 0.85 | 0.67 |
| labour | -0.15 | 0.70 | 0.17 |
| payrolls | -0.19 | 0.53 | 0.18 |

| Regime from | Agrees with the official regime |
|---|---:|
| Market nowcast of the economic data | 46% |
| Official data carried forward 2 months | 59% |
| Market only (no economic data) | 37% |

| Month | Official | Nowcast | Carry-forward | Market only |
|---|---|---|---|---|
| 2025-12 | RECESSION | REFLATION | STAGFLATION | GOLDILOCKS |
| 2026-01 | GOLDILOCKS | REFLATION | RECESSION | GOLDILOCKS |
| 2026-02 | RECESSION | INFLATION | RECESSION | GOLDILOCKS |
| 2026-03 | INFLATION | INFLATION | GOLDILOCKS | REFLATION |
| 2026-04 | INFLATION | INFLATION | STAGFLATION | REFLATION |
| 2026-05 | INFLATION | INFLATION | INFLATION | REFLATION |
| 2026-06 | INFLATION | INFLATION | INFLATION | REFLATION |
| 2026-07 | REFLATION | REFLATION | INFLATION | REFLATION |
| 2026-08 | REFLATION | GOLDILOCKS | INFLATION | REFLATION |
| 2026-09 | INFLATION | GOLDILOCKS | REFLATION | REFLATION |
| 2026-10 | INFLATION | GOLDILOCKS | REFLATION | REFLATION |
| 2026-11 | INFLATION | GOLDILOCKS | REFLATION | RECESSION |

Nowcast for 2026-11: CPI level -0.41, CPI trend -0.95, labour +0.85, payrolls +0.61 (signals from -1 to +1).

**Verdict:** does not pass: when official data are missing, carry the last official reading forward (or use the better baseline above) rather than this nowcast.
