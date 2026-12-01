# Signal lab: RSI, MACD, volume and context as buy signals

79 assets (watchlist Blue + the 30 of the Light CT test). Edge = mean return after the signal minus the mean after any day in the same context (above / below SMA 200). Judged on 2010-now; passes with a positive edge at 20 and 60 sessions on 60%+ of assets and t >= 2.7 across assets.

## 2010-now (decides)

Batch 1 (RSI, MACD, volume) above the line, batch 2 (Ichimoku, hammers, weekly confirmation) below it.

| Signal | Assets | Signals | 20 d edge vs same context | positive | t | 60 d edge vs same context | positive | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| RSI 14 below 30 | 79 | 2717 | +1.41% | 73% | 2.0 | +2.27% | 75% | 2.6 | no |
| RSI 14 below 30 + volume > 1.5x | 79 | 1272 | -0.29% | 51% | -0.4 | +2.31% | 68% | 2.1 | no |
| RSI 14 below 30, above SMA 200 | 75 | 452 | +1.06% | 55% | 0.7 | +2.95% | 65% | 2.5 | no |
| RSI 14 below 30, below SMA 200 | 79 | 2265 | +1.60% | 71% | 2.0 | +2.29% | 77% | 2.5 | no |
| Weekly RSI 14 below 30 | 74 | 331 | +4.04% | 68% | 2.9 | +3.81% | 69% | 2.2 | no |
| RSI 2 below 10, above SMA 200 | 79 | 9101 | +0.46% | 68% | 1.9 | +0.37% | 78% | 0.8 | no |
| MACD cross up below zero | 79 | 5833 | -0.12% | 65% | -0.5 | +0.53% | 68% | 1.4 | no |
| MACD cross up, above SMA 200 | 79 | 7754 | -0.01% | 38% | -0.1 | -0.38% | 37% | -1.1 | no |
| **batch 2** | | | | | | | | | |
| Ichimoku: close breaks above the cloud, Tenkan > Kijun | 79 | 4049 | +0.38% | 47% | 0.8 | -0.61% | 38% | -0.8 | no |
| Ichimoku: Tenkan crosses above Kijun, above the cloud | 79 | 3449 | -0.12% | 48% | -0.3 | -1.71% | 37% | -3.2 | no |
| Weekly Ichimoku: close breaks above the weekly cloud | 78 | 674 | +1.52% | 45% | 0.8 | +4.21% | 50% | 1.6 | no |
| Hammer in a downtrend + confirmation close above its high | 79 | 1659 | -0.12% | 53% | -0.2 | +1.65% | 61% | 2.0 | no |
| Weekly hammer + confirming week | 73 | 361 | +1.76% | 62% | 1.6 | +1.98% | 58% | 0.8 | no |
| Weekly RSI < 30 + next week up (confirmation) | 67 | 191 | +1.67% | 55% | 1.2 | +0.58% | 54% | 0.3 | no |

## Before 2010 (reference)

Batch 1 (RSI, MACD, volume) above the line, batch 2 (Ichimoku, hammers, weekly confirmation) below it.

| Signal | Assets | Signals | 20 d edge vs same context | positive | t | 60 d edge vs same context | positive | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| RSI 14 below 30 | 57 | 1661 | +1.89% | 67% | 3.0 | +2.84% | 74% | 2.2 | no |
| RSI 14 below 30 + volume > 1.5x | 57 | 718 | +2.47% | 58% | 1.9 | +4.23% | 65% | 1.3 | no |
| RSI 14 below 30, above SMA 200 | 54 | 207 | +1.89% | 72% | 2.1 | +4.47% | 72% | 3.2 | no |
| RSI 14 below 30, below SMA 200 | 57 | 1454 | +1.90% | 67% | 2.8 | +2.49% | 74% | 1.8 | no |
| Weekly RSI 14 below 30 | 54 | 283 | +2.97% | 80% | 2.6 | +4.49% | 70% | 2.6 | no |
| RSI 2 below 10, above SMA 200 | 57 | 5537 | +0.56% | 75% | 4.1 | +0.76% | 72% | 3.6 | yes |
| MACD cross up below zero | 57 | 3800 | +0.06% | 56% | 0.3 | +0.27% | 65% | 0.9 | no |
| MACD cross up, above SMA 200 | 57 | 4901 | -0.58% | 42% | -1.7 | -0.79% | 30% | -2.0 | no |
| **batch 2** | | | | | | | | | |
| Ichimoku: close breaks above the cloud, Tenkan > Kijun | 57 | 2777 | -0.62% | 40% | -1.7 | -0.55% | 47% | -1.2 | no |
| Ichimoku: Tenkan crosses above Kijun, above the cloud | 57 | 2105 | +0.14% | 40% | 0.2 | -0.57% | 39% | -1.0 | no |
| Weekly Ichimoku: close breaks above the weekly cloud | 56 | 517 | -1.57% | 38% | -2.3 | -1.08% | 41% | -1.0 | no |
| Hammer in a downtrend + confirmation close above its high | 56 | 936 | -0.59% | 41% | -1.2 | +1.23% | 50% | 0.9 | no |
| Weekly hammer + confirming week | 54 | 225 | -2.16% | 35% | -1.9 | -4.02% | 31% | -2.1 | no |
| Weekly RSI < 30 + next week up (confirmation) | 47 | 160 | +2.61% | 66% | 2.0 | +3.64% | 64% | 1.9 | no |

## Signals on the last close

- ASTS: MACD cross up below zero, Weekly RSI < 30 + next week up (confirmation)
- BA: Hammer in a downtrend + confirmation close above its high
- BATL: Hammer in a downtrend + confirmation close above its high
- CDE: MACD cross up below zero
- CSCO: Hammer in a downtrend + confirmation close above its high
- DT: Weekly Ichimoku: close breaks above the weekly cloud
- DVN: MACD cross up below zero
- EEM: MACD cross up below zero
- IBM: MACD cross up below zero, MACD cross up, above SMA 200
- IREN: MACD cross up below zero, Weekly RSI < 30 + next week up (confirmation)
- IWM: MACD cross up below zero
- MC.PA: MACD cross up below zero
- META: MACD cross up below zero, MACD cross up, above SMA 200
- MP: Hammer in a downtrend + confirmation close above its high
- NOVO-B.CO: MACD cross up, above SMA 200, Ichimoku: close breaks above the cloud, Tenkan > Kijun
- NVDA: MACD cross up below zero, Hammer in a downtrend + confirmation close above its high
- PTON: MACD cross up, above SMA 200
- PYPL: Weekly Ichimoku: close breaks above the weekly cloud
- QQQ: MACD cross up below zero
- RCAT: Weekly RSI < 30 + next week up (confirmation)
- RHM.DE: MACD cross up below zero
- SPY: Hammer in a downtrend + confirmation close above its high
- SZU.DE: MACD cross up below zero
- VG: MACD cross up below zero
- XLI: MACD cross up below zero, Hammer in a downtrend + confirmation close above its high
- XLK: MACD cross up below zero, Hammer in a downtrend + confirmation close above its high
