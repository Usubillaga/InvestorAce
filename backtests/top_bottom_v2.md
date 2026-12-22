# Bottom score v2 and the top score as a crash alarm

Rules fixed before the run (top_bottom_v2_backtest.py). Research only.

Stock-weeks: 1769724, stocks: 2160.

## A. Bottom score v2

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 112381 | -0.3% | -1.0% | -2.9% | +8.6% |
| 1 | 347100 | +0.1% | +0.7% | +2.3% | +20.5% |
| 2 | 277915 | +0.6% | +0.8% | +0.4% | +17.6% |
| 3 | 273205 | -0.2% | -0.1% | -0.9% | +16.0% |
| 4 | 360586 | -0.3% | -0.3% | -0.6% | +15.3% |
| 5 | 277170 | +0.1% | -0.2% | +0.2% | +18.2% |
| 6 | 112206 | -0.4% | -0.9% | -0.6% | +19.2% |
| 7 | 9161 | -2.5% | -4.1% | -7.1% | +15.8% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | -0.55 | 393145 | -0.1% | +1.8 | -0.1% | -0.1% |
| 26w | -0.45 | 386028 | -0.5% | +0.8 | -0.6% | -0.3% |
| 52w | -0.29 | 374998 | -0.2% | -0.3 | -0.6% | +0.2% |

Timing: +3.4% near a real bottom vs +20.3% (ratio +0.17x).
Hit (higher after 26 weeks): +59.5% vs base +58.7%; 2006-2017: +61.1% vs +61.8%; 2018-now: +58.0% vs +55.6%.
Crash within 13 weeks: score >= 5 +18.5% vs all +17.1%.

Tested rule: order ✗, edge ✗, timing ✗; owner rule ✗; crash not higher ✗ -> **NOT CONFIRMED**

## B. Top score >= 5 as a crash alarm, inside the same volatility tercile

| Crash window | mean difference | t | weeks | 2006-2017 | 2018-now | result |
|---|---:|---:|---:|---:|---:|---|
| 13 weeks (judged) | +6.6% | +2.0 | 1035 | +7.8% | +5.1% | NOT CONFIRMED |
| 26 weeks | +6.2% | +1.4 | 1022 | +8.0% | +3.7% | NOT CONFIRMED |

| Volatility tercile | signals | crash 13w with signal | without |
|---|---:|---:|---:|
| low volatility | 302 | +6.0% | +6.7% |
| mid volatility | 1033 | +15.9% | +14.8% |
| high volatility | 7977 | +35.0% | +29.6% |

Survivorship: listed stocks only; bottoms that ended in delisting are missing.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2278, 'priced': 2218}
