# Hammer + volume confirmation ("Calmar diario"): back test

80 assets (watchlist Blue + the 30 of the Light CT test), daily bars since 1993. Signal at the close of the confirming day, entry at the next open, one position per asset, 0.1% per executed side for both legs. Open positions are marked without a sale. Edge = mean close-to-close return after the signal minus the mean after any day in the same context (above / below SMA 200). Judged on 2010-now.

## 2010-now (decides)

| Horizon | Assets | Signals | Edge vs same context | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 5 d | 80 | 1582 | -0.06% | 40% | -0.2 |
| 20 d | 80 | 1575 | -0.23% | 51% | -0.3 |
| 60 d | 80 | 1562 | -0.47% | 38% | -0.3 |

Signal passes: **no**

| Exit | Trades | Mean | Median | Win rate | Worst | Sessions held | Still open | vs holding same bars | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| +30% only (Pine as is) | 454 | +23.70% | +29.74% | 91% | -95.21% | 442 | 54 | +0.04% | 0.2 | no |
| +30%, stop hammer low | 1182 | +2.26% | -2.94% | 21% | -48.10% | 61 | 7 | -0.18% | -2.8 | no |
| +30%, stop, 60 sessions | 1378 | +0.73% | -2.30% | 29% | -48.10% | 27 | 0 | -0.17% | -3.2 | no |
| +15%, stop, 40 sessions | 1435 | +0.43% | -1.89% | 35% | -48.10% | 19 | 0 | -0.13% | -2.2 | no |
| 20 sessions, no stop | 1447 | +0.76% | +0.87% | 57% | -68.63% | 20 | 0 | +0.00% | — | no |

## Before 2010 (reference)

| Horizon | Assets | Signals | Edge vs same context | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 5 d | 56 | 1058 | -0.16% | 41% | -1.1 |
| 20 d | 56 | 1050 | -0.25% | 39% | -1.1 |
| 60 d | 56 | 1036 | -0.10% | 43% | -0.2 |

Signal passes: **no**

| Exit | Trades | Mean | Median | Win rate | Worst | Sessions held | Still open | vs holding same bars | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| +30% only (Pine as is) | 281 | +22.64% | +29.74% | 87% | -90.91% | 490 | 51 | -0.22% | -1.5 | no |
| +30%, stop hammer low | 813 | +2.41% | -3.48% | 22% | -26.94% | 56 | 22 | -0.28% | -3.9 | no |
| +30%, stop, 60 sessions | 950 | +1.12% | -2.76% | 30% | -21.47% | 27 | 0 | -0.19% | -3.4 | no |
| +15%, stop, 40 sessions | 1002 | +0.80% | -2.35% | 35% | -17.53% | 18 | 0 | -0.10% | -1.7 | no |
| 20 sessions, no stop | 997 | +0.81% | +0.72% | 55% | -27.94% | 20 | 0 | +0.00% | — | no |

**Verdict:** the signal does not pass; no exit beats holding the same bars.

## Signals in the last 7 days

- AWR: 2026-12-11
- QQQ: 2026-12-17
- XLK: 2026-12-17
