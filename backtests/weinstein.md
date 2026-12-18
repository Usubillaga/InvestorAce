# Weinstein Stage 2 breakout: back test

177 assets (InvestorAce universe + watchlist Blue + the six of the screen), weekly bars from daily data since 1993. Signal at the weekly close, entry at the next week's open. Edge = mean close-to-close return after the signal minus the mean after any stage-2 week of the same asset. Judged on 2010-now. The universe is today's list (survivorship risk). Equity starts at the first in-period open. Both accounts pay 0.1% per execution with zero cash yield and no sale fee on open marks.

## Stage 2 + 13W breakout + upper quarter + RS > 0 · 2010-now (decides)

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 176 | 8152 | -0.05% | 44% | -0.1 |
| 13 w | 175 | 8100 | -1.37% | 39% | -1.9 |
| 26 w | 175 | 8030 | -4.62% | 37% | -2.4 |

Passes: **no**

## Stage 2 + 13W breakout + upper quarter + RS > 0 · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 101 | 3568 | -2.26% | 27% | -3.2 |
| 13 w | 101 | 3518 | -2.02% | 34% | -2.5 |
| 26 w | 97 | 3396 | -2.18% | 36% | -2.0 |

Passes: **no**

## same without the RS filter · 2010-now

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 176 | 8835 | -0.23% | 40% | -0.6 |
| 13 w | 176 | 8780 | -1.34% | 39% | -2.2 |
| 26 w | 176 | 8706 | -2.81% | 35% | -2.6 |

Passes: **no**

## same without the RS filter · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 102 | 3893 | -1.95% | 25% | -2.9 |
| 13 w | 101 | 3827 | -1.44% | 38% | -1.9 |
| 26 w | 97 | 3687 | -0.89% | 36% | -0.9 |

Passes: **no**

## primary + volume >= 2x 10-week mean · 2010-now

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 149 | 639 | +0.05% | 54% | 0.1 |
| 13 w | 149 | 637 | -0.07% | 47% | -0.1 |
| 26 w | 149 | 636 | -2.57% | 47% | -1.7 |

Passes: **no**

## primary + volume >= 2x 10-week mean · before 2010

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 91 | 395 | -0.22% | 45% | -0.2 |
| 13 w | 89 | 388 | +0.76% | 46% | 0.4 |
| 26 w | 85 | 376 | +4.21% | 49% | 1.7 |

Passes: **no**

## Primary signal by distance above the 30-week SMA · 2010-now (reference)

### Within 25%

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 163 | 5801 | +0.18% | 44% | 0.4 |
| 13 w | 163 | 5777 | +0.14% | 44% | 0.1 |
| 26 w | 161 | 5733 | -1.25% | 40% | -0.9 |

Passes: **no**

### More than 25% ("extended")

| Horizon | Assets | Signals | Edge vs any stage-2 week | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 4 w | 161 | 2351 | -1.10% | 40% | -2.0 |
| 13 w | 159 | 2323 | -2.70% | 42% | -2.7 |
| 26 w | 157 | 2297 | -5.86% | 39% | -2.6 |

Passes: **no**

## Trades with the 30-week SMA exit (sell at the next open after a weekly close below it)

| Period | Trades | Mean | Median | Win rate | Worst | Best | Weeks held | Still open |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2010-now | 1802 | +13.15% | -1.56% | 46% | -72.93% | +1110.92% | 26 | 37 |
| before 2010 | 945 | +12.29% | -2.05% | 47% | -53.11% | +543.87% | 25 | 62 |

## Strategy vs buy-and-hold of the same asset · 2010-now (decides the exit)

| | Median CAGR | Median max drawdown |
|---|---:|---:|
| Breakout + 30-week exit | +3.71% | -44.55% |
| Buy and hold | +12.00% | -65.61% |

174 assets; median time invested 36%. Better return per unit of drawdown than buy-and-hold on 28% of the assets (pass: 60%); higher CAGR on 18%.

Passes: **no**

**Verdict:** the signal does not add to simply being in stage 2; the 30-week exit does not beat buy-and-hold per unit of drawdown.

## The six names of the screen (week ending 2026-12-11)

| Ticker | Close | 30-week SMA | Above SMA | Stage 2 | Mansfield RS | Signal this week | Open trade |
|---|---:|---:|---:|---|---:|---|---|
| PANW | 439.82 | 347.23 | +26.66% | yes | +66.67% | no | yes |
| NET | 309.43 | 288.24 | +7.35% | yes | +28.95% | no | yes |
| NOC | 568.49 | 535.42 | +6.18% | yes | -0.35% | no | no |
| NBIX | 166.64 | 158.29 | +5.27% | yes | +15.37% | no | yes |
| CELH | 35.41 | 30.04 | +17.89% | no | +1.24% | no | no |
| RAL | no data | | | | | | |

Signals in the week ending 2026-12-11: AWR
