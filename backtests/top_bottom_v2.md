# Bottom score v2 and the top score as a crash alarm

Rules fixed before the run (top_bottom_v2_backtest.py). Research only.

Stock-weeks: 1772185, stocks: 2163.

## A. Bottom score v2

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 112534 | -0.3% | -1.0% | -2.9% | +8.6% |
| 1 | 347551 | +0.1% | +0.7% | +2.2% | +20.5% |
| 2 | 278367 | +0.6% | +1.0% | +0.5% | +17.6% |
| 3 | 273665 | -0.2% | -0.4% | -1.0% | +16.0% |
| 4 | 361100 | -0.3% | -0.3% | -0.6% | +15.3% |
| 5 | 277491 | +0.1% | -0.2% | +0.1% | +18.2% |
| 6 | 112297 | -0.4% | -0.9% | -0.6% | +19.2% |
| 7 | 9180 | -2.4% | -4.0% | -7.0% | +15.8% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | -0.55 | 393562 | -0.1% | +1.8 | -0.1% | -0.1% |
| 26w | -0.38 | 386432 | -0.5% | +0.8 | -0.6% | -0.3% |
| 52w | -0.29 | 375398 | -0.2% | -0.3 | -0.6% | +0.1% |

Timing: +3.4% near a real bottom vs +20.2% (ratio +0.17x).
Hit (higher after 26 weeks): +59.5% vs base +58.7%; 2006-2017: +61.1% vs +61.8%; 2018-now: +58.0% vs +55.6%.
Crash within 13 weeks: score >= 5 +18.5% vs all +17.1%.

Tested rule: order ✗, edge ✗, timing ✗; owner rule ✗; crash not higher ✗ -> **NOT CONFIRMED**

## B. Top score >= 5 as a crash alarm, inside the same volatility tercile

| Crash window | mean difference | t | weeks | 2006-2017 | 2018-now | result |
|---|---:|---:|---:|---:|---:|---|
| 13 weeks (judged) | +6.7% | +2.0 | 1035 | +7.9% | +5.1% | NOT CONFIRMED |
| 26 weeks | +6.2% | +1.4 | 1022 | +8.1% | +3.7% | NOT CONFIRMED |

| Volatility tercile | signals | crash 13w with signal | without |
|---|---:|---:|---:|
| low volatility | 302 | +6.0% | +6.7% |
| mid volatility | 1035 | +15.8% | +14.8% |
| high volatility | 7981 | +35.0% | +29.6% |

Survivorship: listed stocks only; bottoms that ended in delisting are missing.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2221}
