# Weinstein sub-stages: ranking and crash risk (v2 stage rule)

169 InvestorAce universe members, weekly bars since 1993. Stage from the 40-week SMA: stage 4 when the close is more than 15% below it or above a SMA that fell more than 1% in 4 weeks; stage 1 needs a flat SMA; a new stage needs 2 weekly closes. Early = 8 weeks or fewer. Excess = forward return minus the universe mean of the same week. Today's universe (survivorship risk). v1 results: git history, commit d92101a.

## B/C. Crash risk 2010-now (worst weekly close within 13 weeks at least 20% below entry)

| Sub-stage | All | Low vol | Mid vol | High vol |
|---|---:|---:|---:|---:|
| 1 late | 9.5% | 5.4% (184) | 14.5% (117) | 12.5% (48) |
| 2 early | 9.7% | 3.6% (4285) | 7.6% (4214) | 21.5% (3027) |
| 1 early | 9.9% | 4.3% (1436) | 8.5% (1609) | 22.2% (839) |
| 3 late | 10.9% | 6.1% (606) | 10.6% (602) | 19.5% (364) |
| 2 late | 10.9% | 3.8% (21266) | 8.7% (17122) | 23.2% (15519) |
| 3 early | 11.9% | 3.8% (2875) | 9.7% (3181) | 24.0% (2518) |
| 4 early | 16.0% | 3.1% (2634) | 11.8% (3400) | 29.2% (3631) |
| 4 late | 21.7% | 6.0% (4268) | 14.2% (7658) | 32.0% (12237) |

Cells: crash rate (stock-weeks).

All sub-stages: low vol 4.0%, mid 10.1%, high 26.4%. High minus low per week +21.53% (t 10.0); 2010-17 +17.41%, 2018-now +25.32%; before 2010 +20.43%.

**Volatility SEPARATES crash risk** (pass: t ≥ 2.0 and both halves positive): the site shows a crash rate per stock (sub-stage x tercile).

## D. Safest combination of sub-stage and volatility

Volatility = standard deviation of weekly log returns over 26 weeks, annualised (x sqrt 52). Terciles are relative to the universe each week; in 2010-now the median cut-offs were low/mid 24.2% and mid/high 35.6% a year.

| Rank | Sub-stage | Volatility | Crash rate | 2010-17 | 2018-now | Before 2010 | Median worst close 13w | Mean 13w excess | Stock-weeks |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 4 early | low volatility | 3.1% | 0.1% | 4.1% | 9.6% | -4.14% | -2.63% | 2634 |
| 2 | 2 early | low volatility | 3.6% | 1.0% | 5.1% | 5.9% | -3.26% | -1.84% | 4285 |
| 3 | 2 late | low volatility | 3.8% | 1.6% | 5.7% | 4.1% | -3.54% | -1.62% | 21266 |
| 4 | 3 early | low volatility | 3.8% | 1.8% | 5.0% | 6.1% | -3.14% | -0.84% | 2875 |
| 5 | 1 early | low volatility | 4.3% | 1.3% | 5.7% | 8.4% | -3.83% | -2.21% | 1436 |
| 6 | 4 late | low volatility | 6.0% | 1.3% | 7.1% | 12.1% | -4.98% | -2.44% | 4268 |
| 7 | 3 late | low volatility | 6.1% | 0.9% | 9.4% | 4.1% | -4.04% | -0.26% | 606 |
| 8 | 2 early | mid volatility | 7.6% | 6.5% | 8.5% | 11.4% | -4.70% | -1.14% | 4214 |
| 9 | 1 early | mid volatility | 8.5% | 4.2% | 11.2% | 16.1% | -5.65% | -0.88% | 1609 |
| 10 | 2 late | mid volatility | 8.7% | 4.7% | 12.3% | 9.9% | -5.34% | -0.72% | 17122 |
| 11 | 3 early | mid volatility | 9.7% | 5.9% | 12.4% | 14.3% | -5.82% | -1.79% | 3181 |
| 12 | 3 late | mid volatility | 10.6% | 6.6% | 13.9% | 8.9% | -5.71% | -1.11% | 602 |
| 13 | 4 early | mid volatility | 11.8% | 6.2% | 14.8% | 18.4% | -5.99% | -2.32% | 3400 |
| 14 | 4 late | mid volatility | 14.2% | 7.5% | 16.4% | 18.2% | -6.97% | -1.68% | 7658 |
| 15 | 3 late | high volatility | 19.5% | 18.5% | 20.6% | 16.2% | -9.08% | -1.83% | 364 |
| 16 | 2 early | high volatility | 21.5% | 17.2% | 24.8% | 21.7% | -8.27% | +0.30% | 3027 |
| 17 | 1 early | high volatility | 22.2% | 14.2% | 31.7% | 24.6% | -8.55% | -1.96% | 839 |
| 18 | 2 late | high volatility | 23.2% | 16.5% | 28.0% | 22.8% | -8.63% | +4.92% | 15519 |
| 19 | 3 early | high volatility | 24.0% | 19.4% | 27.7% | 24.6% | -8.59% | +0.33% | 2518 |
| 20 | 4 early | high volatility | 29.2% | 20.3% | 35.3% | 32.5% | -10.12% | +1.18% | 3631 |
| 21 | 4 late | high volatility | 32.0% | 22.3% | 37.4% | 30.9% | -11.68% | +2.56% | 12237 |

Cells under 200 stock-weeks left out: 1 late low volatility (184), 1 late mid volatility (117), 1 late high volatility (48).

Stability test (20 cells in both halves): Spearman 2010-17 vs 2018-now = 0.91; the 5 safest cells of 2010-17 crashed 5.9% in 2018-now, the 5 riskiest 31.7%.

**Safety ranking STABLE** (pass: Spearman ≥ 0.6 and safest below riskiest out of sample). Lower crash risk is not higher return: see the excess column.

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

843 weeks, 98 names. Spearman(priority, excess) = -0.81; top two minus bottom two = -1.96% (t -3.3).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -1.65% | -3.4 |
| 2 | 1 late | 0.2% | -1.35% | -1.0 |
| 3 | 1 early | 3.3% | -1.85% | -1.3 |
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

843 weeks, 98 names. Spearman(priority, excess) = -0.55; top two minus bottom two = -2.58% (t -1.7).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -3.32% | -1.6 |
| 2 | 1 late | 0.2% | -7.94% | 1.0 |
| 3 | 1 early | 3.3% | -4.63% | -1.2 |
| 4 | 2 late | 44.4% | +0.24% | -0.1 |
| 5 | 4 late | 24.9% | -0.53% | -0.6 |
| 6 | 3 early | 6.9% | -2.87% | -0.9 |
| 7 | 4 early | 8.9% | -1.40% | 0.2 |
| 8 | 3 late | 1.1% | -0.59% | 0.3 |

Checks at 26 weeks: a Spearman ≥ 0.6 ✗ · b spread t ≥ 2.0 ✗ · c both halves positive ✗ (2010-17 +0.21%, 2018-now -1.75%)

Research only: no trading rule in InvestorAce reads this.
