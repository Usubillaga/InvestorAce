# Owner earnings vs free cash flow: back test

US filers with revenue >= $2bn, SEC XBRL frames, rebalance each July on the previous calendar year, 12-month total return. IC = Spearman rank correlation of the yield with that return; top fifth = mean return of the highest-yield fifth minus the year's average. Survivorship: today's ticker map.

## Averages over all rebalances

| Yield | Mean IC | Top fifth vs average |
|---|---:|---:|
| FCF = OCF - all capex (InvestorAce today) | +0.004 | +1.23% |
| OCF - min(capex, depreciation) | -0.016 | +0.49% |
| OCF - maintenance capex (Greenwald) | -0.016 | -0.04% |

## Decision (against FCF)

| Variant | Years | IC minus FCF IC | t | Top fifth beats FCF top fifth | Passes |
|---|---:|---:|---:|---:|---|
| OCF - min(capex, depreciation) | 16 | -0.021 | -1.5 | 44% | no |
| OCF - maintenance capex (Greenwald) | 16 | -0.020 | -1.6 | 25% | no |

## By year

| Rebalance | Stocks | Changed by Greenwald | FCF IC | Dep IC | Greenwald IC | FCF top | Dep top | Greenwald top |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2010 | 147 | 31% | +0.025 | -0.023 | -0.047 | +13.77% | +3.58% | +7.89% |
| 2011 | 294 | 80% | +0.077 | +0.102 | +0.039 | +3.58% | +1.55% | -0.49% |
| 2012 | 376 | 86% | -0.005 | -0.104 | -0.015 | +3.32% | -0.11% | +2.57% |
| 2013 | 405 | 73% | -0.005 | +0.022 | +0.044 | +0.54% | +0.82% | +1.67% |
| 2014 | 431 | 76% | -0.009 | -0.147 | -0.088 | -3.71% | -6.15% | -6.71% |
| 2015 | 460 | 78% | -0.093 | -0.117 | -0.067 | -6.18% | -2.97% | -1.75% |
| 2016 | 464 | 53% | +0.097 | +0.080 | +0.083 | +2.80% | +2.86% | +0.52% |
| 2017 | 473 | 62% | +0.058 | -0.025 | +0.028 | +1.10% | +0.38% | -0.54% |
| 2018 | 598 | 83% | -0.161 | -0.182 | -0.233 | -10.06% | -10.49% | -10.67% |
| 2019 | 644 | 88% | -0.155 | -0.221 | -0.277 | -11.63% | -14.24% | -14.23% |
| 2020 | 667 | 67% | +0.223 | +0.259 | +0.268 | +36.20% | +38.97% | +30.75% |
| 2021 | 641 | 49% | +0.060 | +0.115 | +0.064 | -1.22% | +1.57% | +0.27% |
| 2022 | 680 | 92% | +0.001 | -0.013 | -0.001 | +0.06% | +0.65% | +2.58% |
| 2023 | 716 | 81% | +0.040 | +0.005 | -0.017 | -1.76% | -3.13% | -4.27% |
| 2024 | 735 | 62% | -0.097 | -0.066 | -0.084 | -9.24% | -6.41% | -10.02% |
| 2025 | 741 | 68% | +0.015 | +0.054 | +0.048 | +2.16% | +1.00% | +1.78% |

**Verdict:** no owner-earnings variant beats free cash flow; InvestorAce keeps FCF.
