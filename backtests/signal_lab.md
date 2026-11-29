# Signal lab: RSI, MACD, volume and context as buy signals

78 assets (watchlist Blue + the 30 of the Light CT test). Edge = mean return after the signal minus the mean after any day in the same context (above / below SMA 200). Judged on 2010-now; passes with a positive edge at 20 and 60 sessions on 60%+ of assets and t >= 2.7 across assets.

## 2010-now (decides)

Batch 1 (RSI, MACD, volume) above the line, batch 2 (Ichimoku, hammers, weekly confirmation) below it.

| Signal | Assets | Signals | 20 d edge vs same context | positive | t | 60 d edge vs same context | positive | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| RSI 14 below 30 | 78 | 2702 | +1.37% | 72% | 1.9 | +2.23% | 74% | 2.6 | no |
| RSI 14 below 30 + volume > 1.5x | 78 | 1268 | -0.25% | 53% | -0.3 | +2.36% | 69% | 2.1 | no |
| RSI 14 below 30, above SMA 200 | 74 | 450 | +1.13% | 55% | 0.7 | +2.74% | 65% | 2.3 | no |
| RSI 14 below 30, below SMA 200 | 78 | 2252 | +1.55% | 71% | 1.9 | +2.28% | 77% | 2.5 | no |
| Weekly RSI 14 below 30 | 73 | 329 | +3.73% | 67% | 2.7 | +3.52% | 68% | 2.0 | no |
| RSI 2 below 10, above SMA 200 | 78 | 9067 | +0.44% | 69% | 1.8 | +0.31% | 78% | 0.7 | no |
| MACD cross up below zero | 78 | 5806 | -0.14% | 64% | -0.5 | +0.50% | 68% | 1.3 | no |
| MACD cross up, above SMA 200 | 78 | 7734 | +0.01% | 38% | 0.0 | -0.37% | 38% | -1.1 | no |
| **batch 2** | | | | | | | | | |
| Ichimoku: close breaks above the cloud, Tenkan > Kijun | 78 | 4027 | +0.45% | 47% | 0.9 | -0.57% | 38% | -0.7 | no |
| Ichimoku: Tenkan crosses above Kijun, above the cloud | 78 | 3443 | -0.13% | 46% | -0.3 | -1.75% | 36% | -3.2 | no |
| Weekly Ichimoku: close breaks above the weekly cloud | 77 | 669 | +1.50% | 44% | 0.8 | +4.20% | 49% | 1.6 | no |
| Hammer in a downtrend + confirmation close above its high | 78 | 1648 | +0.03% | 54% | 0.0 | +1.54% | 63% | 1.8 | no |
| Weekly hammer + confirming week | 73 | 360 | +1.76% | 62% | 1.6 | +1.98% | 58% | 0.8 | no |
| Weekly RSI < 30 + next week up (confirmation) | 66 | 189 | +1.50% | 55% | 1.1 | +0.45% | 53% | 0.2 | no |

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
| Ichimoku: close breaks above the cloud, Tenkan > Kijun | 57 | 2774 | -0.60% | 42% | -1.7 | -0.54% | 47% | -1.1 | no |
| Ichimoku: Tenkan crosses above Kijun, above the cloud | 57 | 2099 | +0.15% | 35% | 0.2 | -0.49% | 39% | -0.9 | no |
| Weekly Ichimoku: close breaks above the weekly cloud | 56 | 517 | -1.59% | 38% | -2.3 | -1.10% | 41% | -1.0 | no |
| Hammer in a downtrend + confirmation close above its high | 56 | 926 | -0.64% | 46% | -1.3 | +1.22% | 50% | 0.9 | no |
| Weekly hammer + confirming week | 54 | 231 | -1.75% | 35% | -1.9 | -3.77% | 33% | -2.1 | no |
| Weekly RSI < 30 + next week up (confirmation) | 47 | 160 | +2.61% | 66% | 2.0 | +3.64% | 64% | 1.9 | no |

## Signals on the last close

- AAPL: MACD cross up, above SMA 200
- ABT: Weekly Ichimoku: close breaks above the weekly cloud
- ASTS: MACD cross up below zero, Weekly RSI < 30 + next week up (confirmation)
- BA: Weekly RSI < 30 + next week up (confirmation)
- BATL: Hammer in a downtrend + confirmation close above its high
- CSCO: MACD cross up below zero
- DT: Weekly Ichimoku: close breaks above the weekly cloud
- IREN: MACD cross up below zero, Weekly RSI < 30 + next week up (confirmation)
- MC.PA: MACD cross up below zero
- META: MACD cross up below zero, MACD cross up, above SMA 200
- MP: Hammer in a downtrend + confirmation close above its high
- NOVO-B.CO: MACD cross up, above SMA 200, Ichimoku: close breaks above the cloud, Tenkan > Kijun
- NVDA: Weekly RSI < 30 + next week up (confirmation)
- PTON: MACD cross up, above SMA 200
- PYPL: Weekly Ichimoku: close breaks above the weekly cloud
- RCAT: Weekly RSI < 30 + next week up (confirmation)
- RHM.DE: MACD cross up below zero
- SZU.DE: MACD cross up below zero
- TLT: Ichimoku: Tenkan crosses above Kijun, above the cloud
