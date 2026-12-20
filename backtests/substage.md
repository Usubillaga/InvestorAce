# Weinstein sub-stages: ranking and crash risk (v2 stage rule)

169 InvestorAce universe members, weekly bars since 1993. Stage from the 40-week SMA: stage 4 when the close is more than 15% below it or above a SMA that fell more than 1% in 4 weeks; stage 1 needs a flat SMA; a new stage needs 2 weekly closes. Early = 8 weeks or fewer. Excess = forward return minus the universe mean of the same week. Today's universe (survivorship risk). v1 results: git history, commit d92101a.

## B/C. Crash risk 2010-now (worst weekly close within 13 weeks at least 20% below entry)

| Sub-stage | All | Low vol | Mid vol | High vol |
|---|---:|---:|---:|---:|
| 1 late | 9.5% | 5.4% (184) | 14.5% (117) | 12.5% (48) |
| 2 early | 9.7% | 3.6% (4285) | 7.6% (4214) | 21.5% (3027) |
| 1 early | 9.9% | 4.3% (1436) | 8.5% (1609) | 22.1% (839) |
| 3 late | 10.9% | 6.1% (606) | 10.6% (602) | 19.5% (364) |
| 2 late | 10.9% | 3.8% (21266) | 8.7% (17122) | 23.2% (15519) |
| 3 early | 11.9% | 3.8% (2875) | 9.7% (3181) | 24.0% (2518) |
| 4 early | 16.0% | 3.1% (2634) | 11.8% (3400) | 29.2% (3631) |
| 4 late | 21.7% | 6.0% (4268) | 14.2% (7658) | 31.9% (12237) |

Cells: crash rate (stock-weeks).

All sub-stages: low vol 4.0%, mid 10.1%, high 26.4%. High minus low per week +21.52% (t 10.0); 2010-17 +17.39%, 2018-now +25.32%; before 2010 +20.41%.

**Volatility SEPARATES crash risk** (pass: t ≥ 2.0 and both halves positive): the site shows a crash rate per stock (sub-stage x tercile).

## A. The user's ranking order

Priority tested: 2 early > 1 late > 1 early > 2 late > 4 late > 3 early > 4 early > 3 late

**NOT CONFIRMED: the order does not rank future returns as proposed; nothing in the model changes.**

### 13 weeks · 2010-now (decides)

873 weeks, 169 names. Spearman(priority, excess) = -0.02; top two minus bottom two = -0.45% (t -0.5).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.1% | -0.98% | -1.4 |
| 2 | 1 late | 0.3% | +0.16% | 1.5 |
| 3 | 1 early | 3.4% | -1.93% | -1.0 |
| 4 | 2 late | 47.4% | +0.56% | 0.6 |
| 5 | 4 late | 21.3% | -0.39% | 0.2 |
| 6 | 3 early | 7.5% | -0.65% | -1.1 |
| 7 | 4 early | 8.5% | -0.66% | -0.4 |
| 8 | 3 late | 1.4% | -0.85% | -0.0 |

### 13 weeks · before 2010 (reference)

843 weeks, 98 names. Spearman(priority, excess) = -0.81; top two minus bottom two = -1.94% (t -3.3).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -1.63% | -3.4 |
| 2 | 1 late | 0.2% | -1.35% | -1.0 |
| 3 | 1 early | 3.3% | -1.87% | -1.3 |
| 4 | 2 late | 44.4% | -0.34% | -0.3 |
| 5 | 4 late | 24.9% | +0.39% | 0.9 |
| 6 | 3 early | 6.9% | -1.00% | 0.9 |
| 7 | 4 early | 8.9% | -0.19% | 0.8 |
| 8 | 3 late | 1.1% | +1.35% | 1.4 |

Checks at 13 weeks: a Spearman ≥ 0.6 ✗ · b spread t ≥ 2.0 ✗ · c both halves positive ✗ (2010-17 -1.00%, 2018-now +0.05%)

### 26 weeks · 2010-now (decides)

860 weeks, 169 names. Spearman(priority, excess) = -0.05; top two minus bottom two = -0.80% (t 0.2).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -2.19% | -0.7 |
| 2 | 1 late | 0.3% | +0.85% | -0.9 |
| 3 | 1 early | 3.4% | -2.78% | -0.6 |
| 4 | 2 late | 47.8% | +0.66% | -0.1 |
| 5 | 4 late | 20.8% | -0.42% | 0.5 |
| 6 | 3 early | 7.6% | -1.89% | -0.4 |
| 7 | 4 early | 8.5% | -1.20% | -1.9 |
| 8 | 3 late | 1.4% | -1.45% | -0.8 |

### 26 weeks · before 2010 (reference)

843 weeks, 98 names. Spearman(priority, excess) = -0.55; top two minus bottom two = -2.57% (t -1.7).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -3.31% | -1.6 |
| 2 | 1 late | 0.2% | -7.94% | 1.0 |
| 3 | 1 early | 3.3% | -4.64% | -1.2 |
| 4 | 2 late | 44.4% | +0.24% | -0.1 |
| 5 | 4 late | 24.9% | -0.53% | -0.6 |
| 6 | 3 early | 6.9% | -2.87% | -0.9 |
| 7 | 4 early | 8.9% | -1.40% | 0.2 |
| 8 | 3 late | 1.1% | -0.59% | 0.3 |

Checks at 26 weeks: a Spearman ≥ 0.6 ✗ · b spread t ≥ 2.0 ✗ · c both halves positive ✗ (2010-17 +0.21%, 2018-now -1.75%)

Research only: no trading rule in InvestorAce reads this.
