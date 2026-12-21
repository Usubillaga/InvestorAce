# Weinstein sub-stages: ranking and crash risk (v3 stage rule)

169 InvestorAce universe members, weekly bars since 1993. Stage from the 40-week SMA: stage 4 when the close is more than 15% below it or above a SMA that fell more than 1% in 4 weeks; a flat or turning zone (above a flat SMA, or below a rising one within 15%, or below a flat one) is a top (3) after a stage 2, a base (1) after a stage 4, sideways (5) when neither was confirmed in the last 104 weeks; a new stage needs 2 weekly closes. Early = 8 weeks or fewer. Excess = forward return minus the universe mean of the same week. Today's universe (survivorship risk). v1 results: git history, commit d92101a; v2 results: commit c73cea9.

## B/C. Crash risk 2010-now (worst weekly close within 13 weeks at least 20% below entry)

| Sub-stage | All | Low vol | Mid vol | High vol |
|---|---:|---:|---:|---:|
| sideways late | 1.9% | 0.0% (39) | 8.3% (12) | 0.0% (1) |
| 3 late | 8.5% | 3.9% (2636) | 10.4% (2086) | 19.6% (731) |
| 1 late | 8.6% | 3.0% (658) | 11.4% (563) | 17.3% (249) |
| 2 early | 9.7% | 3.6% (4269) | 7.6% (4205) | 21.4% (3003) |
| 3 early | 10.9% | 3.6% (3880) | 9.3% (3945) | 23.6% (2725) |
| 2 late | 10.9% | 3.8% (21179) | 8.7% (17051) | 23.3% (15451) |
| 1 early | 13.7% | 4.8% (1152) | 9.6% (1943) | 25.9% (1481) |
| 4 early | 18.2% | 3.2% (1613) | 12.9% (2760) | 28.9% (3627) |
| sideways early | 21.5% | 0.0% (16) | 19.4% (31) | 34.4% (32) |
| 4 late | 25.2% | 8.9% (2112) | 15.7% (5307) | 32.9% (10883) |

Cells: crash rate (stock-weeks).

All sub-stages: low vol 4.0%, mid 10.1%, high 26.4%. High minus low per week +21.52% (t 10.0); 2010-17 +17.39%, 2018-now +25.32%; before 2010 +20.41%.

**Volatility SEPARATES crash risk** (pass: t ≥ 2.0 and both halves positive): the site shows a crash rate per stock (sub-stage x tercile).

## D. Safest combination of sub-stage and volatility

Volatility = standard deviation of weekly log returns over 26 weeks, annualised (x sqrt 52). Terciles are relative to the universe each week; in 2010-now the median cut-offs were low/mid 24.2% and mid/high 35.6% a year.

| Rank | Sub-stage | Volatility | Crash rate | 2010-17 | 2018-now | Before 2010 | Median worst close 13w | Mean 13w excess | Stock-weeks |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 late | low volatility | 3.0% | 0.0% | 4.1% | 8.4% | -4.01% | -2.12% | 658 |
| 2 | 4 early | low volatility | 3.2% | 0.0% | 4.0% | 13.6% | -4.03% | -2.61% | 1613 |
| 3 | 3 early | low volatility | 3.6% | 1.4% | 4.8% | 7.3% | -3.30% | -1.48% | 3880 |
| 4 | 2 early | low volatility | 3.6% | 1.1% | 5.2% | 5.9% | -3.26% | -1.86% | 4269 |
| 5 | 2 late | low volatility | 3.8% | 1.6% | 5.7% | 4.1% | -3.54% | -1.62% | 21179 |
| 6 | 3 late | low volatility | 3.9% | 0.3% | 5.8% | 6.5% | -3.87% | -1.24% | 2636 |
| 7 | 1 early | low volatility | 4.8% | 2.3% | 5.5% | 9.2% | -4.36% | -2.75% | 1152 |
| 8 | 2 early | mid volatility | 7.6% | 6.4% | 8.6% | 11.2% | -4.71% | -1.15% | 4205 |
| 9 | 2 late | mid volatility | 8.7% | 4.7% | 12.2% | 10.0% | -5.33% | -0.70% | 17051 |
| 10 | 4 late | low volatility | 8.9% | 3.4% | 9.9% | 11.8% | -5.90% | -2.81% | 2112 |
| 11 | 3 early | mid volatility | 9.3% | 5.3% | 12.3% | 15.9% | -5.71% | -1.32% | 3945 |
| 12 | 1 early | mid volatility | 9.6% | 6.0% | 11.1% | 17.5% | -5.54% | -1.45% | 1943 |
| 13 | 3 late | mid volatility | 10.4% | 5.8% | 14.3% | 8.9% | -6.08% | -2.07% | 2086 |
| 14 | 1 late | mid volatility | 11.4% | 12.3% | 10.9% | 16.1% | -6.12% | -4.37% | 563 |
| 15 | 4 early | mid volatility | 12.9% | 6.3% | 15.3% | 19.6% | -5.98% | -2.26% | 2760 |
| 16 | 4 late | mid volatility | 15.7% | 8.2% | 17.9% | 18.9% | -7.72% | -1.52% | 5307 |
| 17 | 1 late | high volatility | 17.3% | 12.0% | 25.3% | 16.4% | -7.41% | +3.06% | 249 |
| 18 | 3 late | high volatility | 19.6% | 15.4% | 25.6% | 15.4% | -8.36% | -1.59% | 731 |
| 19 | 2 early | high volatility | 21.4% | 17.0% | 24.8% | 21.6% | -8.25% | +0.36% | 3003 |
| 20 | 2 late | high volatility | 23.3% | 16.5% | 28.0% | 22.9% | -8.65% | +4.94% | 15451 |
| 21 | 3 early | high volatility | 23.6% | 20.0% | 26.5% | 25.4% | -8.47% | -0.40% | 2725 |
| 22 | 1 early | high volatility | 25.9% | 16.8% | 34.1% | 23.5% | -9.21% | -0.40% | 1481 |
| 23 | 4 early | high volatility | 28.9% | 19.7% | 35.1% | 32.4% | -10.41% | +1.35% | 3627 |
| 24 | 4 late | high volatility | 32.9% | 23.3% | 38.0% | 31.8% | -11.97% | +2.91% | 10883 |

Cells under 200 stock-weeks left out: sideways early low volatility (16), sideways early mid volatility (31), sideways early high volatility (32), sideways late low volatility (39), sideways late mid volatility (12), sideways late high volatility (1).

Stability test (22 cells in both halves): Spearman 2010-17 vs 2018-now = 0.91; the 5 safest cells of 2010-17 crashed 5.4% in 2018-now, the 5 riskiest 34.3%.

**Safety ranking STABLE** (pass: Spearman ≥ 0.6 and safest below riskiest out of sample). Lower crash risk is not higher return: see the excess column.

## E. Accumulation and distribution (volume)

Up/down volume ratio over 13 weeks: volume of weeks that closed up over volume of weeks that closed down. Accumulation (A) at 1.20 or more, distribution (D) at 0.83 or less, neither (N) between. Test: crash minus the crash rate of the same sub-stage x volatility cell; per week D minus A.

| Class | Stock-weeks | Crash rate | Crash vs its cell | Mean 13w excess |
|---|---:|---:|---:|---:|
| accumulation | 53685 | 12.5% | -0.02% | -0.03% |
| neither | 25647 | 13.1% | -0.26% | -0.18% |
| distribution | 34184 | 15.5% | +0.23% | +0.02% |

| Sub-stage | Accumulation | Neither | Distribution |
|---|---:|---:|---:|
| 1 early | 13.3% (2148) | 12.9% (1152) | 14.6% (1265) |
| 1 late | 10.7% (674) | 7.2% (375) | 6.7% (421) |
| 3 early | 12.3% (2147) | 11.6% (2591) | 10.0% (5808) |
| 3 late | 7.7% (1243) | 10.3% (1533) | 7.7% (2677) |
| 2 early | 9.5% (6969) | 9.4% (2697) | 11.0% (1803) |
| 2 late | 11.0% (33583) | 10.5% (11417) | 11.2% (8660) |
| 4 early | 19.9% (1367) | 15.4% (1667) | 18.5% (4934) |
| 4 late | 24.7% (5515) | 23.8% (4181) | 26.0% (8558) |

D minus A per week -0.09% (t 0.7); 2010-17 +0.69%, 2018-now -0.00%; before 2010 -2.15%.

**Distribution DOES NOT ADD crash information beyond stage and volatility** (pass: t ≥ 2.0 and both halves positive): the site shows the A/D mark only as a description.

## A. The user's ranking order

Priority tested: 2 early > 1 late > 1 early > 2 late > 4 late > 3 early > 4 early > 3 late

**NOT CONFIRMED: the order does not rank future returns as proposed; nothing in the model changes.**

### 13 weeks · 2010-now (decides)

873 weeks, 169 names. Spearman(priority, excess) = 0.26; top two minus bottom two = -0.22% (t 0.7).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.1% | -0.97% | -1.5 |
| 2 | 1 late | 1.3% | -1.05% | 1.1 |
| 3 | 1 early | 4.0% | -1.10% | -0.8 |
| 4 | 2 late | 47.2% | +0.57% | 0.7 |
| 5 | 4 late | 16.1% | +0.25% | 0.6 |
| 6 | 3 early | 9.3% | -1.43% | -1.5 |
| 7 | 4 early | 7.0% | +0.04% | -0.3 |
| 8 | 3 late | 4.8% | -1.77% | -2.0 |

### 13 weeks · before 2010 (reference)

843 weeks, 98 names. Spearman(priority, excess) = -0.52; top two minus bottom two = -1.19% (t -1.5).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -1.50% | -3.4 |
| 2 | 1 late | 1.2% | -4.32% | -1.5 |
| 3 | 1 early | 3.9% | -2.50% | -1.8 |
| 4 | 2 late | 44.2% | -0.44% | -0.3 |
| 5 | 4 late | 20.3% | +0.86% | 0.9 |
| 6 | 3 early | 8.3% | -0.29% | 1.2 |
| 7 | 4 early | 7.6% | -0.89% | -0.2 |
| 8 | 3 late | 4.1% | -1.31% | -1.9 |

Checks at 13 weeks: a Spearman ≥ 0.6 ✗ · b spread t ≥ 2.0 ✗ · c both halves positive ✗ (2010-17 -1.17%, 2018-now +0.66%)

### 26 weeks · 2010-now (decides)

860 weeks, 169 names. Spearman(priority, excess) = 0.02; top two minus bottom two = -1.14% (t 0.1).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -2.20% | -0.6 |
| 2 | 1 late | 1.3% | -2.92% | -0.8 |
| 3 | 1 early | 4.0% | -2.41% | -1.3 |
| 4 | 2 late | 47.6% | +0.69% | -0.1 |
| 5 | 4 late | 15.6% | +0.87% | 0.7 |
| 6 | 3 early | 9.3% | -3.01% | -0.9 |
| 7 | 4 early | 7.0% | +0.17% | -0.9 |
| 8 | 3 late | 4.8% | -2.63% | -0.8 |

### 26 weeks · before 2010 (reference)

843 weeks, 98 names. Spearman(priority, excess) = -0.33; top two minus bottom two = -0.67% (t -0.2).

| Priority | Sub-stage | Share | Mean excess | t |
|---:|---|---:|---:|---:|
| 1 | 2 early | 10.2% | -3.22% | -1.6 |
| 2 | 1 late | 1.2% | -6.42% | -0.7 |
| 3 | 1 early | 3.9% | -5.75% | -1.0 |
| 4 | 2 late | 44.2% | +0.18% | -0.1 |
| 5 | 4 late | 20.3% | +0.43% | -0.7 |
| 6 | 3 early | 8.3% | -2.67% | -0.6 |
| 7 | 4 early | 7.6% | -2.10% | -0.8 |
| 8 | 3 late | 4.1% | -5.60% | -0.7 |

Checks at 26 weeks: a Spearman ≥ 0.6 ✗ · b spread t ≥ 2.0 ✗ · c both halves positive ✗ (2010-17 -1.42%, 2018-now -0.88%)

Research only: no trading rule in InvestorAce reads this.
