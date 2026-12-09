# Point-in-time test: latest-quarter vs fiscal-year inputs

1670 US stocks, 43590 stock-dates, 59 sample dates 2012-02-24 to 2026-08-28; 13-week forward returns. The two readings disagree by at least 0.67 composite points in 62.4% of the stock-dates.

**NOT CONFIRMED: the official model keeps the fiscal-year inputs.**

| Check | Result |
|---|---|
| a  IC difference Q − FY > 0, t ≥ 2 | +0.006 (t 0.6) ✗ |
| b  positive 2012-2018 and 2019-2026 | +0.011 / +0.001 ✓ |
| c  disagreement spread > 0, t ≥ 2 | +0.16% (t 0.5) ✗ |

## Rank IC with the 13-week return (mean across dates)

| Input | Quarter (Q) | Fiscal year (FY) |
|---|---|---|
| Composite g + r + d | +0.018 (t 1.6) | +0.013 (t 1.0) |
| Growth g | +0.001 (t 0.1) | -0.008 (t -0.5) |
| Dilution d | +0.023 (t 1.7) | +0.032 (t 2.5) |

## Where the readings disagree (excess return over 13 weeks)

| Inputs | Q better: names / excess | Q worse: names / excess | Spread | t | Years positive |
|---|---|---|---|---|---|
| Composite | 13578 / +0.06% | 13625 / -0.10% | +0.16% | 0.5 | 80% |
| Growth only | 13642 / +0.10% | 14713 / -0.01% | +0.12% | 0.3 | 67% |
| Shares only (d + r) | 15229 / -0.15% | 13216 / +0.09% | -0.24% | -0.8 | 40% |

Growth alone, IC difference Q − FY: +0.009 (t 0.8); 2012-2018 +0.020, 2019-2026 -0.000.

Research only. Survivorship: today's SEC ticker map; delisted companies are missing for both readings.

Coverage: {'sec_calls': 451, 'sec_failures': 0, 'symbols_wanted': 2292, 'priced': 2186}
