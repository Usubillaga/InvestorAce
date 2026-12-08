# Sector dispersion: what follows a +2σ reading?

Nine sector SPDRs and SPY, 1998-12-22 → 2026-12-07 (7032 sessions). Dispersion = annualized cross-sectional volatility of the sector returns over 21 sessions; z against 1260 sessions. 11 episodes with z ≥ 2 (first day after 21 sessions below). Bootstrap against random dates (5000 draws, two-sided). A hypothesis holds only with p < 0.05 and the same sign in 1999-2012 and 2013-now.

**Now (2026-12-07):** dispersion 19.31, z 1.75, average pair correlation 0.48, SPY 21 sessions -1.62%.

## 5 sessions after the signal

| Hypothesis | n | After signal | All days | Difference | p | 1999-2012 | 2013-now | Holds |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| H1 SPY return | 11 | -0.26% | +0.23% | -0.48% | 0.463 | -0.09% | -0.58% | no |
| H2 equal-weight sectors minus SPY | 11 | -0.07% | +0.00% | -0.08% | 0.646 | -0.12% | -0.05% | no |
| H3 worst minus best sector (reversal) | 11 | +0.23% | -0.00% | +0.23% | 0.832 | -3.34% | +0.61% | no |
| H4 SPY realized volatility | 11 | +29.25% | +14.58% | +14.67% | 0.004 | +12.58% | +15.92% | yes |

## 21 sessions after the signal

| Hypothesis | n | After signal | All days | Difference | p | 1999-2012 | 2013-now | Holds |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| H1 SPY return | 11 | +1.69% | +0.94% | +0.75% | 0.551 | +3.41% | +0.26% | no |
| H2 equal-weight sectors minus SPY | 11 | +0.17% | +0.01% | +0.16% | 0.625 | +0.11% | +0.25% | no |
| H3 worst minus best sector (reversal) | 11 | -2.63% | -0.05% | -2.58% | 0.208 | -5.76% | -2.37% | no |
| H4 SPY realized volatility | 11 | +23.80% | +15.43% | +8.36% | 0.020 | +8.53% | +9.34% | yes |

## 63 sessions after the signal

| Hypothesis | n | After signal | All days | Difference | p | 1999-2012 | 2013-now | Holds |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| H1 SPY return | 10 | +7.05% | +2.87% | +4.18% | 0.077 | -6.30% | +4.71% | no |
| H2 equal-weight sectors minus SPY | 10 | +0.07% | -0.03% | +0.10% | 0.882 | +1.46% | +0.24% | no |
| H3 worst minus best sector (reversal) | 10 | +0.86% | +0.78% | +0.08% | 0.983 | -7.17% | +0.67% | no |
| H4 SPY realized volatility | 10 | +18.61% | +15.98% | +2.63% | 0.379 | +4.34% | +3.37% | no |

## Episodes

| Date | Dispersion | z | Pair corr | SPY +5 | SPY +21 | SPY +63 |
|---|---:|---:|---:|---:|---:|---:|
| 2007-11-12 | 14.74 | 2.45 | 0.7 | +0.04% | +3.95% | -4.60% |
| 2014-11-28 | 12.29 | 2.03 | 0.2 | +0.39% | +0.75% | +2.45% |
| 2016-01-28 | 13.49 | 2.26 | 0.75 | +1.32% | +2.35% | +10.26% |
| 2016-11-10 | 12.96 | 2.11 | 0.35 | +0.95% | +4.30% | +7.94% |
| 2018-10-24 | 14.44 | 2.44 | 0.53 | +2.00% | -0.78% | -0.01% |
| 2020-03-09 | 20.23 | 4.96 | 0.9 | -12.54% | -2.75% | +18.55% |
| 2020-11-09 | 21.85 | 2.38 | 0.58 | +2.26% | +3.47% | +10.49% |
| 2025-04-24 | 20.35 | 2.06 | 0.84 | +2.15% | +5.93% | +16.88% |
| 2026-04-24 | 18.23 | 2.01 | 0.22 | +0.94% | +5.13% | +3.79% |
| 2026-06-05 | 18.57 | 2.06 | 0.12 | +0.57% | +1.32% | +4.69% |
| 2026-11-04 | 21.0 | 2.48 | 0.11 | -0.91% | -5.05% | — |

**Verdict:** at least one hypothesis holds (see the tables; with twelve tests one hit is expected by chance).
