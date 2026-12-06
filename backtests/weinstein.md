# Weinstein Stage 2 breakout: back test

162 assets (InvestorAce universe + watchlist Blue + the six of the screen), weekly bars from daily data since 1993. Signal at the weekly close, entry at the next week's open. Edge = mean return after the signal minus the mean after any stage-2 week of the same asset. Judged on 2010-now. The universe is today's list (survivorship), so absolute returns are flattering; the edge is the fairer number.

## Stage 2 + 13W breakout + upper quarter + RS > 0 · 2010-now (decides)

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 162 | 7527 | -0.08% | 42% | -0.2 |
| 13 w | 161 | 7482 | -1.54% | 39% | -2.0 |
| 26 w | 161 | 7417 | -4.60% | 39% | -2.2 |

Passes: **no**

## Stage 2 + 13W breakout + upper quarter + RS > 0 · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 96 | 3464 | -2.18% | 26% | -3.0 |
| 13 w | 96 | 3464 | -1.50% | 33% | -2.3 |
| 26 w | 96 | 3464 | -2.76% | 31% | -3.0 |

Passes: **no**

## same without the RS filter · 2010-now

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 162 | 8179 | -0.28% | 39% | -0.7 |
| 13 w | 162 | 8131 | -1.63% | 38% | -2.5 |
| 26 w | 162 | 8062 | -2.87% | 35% | -2.6 |

Passes: **no**

## same without the RS filter · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 97 | 3778 | -1.88% | 26% | -2.6 |
| 13 w | 97 | 3778 | -0.97% | 36% | -1.7 |
| 26 w | 97 | 3778 | -1.66% | 31% | -1.8 |

Passes: **no**

## primary + volume >= 2x 10-week mean · 2010-now

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 138 | 566 | -0.29% | 53% | -0.3 |
| 13 w | 138 | 565 | -0.42% | 47% | -0.3 |
| 26 w | 138 | 564 | -3.18% | 46% | -2.1 |

Passes: **no**

## primary + volume >= 2x 10-week mean · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 86 | 361 | -0.37% | 44% | -0.3 |
| 13 w | 86 | 361 | +0.55% | 42% | 0.3 |
| 26 w | 86 | 361 | +2.15% | 45% | 0.8 |

Passes: **no**

## Primary signal by distance above the 30-week SMA · 2010-now (reference)

### Within 25%

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 149 | 5499 | +0.11% | 42% | 0.2 |
| 13 w | 148 | 5477 | +0.35% | 43% | 0.3 |
| 26 w | 147 | 5433 | -1.37% | 41% | -1.2 |

Passes: **no**

### More than 25% ("extended")

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 148 | 2028 | -1.21% | 40% | -2.1 |
| 13 w | 146 | 2005 | -3.14% | 41% | -3.0 |
| 26 w | 144 | 1984 | -6.38% | 40% | -2.6 |

Passes: **no**

## Trades with the 30-week SMA exit (sell at the next open after a weekly close below it)

| Period | Trades | Mean | Median | Win rate | Worst | Best | Weeks held | Still open |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2010-now | 1671 | +12.81% | -1.52% | 46% | -72.93% | +1110.92% | 26 | 31 |
| before 2010 | 917 | +12.59% | -2.20% | 46% | -53.11% | +543.87% | 26 | 0 |

## Strategy vs buy-and-hold of the same asset · 2010-now (decides the exit)

| | Median CAGR | Median max drawdown |
|---|---:|---:|
| Breakout + 30-week exit | +3.82% | -44.17% |
| Buy and hold | +12.22% | -64.57% |

160 assets; median time invested 36%. Better return per unit of drawdown than buy-and-hold on 28% of the assets (pass: 60%); higher CAGR on 18%.

Passes: **no**

**Verdict:** the signal does not add to simply being in stage 2; the 30-week exit does not beat buy-and-hold per unit of drawdown.

## The six names of the screen (week ending 2026-12-04)

| Ticker | Close | 30-week SMA | Above SMA | Stage 2 | Mansfield RS | Signal this week | Open trade |
|---|---:|---:|---:|---|---:|---|---|
| PANW | 466.61 | 340.67 | +36.97% | yes | +74.29% | yes | no |
| NET | 384.01 | 284.51 | +34.97% | yes | +56.22% | yes | no |
| NOC | 586.80 | 534.26 | +9.84% | no | -0.44% | no | no |
| NBIX | 174.66 | 158.02 | +10.53% | yes | +17.22% | yes | no |
| CELH | 33.84 | 29.86 | +13.32% | no | -6.82% | no | no |
| RAL | no data | | | | | | |

Signals in the week ending 2026-12-04: AMGN, AWK, ENG.MC, GEN, NBIX, NET, PANW, REGN
