# Weinstein Stage 2 breakout: back test

177 assets (InvestorAce universe + watchlist Blue + the six of the screen), weekly bars from daily data since 1993. Signal at the weekly close, entry at the next week's open. Edge = mean close-to-close return after the signal minus the mean after any stage-2 week of the same asset. Judged on 2010-now. The universe is today's list (survivorship risk). Equity starts at the first in-period open. Both accounts pay 0.1% per execution with zero cash yield and no sale fee on open marks.

## Stage 2 + 13W breakout + upper quarter + RS > 0 · 2010-now (decides)

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 176 | 8151 | -0.05% | 43% | -0.1 |
| 13 w | 176 | 8101 | -1.41% | 39% | -1.9 |
| 26 w | 175 | 8037 | -4.63% | 37% | -2.4 |

Passes: **no**

## Stage 2 + 13W breakout + upper quarter + RS > 0 · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 101 | 3571 | -2.28% | 27% | -3.2 |
| 13 w | 101 | 3521 | -2.00% | 34% | -2.5 |
| 26 w | 97 | 3399 | -2.14% | 38% | -2.0 |

Passes: **no**

## same without the RS filter · 2010-now

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 176 | 8834 | -0.23% | 40% | -0.6 |
| 13 w | 176 | 8781 | -1.26% | 39% | -2.1 |
| 26 w | 176 | 8713 | -2.85% | 35% | -2.6 |

Passes: **no**

## same without the RS filter · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 102 | 3893 | -1.97% | 25% | -2.9 |
| 13 w | 101 | 3827 | -1.43% | 37% | -1.9 |
| 26 w | 97 | 3687 | -0.87% | 37% | -0.9 |

Passes: **no**

## primary + volume >= 2x 10-week mean · 2010-now

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 149 | 639 | +0.05% | 54% | 0.1 |
| 13 w | 149 | 637 | -0.05% | 47% | -0.0 |
| 26 w | 149 | 636 | -2.53% | 47% | -1.7 |

Passes: **no**

## primary + volume >= 2x 10-week mean · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 91 | 395 | -0.32% | 46% | -0.3 |
| 13 w | 89 | 388 | +0.63% | 45% | 0.3 |
| 26 w | 85 | 376 | +4.32% | 52% | 1.7 |

Passes: **no**

## Primary signal by distance above the 30-week SMA · 2010-now (reference)

### Within 25%

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 163 | 5800 | +0.18% | 44% | 0.4 |
| 13 w | 163 | 5776 | +0.16% | 44% | 0.1 |
| 26 w | 161 | 5733 | -1.20% | 41% | -0.8 |

Passes: **no**

### More than 25% ("extended")

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 161 | 2351 | -1.10% | 40% | -2.0 |
| 13 w | 160 | 2325 | -2.73% | 41% | -2.8 |
| 26 w | 157 | 2304 | -5.90% | 39% | -2.6 |

Passes: **no**

## Trades with the 30-week SMA exit (sell at the next open after a weekly close below it)

| Period | Trades | Mean | Median | Win rate | Worst | Best | Weeks held | Still open |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2010-now | 1802 | +13.16% | -1.58% | 46% | -72.93% | +1110.92% | 26 | 35 |
| before 2010 | 947 | +12.21% | -2.14% | 47% | -53.11% | +543.87% | 25 | 62 |

## Strategy vs buy-and-hold of the same asset · 2010-now (decides the exit)

| | Median CAGR | Median max drawdown |
|---|---:|---:|
| Breakout + 30-week exit | +3.59% | -44.55% |
| Buy and hold | +11.75% | -65.74% |

174 assets; median time invested 36%. Better return per unit of drawdown than buy-and-hold on 28% of the assets (pass: 60%); higher CAGR on 19%.

Passes: **no**

**Verdict:** the signal does not add to simply being in stage 2; the 30-week exit does not beat buy-and-hold per unit of drawdown.

## The six names of the screen (week ending 2026-12-18)

| Ticker | Close | 30-week SMA | Above SMA | Stage 2 | Mansfield RS | Signal this week | Open trade |
|---|---:|---:|---:|---|---:|---|---|
| PANW | 487.45 | 354.80 | +37.39% | yes | +75.21% | yes | yes |
| NET | 374.83 | 293.52 | +27.70% | yes | +49.26% | no | yes |
| NOC | 560.67 | 535.84 | +4.63% | yes | -4.77% | no | no |
| NBIX | 161.34 | 158.45 | +1.83% | yes | +8.01% | no | yes |
| CELH | 35.80 | 30.23 | +18.44% | yes | -0.41% | no | no |
| RAL | no data | | | | | | |

Signals in the week ending 2026-12-18: CSCO, PANW
