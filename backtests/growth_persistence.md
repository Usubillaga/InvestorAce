# Growth persistence: back test

1788 US stocks, 59 quarterly sample dates from 2012-02-24 to 2026-08-28. Persistence = growth quarters among the last 8 usable ones (HIGH >= 5, MID 3-4, LOW <= 2). Excess = 13-week return minus the mean of all liquid stocks on that date. SEC data starts in 2009, so the test cannot start in 2000. Survivorship: today's ticker map.

## Method 1: strict-screen signals by persistence (decides a, b)

| Persistence | Signals | Dates | Mean excess 13 w | t | Years positive |
|---|---:|---:|---:|---:|---:|
| HIGH | 449 | 58 | +1.91% | 1.7 | 60% |
| MID | 723 | 58 | +0.09% | 0.1 | 53% |
| LOW | 812 | 58 | -0.47% | -0.6 | 60% |

## Method 2: rank correlation of persistence with the 13-week return

| Population | Dates | Mean IC | t |
|---|---:|---:|---:|
| All liquid stocks | 59 | -0.006 | -0.5 |
| Screen signals only | 27 | +0.041 | 1.2 |

## Method 3: portfolios, equal weight, rebalanced quarterly (decides c)

| Portfolio | CAGR | Max drawdown | Quarters invested | Mean names |
|---|---:|---:|---:|---:|
| HIGH-persistence signals | +14.96% | -21.21% | 93% | 8 |
| LOW-persistence signals | +10.76% | -27.44% | 95% | 14 |
| All liquid stocks | +12.32% | -15.19% | 100% | — |

HIGH minus LOW per quarter: +1.66%, t 1.4, 54 quarters.

## Method 4: the look-ahead version (biased, for comparison only)

Signals grouped by how often the stock signals over the WHOLE sample, as in the first reading.

| Group | Stocks | Mean excess 13 w | t |
|---|---:|---:|---:|
| Signals often (top third) | 290 | +2.53% | 3.0 |
| Signals rarely (bottom third) | 137 | -7.49% | -3.8 |

## Method 5: 2012-2018 (d uses the two periods)

| Persistence | Signals | Dates | Mean excess 13 w | t | Years positive |
|---|---:|---:|---:|---:|---:|
| HIGH | 191 | 27 | +1.22% | 0.7 | 43% |
| MID | 229 | 28 | -0.41% | -0.3 | 43% |
| LOW | 252 | 27 | -0.44% | -0.5 | 57% |

## Method 5: 2019-now (d uses the two periods)

| Persistence | Signals | Dates | Mean excess 13 w | t | Years positive |
|---|---:|---:|---:|---:|---:|
| HIGH | 258 | 31 | +2.52% | 1.7 | 75% |
| MID | 494 | 30 | +0.56% | 0.5 | 62% |
| LOW | 560 | 31 | -0.50% | -0.4 | 62% |

## Method 5: above-median dollar volume (d uses the two periods)

| Persistence | Signals | Dates | Mean excess 13 w | t | Years positive |
|---|---:|---:|---:|---:|---:|
| HIGH | 263 | 57 | +2.14% | 1.7 | 67% |
| MID | 382 | 58 | +0.15% | 0.1 | 47% |
| LOW | 439 | 57 | +0.01% | 0.0 | 67% |

## Method 5: below-median dollar volume (d uses the two periods)

| Persistence | Signals | Dates | Mean excess 13 w | t | Years positive |
|---|---:|---:|---:|---:|---:|
| HIGH | 186 | 53 | +2.69% | 2.0 | 67% |
| MID | 341 | 57 | +0.06% | 0.1 | 53% |
| LOW | 373 | 58 | -1.41% | -1.5 | 47% |

## Decision

| Rule | Holds |
|---|---|
| a: HIGH excess > 0, t >= 2, >= 60% of years | no |
| b: LOW excess < 0 | yes |
| c: HIGH-LOW spread > 0, t >= 2 | no |
| d: HIGH positive in both periods | yes |

**Verdict:** not confirmed with point-in-time persistence.
