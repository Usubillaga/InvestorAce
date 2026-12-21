# Top and bottom score: does it forecast turns?

Fixed before the run (top_bottom_score_backtest.py). Research only.

Stock-weeks: 1771926, stocks: 2162.

## Bottom score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 62034 | -1.3% | -2.3% | -4.4% | +12.6% |
| 1 | 402187 | -0.8% | -1.6% | -3.6% | +12.4% |
| 2 | 717827 | -0.5% | -0.9% | -1.6% | +15.4% |
| 3 | 451017 | +0.7% | +1.2% | +2.7% | +20.5% |
| 4 | 115011 | +2.6% | +5.1% | +9.6% | +28.5% |
| 5 | 21085 | +4.5% | +10.8% | +25.3% | +36.6% |
| 6 | 2705 | +3.1% | +9.4% | +29.4% | +41.3% |
| 7 | 60 | +24.9% | +21.9% | -7.9% | +36.7% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | +0.96 | 23596 | +4.4% | +2.6 | +4.9% | +4.1% |
| 26w | +0.96 | 23118 | +10.7% | +2.6 | +10.6% | +10.7% |
| 52w | +1.00 | 22156 | +25.7% | +1.1 | +17.5% | +30.9% |

Timing: +37.8% of score >= 5 weeks lie within 8 weeks of a real bottom, vs +20.2% of all weeks (ratio +1.87x).
Crash within 13 weeks: score >= 5 +37.1%, all +17.1%.

Checks: order ✓, edge ✓, timing ✗ -> **NOT CONFIRMED**

Owner rule (manual decision, not a tested rule): hit = higher after 26 weeks. Score >= 5: +54.7% (n 23118) vs base +58.7%; 2006-2017: +57.9% vs +61.8%, excess 26w +10.6%; 2018-now: +52.8% vs +55.6%, excess 26w +10.7% -> **DOES NOT MEET the owner rule**

## Top score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 354361 | -0.6% | -1.3% | -2.5% | +8.4% |
| 1 | 528206 | -0.6% | -1.4% | -2.5% | +15.1% |
| 2 | 528965 | +0.2% | +0.6% | +1.6% | +21.0% |
| 3 | 287276 | +1.0% | +2.1% | +3.8% | +21.9% |
| 4 | 63647 | +1.6% | +2.8% | +3.5% | +25.4% |
| 5 | 8225 | +4.2% | +11.0% | +10.6% | +31.7% |
| 6 | 1227 | +3.6% | +10.7% | +13.4% | +32.5% |
| 7 | 19 | +12.2% | +53.0% | +117.7% | +73.7% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | +0.93 | 9315 | +4.2% | +1.1 | +4.3% | +4.1% |
| 26w | +0.93 | 8968 | +11.1% | +1.1 | +9.2% | +12.3% |
| 52w | +0.96 | 8585 | +11.2% | +0.9 | +11.3% | +11.2% |

Timing: +51.5% of score >= 5 weeks lie within 8 weeks of a real top, vs +19.5% of all weeks (ratio +2.65x).
Crash within 13 weeks: score >= 5 +31.9%, all +17.1%.

Checks: order ✗, edge ✗, timing ✓ -> **NOT CONFIRMED**

Owner rule (manual decision, not a tested rule): hit = 20%+ below within 26 weeks. Score >= 5: +42.2% (n 8968) vs base +28.2%; 2006-2017: +40.4% vs +23.6%, excess 26w +9.2%; 2018-now: +43.4% vs +32.6%, excess 26w +12.3% -> **DOES NOT MEET the owner rule**

Survivorship: listed stocks only; bottoms that ended in delisting are missing.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2220}
