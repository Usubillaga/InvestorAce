# Buffettology evaluator vs free-cash-flow yield: back test

US filers with revenue >= $2bn, SEC XBRL frames, rebalance each July on the previous calendar year. IC = Spearman rank correlation with the next 12 months (36 months shown, not decisive); top fifth = mean 12-month return of the best-ranked fifth minus the year's average. Survivorship: today's ticker map.

## Averages over all rebalances

| Ranking | Mean IC 12m | Top fifth vs average | Mean IC 36m |
|---|---:|---:|---:|
| FCF yield (InvestorAce today) | +0.035 | +1.51% | +0.018 |
| Buffettology 10-yr after-tax return | -0.012 | -0.86% | +0.004 |
| Mean rank of FCF yield and Buffettology | +0.017 | +1.91% | +0.012 |

## Decision (against FCF yield)

| Variant | Years | IC minus FCF IC | t | Top fifth beats FCF top fifth | Passes |
|---|---:|---:|---:|---:|---|
| Buffettology 10-yr after-tax return | 12 | -0.047 | -1.2 | 42% | no |
| Mean rank of FCF yield and Buffettology | 12 | -0.018 | -0.8 | 58% | no |

## By year

| Rebalance | Stocks | Left out (equity or ROE <= 0) | Median Buffett return | FCF IC | Buffett IC | Combo IC | FCF top | Buffett top | Combo top |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2014 | 122 | 2% | +11.20% | +0.167 | +0.026 | +0.127 | -0.68% | -1.18% | -3.04% |
| 2015 | 177 | 2% | +10.10% | -0.014 | -0.311 | -0.197 | +1.26% | -10.54% | -6.83% |
| 2016 | 219 | 4% | +11.08% | +0.183 | +0.071 | +0.158 | +5.07% | +2.44% | +6.12% |
| 2017 | 263 | 4% | +11.40% | +0.057 | +0.117 | +0.112 | -0.54% | +8.96% | +7.04% |
| 2018 | 298 | 5% | +12.10% | -0.137 | -0.060 | -0.138 | -4.15% | -0.75% | -3.80% |
| 2019 | 350 | 7% | +12.45% | -0.133 | +0.106 | -0.015 | -9.74% | +5.90% | +2.10% |
| 2020 | 363 | 9% | +14.94% | +0.279 | +0.175 | +0.297 | +37.73% | +3.81% | +30.69% |
| 2021 | 362 | 10% | +11.73% | +0.062 | -0.060 | +0.002 | +0.29% | -4.42% | +1.19% |
| 2022 | 389 | 9% | +18.02% | +0.035 | +0.117 | +0.095 | -0.21% | +3.48% | +7.09% |
| 2023 | 406 | 10% | +16.41% | +0.047 | -0.069 | +0.009 | +0.82% | -4.25% | +1.73% |
| 2024 | 432 | 10% | +16.13% | -0.095 | -0.142 | -0.155 | -7.84% | -4.66% | -8.98% |
| 2025 | 452 | 10% | +16.06% | -0.027 | -0.107 | -0.086 | -3.93% | -9.15% | -10.37% |

**Verdict:** the Buffettology return does not beat the FCF yield, alone or combined; InvestorAce does not add it.
