# EPV growth-capex deduction: back test

US filers with revenue >= $2bn, SEC XBRL frames, rebalance each July on the previous calendar year, 12-month total return. Earnings power / enterprise value; flat 25% tax. IC = Spearman rank correlation with the return; top fifth = mean return of the highest fifth minus the year's average. Survivorship: today's ticker map.

## Averages over all rebalances

| Earnings power | Mean IC | Top fifth vs average |
|---|---:|---:|
| EBIT - all capex above D&A (epv.py today) | +0.010 | -0.38% |
| EBIT, no growth-capex deduction | +0.001 | +1.05% |
| EBIT - maintenance capex above D&A (Greenwald) | +0.003 | +1.47% |

## Decision (against epv.py today)

| Variant | Years | IC minus today | t | up to 2018 | after 2018 | Top fifth beats today | Passes |
|---|---:|---:|---:|---:|---:|---:|---|
| EBIT, no growth-capex deduction | 14 | -0.009 | -0.5 | -0.045 | +0.028 | 71% | no |
| EBIT - maintenance capex above D&A (Greenwald) | 14 | -0.006 | -0.5 | -0.024 | +0.011 | 57% | no |

## By year

| Rebalance | Stocks | Today below none | Today IC | None IC | Greenwald IC | Today top | None top | Greenwald top |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2012 | 119 | 57% | +0.136 | -0.016 | +0.108 | -3.64% | +3.11% | +2.79% |
| 2013 | 260 | 55% | -0.054 | -0.022 | +0.043 | +2.00% | +5.44% | +7.29% |
| 2014 | 329 | 50% | -0.002 | -0.082 | -0.070 | -4.39% | -3.52% | -4.57% |
| 2015 | 352 | 58% | -0.072 | -0.075 | -0.091 | -3.16% | -6.05% | -6.25% |
| 2016 | 367 | 60% | +0.126 | +0.040 | +0.088 | +4.69% | +4.87% | +6.61% |
| 2017 | 388 | 56% | -0.018 | -0.053 | -0.070 | +1.87% | +1.50% | +1.20% |
| 2018 | 422 | 53% | -0.095 | -0.087 | -0.155 | -6.01% | -3.48% | -6.37% |
| 2019 | 446 | 48% | -0.157 | -0.162 | -0.227 | -12.90% | -8.36% | -11.82% |
| 2020 | 541 | 50% | +0.277 | +0.248 | +0.338 | +22.82% | +21.64% | +30.24% |
| 2021 | 539 | 48% | +0.087 | +0.188 | +0.133 | +0.44% | +2.80% | +3.87% |
| 2022 | 599 | 46% | +0.061 | +0.071 | +0.061 | +3.08% | +5.72% | +5.00% |
| 2023 | 635 | 46% | +0.009 | +0.016 | +0.013 | +0.69% | -0.66% | +4.55% |
| 2024 | 633 | 46% | -0.164 | -0.110 | -0.169 | -12.00% | -10.16% | -12.08% |
| 2025 | 629 | 47% | +0.003 | +0.057 | +0.047 | +1.15% | +1.90% | +0.17% |

**Verdict:** no variant beats the current deduction; epv.py keeps it.
