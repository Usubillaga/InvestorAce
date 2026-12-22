# Top and bottom score: does it forecast turns?

Fixed before the run (top_bottom_score_backtest.py). Research only.

Stock-weeks: 1772185, stocks: 2163.

## Bottom score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 62028 | -1.3% | -2.3% | -4.4% | +12.6% |
| 1 | 402214 | -0.8% | -1.6% | -3.6% | +12.4% |
| 2 | 717931 | -0.5% | -0.8% | -1.6% | +15.4% |
| 3 | 451125 | +0.7% | +1.2% | +2.7% | +20.5% |
| 4 | 115034 | +2.6% | +5.1% | +9.3% | +28.5% |
| 5 | 21089 | +4.5% | +10.6% | +25.1% | +36.6% |
| 6 | 2704 | +3.1% | +9.4% | +29.4% | +41.3% |
| 7 | 60 | +24.9% | +21.9% | -7.9% | +36.7% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | +0.96 | 23599 | +4.4% | +2.6 | +4.8% | +4.1% |
| 26w | +0.96 | 23121 | +10.5% | +2.6 | +10.1% | +10.7% |
| 52w | +1.00 | 22159 | +25.5% | +1.1 | +16.8% | +31.0% |

Timing: +37.8% of score >= 5 weeks lie within 8 weeks of a real bottom, vs +20.2% of all weeks (ratio +1.87x).
Crash within 13 weeks: score >= 5 +37.1%, all +17.1%.

Checks: order ✓, edge ✓, timing ✗ -> **NOT CONFIRMED**

Owner rule (manual decision, not a tested rule): hit = higher after 26 weeks. Score >= 5: +54.7% (n 23121) vs base +58.7%; 2006-2017: +57.8% vs +61.8%, excess 26w +10.1%; 2018-now: +52.9% vs +55.6%, excess 26w +10.7% -> **DOES NOT MEET the owner rule**

## Top score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 354369 | -0.6% | -1.3% | -2.5% | +8.4% |
| 1 | 528262 | -0.6% | -1.4% | -2.5% | +15.1% |
| 2 | 529077 | +0.2% | +0.6% | +1.6% | +21.0% |
| 3 | 287351 | +1.0% | +2.1% | +3.8% | +21.9% |
| 4 | 63658 | +1.6% | +2.8% | +3.5% | +25.4% |
| 5 | 8223 | +4.2% | +11.0% | +10.6% | +31.7% |
| 6 | 1226 | +3.6% | +10.8% | +13.4% | +32.5% |
| 7 | 19 | +12.2% | +53.0% | +117.7% | +73.7% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | +0.93 | 9312 | +4.2% | +1.1 | +4.3% | +4.1% |
| 26w | +0.93 | 8965 | +11.1% | +1.1 | +9.2% | +12.3% |
| 52w | +0.96 | 8582 | +11.2% | +0.9 | +11.3% | +11.1% |

Timing: +51.5% of score >= 5 weeks lie within 8 weeks of a real top, vs +19.5% of all weeks (ratio +2.65x).
Crash within 13 weeks: score >= 5 +31.9%, all +17.1%.

Checks: order ✗, edge ✗, timing ✓ -> **NOT CONFIRMED**

Owner rule (manual decision, not a tested rule): hit = 20%+ below within 26 weeks. Score >= 5: +42.2% (n 8965) vs base +28.2%; 2006-2017: +40.3% vs +23.6%, excess 26w +9.2%; 2018-now: +43.4% vs +32.6%, excess 26w +12.3% -> **DOES NOT MEET the owner rule**

Survivorship: listed stocks only; bottoms that ended in delisting are missing.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2221}
