# Hammer + volume confirmation ("Calmar diario"): back test

79 assets (watchlist Blue + the 30 of the Light CT test), daily bars since 1993. Signal at the close of the confirming day, entry at the next open, one position per asset, 0.1% per side. Edge = mean return after the signal minus the mean after any day in the same context (above / below SMA 200). Judged on 2010-now.

## 2010-now (decides)

| Horizon | Assets | Signals | Edge vs same context | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 5 d | 79 | 1575 | +0.12% | 42% | 0.4 |
| 20 d | 79 | 1571 | -0.36% | 49% | -0.4 |
| 60 d | 79 | 1558 | -0.53% | 38% | -0.3 |

Signal passes: **no**

| Exit | Trades | Mean | Median | Win rate | Worst | Sessions held | Still open | vs holding same bars | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| +30% only (Pine as is) | 451 | +24.28% | +29.74% | 92% | -95.04% | 443 | 53 | -0.21% | -1.1 | no |
| +30%, stop hammer low | 1179 | +2.33% | -2.92% | 21% | -48.10% | 61 | 15 | -0.39% | -6.0 | no |
| +30%, stop, 60 sessions | 1368 | +0.78% | -2.27% | 29% | -48.10% | 27 | 0 | -0.37% | -7.1 | no |
| +15%, stop, 40 sessions | 1425 | +0.47% | -1.88% | 35% | -48.10% | 19 | 0 | -0.33% | -5.5 | no |
| 20 sessions, no stop | 1443 | +0.76% | +0.87% | 57% | -68.63% | 20 | 0 | -0.20% | -407.9 | no |

## Before 2010 (reference)

| Horizon | Assets | Signals | Edge vs same context | Assets positive | t |
|---|---:|---:|---:|---:|---:|
| 5 d | 56 | 1063 | -0.13% | 43% | -0.9 |
| 20 d | 56 | 1063 | -0.32% | 34% | -1.4 |
| 60 d | 56 | 1063 | -0.24% | 45% | -0.5 |

Signal passes: **no**

| Exit | Trades | Mean | Median | Win rate | Worst | Sessions held | Still open | vs holding same bars | t | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| +30% only (Pine as is) | 280 | +30.39% | +29.74% | 100% | -93.39% | 667 | 1 | -0.50% | -3.3 | no |
| +30%, stop hammer low | 819 | +2.41% | -3.59% | 21% | -26.94% | 58 | 0 | -0.54% | -7.1 | no |
| +30%, stop, 60 sessions | 959 | +0.96% | -2.82% | 30% | -21.47% | 27 | 0 | -0.41% | -7.2 | no |
| +15%, stop, 40 sessions | 1010 | +0.72% | -2.40% | 34% | -17.53% | 18 | 0 | -0.30% | -5.1 | no |
| 20 sessions, no stop | 1009 | +0.70% | +0.68% | 55% | -27.94% | 20 | 0 | -0.20% | -367.7 | no |

**Verdict:** the signal does not pass; no exit beats holding the same bars.

## Signals in the last 7 days

- EEM: 2026-12-03
- MP: 2026-12-02
- VG: 2026-12-01
- XLI: 2026-12-01
