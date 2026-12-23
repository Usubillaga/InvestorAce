# Rates watch backtest

S&P 500 monthly closes (price only) and Fed H.15 month-end yields, 1976-06 to 2026-11. Research only; no trading rule changes. Alarms act from the month after the reading.

## Full period 1976-06 to 2026-11

| Rule | Alarm months | 6m return on / off | 12m on / off | 6m loss on / off | 15% drop on / off | Switch CAGR / B&H | Max DD switch / B&H | Improves |
|---|---|---|---|---|---|---|---|---|
| A level>=5 & 3m rise>=0.75 (proposal) | 31 of 606 | +0.1% / +5.2% | +7.9% / +10.3% | 37% / 28% | 23% / 12% | +9.3% / +8.8% | -53% / -53% | no |
| B level>=5 only | 305 of 606 | +4.9% / +5.0% | +10.4% / +10.0% | 32% / 25% | 13% / 12% | +8.5% / +8.8% | -53% / -53% | no |
| C 3m rise>=0.75 only | 48 of 606 | +2.6% / +5.1% | +9.4% / +10.3% | 30% / 28% | 17% / 12% | +8.9% / +8.8% | -53% / -53% | no |
| D 12m rise>1.0 | 100 of 606 | +4.4% / +5.1% | +10.9% / +10.1% | 28% / 28% | 9% / 13% | +9.2% / +8.8% | -53% / -53% | no |
| E 5y 3m rise>=0.75 | 55 of 606 | +0.0% / +5.4% | +5.4% / +10.7% | 41% / 27% | 24% / 11% | +9.7% / +8.8% | -47% / -53% | yes |
| F curve 10y-3m inverted | 93 of 606 | +4.7% / +5.0% | +9.1% / +10.4% | 27% / 28% | 14% / 12% | +8.8% / +8.8% | -55% / -53% | no |
| G A or F | 114 of 606 | +3.6% / +5.3% | +8.7% / +10.5% | 29% / 28% | 16% / 12% | +9.1% / +8.8% | -54% / -53% | no |

## In sample 1976-06 to 2000-12 (threshold grid chosen here)

Best grid cell: **level>=6 & 3m rise>=0.5** (6-month return on minus off: -6.4%).

| Rule | Alarm months | 6m return on / off | 12m on / off | 6m loss on / off | 15% drop on / off | Switch CAGR / B&H | Max DD switch / B&H | Improves |
|---|---|---|---|---|---|---|---|---|
| A level>=5 & 3m rise>=0.75 (proposal) | 29 of 295 | +0.8% / +6.2% | +9.0% / +11.8% | 34% / 28% | 21% / 9% | +11.8% / +11.0% | -19% / -30% | yes |
| B level>=5 only | 290 of 295 | +5.5% / +15.1% | +11.4% / +19.6% | 29% / 0% | 10% / 0% | +8.1% / +11.0% | -3% / -30% | no |
| C 3m rise>=0.75 only | 29 of 295 | +0.8% / +6.2% | +9.0% / +11.8% | 34% / 28% | 21% / 9% | +11.8% / +11.0% | -19% / -30% | yes |
| D 12m rise>1.0 | 73 of 295 | +3.8% / +6.3% | +9.8% / +12.1% | 32% / 28% | 12% / 9% | +11.7% / +11.0% | -19% / -30% | yes |
| E 5y 3m rise>=0.75 | 38 of 295 | +0.5% / +6.5% | +7.2% / +12.2% | 42% / 27% | 24% / 8% | +12.7% / +11.0% | -17% / -30% | yes |
| F curve 10y-3m inverted | 43 of 295 | +0.5% / +6.6% | +1.9% / +13.2% | 47% / 26% | 28% / 7% | +12.5% / +11.0% | -30% / -30% | no |
| G A or F | 62 of 295 | +0.1% / +7.2% | +4.0% / +13.6% | 44% / 25% | 26% / 6% | +13.1% / +11.0% | -19% / -30% | yes |
| H in-sample best: level>=6 & 3m rise>=0.5 | 52 of 295 | +0.4% / +6.8% | +7.1% / +12.5% | 42% / 26% | 19% / 8% | +13.2% / +11.0% | -20% / -30% | yes |

## Out of sample 2001-01 to 2026-11 (the judgment)

| Rule | Alarm months | 6m return on / off | 12m on / off | 6m loss on / off | 15% drop on / off | Switch CAGR / B&H | Max DD switch / B&H | Improves |
|---|---|---|---|---|---|---|---|---|
| A level>=5 & 3m rise>=0.75 (proposal) | 2 of 311 | -19.3% / +4.3% | -24.3% / +9.0% | 100% / 27% | 100% / 15% | +6.9% / +6.7% | -53% / -53% | no |
| B level>=5 only | 15 of 311 | -8.3% / +4.8% | -10.8% / +9.8% | 79% / 25% | 71% / 13% | +8.8% / +6.7% | -53% / -53% | no |
| C 3m rise>=0.75 only | 19 of 311 | +5.6% / +4.1% | +10.0% / +8.8% | 22% / 28% | 11% / 16% | +6.3% / +6.7% | -53% / -53% | no |
| D 12m rise>1.0 | 27 of 311 | +6.0% / +4.0% | +14.1% / +8.4% | 19% / 28% | 0% / 17% | +6.8% / +6.7% | -53% / -53% | no |
| E 5y 3m rise>=0.75 | 17 of 311 | -1.1% / +4.5% | +0.9% / +9.3% | 38% / 27% | 25% / 15% | +6.9% / +6.7% | -47% / -53% | yes |
| F curve 10y-3m inverted | 50 of 311 | +8.3% / +3.4% | +15.3% / +7.6% | 10% / 31% | 2% / 18% | +5.3% / +6.7% | -54% / -53% | no |
| G A or F | 52 of 311 | +7.8% / +3.5% | +14.5% / +7.7% | 12% / 31% | 4% / 18% | +5.5% / +6.7% | -53% / -53% | no |
| H in-sample best: level>=6 & 3m rise>=0.5 | 0 of 311 | – / +4.2% | – / +8.9% | – / 28% | – / 15% | +6.7% / +6.7% | -53% / -53% | no |

"Improves" = alarm months have lower 6-month returns than other months, and the switch keeps at least buy-and-hold CAGR minus 0.5 pp while cutting the max drawdown by at least 1 pp. Months overlap, so on/off gaps are not independent; treat small gaps as noise.

## Cross with inflation and recession (full period / in sample / out of sample)

| Rule | Alarm months | 6m return on / off | 12m on / off | 6m loss on / off | 15% drop on / off | Switch CAGR / B&H | Max DD switch / B&H | Improves |
|---|---|---|---|---|---|---|---|---|
| E 5y 3m rise>=0.75 | 55 of 606 | +0.0% / +5.4% | +5.4% / +10.7% | 41% / 27% | 24% / 11% | +9.7% / +8.8% | -47% / -53% | yes |
| I1 inflation rising (CPI +0.5pp in 6m) | 169 of 606 | +2.3% / +6.0% | +6.9% / +11.5% | 36% / 25% | 20% / 10% | +9.1% / +8.8% | -44% / -53% | yes |
| I2 inflation high (CPI>=3%) | 309 of 606 | +3.6% / +6.4% | +8.2% / +12.3% | 34% / 23% | 17% / 8% | +10.0% / +8.8% | -29% / -53% | yes |
| E & inflation rising | 20 of 606 | -1.1% / +5.1% | +10.0% / +10.2% | 42% / 28% | 26% / 12% | +9.8% / +8.8% | -53% / -53% | no |
| E & inflation not rising | 35 of 606 | +0.6% / +5.2% | +2.8% / +10.7% | 40% / 27% | 23% / 12% | +8.7% / +8.8% | -47% / -53% | yes |
| E & inflation high | 39 of 606 | -2.1% / +5.4% | +3.0% / +10.7% | 50% / 27% | 32% / 11% | +10.1% / +8.8% | -47% / -53% | yes |
| E & real 5y yield >= 2% | 27 of 606 | -1.0% / +5.2% | +6.6% / +10.4% | 48% / 27% | 30% / 12% | +9.6% / +8.8% | -53% / -53% | no |
| R Sahm-type rule (unemployment +0.5pp) | 121 of 606 | +4.5% / +5.1% | +9.8% / +10.3% | 31% / 27% | 21% / 11% | +8.1% / +8.8% | -30% / -53% | no |
| E or Sahm | 162 of 606 | +3.6% / +5.4% | +9.5% / +10.5% | 34% / 26% | 20% / 10% | +8.9% / +8.8% | -25% / -53% | yes |

In sample 1976-06 to 2000-12:

| Rule | Alarm months | 6m return on / off | 12m on / off | 6m loss on / off | 15% drop on / off | Switch CAGR / B&H | Max DD switch / B&H | Improves |
|---|---|---|---|---|---|---|---|---|
| E 5y 3m rise>=0.75 | 38 of 295 | +0.5% / +6.5% | +7.2% / +12.2% | 42% / 27% | 24% / 8% | +12.7% / +11.0% | -17% / -30% | yes |
| I1 inflation rising (CPI +0.5pp in 6m) | 72 of 295 | +3.2% / +6.5% | +8.2% / +12.7% | 35% / 27% | 15% / 8% | +10.7% / +11.0% | -24% / -30% | yes |
| I2 inflation high (CPI>=3%) | 206 of 295 | +4.7% / +8.1% | +9.9% / +15.5% | 33% / 18% | 12% / 4% | +11.5% / +11.0% | -16% / -30% | yes |
| E & inflation rising | 14 of 295 | -0.5% / +6.0% | +12.4% / +11.5% | 36% / 28% | 29% / 9% | +12.2% / +11.0% | -24% / -30% | yes |
| E & inflation not rising | 24 of 295 | +1.1% / +6.1% | +4.2% / +12.2% | 46% / 27% | 21% / 9% | +11.6% / +11.0% | -30% / -30% | no |
| E & inflation high | 29 of 295 | -1.0% / +6.4% | +4.9% / +12.3% | 48% / 27% | 31% / 8% | +12.9% / +11.0% | -17% / -30% | yes |
| E & real 5y yield >= 2% | 25 of 295 | -1.2% / +6.3% | +7.7% / +11.9% | 48% / 27% | 28% / 8% | +12.9% / +11.0% | -19% / -30% | yes |
| R Sahm-type rule (unemployment +0.5pp) | 60 of 295 | +7.6% / +5.2% | +11.4% / +11.6% | 20% / 31% | 7% / 11% | +9.1% / +11.0% | -30% / -30% | no |
| E or Sahm | 88 of 295 | +5.1% / +5.9% | +10.7% / +11.9% | 28% / 29% | 11% / 9% | +11.0% / +11.0% | -17% / -30% | yes |

Out of sample 2001-01 to 2026-11:

| Rule | Alarm months | 6m return on / off | 12m on / off | 6m loss on / off | 15% drop on / off | Switch CAGR / B&H | Max DD switch / B&H | Improves |
|---|---|---|---|---|---|---|---|---|
| E 5y 3m rise>=0.75 | 17 of 311 | -1.1% / +4.5% | +0.9% / +9.3% | 38% / 27% | 25% / 15% | +6.9% / +6.7% | -47% / -53% | yes |
| I1 inflation rising (CPI +0.5pp in 6m) | 97 of 311 | +1.5% / +5.4% | +5.9% / +10.2% | 38% / 23% | 23% / 12% | +7.6% / +6.7% | -41% / -53% | yes |
| I2 inflation high (CPI>=3%) | 103 of 311 | +1.2% / +5.6% | +4.5% / +10.9% | 34% / 25% | 28% / 9% | +8.5% / +6.7% | -29% / -53% | yes |
| E & inflation rising | 6 of 311 | -2.8% / +4.3% | +3.3% / +9.0% | 60% / 27% | 20% / 15% | +7.6% / +6.7% | -53% / -53% | no |
| E & inflation not rising | 11 of 311 | -0.3% / +4.4% | -0.2% / +9.2% | 27% / 28% | 27% / 15% | +6.0% / +6.7% | -47% / -53% | no |
| E & inflation high | 10 of 311 | -5.8% / +4.5% | -3.0% / +9.2% | 56% / 27% | 33% / 15% | +7.4% / +6.7% | -47% / -53% | yes |
| E & real 5y yield >= 2% | 2 of 311 | +1.0% / +4.2% | -6.1% / +9.0% | 50% / 27% | 50% / 15% | +6.5% / +6.7% | -53% / -53% | no |
| R Sahm-type rule (unemployment +0.5pp) | 61 of 311 | +1.4% / +4.9% | +8.3% / +9.0% | 43% / 24% | 34% / 11% | +7.0% / +6.7% | -25% / -53% | yes |
| E or Sahm | 74 of 311 | +1.8% / +5.0% | +8.1% / +9.1% | 40% / 24% | 30% / 11% | +7.0% / +6.7% | -20% / -53% | yes |

Now: CPI YoY known 3.7%, CPI 6-month change -0.1 pp, real 5y yield +1.06%, unemployment 4.1%, Sahm-type gap +0.00 pp.

- E 5y 3m rise>=0.75: off; last alarm 2026-09
- I1 inflation rising (CPI +0.5pp in 6m): off; last alarm 2026-09
- I2 inflation high (CPI>=3%): ON; last alarm 2026-11
- E & inflation rising: off; last alarm 2026-09
- E & inflation not rising: off; last alarm 2024-12
- E & inflation high: off; last alarm 2026-09
- E & real 5y yield >= 2%: off; last alarm 2009-06
- R Sahm-type rule (unemployment +0.5pp): off; last alarm 2024-10
- E or Sahm: off; last alarm 2026-09

## Now (2026-11): 10y 4.93%, 3-month change +0.18 pp

- A level>=5 & 3m rise>=0.75 (proposal): off; last alarm 2026-09
- B level>=5 only: off; last alarm 2026-09
- C 3m rise>=0.75 only: off; last alarm 2026-09
- D 12m rise>1.0: off; last alarm 2026-09
- E 5y 3m rise>=0.75: off; last alarm 2026-09
- F curve 10y-3m inverted: off; last alarm 2025-07
- G A or F: off; last alarm 2026-09
- H in-sample best: level>=6 & 3m rise>=0.5: off; last alarm 2000-01
