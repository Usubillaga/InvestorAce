# Divergence Stack Scanner and RSI divergence: back test

79 assets (watchlist Blue + the 30 of the Light CT test), daily bars. Entry at the close of the bar on which the signal first shows (the pivot needs 5 bars). Edge = mean return after the signal minus the mean after any day in the same context (above / below SMA 200). Judged on 2010-now; a bull signal passes with a positive edge at 20 and 60 sessions on 60%+ of the assets and t >= 2.8; a bear signal with the mirror.

## 2010-now (decides)

| Signal | Assets | Signals | 10 d edge | 20 d edge | positive | t | 60 d edge | positive | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Stack 3+ (WATCH or better) | 79 | 1439 | -0.01% | +0.41% | 54% | 1.0 | +0.12% | 54% | 0.2 | no |
| Stack READY on appearance | 78 | 549 | +0.28% | +1.18% | 58% | 1.4 | +0.86% | 49% | 0.5 | no |
| Stack READY incl. later confirmation | 79 | 718 | +0.33% | +0.98% | 62% | 1.2 | +0.81% | 48% | 0.6 | no |
| RSI divergence alone | 79 | 1495 | -0.07% | +1.16% | 63% | 2.0 | +0.95% | 54% | 0.8 | no |
| RSI divergence, confirmed close | 79 | 1352 | +0.43% | +1.11% | 56% | 2.0 | +1.11% | 57% | 0.8 | no |
| Stack 3+ (WATCH or better) (bear) | 79 | 2635 | -0.18% | -0.13% | 34% | -0.3 | -0.15% | 44% | -0.2 | no |
| Stack READY on appearance (bear) | 78 | 1224 | +0.41% | +0.08% | 41% | 0.1 | +2.55% | 49% | 1.2 | no |
| Stack READY incl. later confirmation (bear) | 79 | 1573 | +1.70% | +1.02% | 39% | 1.2 | +1.65% | 48% | 1.0 | no |
| RSI divergence alone (bear) | 79 | 2728 | +0.12% | -0.30% | 37% | -1.1 | -0.71% | 39% | -1.2 | no |
| RSI divergence, confirmed close (bear) | 79 | 2327 | +0.55% | +0.06% | 46% | 0.1 | -0.69% | 49% | -1.0 | no |

Bull signals traded as the panel draws them (stop at invalidation, target, at most 34 bars, 0.1% per side):

| Signal | Trades | Mean per trade | Win rate | Bars held | vs holding the same bars |
|---|---:|---:|---:|---:|---:|
| Stack 3+ (WATCH or better) | 1465 | +0.64% | 57% | 10.8 | +0.31% |
| Stack READY on appearance | 558 | +0.58% | 56% | 12.3 | +0.21% |
| Stack READY incl. later confirmation | 726 | +0.69% | 56% | 12.3 | +0.33% |
| RSI divergence alone | 1531 | +0.73% | 59% | 10.6 | +0.41% |
| RSI divergence, confirmed close | 1380 | +0.81% | 63% | 11.0 | +0.45% |

## Before 2010 (reference)

| Signal | Assets | Signals | 10 d edge | 20 d edge | positive | t | 60 d edge | positive | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Stack 3+ (WATCH or better) | 57 | 990 | -0.38% | -1.18% | 46% | -1.6 | -1.36% | 46% | -1.8 | no |
| Stack READY on appearance | 56 | 394 | +1.32% | -1.41% | 55% | -1.0 | -1.35% | 45% | -1.1 | no |
| Stack READY incl. later confirmation | 56 | 522 | +1.16% | -1.42% | 43% | -1.4 | -2.09% | 38% | -1.7 | no |
| RSI divergence alone | 57 | 1016 | -0.67% | -1.13% | 46% | -1.4 | -1.50% | 39% | -2.2 | no |
| RSI divergence, confirmed close | 57 | 894 | -0.80% | -1.61% | 46% | -1.5 | -1.42% | 39% | -2.5 | no |
| Stack 3+ (WATCH or better) (bear) | 57 | 1701 | +0.38% | -0.04% | 44% | -0.2 | -0.43% | 46% | -0.8 | no |
| Stack READY on appearance (bear) | 57 | 754 | +1.36% | +0.34% | 56% | 0.6 | -0.20% | 53% | -0.2 | no |
| Stack READY incl. later confirmation (bear) | 57 | 983 | +1.29% | +0.78% | 53% | 2.1 | +0.15% | 51% | 0.3 | no |
| RSI divergence alone (bear) | 57 | 1772 | +0.05% | -0.34% | 46% | -0.9 | -0.15% | 51% | -0.4 | no |
| RSI divergence, confirmed close (bear) | 57 | 1478 | +0.49% | +0.04% | 51% | 0.1 | -0.21% | 47% | -0.4 | no |

Bull signals traded as the panel draws them (stop at invalidation, target, at most 34 bars, 0.1% per side):

| Signal | Trades | Mean per trade | Win rate | Bars held | vs holding the same bars |
|---|---:|---:|---:|---:|---:|
| Stack 3+ (WATCH or better) | 1044 | +0.34% | 56% | 11.4 | -0.08% |
| Stack READY on appearance | 413 | +1.08% | 60% | 12.7 | +0.60% |
| Stack READY incl. later confirmation | 544 | +0.50% | 58% | 12.4 | +0.03% |
| RSI divergence alone | 1080 | -0.20% | 55% | 11.4 | -0.62% |
| RSI divergence, confirmed close | 953 | -0.19% | 61% | 11.7 | -0.62% |

**Verdict:** no signal passes the rule fixed before the run; research only.

## Signals in the last 7 days

- CSCO: Stack 3+ (WATCH or better), Stack READY on appearance, Stack READY incl. later confirmation, RSI divergence alone, RSI divergence, confirmed close
- JNJ: Stack 3+ (WATCH or better) (bear), Stack READY on appearance (bear), Stack READY incl. later confirmation (bear)
- NOVO-B.CO: RSI divergence alone (bear), RSI divergence, confirmed close (bear)
