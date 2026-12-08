# Steady growth + valuation: back test

1675 US stocks, 58 quarterly dates 2012-05-25 to 2026-08-28. VALUE = (FCF - SBC) / market value in the top third and positive (the InvestorAce valuation cash flow, as a stand-in for the buy price, which cannot be rebuilt historically); GROWTH = steady-growth score in the top fifth; COMBO = both. Excess = 13-week return minus all liquid stocks on the date. Cash yield available for 67% of stock-dates. Survivorship: today's ticker map.

| Group | Mean names | Excess 13 w | t | 2012-2018 | 2019-now | Years positive |
|---|---:|---:|---:|---:|---:|---:|
| COMBO | 36 | -0.14% | -0.3 | -0.75% | +0.39% | 53% |
| VALUE | 178 | +0.01% | 0.0 | -0.30% | +0.28% | 47% |
| GROWTH | 160 | +0.15% | 0.5 | +0.23% | +0.08% | 60% |

COMBO minus VALUE per date: -0.15%, t -0.4, 58 dates.

| Year | COMBO | VALUE | GROWTH |
|---|---:|---:|---:|
| 2012 | -2.18% | -1.34% | -0.56% |
| 2013 | +0.91% | +0.63% | -0.45% |
| 2014 | -1.00% | -0.21% | +0.27% |
| 2015 | -1.55% | +0.16% | +0.75% |
| 2016 | +0.94% | +0.58% | -0.53% |
| 2017 | +0.27% | -0.80% | +1.51% |
| 2018 | -2.98% | -1.36% | +0.39% |
| 2019 | -1.92% | -0.82% | +0.81% |
| 2020 | -3.64% | -0.17% | -2.13% |
| 2021 | +1.43% | +1.99% | +0.35% |
| 2022 | +2.23% | +1.28% | -0.01% |
| 2023 | +2.33% | +0.07% | +1.89% |
| 2024 | +0.77% | -1.40% | +1.41% |
| 2025 | -0.74% | -0.37% | -2.13% |
| 2026 | +3.44% | +2.15% | +0.57% |

## Decision

| Rule | Holds |
|---|---|
| a: COMBO excess > 0, t >= 2, >= 60% of years | no |
| b: COMBO positive in both periods | no |
| c: COMBO beats VALUE alone | no |

**Verdict:** the combination does not pass.
