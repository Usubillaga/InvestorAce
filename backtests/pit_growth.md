# Point-in-time test: latest-quarter vs fiscal-year inputs

1696 US stocks, 44258 stock-dates, 59 sample dates 2012-02-24 to 2026-08-28; 13-week forward returns. The two readings disagree by at least 0.67 composite points in 62.4% of the stock-dates.

**NOT CONFIRMED: the official model keeps the fiscal-year inputs.**

| Check | Result |
|---|---|
| a  IC difference Q − FY > 0, t ≥ 2 | +0.005 (t 0.5) ✗ |
| b  positive 2012-2018 and 2019-2026 | +0.010 / +0.001 ✓ |
| c  disagreement spread > 0, t ≥ 2 | +0.14% (t 0.4) ✗ |

## Rank IC with the 13-week return (mean across dates)

| Input | Quarter (Q) | Fiscal year (FY) |
|---|---|---|
| Composite g + r + d | +0.017 (t 1.4) | +0.012 (t 0.9) |
| Growth g | +0.000 (t 0.0) | -0.009 (t -0.5) |
| Dilution d | +0.023 (t 1.6) | +0.031 (t 2.5) |

## Where the readings disagree (excess return over 13 weeks)

| Inputs | Q better: names / excess | Q worse: names / excess | Spread | t | Years positive |
|---|---|---|---|---|---|
| Composite | 13792 / +0.05% | 13836 / -0.09% | +0.14% | 0.4 | 73% |
| Growth only | 13861 / +0.11% | 14943 / -0.01% | +0.12% | 0.3 | 67% |
| Shares only (d + r) | 15444 / -0.18% | 13417 / +0.09% | -0.27% | -0.9 | 40% |

Growth alone, IC difference Q − FY: +0.009 (t 0.8); 2012-2018 +0.019, 2019-2026 +0.000.

Research only. Survivorship: today's SEC ticker map; delisted companies are missing for both readings.

Coverage: {'sec_calls': 451, 'sec_failures': 0, 'symbols_wanted': 2292, 'priced': 2223}
