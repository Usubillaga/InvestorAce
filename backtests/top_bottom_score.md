# Top and bottom score: does it forecast turns?

Fixed before the run (top_bottom_score_backtest.py). Research only.

Stock-weeks: 1773109, stocks: 2163.

## Bottom score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 62039 | -inf% | -inf% | -inf% | +12.6% |
| 1 | 402240 | -inf% | -inf% | -inf% | +12.4% |
| 2 | 718071 | -inf% | -inf% | -inf% | +15.4% |
| 3 | 451558 | -inf% | -inf% | -inf% | +20.5% |
| 4 | 115218 | -inf% | -inf% | -inf% | +28.4% |
| 5 | 21206 | -inf% | -inf% | -inf% | +36.4% |
| 6 | 2717 | -inf% | -inf% | -inf% | +41.1% |
| 7 | 60 | +24.9% | -inf% | -inf% | +36.7% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | – | 23729 | -inf% | +2.6 | +4.8% | -inf% |
| 26w | – | 23251 | -inf% | +2.7 | +10.4% | -inf% |
| 52w | – | 22289 | -inf% | +1.1 | +17.2% | -inf% |

Timing: +37.7% of score >= 5 weeks lie within 8 weeks of a real bottom, vs +20.3% of all weeks (ratio +1.86x).
Crash within 13 weeks: score >= 5 +36.9%, all +17.1%.

Checks: order ✗, edge ✗, timing ✗ -> **NOT CONFIRMED**

## Top score

| Score | stock-weeks | excess 13w | excess 26w | excess 52w | crash 13w |
|---:|---:|---:|---:|---:|---:|
| 0 | 354384 | -inf% | -inf% | -inf% | +8.4% |
| 1 | 528240 | -inf% | -inf% | -inf% | +15.1% |
| 2 | 529403 | -inf% | -inf% | -inf% | +21.0% |
| 3 | 287604 | -inf% | -inf% | -inf% | +21.9% |
| 4 | 63908 | -inf% | -inf% | -inf% | +25.3% |
| 5 | 8324 | -inf% | -inf% | -inf% | +31.4% |
| 6 | 1227 | -inf% | -inf% | -inf% | +32.5% |
| 7 | 19 | +12.3% | +53.1% | +117.9% | +73.7% |

| Horizon | Spearman | score >= 5: weeks | excess | t | 2006-2017 | 2018-now |
|---:|---:|---:|---:|---:|---:|---:|
| 13w | – | 9414 | -inf% | +1.1 | +4.2% | -inf% |
| 26w | – | 9067 | -inf% | +1.0 | +9.2% | -inf% |
| 52w | – | 8684 | -inf% | +0.9 | +11.0% | -inf% |

Timing: +51.0% of score >= 5 weeks lie within 8 weeks of a real top, vs +19.5% of all weeks (ratio +2.62x).
Crash within 13 weeks: score >= 5 +31.6%, all +17.1%.

Checks: order ✗, edge ✗, timing ✓ -> **NOT CONFIRMED**

Survivorship: listed stocks only; bottoms that ended in delisting are missing.

Coverage: {'sec_calls': 361, 'sec_failures': 0, 'symbols_wanted': 2279, 'priced': 2221}
