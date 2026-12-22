# Top and bottom score: does it forecast turns?

Fixed before the run (top_bottom_score_backtest.py). Research only.

Stock-weeks: 1770533, stocks: 2160.

## Bottom score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 61974 | -1.3% | -2.3% | -4.4% | +12.6% |
| 1 | 401892 | -0.8% | -1.6% | -3.6% | +12.4% |
| 2 | 717279 | -0.5% | -0.9% | -1.6% | +15.4% |
| 3 | 450633 | +0.7% | +1.2% | +2.7% | +20.5% |
| 4 | 114921 | +2.7% | +5.1% | +9.4% | +28.4% |
| 5 | 21084 | +4.5% | +10.8% | +25.3% | +36.6% |
| 6 | 2690 | +2.9% | +9.3% | +29.6% | +41.5% |
| 7 | 60 | +24.8% | +21.9% | -7.9% | +36.7% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | +0.96 | 23580 | +4.4% | +2.6 | +4.8% | +4.1% |
| 26w | +0.96 | 23110 | +10.7% | +2.6 | +10.5% | +10.7% |
| 52w | +1.00 | 22149 | +25.7% | +1.1 | +17.3% | +31.0% |

Timing: +37.8% of score >= 5 weeks lie within 8 weeks of a real bottom, vs +20.3% of all weeks (ratio +1.87x).
Crash within 13 weeks: score >= 5 +37.1%, all +17.1%.

Checks: order ✓, edge ✓, timing ✗ -> **NOT CONFIRMED**

Owner rule (manual decision, not a tested rule): hit = higher after 26 weeks. Score >= 5: +54.7% (n 23110) vs base +58.7%; 2006-2017: +57.8% vs +61.8%, excess 26w +10.5%; 2018-now: +52.9% vs +55.7%, excess 26w +10.7% -> **DOES NOT MEET the owner rule**

## Top score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 354087 | -0.6% | -1.3% | -2.5% | +8.4% |
| 1 | 527724 | -0.6% | -1.4% | -2.5% | +15.1% |
| 2 | 528589 | +0.2% | +0.6% | +1.6% | +21.0% |
| 3 | 287029 | +1.0% | +2.1% | +3.8% | +21.9% |
| 4 | 63637 | +1.6% | +2.8% | +3.5% | +25.4% |
| 5 | 8223 | +4.2% | +11.1% | +10.6% | +31.7% |
| 6 | 1226 | +3.6% | +10.8% | +13.4% | +32.6% |
| 7 | 18 | +12.2% | +51.8% | +125.9% | +77.8% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | +0.93 | 9311 | +4.2% | +1.1 | +4.3% | +4.1% |
| 26w | +0.93 | 8964 | +11.1% | +1.1 | +9.2% | +12.4% |
| 52w | +0.96 | 8581 | +11.2% | +0.9 | +11.3% | +11.1% |

Timing: +51.5% of score >= 5 weeks lie within 8 weeks of a real top, vs +19.4% of all weeks (ratio +2.65x).
Crash within 13 weeks: score >= 5 +31.9%, all +17.1%.

Checks: order ✗, edge ✗, timing ✓ -> **NOT CONFIRMED**

Owner rule (manual decision, not a tested rule): hit = 20%+ below within 26 weeks. Score >= 5: +42.2% (n 8964) vs base +28.1%; 2006-2017: +40.4% vs +23.6%, excess 26w +9.2%; 2018-now: +43.4% vs +32.6%, excess 26w +12.4% -> **DOES NOT MEET the owner rule**

Survivorship: listed stocks only; bottoms that ended in delisting are missing.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2278, 'priced': 2218}
