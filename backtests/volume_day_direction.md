# InvestorAce™ — which way the price leaves a heavy-volume day (2026-12-28)

5,729 stocks, signals 2000–2026, same universe and definitions as volume_day.md. Break = first close above the heavy day's high or below its low within 10 sessions. Rules fixed before the results of either study were known; research only.

## First break within 10 sessions

| Day | Days | Up | Down | None | Up, of the breaks | 2000–12 | 2013–now | Sessions to the break (median) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Down day ("selling"), volume 2–3× | 191,118 | 40% | 56% | 4% | 41% | 41% | 41% | 2 |
| Down day ("selling"), volume above 3× | 98,149 | 36% | 54% | 10% | 40% | 40% | 40% | 2 |
| Up day ("buying"), volume 2–3× | 209,395 | 59% | 37% | 4% | 62% | 63% | 61% | 2 |
| Up day ("buying"), volume above 3× | 109,001 | 53% | 37% | 10% | 59% | 63% | 58% | 2 |
| Any liquid day | 11,285,565 | 51% | 48% | 1% | 52% | 52% | 52% | |

## Does the break go on? Entry at the next open, 10 sessions

| Day | Break | Cases | Mean | Up | Edge | 2000–12 | 2013–now | t | Passes | Usable |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Down day ("selling"), volume 2–3× | break up | 75,805 | -0.07% | 52% | +0.06% | +0.16% | +0.01% | 1.6 | yes | no |
| Down day ("selling"), volume 2–3× | break down | 107,493 | +0.31% | 53% | +0.10% | +0.20% | +0.06% | 1.0 | no | no |
| Down day ("selling"), volume above 3× | break up | 35,305 | -0.28% | 50% | -0.21% | +0.12% | -0.34% | -2.2 | no | no |
| Down day ("selling"), volume above 3× | break down | 53,048 | -0.19% | 51% | -0.45% | +0.31% | -0.74% | -3.6 | no | no |
| Up day ("buying"), volume 2–3× | break up | 123,960 | +0.03% | 51% | -0.06% | -0.02% | -0.07% | -1.9 | no | no |
| Up day ("buying"), volume 2–3× | break down | 76,624 | +0.16% | 51% | -0.04% | +0.11% | -0.10% | -0.9 | no | no |
| Up day ("buying"), volume above 3× | break up | 58,202 | -0.63% | 49% | -0.77% | -0.07% | -1.05% | -8.1 | no | no |
| Up day ("buying"), volume above 3× | break down | 40,279 | -1.13% | 48% | -1.36% | -0.21% | -1.74% | -8.4 | yes | no |

**Verdict (volume 2–3×):** 1 of 4 cells pass: Down day ("selling"), break up.

## Oversold and overbought: what the next day does

| Day | Cases | Next day up | Next day down | Mean next day |
|---|---:|---:|---:|---:|
| Oversold (RSI ≤ 30), heavy down day, volume 2–3× | 32,945 | 53% | 47% | +0.32% |
| Oversold (RSI ≤ 30), heavy down day, volume above 3× | 23,119 | 51% | 48% | -0.02% |
| Overbought (RSI ≥ 70), heavy up day, volume 2–3× | 45,156 | 48% | 51% | +0.01% |
| Overbought (RSI ≥ 70), heavy up day, volume above 3× | 35,552 | 46% | 53% | -0.55% |
| Oversold down day, any volume | 331,834 | 51% | 48% | +0.17% |
| Overbought up day, any volume | 576,852 | 48% | 51% | -0.05% |
| Any liquid day | 11,313,592 | 50% | 49% | +0.03% |

## Entry at the next open without waiting: return and edge in brackets

| Day | Cases | 1 session | 3 | 5 | 10 | t (10) |
|---|---:|---:|---:|---:|---:|---:|
| Oversold (RSI ≤ 30), heavy down day, volume 2–3× | 32,807 | +0.18% (+0.11%) | +0.41% (+0.34%) | +0.50% (+0.40%) | +0.03% (+0.33%) | 0.9 |
| Oversold (RSI ≤ 30), heavy down day, volume above 3× | 23,057 | -0.16% (-0.13%) | -0.21% (-0.26%) | -0.24% (-0.31%) | -0.72% (-0.67%) | -3.6 |
| Overbought (RSI ≥ 70), heavy up day, volume 2–3× | 45,118 | -0.13% (-0.09%) | -0.26% (-0.25%) | -0.29% (-0.28%) | -0.12% (-0.28%) | -4.0 |
| Overbought (RSI ≥ 70), heavy up day, volume above 3× | 35,522 | -0.51% (-0.47%) | -0.85% (-0.84%) | -1.06% (-1.08%) | -1.44% (-1.58%) | -8.9 |

## After waiting for the next day: entry at the open after it, 10 sessions

| Day | Next day | Cases | Mean | Up | Edge | 2000–12 | 2013–now | t | Passes | Usable |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Oversold (RSI ≤ 30), heavy down day, volume 2–3× | rebounds the next day | 17,246 | -0.76% | 51% | +0.02% | +0.77% | -0.29% | -0.4 | no | no |
| Oversold (RSI ≤ 30), heavy down day, volume 2–3× | does not rebound | 15,497 | +0.37% | 54% | +0.21% | +0.94% | -0.07% | -0.8 | no | no |
| Oversold (RSI ≤ 30), heavy down day, volume above 3× | rebounds the next day | 11,707 | -0.66% | 50% | -0.34% | +0.20% | -0.56% | -4.3 | no | no |
| Oversold (RSI ≤ 30), heavy down day, volume above 3× | does not rebound | 11,321 | -0.91% | 50% | -1.13% | +0.80% | -1.81% | -4.1 | no | no |
| Overbought (RSI ≥ 70), heavy up day, volume 2–3× | falls the next day | 23,075 | +0.17% | 50% | -0.02% | +0.11% | -0.09% | -0.8 | no | no |
| Overbought (RSI ≥ 70), heavy up day, volume 2–3× | does not fall | 22,037 | -0.22% | 49% | -0.34% | -0.35% | -0.33% | -3.4 | no | no |
| Overbought (RSI ≥ 70), heavy up day, volume above 3× | falls the next day | 18,852 | -0.90% | 48% | -1.04% | +0.31% | -1.56% | -5.1 | no | no |
| Overbought (RSI ≥ 70), heavy up day, volume above 3× | does not fall | 16,668 | -0.91% | 49% | -1.06% | -0.28% | -1.35% | -6.2 | no | no |

**Verdict (volume 2–3×):** oversold + rebound does not pass; overbought + fall does not pass. "Passes" = the move goes on in the direction of the next day, both halves, |t| ≥ 1.5.
